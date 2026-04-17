"""K 线采集服务（从 market_overview 读取股票列表并采集日K线）.

该服务承载原 `scripts/collect/collect_kline_from_stock_list.py` 的核心编排逻辑，
脚本层仅保留 CLI 入口与项目路径初始化。
"""

from __future__ import annotations

import argparse
import signal
import sys
import time
from concurrent.futures import Future
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median
from typing import Any, Dict, Optional, Set

from stock_collector.core.http_client import HttpClient
from stock_collector.core.mysql_db import MySQLDB
from stock_collector.core.storage import create_storage
from stock_collector.core.thread_pool_executor import get_thread_pool_executor
from stock_collector.data.history_data_manager import HistoryDataManager
from stock_collector.providers.eastmoney.collectors.history_market_trends import (
    collect_history_market_trends,
)
from stock_collector.services.kline_collection_support import (
    CheckpointManager,
    DataCacheManager,
    find_latest_checkpoint,
    get_stock_codes_from_market_overview,
)
from stock_collector.utils.Logger import get_logger
from stock_collector.utils.interval import Interval, sleep_interval
from stock_collector.utils.stock_code import normalize_stock_code

logger = get_logger(__name__)


def _get_project_root() -> Path:
    # src/stock_collector/services/kline_collection_service.py -> project root (parents[3])
    return Path(__file__).resolve().parents[3]


PROJECT_ROOT = _get_project_root()


def _last_trading_day_on_or_before(d: date) -> date:
    """返回不晚于给定日期的「最后交易日」（A 股按周一至周五，未考虑节假日）。"""
    w = d.weekday()  # 0=周一, 6=周日
    if w < 5:
        return d
    return d - timedelta(days=w - 4)


def _check_async_futures(
    async_futures: list[tuple[str, Future[int], Any]],
    *,
    cache_manager: Optional[DataCacheManager] = None,
) -> tuple[list[tuple[str, Future[int], Any]], dict[str, int]]:
    """非阻塞检查异步任务完成情况，只处理已完成的任务."""
    if not async_futures:
        return [], {}

    results: dict[str, int] = {}
    remaining: list[tuple[str, Future[int], Any]] = []

    for stock_code, future, data in async_futures:
        if not future.done():
            remaining.append((stock_code, future, data))
            continue

        try:
            saved_count = future.result()
            results[stock_code] = saved_count
        except Exception as e:
            results[stock_code] = -1
            logger.error(f"异步存库任务失败: {stock_code}, 错误: {str(e)}", exc_info=True)
            if cache_manager is not None:
                try:
                    cache_manager.save_failed_data(stock_code, data)
                    logger.info(f"已保存失败数据到缓存: {stock_code}")
                except Exception as cache_error:
                    logger.error(
                        f"保存失败数据到缓存失败: {stock_code}, 错误: {str(cache_error)}",
                        exc_info=True,
                    )

    return remaining, results


