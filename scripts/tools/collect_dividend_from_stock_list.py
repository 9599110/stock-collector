#!/usr/bin/env python3
"""
从 stock_code 表读取股票代码并批量采集分红数据脚本.

此脚本用于从 stock_code 表中读取所有股票代码，然后对每个股票采集分红数据。

功能特点：
1. 从 stock_code 表读取所有股票代码（code, name, jys 字段）
2. 对每个股票调用 collect_stock_dividend_info 采集分红数据
3. 支持断点续传功能
4. 使用 Interval 工具控制请求间隔，避免被反爬虫检测
5. 支持指定采集数量限制（测试用）

断点续传功能：
- 脚本支持异常退出后从上次采集位置继续
- 进度保存在 data/checkpoints/collect_dividend_from_stock_list_YYYY-MM-DD.json
- 默认自动启用断点续传，如果检测到未完成的采集任务会自动继续
- 使用 --clear-checkpoint 可以清除检查点，从头开始采集

使用方式：
1. 直接运行（手动执行）:
   python scripts/tools/collect_dividend_from_stock_list.py

2. 指定只采集前10只股票（测试用）:
   python scripts/tools/collect_dividend_from_stock_list.py --limit 10

3. 不使用代理:
   python scripts/tools/collect_dividend_from_stock_list.py --no-proxy

4. 清除检查点，从头开始采集:
   python scripts/tools/collect_dividend_from_stock_list.py --clear-checkpoint

5. 设置请求间隔:
   python scripts/tools/collect_dividend_from_stock_list.py --interval 2.0 --variance 0.5

6. 定时任务（使用 cron）:
   在 crontab 中添加：
   30 2 * * 0 /path/to/python /path/to/scripts/tools/collect_dividend_from_stock_list.py
   （每周日凌晨 2:30 执行，更新分红数据）

注意：
- 脚本默认启用异步执行存库任务，提高整体性能（2-3倍提升）
- 数据采集和存库操作分离，采集完成后立即开始下一只股票的采集
- 存库任务在后台线程池中异步执行，停止脚本前会自动等待所有任务完成
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
import time
from concurrent.futures import Future
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional, Set, Tuple, List, Dict, Any

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

# 标准库
# 第三方库

# 核心模块
from stock_collector.core.mysql_db import MySQLDB
from stock_collector.core.http_client import HttpClient
from stock_collector.core.thread_pool_executor import get_thread_pool_executor
from stock_collector.utils.Logger import get_logger
from stock_collector.utils.interval import Interval, sleep_interval

# 导入分红采集相关函数（从同目录下的 collect_dividend_info.py）
# 使用 sys.path 添加当前目录，然后导入模块
tools_dir = Path(__file__).parent
if str(tools_dir) not in sys.path:
    sys.path.insert(0, str(tools_dir))

# 导入 collect_dividend_info 模块中的函数
# 注意：需要避免执行 typer app，所以只导入需要的函数
from collect_dividend_info import collect_stock_dividend_info
from stock_collector.data.dividend_data_manager import DividendDataManager

logger = get_logger(__name__)

# 全局变量，用于信号处理
_running = True
_checkpoint_file: Optional[Path] = None
_processed_codes: Set[str] = set()
_checkpoint_manager: Optional["CheckpointManager"] = None


def _check_async_futures(
    async_futures: List[Tuple[str, Future[int]]],
    logger=None,
) -> Tuple[List[Tuple[str, Future[int]]], Dict[str, int]]:
    """
    非阻塞检查异步任务完成情况，只处理已完成的任务.
    
    此函数不会阻塞采集线程，只检查已完成的任务并返回结果。
    
    Args:
        async_futures: 异步任务列表，每个元素是 (stock_code, future) 元组
        logger: 日志记录器，如果为 None 则使用全局 logger
        
    Returns:
        (remaining_futures, results) 元组
        - remaining_futures: 未完成的任务列表
        - results: 已完成任务的结果字典，键是股票代码，值是成功保存的条数（失败为-1）
    """
    if logger is None:
        logger = get_logger(__name__)
    
    if not async_futures:
        return [], {}
    
    results: Dict[str, int] = {}
    remaining_futures: List[Tuple[str, Future[int]]] = []
    
    for stock_code, future in async_futures:
        if future.done():
            # 任务已完成，检查结果
            try:
                saved_count = future.result()  # 获取结果，如果有异常会抛出
                results[stock_code] = saved_count
                if saved_count > 0:
                    logger.debug(
                        f"异步存库任务完成: {stock_code}, 保存 {saved_count} 条数据"
                    )
                else:
                    logger.warning(
                        f"异步存库任务完成: {stock_code}, 但保存条数为 0（可能数据已存在）"
                    )
            except Exception as e:
                # 任务失败
                results[stock_code] = -1
                logger.error(
                    f"异步存库任务失败: {stock_code}, 错误: {str(e)}", exc_info=True
                )
        else:
            # 任务未完成，保留在列表中
            remaining_futures.append((stock_code, future))
    
    if results:
        success_count = sum(1 for v in results.values() if v > 0)
        error_count = sum(1 for v in results.values() if v == -1)
        logger.debug(
            f"异步任务检查: 已完成 {len(results)}, 成功 {success_count}, 失败 {error_count}, "
            f"待完成 {len(remaining_futures)}"
        )
    
    return remaining_futures, results


class CheckpointManager:
    """进度检查点管理器，用于断点续传."""

    def __init__(self, checkpoint_file: Path):
        """
        初始化检查点管理器.

        Args:
            checkpoint_file: 检查点文件路径
        """
        self.checkpoint_file = checkpoint_file
        self.checkpoint_file.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> Optional[dict]:
        """
        加载检查点数据.

        Returns:
            检查点数据字典，包含 processed_codes 等，如果文件不存在则返回 None
        """
        if not self.checkpoint_file.exists():
            return None

        try:
            with open(self.checkpoint_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                logger.info(f"成功加载检查点文件: {self.checkpoint_file}")
                logger.info(
                    f"检查点信息: 已处理股票数={len(data.get('processed_codes', []))}"
                )
                return data
        except Exception as e:
            logger.warning(f"加载检查点文件失败: {e}")
            return None

    def save(self, processed_codes: Set[str]) -> None:
        """
        保存检查点数据.

        Args:
            processed_codes: 已处理的股票代码集合（Set，无序）

        注意：
            - processed_codes 是集合（Set），集合是无序的
            - 保存时转换为排序后的列表，提高可读性和一致性
            - 加载时转换为集合，过滤逻辑使用 "not in" 检查，不依赖顺序
            - 因此顺序变乱不会影响功能
        """
        try:
            # 转换为排序后的列表，提高可读性和一致性（虽然不影响功能）
            sorted_codes = sorted(processed_codes)
            data = {
                "processed_codes": sorted_codes,
                "updated_at": datetime.now().isoformat(),
            }
            with open(self.checkpoint_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.debug(f"已保存检查点: {len(processed_codes)} 个已处理股票")
        except Exception as e:
            logger.error(f"保存检查点文件失败: {e}", exc_info=True)

    def clear(self) -> None:
        """清除检查点文件."""
        try:
            if self.checkpoint_file.exists():
                self.checkpoint_file.unlink()
                logger.info(f"已清除检查点文件: {self.checkpoint_file}")
        except Exception as e:
            logger.error(f"清除检查点文件失败: {e}", exc_info=True)


def signal_handler(sig, frame):
    """信号处理函数."""
    global _running, _checkpoint_file, _processed_codes, _checkpoint_manager
    logger.info("接收到停止信号，正在保存进度并停止采集...")
    _running = False

    # 保存进度
    if _checkpoint_manager and _processed_codes:
        try:
            _checkpoint_manager.save(_processed_codes)
            logger.info(
                f"进度已保存，可以从上次位置继续（已处理 {len(_processed_codes)} 只股票）"
            )
        except Exception as e:
            logger.error(f"保存进度失败: {e}", exc_info=True)

    # 抛出 KeyboardInterrupt 异常，让主循环捕获并正常退出
    raise KeyboardInterrupt("接收到停止信号")


def get_stock_codes_from_stock_code(
    mysql_db: MySQLDB, limit: Optional[int] = None
) -> list[dict]:
    """
    从 stock_code 表读取股票代码列表.

    Args:
        mysql_db: MySQLDB 实例
        limit: 限制返回的股票数量，None 表示返回所有

    Returns:
        股票信息列表，每个元素包含 code (代码), name (名称), jys (交易所)
    """
    try:
        # 从 stock_code 表读取股票代码
        # 表结构：code (varchar(6)), name (varchar(20)), jys (char(2))
        sql = """
            SELECT 
                code,
                name,
                jys
            FROM stock_code
            ORDER BY code ASC
        """

        if limit:
            sql += f" LIMIT {limit}"

        logger.debug(f"执行 SQL 查询: {sql}")

        result = mysql_db.execute(sql, fetch=True)

        if not result:
            logger.warning("stock_code 表中没有数据")
            return []

        stocks = []
        for row in result:
            stock_code = row.get("code")
            stock_name = row.get("name")
            stock_jys = row.get("jys")

            if not stock_code:
                logger.warning(f"跳过无效记录（缺少code）: jys={stock_jys}")
                continue

            stocks.append(
                {
                    "code": stock_code,
                    "name": stock_name or "未知",
                    "jys": stock_jys or "未知",
                }
            )

        logger.info(f"从 stock_code 表读取到 {len(stocks)} 只股票")
        return stocks

    except Exception as e:
        logger.error(f"从 stock_code 表读取股票代码失败: {str(e)}", exc_info=True)
        return []


def main():
    """主函数."""
    global _running, _checkpoint_file, _processed_codes, _checkpoint_manager

    parser = argparse.ArgumentParser(
        description="从 stock_code 表读取股票代码并批量采集分红数据"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="限制采集的股票数量（测试用），默认None表示采集所有",
    )
    parser.add_argument(
        "--use-proxy",
        action="store_true",
        default=True,
        help="是否使用代理，默认True",
    )
    parser.add_argument(
        "--no-proxy",
        action="store_true",
        help="不使用代理（与 --use-proxy 互斥）",
    )
    parser.add_argument(
        "--prefer-hsf10",
        action="store_true",
        default=False,
        help="是否优先使用HSF10接口（默认使用datacenter接口）",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="请求间隔（秒），默认1.0秒",
    )
    parser.add_argument(
        "--variance",
        type=float,
        default=0.3,
        help="间隔随机波动范围（0-1），默认0.3",
    )
    parser.add_argument(
        "--clear-checkpoint",
        action="store_true",
        help="清除检查点，从头开始采集",
    )
    # 异步执行模式默认启用，无需参数控制
    # async_exec = True（固定启用）
    # async_timeout = 300.0（固定5分钟超时）
    # max_pending_futures = 10（固定最大10个并发任务）

    args = parser.parse_args()

    # 处理代理参数
    use_proxy = args.use_proxy and not args.no_proxy

    # 注册信号处理函数
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # 初始化检查点管理器
    checkpoint_dir = Path(__file__).parent.parent.parent / "data" / "checkpoints"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    today_str = date.today().isoformat()
    checkpoint_file = checkpoint_dir / f"collect_dividend_from_stock_list_{today_str}.json"
    _checkpoint_file = checkpoint_file
    _checkpoint_manager = CheckpointManager(checkpoint_file)

    # 清除检查点（如果指定）
    if args.clear_checkpoint:
        _checkpoint_manager.clear()
        logger.info("已清除检查点，将从头开始采集")

    # 加载之前的进度（如果有）
    checkpoint_data = _checkpoint_manager.load()
    if checkpoint_data:
        _processed_codes = set(checkpoint_data.get("processed_codes", []))
        logger.info(
            f"发现未完成的进度: 已处理 {len(_processed_codes)} 只股票，将继续采集..."
        )
    else:
        _processed_codes = set()

    # 初始化数据库连接
    mysql_db = MySQLDB()

    try:
        # 从 stock_code 表读取股票代码
        logger.info("=" * 80)
        logger.info("开始从 stock_code 表采集分红数据")
        logger.info("=" * 80)

        stocks = get_stock_codes_from_stock_code(mysql_db, limit=args.limit)

        if not stocks:
            logger.error("未找到任何股票代码，退出")
            sys.exit(1)

        # 过滤已处理的股票
        remaining_stocks = [
            stock
            for stock in stocks
            if stock["code"] not in _processed_codes
        ]

        total_stocks = len(stocks)
        processed_count = len(_processed_codes)
        remaining_count = len(remaining_stocks)

        logger.info(f"总股票数: {total_stocks}, 已处理: {processed_count}, 待处理: {remaining_count}")
        logger.info(
            f"参数: use_proxy={use_proxy}, prefer_hsf10={args.prefer_hsf10}, "
            f"interval={args.interval}s, variance={args.variance}"
        )
        logger.info(
            f"异步执行模式: max_pending_futures=10, async_timeout=300秒（默认启用）"
        )

        if remaining_count == 0:
            logger.info("所有股票已处理完成，退出")
            return

        # 创建HttpClient（共享连接，提高效率）
        api_client = HttpClient(load_proxies_from_file=use_proxy)

        # 创建分红数据管理器（复用连接池，避免每次采集都创建和关闭连接池）
        dividend_manager = DividendDataManager()

        # 创建时间间隔工具（避免频繁请求）
        sleep_interval_obj = Interval(
            base_interval=args.interval, variance=args.variance
        )

        total_success = 0
        total_failed = 0
        total_records = 0
        
        # 记录开始时间
        start_time = time.time()
        last_log_time = start_time
        
        # 记录上次进度百分比（用于阶段性日志）
        last_progress_percent = -1

        # 异步任务管理（异步执行模式默认启用）
        # 每个元素是 (stock_code, future) 元组
        async_futures: List[Tuple[str, Future[int]]] = []
        MAX_PENDING_FUTURES = 10  # 最大未完成的异步任务数（固定值）
        ASYNC_TIMEOUT = 300.0  # 异步任务等待超时时间（固定值：5分钟）

        try:
            logger.info(f"开始采集，预计处理 {remaining_count} 只股票...")
            logger.info("=" * 80)
            
            for i, stock in enumerate(remaining_stocks, 1):
                if not _running:
                    logger.info("收到停止信号，退出循环")
                    break

                stock_code = stock["code"]
                stock_name = stock["name"]
                stock_jys = stock.get("jys", "未知")

                actual_idx = processed_count + i
                progress_percent = (actual_idx / total_stocks) * 100
                
                # 计算进度信息
                elapsed_time = time.time() - start_time
                if i > 1:
                    avg_time_per_stock = elapsed_time / (i - 1)
                    remaining_stocks_count = remaining_count - i + 1
                    estimated_remaining_time = avg_time_per_stock * remaining_stocks_count
                    estimated_remaining_str = str(timedelta(seconds=int(estimated_remaining_time)))
                else:
                    estimated_remaining_str = "计算中..."
                
                # 处理速度（股票/分钟）
                if elapsed_time > 0:
                    speed = (i - 1) / elapsed_time * 60  # 股票/分钟
                    speed_str = f"{speed:.2f} 只/分钟"
                else:
                    speed_str = "计算中..."

                logger.info(
                    f"[{actual_idx}/{total_stocks}] ({progress_percent:.1f}%) "
                    f"开始采集: {stock_code} ({stock_name}) [交易所: {stock_jys}]"
                )
                logger.info(
                    f"  进度: {progress_percent:.1f}% | "
                    f"速度: {speed_str} | "
                    f"预计剩余: {estimated_remaining_str}"
                )

                stock_start_time = time.time()
                
                # 异步模式：非阻塞检查已完成的任务
                if async_futures:
                    # 非阻塞检查已完成的任务（不等待未完成的任务）
                    async_futures, completed_results = _check_async_futures(
                        async_futures, logger=logger
                    )
                    
                    # 处理已完成的任务：更新统计信息
                    if completed_results:
                        for completed_code, saved_count in completed_results.items():
                            if saved_count > 0:
                                # 存库成功
                                total_success += 1
                                total_records += saved_count
                                logger.info(f"✓ 异步存库任务成功: {completed_code}, 保存 {saved_count} 条数据")
                            elif saved_count == 0:
                                # 保存条数为 0（可能数据已存在，但仍视为成功）
                                total_success += 1
                                logger.info(f"✓ 异步存库任务完成（数据可能已存在）: {completed_code}")
                            else:
                                # saved_count == -1，存库失败
                                total_failed += 1
                                logger.warning(f"✗ 异步存库任务失败: {completed_code}")
                    
                    # 如果任务队列仍然满，记录警告但不阻塞
                    if len(async_futures) >= MAX_PENDING_FUTURES:
                        logger.warning(
                            f"异步任务队列已满（{len(async_futures)}/{MAX_PENDING_FUTURES}），"
                            f"继续采集但可能影响性能"
                        )
                
                try:
                    result = collect_stock_dividend_info(
                        stock_code=stock_code,
                        use_proxy=use_proxy,
                        prefer_hsf10=args.prefer_hsf10,
                        client=api_client,  # 共享HttpClient
                        async_exec=True,  # 固定启用异步执行存库任务
                        dividend_manager=dividend_manager,  # 复用分红数据管理器（复用连接池）
                    )
                    stock_elapsed_time = time.time() - stock_start_time

                    # 异步模式：result 是 (data_count, future) 元组
                    if isinstance(result, tuple):
                        data_count, future = result
                        if future is not None:
                            # 记录 Future 对象
                            async_futures.append((stock_code, future))
                            # 立即添加到 processed_codes，避免脚本中断后重复采集
                            _processed_codes.add(stock_code)
                            logger.info(
                                f"✓ [{actual_idx}/{total_stocks}] 存库任务已提交（异步）: {stock_code} ({stock_name}), "
                                f"数据量={data_count}, 待完成任务={len(async_futures)}/{MAX_PENDING_FUTURES} "
                                f"(耗时: {stock_elapsed_time:.2f}秒)"
                            )
                        else:
                            # Future 为 None 表示存库任务提交失败或数据为空
                            # 这种情况不应该退出，应该继续处理下一只股票
                            if data_count == 0:
                                logger.warning(
                                    f"⚠ [{actual_idx}/{total_stocks}] 股票 {stock_code} ({stock_name}): "
                                    f"无分红信息或获取失败，跳过 (耗时: {stock_elapsed_time:.2f}秒)"
                                )
                            else:
                                logger.warning(
                                    f"⚠ [{actual_idx}/{total_stocks}] 股票 {stock_code} ({stock_name}): "
                                    f"存库任务提交失败，数据量={data_count}，跳过 (耗时: {stock_elapsed_time:.2f}秒)"
                                )
                            # 标记为已处理，避免重复采集，继续处理下一只股票
                            _processed_codes.add(stock_code)
                            total_failed += 1
                    else:
                        # 返回的不是元组，可能是异常情况，记录警告但继续处理
                        logger.warning(
                            f"⚠ [{actual_idx}/{total_stocks}] 异步模式返回格式异常: {stock_code}, "
                            f"result类型={type(result)}，跳过"
                        )
                        # 标记为已处理，避免重复采集，继续处理下一只股票
                        _processed_codes.add(stock_code)
                        total_failed += 1

                    # 阶段性进度报告（每10%、25%、50%等）
                    current_progress_percent = int(progress_percent / 10) * 10  # 向下取整到10的倍数
                    if current_progress_percent > last_progress_percent and current_progress_percent > 0:
                        elapsed_str = str(timedelta(seconds=int(elapsed_time)))
                        success_rate = (total_success / (total_success + total_failed) * 100) if (total_success + total_failed) > 0 else 0
                        avg_records = (total_records / total_success) if total_success > 0 else 0
                        
                        logger.info("=" * 80)
                        logger.info(f"📊 进度报告 - {current_progress_percent}% 完成")
                        logger.info(f"  已处理: {actual_idx}/{total_stocks} 只股票 ({progress_percent:.1f}%)")
                        logger.info(f"  已用时间: {elapsed_str}")
                        logger.info(f"  处理速度: {speed_str}")
                        if i < remaining_count:
                            logger.info(f"  预计剩余时间: {estimated_remaining_str}")
                        logger.info(f"  成功: {total_success} 只 | 失败: {total_failed} 只 | 成功率: {success_rate:.1f}%")
                        logger.info(f"  总记录数: {total_records} 条 | 平均每只: {avg_records:.1f} 条")
                        logger.info("=" * 80)
                        last_progress_percent = current_progress_percent

                    # 每处理10只股票保存一次进度
                    if actual_idx % 10 == 0:
                        _checkpoint_manager.save(_processed_codes)
                        current_time = time.time()
                        elapsed_since_last_log = current_time - last_log_time
                        last_log_time = current_time
                        logger.info(
                            f"💾 已处理 {actual_idx} 只股票，进度已自动保存 "
                            f"(最近10只耗时: {elapsed_since_last_log:.1f}秒)"
                        )

                except KeyboardInterrupt:
                    logger.info("收到中断信号，退出循环")
                    # 异步模式：需要等待所有剩余任务完成
                    if async_futures:
                        logger.info("=" * 80)
                        logger.info(f"等待 {len(async_futures)} 个异步存库任务完成...")
                        logger.info("=" * 80)
                        
                        # 轮询等待所有任务完成（最多等待 ASYNC_TIMEOUT 秒）
                        start_wait_time = time.time()
                        max_wait_time = ASYNC_TIMEOUT
                        
                        while async_futures:
                            # 检查超时
                            elapsed_wait_time = time.time() - start_wait_time
                            if elapsed_wait_time > max_wait_time:
                                logger.warning(
                                    f"等待异步任务超时（{max_wait_time}秒），停止等待。"
                                    f"仍有 {len(async_futures)} 个任务未完成"
                                )
                                break
                            
                            # 非阻塞检查已完成的任务
                            async_futures, completed_results = _check_async_futures(
                                async_futures, logger=logger
                            )
                            
                            # 处理已完成的任务：更新统计信息
                            for completed_code, saved_count in completed_results.items():
                                if saved_count > 0:
                                    total_success += 1
                                    total_records += saved_count
                                elif saved_count == 0:
                                    total_success += 1
                                else:
                                    total_failed += 1
                            
                            # 如果还有未完成的任务，等待一小段时间后继续检查
                            if async_futures:
                                sleep_interval(0.5, variance=0.1)  # 等待 0.45-0.55 秒后继续检查
                        
                        if async_futures:
                            logger.warning(
                                f"仍有 {len(async_futures)} 个异步任务未完成，"
                                f"这些任务将在后台继续执行"
                            )
                        else:
                            logger.info("所有异步存库任务已完成")
                    break
                except Exception as e:
                    stock_elapsed_time = time.time() - stock_start_time
                    logger.error(
                        f"✗ [{actual_idx}/{total_stocks}] 股票 {stock_code} ({stock_name}) 采集抛出异常: {str(e)} "
                        f"(耗时: {stock_elapsed_time:.2f}秒)",
                        exc_info=True,
                    )
                    # 采集抛出异常，停止脚本执行
                    logger.error("=" * 80)
                    logger.error(f"采集抛出异常，停止脚本执行")
                    logger.error(f"失败的股票: {stock_code} ({stock_name})")
                    logger.error(f"异常信息: {str(e)}")
                    logger.error("=" * 80)
                    sys.exit(1)

                # 请求间隔（最后一只股票不需要等待）
                if i < remaining_count and _running:
                    sleep_interval_obj.sleep()

        finally:
            api_client.close()
            # 关闭分红数据管理器（关闭连接池）
            dividend_manager.close()

        # 异步模式：需要等待所有剩余任务完成
        if async_futures:
            logger.info("=" * 80)
            logger.info(f"等待 {len(async_futures)} 个异步存库任务完成...")
            logger.info("=" * 80)
            
            # 打印线程执行器中的剩余任务数量（等待前）
            try:
                executor = get_thread_pool_executor()
                pending_count = executor.get_pending_task_count()
                completed_count = executor.get_completed_task_count()
                total_count = executor.get_total_task_count()
                
                logger.info(
                    f"线程执行器状态（等待前）: 剩余任务 {pending_count}, "
                    f"已完成 {completed_count}, 总计 {total_count}"
                )
            except Exception as e:
                logger.debug(f"获取线程执行器状态失败: {str(e)}")
            
            # 轮询等待所有任务完成（最多等待 ASYNC_TIMEOUT 秒）
            start_wait_time = time.time()
            max_wait_time = ASYNC_TIMEOUT
            
            while async_futures:
                # 检查超时
                elapsed_wait_time = time.time() - start_wait_time
                if elapsed_wait_time > max_wait_time:
                    logger.warning(
                        f"等待异步任务超时（{max_wait_time}秒），停止等待。"
                        f"仍有 {len(async_futures)} 个任务未完成"
                    )
                    break
                
                # 非阻塞检查已完成的任务
                async_futures, completed_results = _check_async_futures(
                    async_futures, logger=logger
                )
                
                # 处理已完成的任务：更新统计信息
                for completed_code, saved_count in completed_results.items():
                    if saved_count > 0:
                        # 存库成功
                        total_success += 1
                        total_records += saved_count
                        logger.debug(f"异步存库任务成功: {completed_code}, 保存 {saved_count} 条数据")
                    elif saved_count == 0:
                        # 保存条数为 0（可能数据已存在，但仍视为成功）
                        total_success += 1
                        logger.debug(f"异步存库任务完成（数据可能已存在）: {completed_code}")
                    else:
                        # saved_count == -1，存库失败
                        total_failed += 1
                        logger.warning(f"异步存库任务失败: {completed_code}")
                
                # 如果还有未完成的任务，等待一小段时间后继续检查
                if async_futures:
                    sleep_interval(0.5, variance=0.1)  # 等待 0.45-0.55 秒后继续检查
            
            # 打印线程执行器中的剩余任务数量（等待后）
            try:
                executor = get_thread_pool_executor()
                pending_count = executor.get_pending_task_count()
                completed_count = executor.get_completed_task_count()
                total_count = executor.get_total_task_count()
                
                logger.info(
                    f"线程执行器状态（等待后）: 剩余任务 {pending_count}, "
                    f"已完成 {completed_count}, 总计 {total_count}"
                )
            except Exception as e:
                logger.debug(f"获取线程执行器状态失败: {str(e)}")
            
            # 如果还有未完成的任务，记录警告
            if async_futures:
                logger.warning(
                    f"仍有 {len(async_futures)} 个异步任务未完成，"
                    f"这些任务将在后台继续执行。"
                    f"已将这些股票添加到 processed_codes，避免重复采集"
                )
                # 列出未完成的股票代码
                pending_codes = [code for code, _ in async_futures]
                logger.warning(f"未完成的股票代码: {', '.join(pending_codes[:10])}")
                if len(pending_codes) > 10:
                    logger.warning(f"... 还有 {len(pending_codes) - 10} 个")
            else:
                logger.info("所有异步存库任务已完成")

        # 保存最终进度
        _checkpoint_manager.save(_processed_codes)

        # 计算总耗时
        total_elapsed_time = time.time() - start_time
        total_elapsed_str = str(timedelta(seconds=int(total_elapsed_time)))
        avg_time_per_stock = total_elapsed_time / remaining_count if remaining_count > 0 else 0
        avg_speed = remaining_count / total_elapsed_time * 60 if total_elapsed_time > 0 else 0
        success_rate = (total_success / (total_success + total_failed) * 100) if (total_success + total_failed) > 0 else 0
        avg_records = (total_records / total_success) if total_success > 0 else 0

        logger.info("=" * 80)
        logger.info("📊 采集完成统计")
        logger.info("=" * 80)
        logger.info(f"总股票数: {total_stocks}")
        logger.info(f"本次处理: {remaining_count} 只")
        logger.info(f"已处理总数: {len(_processed_codes)} 只")
        logger.info(f"")
        logger.info(f"✅ 成功采集: {total_success} 只")
        logger.info(f"❌ 采集失败或无数据: {total_failed} 只")
        logger.info(f"📈 成功率: {success_rate:.1f}%")
        logger.info(f"")
        logger.info(f"📝 总记录数: {total_records} 条")
        logger.info(f"📊 平均每只股票: {avg_records:.1f} 条记录")
        logger.info(f"")
        logger.info(f"⏱️  总耗时: {total_elapsed_str}")
        logger.info(f"⚡ 平均速度: {avg_speed:.2f} 只/分钟")
        logger.info(f"⏳ 平均每只耗时: {avg_time_per_stock:.2f} 秒")
        logger.info("=" * 80)

        if remaining_count > 0 and _running:
            logger.info(
                f"💾 已保存进度，下次运行将从上次位置继续（已处理 {len(_processed_codes)} 只股票）"
            )

    finally:
        mysql_db.close()


if __name__ == "__main__":
    main()

