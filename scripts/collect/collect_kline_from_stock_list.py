#!/usr/bin/env python3
"""从 market_overview 表读取股票列表并采集日K线数据（脚本入口）.

核心逻辑已收敛至服务层 `stock_collector.services.kline_collection_service`，
脚本仅负责设置项目路径并调用服务层入口，避免脚本与服务层出现重复实现。
"""

from __future__ import annotations

from stock_collector.utils.script_utils import setup_project_path

setup_project_path()

from stock_collector.services.kline_collection_service import run_kline_collection


if __name__ == "__main__":
    run_kline_collection()

#!/usr/bin/env python3
"""从 market_overview 表读取股票代码并采集日K线数据脚本.

此脚本用于从 market_overview 表中读取所有股票代码和上市日期，然后对每个股票采集日K线数据。

功能特点：
1. 从 market_overview 表读取所有股票代码（code 字段）和上市日期（listing_date 字段）
2. 对每个股票调用 collect_history_market_trends 采集日K线数据
3. 默认从每只股票的上市日期开始采集到当前日期
4. 支持断点续传功能
5. 支持自定义日期范围（使用 --start-date 参数）
6. 采集频率：每次实际请求前 sleep 一次、请求后再 sleep 一次，有效间隔约 2×interval 秒/次（默认 12 秒即约 24 秒/次）；若仍被封请用 --interval 15 或 20

断点续传功能：
- 脚本支持异常退出后从上次采集位置继续
- 进度保存在 data/checkpoints/collect_kline_from_stock_list_YYYY-MM-DD.json
- 默认自动启用断点续传，如果检测到未完成的采集任务会自动继续
- 使用 --clear-checkpoint 可以清除检查点，从头开始采集

使用方式：
\
1. 直接运行（手动执行）:
   python scripts/collect/collect_kline_from_stock_list.py

2. 指定统一的日期范围（所有股票使用相同的开始日期）:
   python scripts/collect/collect_kline_from_stock_list.py --start-date 2024-01-01 --end-date 2024-12-31

   注意：如果不指定 --start-date，每只股票将从其上市日期开始采集

3. 指定只采集前10只股票（测试用）:
   python scripts/collect/collect_kline_from_stock_list.py --limit 10

4. 不使用代理:
   python scripts/collect/collect_kline_from_stock_list.py --no-proxy

5. 使用 SQLite 存储:
   python scripts/collect/collect_kline_from_stock_list.py --storage-type sqlite

6. 清除检查点，从头开始采集:
   python scripts/collect/collect_kline_from_stock_list.py --clear-checkpoint

7. 使用异步执行存库任务（提高性能）:
   python scripts/collect/collect_kline_from_stock_list.py --async-exec
   
   异步执行模式说明：
   - 数据采集和存库操作分离，采集完成后立即开始下一只股票的采集
   - 存库任务在后台线程池中异步执行，提高整体吞吐量
   - 非阻塞设计：不会阻塞采集线程，只检查已完成的任务
   - 失败数据自动缓存：存库失败的数据会自动保存到本地缓存目录
   - 可以通过 --max-pending-futures 控制最大并发任务数（默认10）
   - 可以通过 --cache-dir 指定缓存目录（默认 data/cache/kline_failed）

8. 缓存恢复说明：
   - 脚本启动时会自动检查并恢复缓存的失败数据
   - 读取缓存目录中的失败数据，重新写入数据库
   - 成功后自动删除缓存文件
   - 使用 --skip-cache-recovery 可以跳过自动恢复

9. 清除所有缓存:
   python scripts/collect/collect_kline_from_stock_list.py --clear-cache
   
   注意：清除缓存后，失败的数据将无法恢复

8. 定时任务（使用 cron）:
   在 crontab 中添加：
   30 23 * * 1-5 /path/to/python /path/to/scripts/collect/collect_kline_from_stock_list.py
   （每个交易日的 23:30 执行）
"""

from __future__ import annotations

import argparse
import json
import pickle
import signal
import sys
import time
from concurrent.futures import Future, as_completed
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional, Set, Dict, List, Any
from statistics import median
import pandas as pd

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

from stock_collector.core.mysql_db import MySQLDB
from stock_collector.core.http_client import HttpClient
from stock_collector.core.storage import create_storage
from stock_collector.data.history_data_manager import HistoryDataManager
from stock_collector.providers.eastmoney.collectors.history_market_trends import (
    collect_history_market_trends,
)
from stock_collector.utils.Logger import get_logger
from stock_collector.utils.interval import Interval
from stock_collector.utils.stock_code import normalize_stock_code
from stock_collector.core.thread_pool_executor import get_thread_pool_executor

logger = get_logger(__name__)


def _last_trading_day_on_or_before(d: date) -> date:
    """返回不晚于给定日期的「最后交易日」（A 股按周一至周五，未考虑节假日）。"""
    w = d.weekday()  # 0=周一, 6=周日
    if w < 5:
        return d
    return d - timedelta(days=w - 4)  # 周六退 1 天，周日退 2 天