class KlineCollectionService:
    """日K线采集编排服务."""

    def __init__(self) -> None:
        self._running = True
        self._checkpoint_file: Optional[Path] = None
        self._processed_codes: Set[str] = set()
        self._checkpoint_manager: Optional[CheckpointManager] = None
        self._start_date: Optional[date] = None
        self._end_date: Optional[date] = None

    def _signal_handler(self, sig, frame) -> None:  # noqa: ANN001
        logger.info("接收到停止信号，正在保存进度并停止采集...")
        self._running = False

        if self._checkpoint_manager and self._processed_codes and self._end_date:
            try:
                self._checkpoint_manager.save(self._processed_codes, self._end_date)
                logger.info(
                    f"进度已保存，可以从上次位置继续（已处理 {len(self._processed_codes)} 只股票）"
                )
            except Exception as e:
                logger.error(f"保存进度失败: {e}", exc_info=True)

        raise KeyboardInterrupt("接收到停止信号")

    def run(self, argv: Optional[list[str]] = None) -> None:
        """从命令行参数运行采集."""
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        parser = argparse.ArgumentParser(
            description="从 stock_code 表读取股票代码并采集日K线数据",
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )

        parser.add_argument("--start-date", type=str, default=None)
        parser.add_argument("--end-date", type=str, default=None)
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument("--no-proxy", action="store_true")
        parser.add_argument(
            "--storage-type",
            type=str,
            default="mysql",
            choices=["mysql", "sqlite"],
        )
        parser.add_argument("--clear-checkpoint", action="store_true")
        parser.add_argument("--checkpoint-dir", type=str, default=None)
        parser.add_argument("--interval", type=float, default=12.0)
        parser.add_argument("--interval-variance", type=float, default=0.25)
        parser.add_argument("--fast-insert", action="store_true")
        parser.add_argument("--async-exec", action="store_true")
        parser.add_argument("--async-timeout", type=float, default=300.0)
        parser.add_argument("--max-pending-futures", type=int, default=10)
        parser.add_argument("--cache-dir", type=str, default=None)
        parser.add_argument("--clear-cache", action="store_true")
        parser.add_argument("--skip-cache-recovery", action="store_true")

        args = parser.parse_args(argv)

        # end_date
        if args.end_date:
            try:
                end_date = date.fromisoformat(args.end_date)
            except ValueError:
                logger.error(f"无效的结束日期格式: {args.end_date}，请使用 YYYY-MM-DD 格式")
                raise SystemExit(1)
        else:
            end_date = date.today()

        # start_date
        use_uniform_start_date = args.start_date is not None
        if use_uniform_start_date:
            try:
                start_date = date.fromisoformat(args.start_date)
            except ValueError:
                logger.error(f"无效的开始日期格式: {args.start_date}，请使用 YYYY-MM-DD 格式")
                raise SystemExit(1)
            if start_date > end_date:
                logger.error(f"开始日期 ({start_date}) 不能晚于结束日期 ({end_date})")
                raise SystemExit(1)
        else:
            start_date = None
            logger.info("将使用每只股票的上市日期作为开始日期（从 stock_instrument 表获取）")

        self._start_date = start_date if start_date else date(1970, 1, 1)
        self._end_date = end_date

        # checkpoint dir
        checkpoint_date = datetime.now().date()
        checkpoint_dir = (
            Path(args.checkpoint_dir) if args.checkpoint_dir else (PROJECT_ROOT / "data" / "checkpoints")
        )
        checkpoint_file = checkpoint_dir / f"collect_kline_from_stock_list_{checkpoint_date.isoformat()}.json"

        processed_codes: Set[str] = set()

        if args.clear_checkpoint:
            if checkpoint_file.exists():
                CheckpointManager(checkpoint_file).clear()
            logger.info("已清除检查点文件，将从头开始采集")
            checkpoint_manager = CheckpointManager(checkpoint_file)
        else:
            checkpoint_manager = CheckpointManager(checkpoint_file)
            cp_data = checkpoint_manager.load()
            if cp_data:
                cp_end = date.fromisoformat(cp_data["end_date"])
                if cp_end <= end_date:
                    processed_codes = set(cp_data.get("processed_codes", []))
                    logger.info("检测到未完成的采集任务，将从上次位置继续")
                    logger.info(f"已处理股票数: {len(processed_codes)}")
                else:
                    cp_data = None

            if not processed_codes:
                found = find_latest_checkpoint(checkpoint_dir, end_date)
                if found:
                    other_path, other_data = found
                    processed_codes = set(other_data.get("processed_codes", []))
                    if other_path != checkpoint_file:
                        checkpoint_file = other_path
                        checkpoint_manager = CheckpointManager(checkpoint_file)
                        logger.info(
                            f"使用历史检查点继续: {checkpoint_file.name} "
                            f"(end_date={other_data.get('end_date')}, 已处理 {len(processed_codes)} 只)"
                        )

        self._checkpoint_file = checkpoint_file
        self._checkpoint_manager = checkpoint_manager
        self._processed_codes = processed_codes

        logger.info("=" * 80)
        logger.info("开始从 market_overview 表采集日K线数据")
        logger.info("=" * 80)

        low = args.interval * (1 - args.interval_variance)
        high = args.interval * (1 + args.interval_variance)
        logger.info(
            f"参数: limit={args.limit}, use_proxy={not args.no_proxy}, storage_type={args.storage_type}, "
            f"interval={args.interval}s, async_exec={args.async_exec}, fast_insert={args.fast_insert}"
        )
        logger.info(f"采集频率: 每只股票约 {2*low:.0f}–{2*high:.0f} 秒/次（仍被封可加大 --interval）")

        # cache
        cache_dir = Path(args.cache_dir) if args.cache_dir else (PROJECT_ROOT / "data" / "cache" / "kline_failed")
        cache_manager = DataCacheManager(cache_dir)

        if args.clear_cache:
            cleared_count = cache_manager.clear_all_cache()
            logger.info(f"已清除 {cleared_count} 个缓存文件")

        if not args.skip_cache_recovery:
            cached_codes = cache_manager.list_cached_codes()
            if cached_codes:
                logger.info(f"发现 {len(cached_codes)} 个缓存的股票代码，开始恢复...")
                storage = create_storage(storage_type=args.storage_type)
                manager = HistoryDataManager(storage=storage)
                recovered_count = 0
                failed_count = 0
                for code in cached_codes:
                    try:
                        data = cache_manager.load_failed_data(code)
                        if data is None or len(data) == 0:
                            cache_manager.remove_cache(code)
                            continue
                        data_list = data.to_dict("records")
                        saved_count = manager.batch_insert(code, data_list, replace=True, optimize=True)
                        if saved_count > 0:
                            cache_manager.remove_cache(code)
                            recovered_count += 1
                        else:
                            failed_count += 1
                    except Exception as e:
                        failed_count += 1
                        logger.error(f"恢复失败: {code}, 错误: {str(e)}", exc_info=True)
                manager.close()
                logger.info(f"缓存恢复完成: 成功 {recovered_count}, 失败 {failed_count}")

        mysql_db = MySQLDB()
        manager: Optional[HistoryDataManager] = None
        client: Optional[HttpClient] = None

        try:
            stocks = get_stock_codes_from_market_overview(mysql_db, limit=args.limit)
            if not stocks:
                logger.warning("market_overview 表中没有股票数据")
                raise SystemExit(0)

            last_trading_day = _last_trading_day_on_or_before(end_date)
            try:
                sync_sql = "SELECT code FROM stock_history_data GROUP BY code HAVING MAX(`date`) >= %s"
                sync_rows = mysql_db.execute(sync_sql, (last_trading_day.isoformat(),), fetch=True)
                if sync_rows:
                    db_up_to_date = {normalize_stock_code(r["code"]) for r in sync_rows}
                    processed_codes |= db_up_to_date
                    self._processed_codes = processed_codes
            except Exception as e:
                logger.warning(f"查询库中已采集到 last_trading_day 的股票失败: {e}，继续使用检查点进度")

            remaining_stocks = [
                stock for stock in stocks if normalize_stock_code(stock["code"]) not in processed_codes
            ]
            if not remaining_stocks:
                logger.info("所有股票已处理完成")
                checkpoint_manager.clear()
                raise SystemExit(0)

            interval = Interval(base_interval=args.interval, variance=args.interval_variance)
            storage = create_storage(storage_type=args.storage_type)
            client = HttpClient() if not args.no_proxy else None
            manager = HistoryDataManager(storage=storage)

            success_count = 0
            error_count = 0
            skipped_already_up_to_date = 0
            skipped_listing_date_late = 0
            MAX_ERRORS = 100
            errors: list[str] = []

            start_time = time.perf_counter()
            MAX_ELAPSED_TIMES = 100
            elapsed_times: list[float] = []

            async_futures: list[tuple[str, Future[int], Any]] = []
            MAX_PENDING_FUTURES = args.max_pending_futures

            for stock in remaining_stocks:
                if not self._running:
                    checkpoint_manager.save(processed_codes, end_date)
                    break

                stock_code = normalize_stock_code(stock["code"])
                stock_name = stock.get("name", "未知")

                if use_uniform_start_date:
                    stock_start_date = start_date  # type: ignore[assignment]
                else:
                    listing_date = stock.get("listing_date")
                    if isinstance(listing_date, str):
                        try:
                            stock_start_date = date.fromisoformat(listing_date)
                        except ValueError:
                            stock_start_date = date(1970, 1, 1)
                    elif isinstance(listing_date, date):
                        stock_start_date = listing_date
                    else:
                        stock_start_date = date(1970, 1, 1)

                if stock_start_date > end_date:
                    processed_codes.add(stock_code)
                    self._processed_codes = processed_codes
                    skipped_listing_date_late += 1
                    continue

                latest_date = manager.get_latest_date(stock_code) if manager else None
                last_trading_day = _last_trading_day_on_or_before(end_date)
                if latest_date is not None and latest_date >= last_trading_day:
                    processed_codes.add(stock_code)
                    self._processed_codes = processed_codes
                    skipped_already_up_to_date += 1
                    continue

                if args.async_exec and async_futures:
                    async_futures, completed_results = _check_async_futures(
                        async_futures, cache_manager=cache_manager
                    )
                    for completed_code, saved_count in completed_results.items():
                        if saved_count >= 0:
                            success_count += 1
                        else:
                            error_count += 1
                            errors.append(f"{completed_code}: 异步存库任务失败（已保存到缓存）")
                            if len(errors) > MAX_ERRORS:
                                errors.pop(0)

                    if len(async_futures) >= MAX_PENDING_FUTURES:
                        logger.warning(
                            f"异步任务队列已满（{len(async_futures)}/{MAX_PENDING_FUTURES}），继续采集但可能影响性能"
                        )

                stock_start_time = time.perf_counter()

                try:
                    interval.sleep()
                    result = collect_history_market_trends(
                        code=stock_code,
                        start_date=stock_start_date,
                        end_date=end_date,
                        period="daily",
                        adjust="",
                        client=client,
                        storage=storage,
                        manager=manager,
                        use_proxy=None if not args.no_proxy else False,
                        replace_existing=True,
                        fast_insert=args.fast_insert,
                        async_exec=args.async_exec,
                    )

                    if args.async_exec:
                        data, future = result if isinstance(result, tuple) else (result, None)
                        if future is not None:
                            async_futures.append((stock_code, future, data))
                            processed_codes.add(stock_code)
                            self._processed_codes = processed_codes
                        else:
                            data_count = len(data) if data is not None and hasattr(data, "__len__") else 0
                            if data_count > 0:
                                cache_manager.save_failed_data(stock_code, data)
                                error_count += 1
                                errors.append(f"{stock_code} ({stock_name}): 存库任务提交失败")
                                if len(errors) > MAX_ERRORS:
                                    errors.pop(0)
                            processed_codes.add(stock_code)
                            self._processed_codes = processed_codes
                            continue
                    else:
                        success_count += 1
                        processed_codes.add(stock_code)
                        self._processed_codes = processed_codes

                    stock_elapsed = time.perf_counter() - stock_start_time
                    elapsed_times.append(stock_elapsed)
                    if len(elapsed_times) > MAX_ELAPSED_TIMES:
                        elapsed_times.pop(0)

                    if len(processed_codes) % 50 == 0:
                        checkpoint_manager.save(processed_codes, end_date)

                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    error_count += 1
                    errors.append(f"{stock_code} ({stock_name}): {str(e)}")
                    if len(errors) > MAX_ERRORS:
                        errors.pop(0)
                    processed_codes.add(stock_code)
                    self._processed_codes = processed_codes

                interval.sleep()

            # 等待异步任务
            if args.async_exec and async_futures:
                logger.info(f"等待 {len(async_futures)} 个异步存库任务完成...")
                start_wait_time = time.time()
                while async_futures:
                    if time.time() - start_wait_time > args.async_timeout:
                        logger.warning(
                            f"等待异步任务超时（{args.async_timeout}秒），仍有 {len(async_futures)} 个任务未完成"
                        )
                        break

                    async_futures, completed_results = _check_async_futures(
                        async_futures, cache_manager=cache_manager
                    )
                    for completed_code, saved_count in completed_results.items():
                        if saved_count >= 0:
                            success_count += 1
                        else:
                            error_count += 1
                            errors.append(f"{completed_code}: 异步存库任务失败（已保存到缓存）")
                            if len(errors) > MAX_ERRORS:
                                errors.pop(0)

                    if async_futures:
                        sleep_interval(0.5, variance=0.0)

            checkpoint_manager.save(processed_codes, end_date)

            total_elapsed = time.perf_counter() - start_time
            skipped_total = skipped_already_up_to_date + skipped_listing_date_late
            logger.info(
                f"采集完成: 总={len(stocks)}, 成功={success_count}, 失败={error_count}, 跳过={skipped_total}, "
                f"总耗时={total_elapsed:.2f}秒"
            )

            if errors:
                logger.warning(f"错误示例（最多10条）: {errors[:10]}")

            if error_count == 0:
                checkpoint_manager.clear()
                raise SystemExit(0)
            raise SystemExit(1)

        except KeyboardInterrupt:
            logger.info("接收到中断信号，正在保存进度并停止...")
            self._running = False
            if self._checkpoint_manager and self._processed_codes:
                self._checkpoint_manager.save(self._processed_codes, end_date)
            raise SystemExit(130)

        finally:
            mysql_db.close()
            if manager is not None:
                try:
                    manager.close()
                except Exception:
                    pass
            if client is not None and hasattr(client, "close"):
                try:
                    client.close()
                except Exception:
                    pass


def run_kline_collection(argv: Optional[list[str]] = None) -> None:
    """脚本入口调用的便捷函数."""
    KlineCollectionService().run(argv=argv)

