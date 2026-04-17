"""K 线采集脚本的可复用组件.

此模块用于承载脚本层中可复用/可测试的通用能力，例如：
- 失败数据缓存（pickle）
- 断点续传检查点（json）
- 从数据库读取股票清单（含 listing_date 规范化）
"""

from __future__ import annotations

import json
import pickle
from datetime import date, datetime
from pathlib import Path
from typing import Any, List, Optional, Set, TYPE_CHECKING

try:
    import pandas as pd  # type: ignore
except Exception:  # pragma: no cover
    pd = None  # type: ignore

if TYPE_CHECKING:
    import pandas as pd  # noqa: F401

from stock_collector.core.mysql_db import MySQLDB
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


class DataCacheManager:
    """数据缓存管理器，用于保存失败的日K线数据到本地目录."""

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def save_failed_data(self, code: str, data: Any) -> None:
        if pd is None:
            raise ImportError("pandas 未安装，无法使用 DataCacheManager 保存 DataFrame 缓存数据")
        if data is None or len(data) == 0:
            return

        cache_file = self.cache_dir / f"{code}_failed_data.pkl"
        with open(cache_file, "wb") as f:
            pickle.dump(data, f)
        logger.info(f"已保存失败数据到缓存: {cache_file}, 数据量: {len(data)} 条")

    def load_failed_data(self, code: str) -> Optional[Any]:
        if pd is None:
            raise ImportError("pandas 未安装，无法使用 DataCacheManager 加载 DataFrame 缓存数据")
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
        cached_codes: List[str] = []
        for cache_file in self.cache_dir.glob("*_failed_data.pkl"):
            code = cache_file.stem.replace("_failed_data", "")
            cached_codes.append(code)
        return cached_codes

    def remove_cache(self, code: str) -> bool:
        cache_file = self.cache_dir / f"{code}_failed_data.pkl"
        if not cache_file.exists():
            return False
        try:
            cache_file.unlink()
            logger.debug(f"已删除缓存文件: {cache_file}")
            return True
        except Exception as e:
            logger.error(f"删除缓存文件失败: {cache_file}, 错误: {str(e)}", exc_info=True)
            return False

    def clear_all_cache(self) -> int:
        count = 0
        for cache_file in self.cache_dir.glob("*_failed_data.pkl"):
            try:
                cache_file.unlink()
                count += 1
            except Exception as e:
                logger.error(f"删除缓存文件失败: {cache_file}, 错误: {str(e)}", exc_info=True)
        logger.info(f"已清除 {count} 个缓存文件")
        return count


class CheckpointManager:
    """进度检查点管理器，用于断点续传."""

    def __init__(self, checkpoint_file: Path):
        self.checkpoint_file = checkpoint_file
        self.checkpoint_file.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> Optional[dict]:
        if not self.checkpoint_file.exists():
            return None
        try:
            with open(self.checkpoint_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            logger.info(f"成功加载检查点文件: {self.checkpoint_file}")
            logger.info(f"检查点信息: 已处理股票数={len(data.get('processed_codes', []))}")
            return data
        except Exception as e:
            logger.warning(f"加载检查点文件失败: {e}")
            return None

    def save(self, processed_codes: Set[str], end_date: date) -> None:
        try:
            data = {
                "processed_codes": sorted(processed_codes),
                "end_date": end_date.isoformat(),
                "updated_at": datetime.now().isoformat(),
            }
            with open(self.checkpoint_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.debug(f"已保存检查点: {len(processed_codes)} 个已处理股票")
        except Exception as e:
            logger.error(f"保存检查点文件失败: {e}", exc_info=True)

    def clear(self) -> None:
        try:
            if self.checkpoint_file.exists():
                self.checkpoint_file.unlink()
                logger.info(f"已清除检查点文件: {self.checkpoint_file}")
        except Exception as e:
            logger.error(f"清除检查点文件失败: {e}", exc_info=True)


def find_latest_checkpoint(
    checkpoint_dir: Path,
    end_date: date,
    script_prefix: str = "collect_kline_from_stock_list",
) -> Optional[tuple[Path, dict]]:
    """在检查点目录中查找可用于恢复的、进度最多的检查点文件."""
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
    candidates.sort(key=lambda x: (x[2], x[0].stat().st_mtime), reverse=True)
    path, data, _ = candidates[0]
    return (path, data)


def get_stock_codes_from_market_overview(
    mysql_db: MySQLDB, limit: Optional[int] = None
) -> list[dict]:
    """从 market_overview 表读取股票代码列表和上市日期."""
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

    result = mysql_db.execute(sql, fetch=True)
    if not result:
        logger.warning("market_overview 表中没有数据")
        return []

    stocks: list[dict] = []
    for row in result:
        stock_code = row.get("code")
        stock_name = row.get("name", "未知")
        listing_date_raw = row.get("listing_date")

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
            logger.debug(f"股票 {stock_code} 的上市日期为空，使用默认值")

        stocks.append(
            {
                "code": stock_code,
                "name": stock_name,
                "listing_date": listing_date,
            }
        )

    logger.info(f"从 market_overview 表读取到 {len(stocks)} 只股票")
    return stocks