def _check_async_futures(
    async_futures: list[tuple[str, Future[int], pd.DataFrame]],
    cache_manager: Optional["DataCacheManager"] = None,
    logger=None,
) -> tuple[list[tuple[str, Future[int], pd.DataFrame]], dict[str, int]]:
    """
    非阻塞检查异步任务完成情况，只处理已完成的任务.
    
    此函数不会阻塞采集线程，只检查已完成的任务并返回结果。
    如果任务失败，会将数据保存到缓存。
    
    Args:
        async_futures: 异步任务列表，每个元素是 (stock_code, future, data) 元组
        cache_manager: 数据缓存管理器，用于保存失败的数据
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
    
    results: dict[str, int] = {}
    remaining_futures: list[tuple[str, Future[int], pd.DataFrame]] = []
    
    for stock_code, future, data in async_futures:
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
                # 任务失败，保存数据到缓存
                results[stock_code] = -1
                logger.error(
                    f"异步存库任务失败: {stock_code}, 错误: {str(e)}", exc_info=True
                )
                
                # 保存失败的数据到缓存
                if cache_manager is not None:
                    try:
                        cache_manager.save_failed_data(stock_code, data)
                        logger.info(f"已保存失败数据到缓存: {stock_code}")
                    except Exception as cache_error:
                        logger.error(
                            f"保存失败数据到缓存失败: {stock_code}, 错误: {str(cache_error)}",
                            exc_info=True,
                        )
        else:
            # 任务未完成，保留在列表中
            remaining_futures.append((stock_code, future, data))
    
    if results:
        success_count = sum(1 for v in results.values() if v > 0)
        error_count = sum(1 for v in results.values() if v == -1)
        logger.debug(
            f"异步任务检查: 已完成 {len(results)}, 成功 {success_count}, 失败 {error_count}, "
            f"待完成 {len(remaining_futures)}"
        )
    
    return remaining_futures, results


class DataCacheManager:
    """数据缓存管理器，用于保存失败的日K线数据到本地目录."""

    def __init__(self, cache_dir: Path):
        """
        初始化数据缓存管理器.

        Args:
            cache_dir: 缓存目录路径
        """
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def save_failed_data(self, code: str, data: pd.DataFrame) -> None:
        """
        保存失败的日K线数据到缓存文件.

        Args:
            code: 股票代码
            data: 日K线数据 DataFrame
        """
        if data is None or len(data) == 0:
            return

        # 使用股票代码和日期作为文件名
        cache_file = self.cache_dir / f"{code}_failed_data.pkl"
        
        try:
            # 保存为 pickle 格式（保留 DataFrame 的完整信息）
            with open(cache_file, "wb") as f:
                pickle.dump(data, f)
            logger.info(f"已保存失败数据到缓存: {cache_file}, 数据量: {len(data)} 条")
        except Exception as e:
            logger.error(f"保存缓存文件失败: {cache_file}, 错误: {str(e)}", exc_info=True)
            raise

    def load_failed_data(self, code: str) -> Optional[pd.DataFrame]:
        """
        从缓存文件加载失败的日K线数据.

        Args:
            code: 股票代码

        Returns:
            日K线数据 DataFrame，如果文件不存在则返回 None
        """
        cache_file = self.cache_dir / f"{code}_failed_data.pkl"
        
        if not cache_file.exists():
            return None

        try:
            with open(cache_file, "rb") as f:
                data = pickle.load(f)
            logger.info(f"已加载缓存数据: {cache_file}, 数据量: {len(data)} 条")
            return data
        except Exception as e:
            logger.error(f"加载缓存文件失败: {cache_file}, 错误: {str(e)}", exc_info=True)
            return None

    def list_cached_codes(self) -> List[str]:
        """
        列出所有缓存的股票代码.

        Returns:
            股票代码列表
        """
        cached_codes = []
        for cache_file in self.cache_dir.glob("*_failed_data.pkl"):
            # 从文件名提取股票代码
            code = cache_file.stem.replace("_failed_data", "")
            cached_codes.append(code)
        return cached_codes

    def remove_cache(self, code: str) -> bool:
        """
        删除指定股票代码的缓存文件.

        Args:
            code: 股票代码

        Returns:
            是否成功删除
        """
        cache_file = self.cache_dir / f"{code}_failed_data.pkl"
        
        if cache_file.exists():
            try:
                cache_file.unlink()
                logger.debug(f"已删除缓存文件: {cache_file}")
                return True
            except Exception as e:
                logger.error(f"删除缓存文件失败: {cache_file}, 错误: {str(e)}", exc_info=True)
                return False
        return False

    def clear_all_cache(self) -> int:
        """
        清除所有缓存文件.

        Returns:
            删除的文件数量
        """
        count = 0
        for cache_file in self.cache_dir.glob("*_failed_data.pkl"):
            try:
                cache_file.unlink()
                count += 1
            except Exception as e:
                logger.error(f"删除缓存文件失败: {cache_file}, 错误: {str(e)}", exc_info=True)
        logger.info(f"已清除 {count} 个缓存文件")
        return count


# 全局变量，用于信号处理
_running = True
_checkpoint_file: Optional[Path] = None
_processed_codes: Set[str] = set()
_checkpoint_manager: Optional["CheckpointManager"] = None
_start_date: Optional[date] = None
_end_date: Optional[date] = None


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

    def save(self, processed_codes: Set[str], end_date: date) -> None:
        """
        保存检查点数据.
        
        Args:
            processed_codes: 已处理的股票代码集合（Set，无序）
            end_date: 结束日期（开始日期使用每只股票的上市日期，不统一保存）
        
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
                "end_date": end_date.isoformat(),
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


def _find_latest_checkpoint(
    checkpoint_dir: Path, end_date: date, script_prefix: str = "collect_kline_from_stock_list"
) -> Optional[tuple[Path, dict]]:
    """
    在检查点目录中查找可用于恢复的、进度最多的检查点文件。

    检查点文件名格式为 {prefix}_YYYY-MM-DD.json。跨天运行时不再只读「当天」文件；
    在 end_date <= 当前 end_date 的检查点中，优先选「已处理数量最多」的，避免今天
    新建的检查点（进度少）覆盖昨天的大进度。

    Args:
        checkpoint_dir: 检查点目录
        end_date: 本次运行的结束日期
        script_prefix: 文件名前缀，默认 collect_kline_from_stock_list

    Returns:
        (checkpoint_file_path, checkpoint_data) 或 None（无可用检查点）
    """
    if not checkpoint_dir.is_dir():
        return None
    pattern = f"{script_prefix}_*.json"
    candidates: list[tuple[Path, dict, int]] = []
    for path in checkpoint_dir.glob(pattern):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            cp_end = data.get("end_date")
            if not cp_end:
                continue
            cp_end_date = date.fromisoformat(cp_end)
            if cp_end_date <= end_date:
                n_processed = len(data.get("processed_codes", []))
                candidates.append((path, data, n_processed))
        except (json.JSONDecodeError, ValueError, OSError) as e:
            logger.debug("跳过无效检查点 %s: %s", path, e)
            continue
    if not candidates:
        return None
    # 已处理数量优先（最多者），相同时按文件修改时间取最新
    def sort_key(x: tuple[Path, dict, int]) -> tuple[int, float]:
        path, data, n = x
        return (n, path.stat().st_mtime)

    candidates.sort(key=sort_key, reverse=True)
    path, data, _ = candidates[0]
    return (path, data)


def signal_handler(sig, frame):
    """信号处理函数."""
    global _running, _checkpoint_file, _processed_codes, _checkpoint_manager, _start_date, _end_date
    logger.info("接收到停止信号，正在保存进度并停止采集...")
    _running = False

    # 保存进度
    if _checkpoint_manager and _processed_codes and _end_date:
        try:
            _checkpoint_manager.save(_processed_codes, _end_date)
            logger.info(
                f"进度已保存，可以从上次位置继续（已处理 {len(_processed_codes)} 只股票）"
            )
        except Exception as e:
            logger.error(f"保存进度失败: {e}", exc_info=True)

    # 抛出 KeyboardInterrupt 异常，让主循环捕获并正常退出
    raise KeyboardInterrupt("接收到停止信号")


def get_stock_codes_from_list(
    mysql_db: MySQLDB, limit: Optional[int] = None
) -> list[dict]:
    """
    从 market_overview 表读取股票代码列表和上市日期.

    注意：
    - market_overview 表存放每日行情数据，所以 code 会有重复（每个日期一条记录）
    - 使用 GROUP BY code 来去重，获取每个股票的唯一记录
    - 同一只股票的所有记录的 listing_date（上市日期）应该是一致的，因为上市日期是股票的固有属性

    Args:
        mysql_db: MySQLDB 实例
        limit: 限制返回的股票数量，None 表示返回所有

    Returns:
        股票信息列表，每个元素包含 code (代码), name (名称), listing_date (上市日期)
    """
    try:
        # 从 market_overview 表读取唯一的股票代码和上市日期
        # market_overview 表存放每日行情数据，所以 code 会有重复（每个日期一条记录）
        # 使用 GROUP BY code 来去重，获取每个股票的唯一记录
        # 注意：同一只股票的所有记录的 listing_date（上市日期）应该是一致的，因为上市日期是股票的固有属性
        # 使用 MAX(COALESCE(listing_date, '1970-01-01')) 来获取非 NULL 值，如果所有记录都是 NULL，则返回 NULL
        # 但为了获取所有股票（包括 listing_date 为 NULL 的），我们先不限制 WHERE listing_date IS NOT NULL
        sql = """
            SELECT 
                code,
                MIN(name) as name,
                MAX(listing_date) as listing_date
            FROM market_overview
            GROUP BY code
            ORDER BY code ASC
        """
        
        if limit:
            sql += f" LIMIT {limit}"
        
        logger.debug(f"执行 SQL 查询: {sql}")
        
        result = mysql_db.execute(sql, fetch=True)
        
        if not result:
            logger.warning("market_overview 表中没有数据")
            return []
        
        stocks = []
        for row in result:
            stock_code = row.get("code")
            stock_name = row.get("name", "未知")
            listing_date_raw = row.get("listing_date")
            
            # 处理日期类型转换
            if listing_date_raw:
                if isinstance(listing_date_raw, date):
                    listing_date = listing_date_raw
                elif isinstance(listing_date_raw, datetime):
                    listing_date = listing_date_raw.date()
                elif isinstance(listing_date_raw, str):
                    try:
                        listing_date = date.fromisoformat(listing_date_raw)
                    except ValueError:
                        logger.debug(
                            f"股票 {stock_code} 的上市日期格式无效: {listing_date_raw}，使用默认值"
                        )
                        listing_date = date(1970, 1, 1)
                else:
                    listing_date = date(1970, 1, 1)
            else:
                listing_date = date(1970, 1, 1)
                logger.debug(
                    f"股票 {stock_code} 的上市日期为空，使用默认值"
                )
            
            stocks.append({
                "code": stock_code,
                "name": stock_name,
                "listing_date": listing_date,
            })
        
        logger.info(f"从 market_overview 表读取到 {len(stocks)} 只股票")
        return stocks
    except Exception as e:
        logger.error(f"读取 market_overview 表失败: {e}", exc_info=True)
        raise


def main():
    """主函数：从 market_overview 表读取股票代码并采集日K线数据."""
    global _running, _checkpoint_file, _processed_codes, _checkpoint_manager, _start_date, _end_date

    # 注册信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # 解析命令行参数
    parser = argparse.ArgumentParser(
        description="从 stock_code 表读取股票代码并采集日K线数据",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 手动执行（使用默认参数）
  python scripts/collect/collect_kline_from_stock_list.py

  # 指定日期范围
  python scripts/collect/collect_kline_from_stock_list.py --start-date 2024-01-01 --end-date 2024-12-31

  # 指定只采集前10只股票（测试用）
  python scripts/collect/collect_kline_from_stock_list.py --limit 10

  # 不使用代理
  python scripts/collect/collect_kline_from_stock_list.py --no-proxy

  # 使用 SQLite 存储
  python scripts/collect/collect_kline_from_stock_list.py --storage-type sqlite

  # 清除检查点，从头开始采集
  python scripts/collect/collect_kline_from_stock_list.py --clear-checkpoint

  # 指定检查点目录
  python scripts/collect/collect_kline_from_stock_list.py --checkpoint-dir /path/to/checkpoints

  # 使用快速插入模式（首次批量导入推荐，速度提升2-3倍）
  python scripts/collect/collect_kline_from_stock_list.py --fast-insert

断点续传说明:
  - 脚本默认自动启用断点续传功能
  - 如果检测到未完成的采集任务（检查点文件存在），会自动从上次位置继续
  - 进度文件保存在 data/checkpoints/collect_kline_from_stock_list_YYYY-MM-DD.json
  - 异常退出（Ctrl+C、系统信号、程序异常）时会自动保存进度
  - 使用 --clear-checkpoint 可以清除检查点，从头开始采集

定时任务配置（crontab）:
  # 每个交易日的 23:30 执行
  30 23 * * 1-5 /path/to/python /path/to/scripts/collect/collect_kline_from_stock_list.py >> /path/to/logs/collect_kline.log 2>&1
        """,
    )

    parser.add_argument(
        "--start-date",
        type=str,
        default=None,
        help="开始日期，格式: YYYY-MM-DD，默认为每只股票的上市日期（从 stock_instrument 表获取）",
    )
    parser.add_argument(
        "--end-date",
        type=str,
        default=None,
        help="结束日期，格式: YYYY-MM-DD，默认为今天",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="限制采集的股票数量，默认为None（采集所有股票）",
    )
    parser.add_argument(
        "--no-proxy",
        action="store_true",
        help="不使用代理",
    )
    parser.add_argument(
        "--storage-type",
        type=str,
        default="mysql",
        choices=["mysql", "sqlite"],
        help="存储类型，默认mysql",
    )
    parser.add_argument(
        "--clear-checkpoint",
        action="store_true",
        help="清除检查点文件，从头开始采集",
    )
    parser.add_argument(
        "--checkpoint-dir",
        type=str,
        default=None,
        help="检查点文件目录，默认为 data/checkpoints",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=12.0,
        help="单次 sleep 间隔（秒），默认12；实际每只股票约 2×interval 秒（请求前+请求后各一次），仍被封可用 15 或 20",
    )
    parser.add_argument(
        "--interval-variance",
        type=float,
        default=0.25,
        help="间隔随机变化范围，默认0.25（即正负25%%，12秒时为9–15秒）",
    )
    parser.add_argument(
        "--fast-insert",
        action="store_true",
        help="使用快速插入模式（首次批量导入推荐），速度提升2-3倍",
    )
    parser.add_argument(
        "--async-exec",
        action="store_true",
        help="使用异步执行存库任务（提高性能，但需要等待所有任务完成）",
    )
    parser.add_argument(
        "--async-timeout",
        type=float,
        default=300.0,
        help="异步任务等待超时时间（秒），默认300秒（5分钟）",
    )
    parser.add_argument(
        "--max-pending-futures",
        type=int,
        default=10,
        help="最大未完成的异步任务数，默认10（避免内存占用过大）",
    )
    parser.add_argument(
        "--cache-dir",
        type=str,
        default=None,
        help="失败数据缓存目录，默认为 data/cache/kline_failed",
    )
    parser.add_argument(
        "--clear-cache",
        action="store_true",
        help="清除所有缓存文件（不恢复）",
    )
    parser.add_argument(
        "--skip-cache-recovery",
        action="store_true",
        help="跳过自动缓存恢复（默认自动恢复缓存的失败数据）",
    )

    args = parser.parse_args()

    # 确定结束日期
    if args.end_date:
        try:
            end_date = date.fromisoformat(args.end_date)
        except ValueError:
            logger.error(f"无效的结束日期格式: {args.end_date}，请使用 YYYY-MM-DD 格式")
            sys.exit(1)
    else:
        end_date = date.today()

    # 如果指定了开始日期，使用指定的日期；否则使用每只股票的上市日期
    use_uniform_start_date = args.start_date is not None
    if use_uniform_start_date:
        try:
            start_date = date.fromisoformat(args.start_date)
        except ValueError:
            logger.error(f"无效的开始日期格式: {args.start_date}，请使用 YYYY-MM-DD 格式")
            sys.exit(1)
        if start_date > end_date:
            logger.error(f"开始日期 ({start_date}) 不能晚于结束日期 ({end_date})")
            sys.exit(1)
    else:
        # 默认使用每只股票的上市日期，这里先设置为 None，后续从数据库获取
        start_date = None
        logger.info("将使用每只股票的上市日期作为开始日期（从 stock_instrument 表获取）")

    # 保存到全局变量，供信号处理函数使用
    _start_date = start_date if start_date else date(1970, 1, 1)  # 用于检查点，使用默认值
    _end_date = end_date

    # 设置检查点文件路径
    checkpoint_date = datetime.now().date()
    if args.checkpoint_dir:
        checkpoint_dir = Path(args.checkpoint_dir)
    else:
        # 默认使用项目根目录下的 data/checkpoints
        from stock_collector.config import PROJECT_ROOT

        checkpoint_dir = PROJECT_ROOT / "data" / "checkpoints"

    # 默认使用「当天」的检查点路径；若找到更早的可用检查点则用其路径以便跨天续传
    checkpoint_file = (
        checkpoint_dir
        / f"collect_kline_from_stock_list_{checkpoint_date.isoformat()}.json"
    )
    processed_codes: Set[str] = set()
    checkpoint_manager: CheckpointManager

    if args.clear_checkpoint:
        if checkpoint_file.exists():
            CheckpointManager(checkpoint_file).clear()
        logger.info("已清除检查点文件，将从头开始采集")
        checkpoint_manager = CheckpointManager(checkpoint_file)
    else:
        # 先尝试当天检查点
        checkpoint_manager = CheckpointManager(checkpoint_file)
        checkpoint_data = checkpoint_manager.load()
        if checkpoint_data:
            checkpoint_end_date = date.fromisoformat(checkpoint_data["end_date"])
            if checkpoint_end_date <= end_date:
                processed_codes = set(checkpoint_data.get("processed_codes", []))
                logger.info("检测到未完成的采集任务，将从上次位置继续")
                logger.info(f"已处理股票数: {len(processed_codes)}")
            # 若 end_date 不匹配，下面会尝试历史检查点
            checkpoint_data = None
        # 当天无可用检查点时：查找目录中最新且 end_date <= 当前 end_date 的检查点（解决跨天从头开始问题）
        if not processed_codes:
            found = _find_latest_checkpoint(checkpoint_dir, end_date)
            if found:
                other_path, other_data = found
                checkpoint_end_date = date.fromisoformat(other_data["end_date"])
                processed_codes = set(other_data.get("processed_codes", []))
                if other_path != checkpoint_file:
                    checkpoint_file = other_path
                    checkpoint_manager = CheckpointManager(checkpoint_file)
                    logger.info(
                        f"使用历史检查点继续: {checkpoint_file.name} "
                        f"(end_date={checkpoint_end_date}, 已处理 {len(processed_codes)} 只)"
                    )
                else:
                    logger.info("检测到未完成的采集任务，将从上次位置继续")
                    logger.info(f"已处理股票数: {len(processed_codes)}")

    _checkpoint_file = checkpoint_file
    _checkpoint_manager = checkpoint_manager
    _processed_codes = processed_codes

    logger.info("=" * 80)
    logger.info(f"开始从 market_overview 表采集日K线数据")
    logger.info("=" * 80)
    if use_uniform_start_date:
        logger.info(f"日期范围: {start_date.isoformat()} 到 {end_date.isoformat()}")
    else:
        logger.info(f"结束日期: {end_date.isoformat()}，每只股票从上市日期开始采集")
    logger.info(
        f"参数: limit={args.limit}, use_proxy={not args.no_proxy}, "
        f"storage_type={args.storage_type}, interval={args.interval}s, "
        f"async_exec={args.async_exec}, fast_insert={args.fast_insert}"
    )
    # 有效采集频率约 2×interval 秒/次（请求前、请求后各 sleep 一次），便于判断是否易触发反爬
    low = args.interval * (1 - args.interval_variance)
    high = args.interval * (1 + args.interval_variance)
    logger.info(
        f"采集频率: 每只股票约 {2*low:.0f}–{2*high:.0f} 秒/次（仍被封可加大 --interval）"
    )
    if args.async_exec:
        logger.info(
            f"异步执行模式: max_pending_futures={args.max_pending_futures}, "
            f"async_timeout={args.async_timeout}秒"
        )
    if processed_codes:
        logger.info(
            f"断点续传: 已处理 {len(processed_codes)} 只股票，将从剩余股票继续"
        )

    # 初始化缓存管理器
    if args.cache_dir:
        cache_dir = Path(args.cache_dir)
    else:
        from stock_collector.config import PROJECT_ROOT
        cache_dir = PROJECT_ROOT / "data" / "cache" / "kline_failed"
    
    cache_manager = DataCacheManager(cache_dir)
    
    # 清除缓存（如果指定）
    if args.clear_cache:
        cleared_count = cache_manager.clear_all_cache()
        logger.info(f"已清除 {cleared_count} 个缓存文件")
        # 清除后直接返回，不执行恢复
        if not args.skip_cache_recovery:
            logger.info("提示: 缓存已清除，如需恢复数据请重新运行脚本")
    
    # 自动恢复缓存数据（默认启用，除非明确跳过）
    if not args.skip_cache_recovery:
        logger.info("=" * 80)
        logger.info("自动检查并恢复缓存的失败数据...")
        logger.info("=" * 80)
        
        cached_codes = cache_manager.list_cached_codes()
        if cached_codes:
            logger.info(f"发现 {len(cached_codes)} 个缓存的股票代码")
            
            # 初始化存储和管理器
            storage = create_storage(storage_type=args.storage_type)
            manager = HistoryDataManager(storage=storage)
            
            recovered_count = 0
            failed_count = 0
            
            for code in cached_codes:
                try:
                    # 加载缓存数据
                    data = cache_manager.load_failed_data(code)
                    if data is None or len(data) == 0:
                        logger.warning(f"缓存数据为空或加载失败: {code}，删除无效缓存")
                        # 删除无效的缓存文件
                        cache_manager.remove_cache(code)
                        continue
                    
                    # 转换为字典列表
                    data_list = data.to_dict("records")
                    
                    # 重新写入数据库
                    saved_count = manager.batch_insert(
                        code, data_list, replace=True, optimize=True
                    )
                    
                    if saved_count > 0:
                        # 删除缓存文件（恢复成功）
                        cache_manager.remove_cache(code)
                        recovered_count += 1
                        logger.info(
                            f"✓ 恢复成功: {code}, 保存 {saved_count} 条数据，已删除缓存"
                        )
                    else:
                        failed_count += 1
                        logger.warning(f"✗ 恢复失败: {code}, 保存条数为 0，缓存保留")
                        
                except Exception as e:
                    failed_count += 1
                    logger.error(f"✗ 恢复失败: {code}, 错误: {str(e)}，缓存保留", exc_info=True)
            
            logger.info("=" * 80)
            logger.info(f"缓存恢复完成: 成功 {recovered_count}, 失败 {failed_count}")
            if recovered_count > 0:
                logger.info(f"已自动删除 {recovered_count} 个成功恢复的缓存文件")
            if failed_count > 0:
                logger.warning(f"仍有 {failed_count} 个缓存文件未恢复，将在下次启动时重试")
            logger.info("=" * 80)
            
            # 关闭管理器
            manager.close()
            
            # 如果所有缓存都恢复成功，提示可以继续采集
            if failed_count == 0 and recovered_count > 0:
                logger.info("所有缓存数据已成功恢复，可以继续采集新数据")
        else:
            logger.debug("没有发现缓存的失败数据")

    # 初始化数据库连接
    mysql_db = MySQLDB()
    try:
        # 从 market_overview 表读取股票代码
        stocks = get_stock_codes_from_list(mysql_db, limit=args.limit)
        if not stocks:
            logger.warning("market_overview 表中没有股票数据")
            sys.exit(0)

        # 与 DB 对齐：将「库中已采集到最后交易日」的股票并入 processed_codes，使进度与库中数量一致
        last_trading_day = _last_trading_day_on_or_before(end_date)
        try:
            sync_sql = (
                "SELECT code FROM stock_history_data "
                "GROUP BY code HAVING MAX(`date`) >= %s"
            )
            sync_rows = mysql_db.execute(
                sync_sql, (last_trading_day.isoformat(),), fetch=True
            )
            if sync_rows:
                db_up_to_date = {normalize_stock_code(r["code"]) for r in sync_rows}
                before = len(processed_codes)
                processed_codes |= db_up_to_date
                _processed_codes = processed_codes
                added = len(processed_codes) - before
                if added > 0:
                    logger.info(
                        f"与 DB 对齐: 库中已采集到 {last_trading_day} 的股票 {len(db_up_to_date)} 只，"
                        f"其中 {added} 只并入进度（当前已处理共 {len(processed_codes)} 只）"
                    )
        except Exception as e:
            logger.warning(f"查询库中已采集到 last_trading_day 的股票失败: {e}，继续使用检查点进度")

        # 过滤已处理的股票
        remaining_stocks = [
            stock
            for stock in stocks
            if normalize_stock_code(stock["code"]) not in processed_codes
        ]

        if not remaining_stocks:
            logger.info("所有股票已处理完成")
            checkpoint_manager.clear()
            sys.exit(0)

        logger.info(
            f"总股票数: {len(stocks)}, 已处理: {len(processed_codes)}, "
            f"待处理: {len(remaining_stocks)}"
        )

        # 初始化时间间隔工具
        interval = Interval(
            base_interval=args.interval, variance=args.interval_variance
        )

        # 优化：复用实例，避免每次采集都创建新的（大幅提升性能）
        # 创建共享的 storage、client 和 manager 实例
        storage = create_storage(storage_type=args.storage_type)
        client = HttpClient() if not args.no_proxy else None
        manager = HistoryDataManager(storage=storage)
        
        logger.info("已初始化共享实例（storage、client、manager），将在所有股票采集过程中复用")

        # 统计信息
        success_count = 0
        error_count = 0
        skipped_already_up_to_date = 0  # 因库中已有到 end_date 的数据而跳过
        skipped_listing_date_late = 0   # 因上市日晚于 end_date 而跳过
        MAX_ERRORS = 100  # 只保留最近 100 个错误，避免内存泄漏
        errors: list[str] = []

        # 时间统计（用于计算平均耗时和预估完成时间）
        # 使用 time.perf_counter() 获得更精确的时间测量（不受系统时钟调整影响）
        start_time = time.perf_counter()
        MAX_ELAPSED_TIMES = 100  # 只保留最近 100 个耗时记录，避免内存泄漏
        elapsed_times: list[float] = []  # 记录每只股票的耗时
        
        # 异步任务管理（用于异步执行模式）
        # 每个元素是 (stock_code, future, data) 元组，data 用于失败时缓存
        async_futures: list[tuple[str, Future[int], pd.DataFrame]] = []
        MAX_PENDING_FUTURES = args.max_pending_futures  # 最大未完成的异步任务数（避免内存占用过大）

        # 遍历股票列表，采集日K线数据
        for idx, stock in enumerate(remaining_stocks, 1):
            if not _running:
                logger.info("接收到停止信号，停止采集")
                # 保存进度后再退出
                checkpoint_manager.save(processed_codes, end_date)
                break

            stock_code = normalize_stock_code(stock["code"])
            stock_name = stock.get("name", "未知")

            # 检查股票是否已在 processed_codes 中（双重检查，确保跳过）
            if stock_code in processed_codes:
                logger.debug(
                    f"股票 {stock_code} ({stock_name}) 已在 processed_codes 中，跳过采集"
                )
                continue

            # 确定该股票的开始日期
            if use_uniform_start_date:
                stock_start_date = start_date
            else:
                # 使用该股票的上市日期
                listing_date = stock.get("listing_date")
                if listing_date:
                    if isinstance(listing_date, str):
                        try:
                            stock_start_date = date.fromisoformat(listing_date)
                        except ValueError:
                            stock_start_date = date(1970, 1, 1)
                    elif isinstance(listing_date, date):
                        stock_start_date = listing_date
                    else:
                        stock_start_date = date(1970, 1, 1)
                else:
                    stock_start_date = date(1970, 1, 1)

            # 确保开始日期不晚于结束日期
            if stock_start_date > end_date:
                logger.warning(
                    f"股票 {stock_code} 的上市日期 ({stock_start_date}) 晚于结束日期 ({end_date})，跳过"
                )
                processed_codes.add(stock_code)
                _processed_codes = processed_codes
                skipped_listing_date_late += 1
                continue

            # 若库中已有该股到 end_date 的数据，则跳过并计数（避免重复请求、解决“已有最近交易日仍重采”的问题）
            latest_date = manager.get_latest_date(stock_code)
            last_trading_day = _last_trading_day_on_or_before(end_date)
            if latest_date is not None and latest_date >= last_trading_day:
                processed_codes.add(stock_code)
                _processed_codes = processed_codes
                skipped_already_up_to_date += 1
                logger.debug(
                    f"股票 {stock_code} ({stock_name}) 最后采集日 {latest_date} 已是最后交易日 {last_trading_day}，跳过并计数"
                )
                continue

            # 进度与剩余数以 processed_codes 为准（避免计数不对）
            current_done = len(processed_codes)
            remaining_count = len(stocks) - current_done
            
            # 计算平均耗时和预估完成时间
            avg_time_str = ""
            eta_str = ""
            if elapsed_times and remaining_count > 0:
                avg_time = sum(elapsed_times) / len(elapsed_times)
                avg_time_str = f", 平均耗时: {avg_time:.1f}秒"
                estimated_remaining_time = avg_time * remaining_count
                if remaining_count > 1:
                    estimated_remaining_time += args.interval * (remaining_count - 1)
                if estimated_remaining_time < 60:
                    eta_str = f", 预计剩余: {estimated_remaining_time:.0f}秒"
                elif estimated_remaining_time < 3600:
                    eta_str = f", 预计剩余: {estimated_remaining_time/60:.1f}分钟"
                else:
                    hours = int(estimated_remaining_time // 3600)
                    minutes = int((estimated_remaining_time % 3600) // 60)
                    eta_str = f", 预计剩余: {hours}小时{minutes}分钟"

            logger.info(
                f"[{current_done + 1}/{len(stocks)}] 开始采集: {stock_code} ({stock_name}) "
                f"[{stock_start_date.isoformat()} 到 {end_date.isoformat()}]{avg_time_str}{eta_str}"
            )

            # 记录采集开始时间（使用 perf_counter 获得更精确的测量）
            stock_start_time = time.perf_counter()
            
            # 如果使用异步模式，非阻塞检查已完成的任务
            if args.async_exec and async_futures:
                # 非阻塞检查已完成的任务（不等待未完成的任务）
                async_futures, completed_results = _check_async_futures(
                    async_futures, cache_manager=cache_manager, logger=logger
                )
                
                # 处理已完成的任务：更新统计信息
                # 注意：股票代码在采集时就已经添加到 processed_codes 了，这里只更新统计信息
                if completed_results:
                    for completed_code, saved_count in completed_results.items():
                        if saved_count > 0:
                            # 存库成功
                            success_count += 1
                            logger.info(f"✓ 异步存库任务成功: {completed_code}, 保存 {saved_count} 条数据")
                        elif saved_count == 0:
                            # 保存条数为 0（可能数据已存在，但仍视为成功）
                            success_count += 1
                            logger.info(f"✓ 异步存库任务完成（数据可能已存在）: {completed_code}")
                        else:
                            # saved_count == -1，存库失败
                            error_count += 1
                            error_msg = f"{completed_code}: 异步存库任务失败（已保存到缓存）"
                            errors.append(error_msg)
                            if len(errors) > MAX_ERRORS:
                                errors.pop(0)
                            logger.warning(f"✗ 异步存库任务失败: {completed_code}")
                
                # 打印详细的线程执行器状态和任务队列信息
                try:
                    executor = get_thread_pool_executor()
                    executor_pending = executor.get_pending_task_count()
                    executor_completed = executor.get_completed_task_count()
                    executor_total = executor.get_total_task_count()
                    
                    # 详细记录任务状态
                    logger.debug(
                        f"任务状态详情: "
                        f"本地队列待完成={len(async_futures)}, "
                        f"执行器剩余={executor_pending}, "
                        f"执行器已完成={executor_completed}, "
                        f"执行器总计={executor_total}"
                    )
                    
                    if executor_pending > 0 or len(async_futures) > 0:
                        logger.info(
                            f"异步任务状态: 本地队列 {len(async_futures)} 个, "
                            f"执行器剩余 {executor_pending} 个, "
                            f"执行器已完成 {executor_completed} 个"
                        )
                except Exception as e:
                    logger.debug(f"获取线程执行器状态失败: {str(e)}")
                
                # 如果任务队列仍然满，记录警告但不阻塞
                if len(async_futures) >= MAX_PENDING_FUTURES:
                    logger.warning(
                        f"异步任务队列已满（{len(async_futures)}/{MAX_PENDING_FUTURES}），"
                        f"继续采集但可能影响性能"
                    )
            
            try:
                # 每次实际请求 API 前都等待间隔，避免连续跳过多只后集中请求触发反爬
                interval.sleep()
                # 采集日K线数据（优化：复用共享的 client、storage 和 manager 实例）
                result = collect_history_market_trends(
                    code=stock_code,
                    start_date=stock_start_date,
                    end_date=end_date,
                    period="daily",
                    adjust="",
                    client=client,  # 复用共享的客户端实例
                    storage=storage,  # 复用共享的存储实例
                    manager=manager,  # 复用共享的管理器实例（关键优化）
                    use_proxy=None if not args.no_proxy else False,
                    replace_existing=True,
                    fast_insert=args.fast_insert,  # 使用快速插入模式（首次批量导入推荐）
                    async_exec=args.async_exec,  # 使用异步执行存库任务
                )
                
                if args.async_exec:
                    # 异步模式：result 是 (data, future) 元组
                    data, future = result if isinstance(result, tuple) else (result, None)
                    if future is not None:
                        # 记录 Future 对象和数据，数据用于失败时缓存
                        # 注意：在异步模式下，也要立即添加到 processed_codes（避免重复采集）
                        # 但标记为"待存库"状态，存库任务完成后才会更新状态
                        async_futures.append((stock_code, future, data))
                        # 立即添加到 processed_codes，避免脚本中断后重复采集
                        # 如果存库失败，会在 _check_async_futures 中记录错误，但不会从 processed_codes 中移除（避免重复）
                        processed_codes.add(stock_code)
                        _processed_codes = processed_codes
                        data_count = len(data) if data is not None and hasattr(data, '__len__') else 0
                        logger.info(
                            f"✓ 存库任务已提交（异步）: {stock_code}, "
                            f"数据量={data_count}, "
                            f"待完成任务={len(async_futures)}/{MAX_PENDING_FUTURES}"
                        )
                    else:
                        # Future 为 None 表示存库任务提交失败或数据为空，需要处理
                        data_count = len(data) if data is not None and hasattr(data, '__len__') else 0
                        if data_count == 0:
                            # 数据为空，可能是采集失败或没有数据
                            logger.warning(f"数据为空（异步）: {stock_code}，跳过存库")
                            processed_codes.add(stock_code)
                            _processed_codes = processed_codes
                            continue
                        else:
                            # Future 为 None 且数据不为空，表示存库任务提交失败，直接保存到缓存
                            logger.warning(
                                f"存库任务提交失败（异步）: {stock_code}，"
                                f"数据量={data_count}，保存到缓存"
                            )
                            try:
                                cache_manager.save_failed_data(stock_code, data)
                                logger.info(f"已保存失败数据到缓存: {stock_code}")
                            except Exception as cache_error:
                                logger.error(
                                    f"保存失败数据到缓存失败: {stock_code}, 错误: {str(cache_error)}",
                                    exc_info=True,
                                )
                            error_count += 1
                            error_msg = f"{stock_code} ({stock_name}): 存库任务提交失败"
                            errors.append(error_msg)
                            if len(errors) > MAX_ERRORS:
                                errors.pop(0)
                            # 任务提交失败，标记为已处理（避免重复尝试）
                            processed_codes.add(stock_code)
                            _processed_codes = processed_codes
                            continue
                else:
                    # 同步模式：result 是 DataFrame
                    data = result
                
                # 记录耗时（限制列表大小，避免内存泄漏）
                stock_elapsed_time = time.perf_counter() - stock_start_time
                elapsed_times.append(stock_elapsed_time)
                if len(elapsed_times) > MAX_ELAPSED_TIMES:
                    elapsed_times.pop(0)  # 移除最旧的记录
                
                # 计算总耗时和平均耗时
                total_elapsed = time.perf_counter() - start_time
                avg_time = sum(elapsed_times) / len(elapsed_times) if elapsed_times else 0
                median_time = median(elapsed_times) if elapsed_times else 0
                
                if args.async_exec:
                    # 异步模式：采集完成，但存库任务在后台执行
                    # 注意：股票代码已经添加到 processed_codes，但 success_count 在存库任务完成后才更新
                    logger.info(
                        f"✓ 采集完成（异步存库）: {stock_code} ({stock_name}) "
                        f"[已存库成功: {success_count}, 已存库失败: {error_count}, "
                        f"采集耗时: {stock_elapsed_time:.2f}秒, 平均: {avg_time:.2f}秒/只, "
                        f"待完成存库任务: {len(async_futures)}]"
                    )
                else:
                    # 同步模式：采集和存库都完成，立即添加到 processed_codes
                    logger.info(
                        f"✓ 成功采集: {stock_code} ({stock_name}) "
                        f"[成功: {success_count}, 失败: {error_count}, "
                        f"耗时: {stock_elapsed_time:.2f}秒, 平均: {avg_time:.2f}秒/只, 中位数: {median_time:.2f}秒/只]"
                    )
                    success_count += 1
                    processed_codes.add(stock_code)
                    _processed_codes = processed_codes

                # 保存进度（每处理50只股票保存一次，减少IO操作）
                # 注意：processed_codes 是集合（Set），集合是无序的
                # 过滤逻辑使用 "not in processed_codes"，不依赖顺序，所以顺序变乱不影响功能
                # 但为了内存优化，如果集合过大，可以清理（但需要保留所有已处理的代码用于过滤）
                # 实际上，由于集合的查找是 O(1)，即使保留所有代码也不会造成性能问题
                # 所以这里只保存，不清理（避免丢失已处理记录）
                if len(processed_codes) % 50 == 0:
                    checkpoint_manager.save(processed_codes, end_date)
                    # 注意：不清理 processed_codes，因为：
                    # 1. 集合的成员检查是 O(1)，性能不受影响
                    # 2. 清理可能导致已处理的股票被重复处理
                    # 3. 集合的内存占用相对较小（只存储字符串）
                    logger.debug(f"已保存检查点: {len(processed_codes)} 个已处理股票")

            except KeyboardInterrupt:
                raise
            except Exception as e:
                error_count += 1
                error_msg = f"{stock_code} ({stock_name}): {str(e)}"
                
                # 记录耗时（即使失败也记录，限制列表大小，避免内存泄漏）
                stock_elapsed_time = time.perf_counter() - stock_start_time
                elapsed_times.append(stock_elapsed_time)
                if len(elapsed_times) > MAX_ELAPSED_TIMES:
                    elapsed_times.pop(0)  # 移除最旧的记录
                
                # 检查是否是数据为空导致的错误（不应该算作失败）
                is_data_empty_error = "数据为空" in str(e) or "数据为空" in error_msg
                
                if is_data_empty_error:
                    logger.warning(f"⚠ 采集数据为空: {error_msg}")
                else:
                    logger.error(f"✗ 采集失败: {error_msg}", exc_info=True)

                # 记录错误（限制列表大小，避免内存泄漏）
                errors.append(error_msg)
                if len(errors) > MAX_ERRORS:
                    errors.pop(0)  # 移除最旧的错误

                # 即使失败，也标记为已处理（避免重复尝试）
                processed_codes.add(stock_code)
                _processed_codes = processed_codes

            # 请求间隔（最后一只股票不需要等待）
            if idx < len(remaining_stocks):
                interval.sleep()
        
        # 如果使用异步模式，需要等待所有剩余任务完成
        if args.async_exec and async_futures:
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
            
            # 轮询等待所有任务完成（最多等待 async_timeout 秒）
            from concurrent.futures import wait, as_completed
            import time as time_module
            
            start_wait_time = time_module.time()
            max_wait_time = args.async_timeout
            
            while async_futures:
                # 检查超时
                elapsed_wait_time = time_module.time() - start_wait_time
                if elapsed_wait_time > max_wait_time:
                    logger.warning(
                        f"等待异步任务超时（{max_wait_time}秒），停止等待。"
                        f"仍有 {len(async_futures)} 个任务未完成"
                    )
                    break
                
                # 非阻塞检查已完成的任务
                async_futures, completed_results = _check_async_futures(
                    async_futures, cache_manager=cache_manager, logger=logger
                )
                
                # 处理已完成的任务：更新统计信息
                for completed_code, saved_count in completed_results.items():
                    # 注意：completed_code 已经在采集时添加到 processed_codes 了
                    if saved_count > 0:
                        # 存库成功
                        success_count += 1
                        logger.debug(f"异步存库任务成功: {completed_code}, 保存 {saved_count} 条数据")
                    elif saved_count == 0:
                        # 保存条数为 0（可能数据已存在，但仍视为成功）
                        success_count += 1
                        logger.debug(f"异步存库任务完成（数据可能已存在）: {completed_code}")
                    else:
                        # saved_count == -1，存库失败
                        error_count += 1
                        error_msg = f"{completed_code}: 异步存库任务失败（已保存到缓存）"
                        errors.append(error_msg)
                        if len(errors) > MAX_ERRORS:
                            errors.pop(0)
                
                # 如果还有未完成的任务，等待一小段时间后继续检查
                if async_futures:
                    time_module.sleep(0.5)  # 等待 0.5 秒后继续检查
            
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
                    f"这些任务将在后台继续执行，失败的数据已保存到缓存。"
                    f"已将这些股票添加到 processed_codes，避免重复采集"
                )
                # 列出未完成的股票代码
                pending_codes = [code for code, _, _ in async_futures]
                logger.warning(f"未完成的股票代码: {', '.join(pending_codes[:10])}")
                if len(pending_codes) > 10:
                    logger.warning(f"... 还有 {len(pending_codes) - 10} 个")
            else:
                logger.info("所有异步存库任务已完成")

        # 最终保存进度
        checkpoint_manager.save(processed_codes, end_date)

        # 计算总耗时
        total_elapsed_time = time.perf_counter() - start_time

        # 输出结果
        logger.info("=" * 80)
        logger.info("采集完成")
        logger.info("=" * 80)
        skipped_total = skipped_already_up_to_date + skipped_listing_date_late
        logger.info(f"总股票数: {len(stocks)}")
        logger.info(f"成功: {success_count} 只")
        logger.info(f"失败: {error_count} 只")
        logger.info(
            f"跳过: 已是最后交易日 {skipped_already_up_to_date} 只, "
            f"上市日晚于 end_date {skipped_listing_date_late} 只, 合计 {skipped_total} 只"
        )
        batch_done = success_count + error_count + skipped_total
        logger.info(
            f"已处理: {len(processed_codes)} 只 "
            f"(本批: 成功 {success_count} + 失败 {error_count} + 跳过 {skipped_total} = {batch_done})"
        )
        
        # 输出时间统计（详细性能分析）
        if elapsed_times:
            avg_time = sum(elapsed_times) / len(elapsed_times)
            min_time = min(elapsed_times)
            max_time = max(elapsed_times)
            median_time = median(elapsed_times)
            
            # 计算百分位数（P50, P75, P95, P99）
            sorted_times = sorted(elapsed_times)
            n = len(sorted_times)
            if n > 0:
                # 使用更安全的百分位数计算方法，避免索引越界
                def percentile(p: float) -> float:
                    idx = int((n - 1) * p)
                    return sorted_times[min(idx, n - 1)]
                
                p50 = percentile(0.50)
                p75 = percentile(0.75)
                p95 = percentile(0.95)
                p99 = percentile(0.99)
            else:
                p50 = p75 = p95 = p99 = 0
            
            # 计算吞吐量（只/小时）
            if total_elapsed_time > 0:
                throughput = len(processed_codes) / (total_elapsed_time / 3600)
            else:
                throughput = 0
            
            # 格式化总耗时
            if total_elapsed_time < 60:
                total_time_str = f"{total_elapsed_time:.2f}秒"
            elif total_elapsed_time < 3600:
                total_time_str = f"{total_elapsed_time/60:.2f}分钟"
            else:
                hours = int(total_elapsed_time // 3600)
                minutes = int((total_elapsed_time % 3600) // 60)
                seconds = int(total_elapsed_time % 60)
                total_time_str = f"{hours}小时{minutes}分钟{seconds}秒"
            
            logger.info("=" * 80)
            logger.info("性能统计")
            logger.info("=" * 80)
            logger.info(f"总耗时: {total_time_str}")
            logger.info(f"处理股票数: {len(processed_codes)} 只")
            logger.info(f"吞吐量: {throughput:.2f} 只/小时")
            logger.info("")
            logger.info("单只股票耗时统计:")
            logger.info(f"  平均耗时: {avg_time:.2f}秒/只")
            logger.info(f"  中位数耗时: {median_time:.2f}秒/只")
            logger.info(f"  最快: {min_time:.2f}秒")
            logger.info(f"  最慢: {max_time:.2f}秒")
            logger.info("")
            logger.info("耗时百分位数:")
            logger.info(f"  P50 (中位数): {p50:.2f}秒")
            logger.info(f"  P75: {p75:.2f}秒")
            logger.info(f"  P95: {p95:.2f}秒")
            logger.info(f"  P99: {p99:.2f}秒")
            logger.info("=" * 80)

        if errors:
            error_count = len(errors)
            logger.warning(f"处理失败的股票: {error_count} 只")
            if error_count <= 10:
                for error in errors:
                    logger.warning(f"  - {error}")
            else:
                for error in errors[:10]:
                    logger.warning(f"  - {error}")
                logger.warning(f"  ... 还有 {error_count - 10} 个错误未显示")

        # 如果成功完成，清除检查点
        if error_count == 0:
            logger.info("✓ 所有股票处理成功")
            checkpoint_manager.clear()
            sys.exit(0)
        else:
            logger.warning(f"✗ 部分股票处理失败: {error_count} 个错误")
            sys.exit(1)

    except KeyboardInterrupt:
        logger.info("\n接收到中断信号，正在保存进度并停止...")
        _running = False
        # 保存进度
        if _checkpoint_file and _processed_codes:
            checkpoint_manager.save(_processed_codes, end_date)
            logger.info(
                f"已保存进度，下次运行将从上次位置继续（已处理 {len(_processed_codes)} 只股票）"
            )
        sys.exit(130)  # 130 是 Ctrl+C 的标准退出码
    except Exception as e:
        logger.error(f"采集日K线数据时发生异常: {str(e)}", exc_info=True)
        # 异常时也保存进度
        if _checkpoint_file and _processed_codes:
            try:
                checkpoint_manager.save(_processed_codes, end_date)
                logger.info(
                    f"异常退出，已保存进度，下次运行将从上次位置继续（已处理 {len(_processed_codes)} 只股票）"
                )
            except Exception as save_error:
                logger.error(f"保存进度失败: {save_error}", exc_info=True)
        sys.exit(1)
    finally:
        # 关闭共享的资源
        mysql_db.close()
        # 关闭共享的 manager（如果已创建）
        if 'manager' in locals():
            try:
                manager.close()
            except Exception:
                pass
        # HttpClient 通常不需要显式关闭，但如果有 close 方法则调用
        if 'client' in locals() and client and hasattr(client, 'close'):
            try:
                client.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()

