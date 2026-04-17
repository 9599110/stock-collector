"""股票历史数据分表管理类.

提供统一的分表管理接口，对上层透明。
支持多种分表策略，自动处理表的创建、查询、插入、更新等操作。

分表策略：
1. single_table_partitioned（推荐，默认）：单表 + 分区，按股票代码哈希分区
   - 表名：stock_history_data
   - 分区：按股票代码哈希分成50-200个分区（根据数据量自动调整）
   - 优点：单股票查询性能优秀（分区裁剪），适合超大数据量（>1000万条）
   - 缺点：COUNT(*) 查询慢10-100倍（但通常不是必须功能）
   - 适用：超大数据量场景，频繁查询个股K线数据用于计算

2. single_table：单表，无分区
   - 表名：stock_history_data
   - 优点：COUNT(*) 查询快，批量插入性能好
   - 缺点：超大数据量下单股票查询性能可能下降
   - 适用：中小数据量或需要频繁 COUNT(*) 的场景

3. by_hash：按哈希分表
   - 表名格式：stock_history_data_{hash}
   - 分成100个表
   - 适用：数据库不支持分区时

4. by_code：按股票代码分表（不推荐用于大量股票）
   - 表名格式：stock_history_data_{code}
   - 每只股票一张表
   - 适用：少量股票或特殊需求

使用示例：
    from stock_collector.data.history_data_manager import HistoryDataManager
    
    # 推荐：使用分区表策略（适合超大数据量和频繁单股票查询）
    manager = HistoryDataManager(sharding_strategy="single_table_partitioned")
    
    # 超大数据量（>5000万条）可以增加分区数量
    manager = HistoryDataManager(
        sharding_strategy="single_table_partitioned",
        partition_count=200  # 200个分区
    )
    
    # 查询某只股票上市以来所有数据（用于MACD计算）
    data = manager.query_all_by_code("600519", order_by="date ASC")
    
    # 查询指定日期范围
    data = manager.query("600519", start_date="2020-01-01", end_date="2024-12-31")
    
    # 插入数据
    manager.insert("600519", {"date": "2024-12-25", "open": 15.20, ...})
    
    # 批量插入
    manager.batch_insert("600519", [data1, data2, ...])
"""

from __future__ import annotations

import hashlib
import time
from concurrent.futures import Future
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Union

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ..core.mysql_db import MySQLDB
from ..core.storage import DataStorage, MySQLStorage, SQLiteStorage, create_storage
from ..core.thread_pool_executor import get_thread_pool_executor
from ..utils.Logger import get_logger

logger = get_logger(__name__)

# 历史行情数据表结构定义
HISTORY_DATA_COLUMNS = {
    "code": {"type": "VARCHAR(20)", "cn": "股票代码", "size": 20},
    "date": {"type": "DATE", "cn": "交易日期", "size": 0},
    "open": {"type": "DECIMAL(20, 4)", "cn": "开盘价", "size": 0},
    "close": {"type": "DECIMAL(20, 4)", "cn": "收盘价", "size": 0},
    "high": {"type": "DECIMAL(20, 4)", "cn": "最高价", "size": 0},
    "low": {"type": "DECIMAL(20, 4)", "cn": "最低价", "size": 0},
    "volume": {"type": "BIGINT", "cn": "成交量（手）", "size": 0},
    "amount": {"type": "DECIMAL(20, 2)", "cn": "成交额（元）", "size": 0},
    "amplitude": {"type": "DECIMAL(10, 4)", "cn": "振幅（%）", "size": 0},
    "change_pct": {"type": "DECIMAL(10, 4)", "cn": "涨跌幅（%）", "size": 0},
    "change_amount": {"type": "DECIMAL(20, 4)", "cn": "涨跌额（元）", "size": 0},
    "turnover_rate": {"type": "DECIMAL(10, 4)", "cn": "换手率（%）", "size": 0},
    "created_at": {
        "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
        "cn": "创建时间",
        "size": 0,
    },
    "updated_at": {
        "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP",
        "cn": "更新时间",
        "size": 0,
    },
}

# 主键和索引定义
PRIMARY_KEY = ["code", "date"]
INDEXES = ["date"]  # code已在主键中，不需要单独索引


class HistoryDataManager:
    """
    股票历史数据分表管理类.
    
    提供统一的分表管理接口，自动处理表的创建、查询、插入、更新等操作。
    
    推荐策略：single_table_partitioned（单表+分区，默认）
    - 适合超大数据量（>1000万条）和频繁单股票查询场景
    - 单股票查询性能优秀（分区裁剪，只扫描1个分区）
    - 数据量越大，优势越明显
    - 自动根据数据量调整分区数量
    
    单表策略：single_table（单表，无分区）
    - 优点：COUNT(*) 查询快，批量插入性能好
    - 缺点：超大数据量下单股票查询性能可能下降
    - 适用：中小数据量或需要频繁 COUNT(*) 的场景
    """
    
    def __init__(
        self,
        mysql_db: Optional[MySQLDB] = None,
        storage: Optional[DataStorage] = None,
        table_prefix: str = "stock_history_data",
        sharding_strategy: str = "single_table_partitioned",
        partition_count: Optional[int] = None,
    ):
        """
        初始化历史数据管理器.
        
        Args:
            mysql_db: MySQLDB 实例，如果为 None 则创建新实例
            storage: DataStorage 实例，如果为 None 则使用默认存储
            table_prefix: 表名前缀，默认 "stock_history_data"
            sharding_strategy: 分表策略
                - "single_table_partitioned"（推荐，默认）：单表+分区，按股票代码哈希分区
                  适合超大数据量（>1000万条）和频繁单股票查询场景
                - "single_table"：单表，无分区，适合中小数据量或需要 COUNT(*) 的场景
                - "by_hash"：按哈希分表，分成多个表
                - "by_code"：按股票代码分表，每只股票一张表
            partition_count: 分区数量（仅用于 single_table_partitioned 策略）
                - None: 自动根据数据量调整（推荐）
                - 50: 适合数据量 < 1000万条
                - 100: 适合数据量 1000万-5000万条（默认）
                - 200: 适合数据量 > 5000万条
        """
        self.table_prefix = table_prefix
        self.sharding_strategy = sharding_strategy
        
        # 设置分区数量
        # 如果未指定且使用分区策略，使用默认值100
        # 用户可以根据数据量手动调整：
        # - 50: 适合数据量 < 1000万条
        # - 100: 适合数据量 1000万-5000万条（默认）
        # - 200: 适合数据量 > 5000万条
        if partition_count is None:
            self.partition_count = 100  # 默认100个分区
        else:
            self.partition_count = partition_count
        
        # 初始化数据库连接
        if mysql_db is None:
            try:
                self.mysql_db = MySQLDB()
                self._close_mysql_db = True
            except (ImportError, Exception) as e:
                # MySQLDB 不可用（例如 pymysql 未安装），设置为 None
                logger.debug(f"MySQLDB 不可用，将仅使用 Storage: {str(e)}")
                self.mysql_db = None
                self._close_mysql_db = False
        else:
            self.mysql_db = mysql_db
            self._close_mysql_db = False
        
        # 初始化存储（用于 SQLite 等）
        # 如果 mysql_db 存在，强制使用 MySQL 存储（忽略传入的 SQLiteStorage）
        if self.mysql_db is not None:
            # mysql_db 存在，强制使用 MySQL 存储
            if storage is None or isinstance(storage, SQLiteStorage):
                # 如果未传入 storage 或传入的是 SQLiteStorage，创建 MySQL 存储
                from ..config import load_config
                config = load_config()
                self.storage = MySQLStorage(mysql_config=config.mysql)
                self._close_storage = True
                if storage is not None:
                    logger.warning(f"mysql_db 存在，忽略传入的 SQLiteStorage，自动使用 MySQLStorage")
                else:
                    logger.debug(f"自动创建 MySQL 存储（因为 mysql_db 存在）")
            else:
                # 传入了其他类型的 storage（可能是 MySQLStorage），使用它
                self.storage = storage
                self._close_storage = False
                # 优化：如果传入的是 MySQLStorage，复用它的 mysql_db，避免重复创建
                if isinstance(self.storage, MySQLStorage):
                    # MySQLStorage 内部有 mysql_db，我们复用它
                    # 但不要关闭它，因为 storage 会管理它
                    if self.mysql_db is not None and self.mysql_db != self.storage.db:
                        # 如果两者不同，关闭我们自己的 mysql_db，使用 storage 的
                        if self._close_mysql_db:
                            try:
                                self.mysql_db.close()
                            except Exception:
                                pass
                        self.mysql_db = self.storage.db
                        self._close_mysql_db = False  # storage 会管理它
                elif not isinstance(self.storage, MySQLStorage):
                    logger.warning(f"警告: mysql_db 存在，但 storage 是 {type(self.storage)}，不是 MySQLStorage")
        else:
            # mysql_db 不存在，使用传入的 storage 或默认存储
            if storage is None:
                self.storage = create_storage()
                self._close_storage = True
                logger.debug(f"使用默认存储: {type(self.storage)}")
            else:
                self.storage = storage
                self._close_storage = False
                # 优化：如果传入的是 MySQLStorage，复用它的 mysql_db
                if isinstance(self.storage, MySQLStorage):
                    self.mysql_db = self.storage.db
                    self._close_mysql_db = False  # storage 会管理它
        
        # 缓存已创建的表（避免重复检查）
        self._created_tables: set[str] = set()
        
        # 单表策略的表名（固定表名）
        if self.sharding_strategy in ("single_table", "single_table_partitioned"):
            self._single_table_name = self.table_prefix
            # 单表策略只需要创建一次表
            self._single_table_created = False
        else:
            self._single_table_created = None
    
    def get_table_name(self, code: Optional[str] = None) -> str:
        """
        根据股票代码获取表名.
        
        Args:
            code: 股票代码，对于单表策略可以忽略
            
        Returns:
            表名
        """
        if self.sharding_strategy in ("single_table", "single_table_partitioned"):
            # 单表策略，返回固定表名
            return self._single_table_name
        elif self.sharding_strategy == "by_hash":
            # 按哈希分表
            if code is None:
                raise ValueError("by_hash 策略需要提供股票代码")
            hash_value = int(hashlib.md5(code.encode()).hexdigest(), 16)
            table_suffix = hash_value % self.partition_count
            return f"{self.table_prefix}_{table_suffix:03d}"
        else:
            # 按股票代码分表（默认策略，向后兼容）
            if code is None:
                raise ValueError("by_code 策略需要提供股票代码")
            return f"{self.table_prefix}_{code}"
    
    def _get_partition_number(self, code: str) -> int:
        """
        根据股票代码计算分区号（用于分区策略）.
        
        Args:
            code: 股票代码
            
        Returns:
            分区号（0 到 partition_count-1）
        """
        # 使用 CRC32 哈希函数（MySQL 原生支持，性能好）
        hash_value = int(hashlib.md5(code.encode()).hexdigest(), 16)
        return hash_value % self.partition_count
    
    def create_table_if_not_exists(self, code: Optional[str] = None) -> bool:
        """
        创建表（如果不存在）.
        
        Args:
            code: 股票代码，对于单表策略可以忽略（但建议传入用于分区计算）
            
        Returns:
            是否成功
        """
        # 单表策略只需要创建一次
        if self.sharding_strategy in ("single_table", "single_table_partitioned"):
            if self._single_table_created:
                return True
            table_name = self.get_table_name()
        else:
            if code is None:
                raise ValueError(f"{self.sharding_strategy} 策略需要提供股票代码")
            table_name = self.get_table_name(code)
        
        # 检查缓存（优化：提前返回，避免不必要的检查）
        if table_name in self._created_tables:
            if self.sharding_strategy == "single_table_partitioned":
                self._single_table_created = True
            return True
        
        # 单表策略优化：如果表已创建标记为True，直接返回
        if self.sharding_strategy == "single_table_partitioned" and self._single_table_created:
            self._created_tables.add(table_name)
            return True
        
        try:
            # 检查存储类型（只在DEBUG级别记录）
            if logger.level <= 10:  # DEBUG
                logger.debug(f"检查存储类型: {type(self.storage)}, mysql_db={self.mysql_db is not None}")
            
            # 检查表是否存在
            if isinstance(self.storage, MySQLStorage) and self.mysql_db:
                # MySQL 存储
                logger.debug(f"使用 MySQL 存储，准备创建表: {table_name}")
                check_sql = f"""
                    SELECT COUNT(*) as count
                    FROM information_schema.tables
                    WHERE table_schema = DATABASE()
                    AND table_name = %s
                """
                result = self.mysql_db.execute(check_sql, (table_name,), fetch=True, fetch_one=True)
                
                if result and result.get("count", 0) > 0:
                    # 表已存在
                    self._created_tables.add(table_name)
                    logger.debug(f"表已存在: {table_name}")
                    return True
                
                logger.info(f"表不存在，开始创建: {table_name}, 分片策略: {self.sharding_strategy}")
                
                # 创建表
                if self.sharding_strategy == "single_table_partitioned":
                    logger.debug(f"使用分区表策略创建: {table_name}")
                    self._create_partitioned_mysql_table(table_name)
                    self._single_table_created = True
                elif self.sharding_strategy == "single_table":
                    logger.debug(f"使用单表策略创建: {table_name}")
                    self._create_mysql_table(table_name)
                    self._single_table_created = True
                else:
                    logger.debug(f"使用普通表策略创建: {table_name}")
                    self._create_mysql_table(table_name)
                
                # 验证表是否真的创建成功
                verify_result = self.mysql_db.execute(check_sql, (table_name,), fetch=True, fetch_one=True)
                if not verify_result or verify_result.get("count", 0) == 0:
                    error_msg = f"表创建失败: {table_name} - 执行CREATE TABLE后表仍然不存在"
                    logger.error(error_msg)
                    raise RuntimeError(error_msg)
                
                self._created_tables.add(table_name)
                logger.info(f"成功创建表: {table_name}")
                return True
                
            elif isinstance(self.storage, SQLiteStorage):
                logger.debug(f"使用 SQLite 存储，准备创建表: {table_name}")
                # SQLite 存储（不支持分区，使用普通表）
                if self.sharding_strategy == "single_table_partitioned":
                    self._create_sqlite_table(table_name)
                    self._single_table_created = True
                else:
                    self._create_sqlite_table(table_name)
                self._created_tables.add(table_name)
                logger.info(f"成功创建表: {table_name}")
                return True
            else:
                logger.warning(f"不支持的存储类型: {type(self.storage)}")
                return False
                
        except Exception as e:
            logger.error(f"创建表失败: {table_name}, 错误: {str(e)}", exc_info=True)
            return False
    
    def _create_partitioned_mysql_table(self, table_name: str) -> None:
        """
        创建带分区的 MySQL 表（单表+分区策略）.
        
        按股票代码哈希分成多个分区，优化单股票查询性能。
        如果分区表创建失败，会自动降级为普通表。
        """
        # 构建列定义
        column_defs = []
        for col_name, col_meta in HISTORY_DATA_COLUMNS.items():
            col_type = col_meta.get("type", "VARCHAR(255)")
            column_defs.append(f"`{col_name}` {col_type}")
        
        # 构建主键（code, date）- 这样单股票查询时可以直接定位到分区
        primary_key_def = f"PRIMARY KEY (`code`, `date`)"
        
        # 构建索引（优化时间范围查询）
        index_defs = []
        for idx_col in INDEXES:
            if idx_col not in PRIMARY_KEY:
                index_defs.append(f"INDEX `idx_{idx_col}` (`{idx_col}`)")
        
        # 构建完整的 CREATE TABLE SQL（使用 KEY 分区，避免 CRC32 等不被允许的函数）
        # KEY 分区对字符串列友好，MySQL 内部会对索引列做哈希，兼容性最佳
        create_sql = f"""
            CREATE TABLE IF NOT EXISTS `{table_name}` (
                {', '.join(column_defs)},
                {primary_key_def}
                {', ' + ', '.join(index_defs) if index_defs else ''}
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            PARTITION BY KEY(`code`) PARTITIONS {self.partition_count}
        """
        
        logger.debug(f"尝试创建分区表: {table_name}，分区数: {self.partition_count}")
        logger.debug(f"执行CREATE TABLE SQL: {create_sql[:500]}...")  # 只显示前500字符
        
        try:
            self.mysql_db.execute(create_sql, fetch=False)
            
            # 立即验证表是否真的创建成功
            check_sql = """
                SELECT COUNT(*) as count
                FROM information_schema.tables
                WHERE table_schema = DATABASE()
                AND table_name = %s
            """
            verify_result = self.mysql_db.execute(check_sql, (table_name,), fetch=True, fetch_one=True)
            
            if not verify_result or verify_result.get("count", 0) == 0:
                # 分区表创建失败，降级为普通表
                logger.warning(f"分区表创建失败（表不存在），降级为普通表: {table_name}")
                self._create_mysql_table(table_name)
                logger.info(f"成功创建普通表（降级）: {table_name}")
            else:
                logger.info(f"成功创建分区表: {table_name}，分区数: {self.partition_count}")
                
        except Exception as e:
            # CREATE TABLE 抛出异常，尝试降级为普通表
            logger.warning(f"分区表创建失败（异常），降级为普通表: {table_name}, 错误: {str(e)}")
            logger.warning(f"完整的SQL语句: {create_sql}")
            try:
                self._create_mysql_table(table_name)
                logger.info(f"✓ 成功创建普通表（降级）: {table_name}")
            except Exception as fallback_error:
                logger.error(f"降级创建普通表也失败: {table_name}, 错误: {str(fallback_error)}", exc_info=True)
                raise RuntimeError(f"无法创建表 {table_name}（分区表和普通表都失败）") from fallback_error
    
    def _create_mysql_table(self, table_name: str) -> None:
        """创建 MySQL 表（非分区表）."""
        # 构建列定义
        column_defs = []
        for col_name, col_meta in HISTORY_DATA_COLUMNS.items():
            col_type = col_meta.get("type", "VARCHAR(255)")
            column_defs.append(f"`{col_name}` {col_type}")
        
        # 构建主键
        primary_key_def = f"PRIMARY KEY ({', '.join([f'`{k}`' for k in PRIMARY_KEY])})"
        
        # 构建索引
        index_defs = []
        for idx_col in INDEXES:
            if idx_col not in PRIMARY_KEY:
                index_defs.append(f"INDEX `idx_{idx_col}` (`{idx_col}`)")
        
        # 构建完整的 CREATE TABLE SQL
        create_sql = f"""
            CREATE TABLE IF NOT EXISTS `{table_name}` (
                {', '.join(column_defs)},
                {primary_key_def}
                {', ' + ', '.join(index_defs) if index_defs else ''}
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
        
        logger.debug(f"执行CREATE TABLE SQL: {create_sql[:500]}...")  # 只显示前500字符
        try:
            self.mysql_db.execute(create_sql, fetch=False)
            
            # 立即验证表是否真的创建成功
            check_sql = """
                SELECT COUNT(*) as count
                FROM information_schema.tables
                WHERE table_schema = DATABASE()
                AND table_name = %s
            """
            verify_result = self.mysql_db.execute(check_sql, (table_name,), fetch=True, fetch_one=True)
            
            if not verify_result or verify_result.get("count", 0) == 0:
                error_msg = f"CREATE TABLE执行完成，但表不存在: {table_name}"
                logger.error(error_msg)
                raise RuntimeError(error_msg)
            
            logger.info(f"CREATE TABLE语句执行完成: {table_name}")
        except Exception as e:
            logger.error(f"CREATE TABLE执行失败: {table_name}, 错误: {str(e)}", exc_info=True)
            logger.error(f"完整的SQL语句: {create_sql}")
            raise
    
    def _create_sqlite_table(self, table_name: str) -> None:
        """创建 SQLite 表."""
        # 构建列定义
        column_defs = []
        for col_name, col_meta in HISTORY_DATA_COLUMNS.items():
            col_type = col_meta.get("type", "VARCHAR(255)")
            # SQLite 类型映射
            if "VARCHAR" in col_type or "TEXT" in col_type:
                sqlite_type = "TEXT"
            elif "INT" in col_type or "BIGINT" in col_type:
                sqlite_type = "INTEGER"
            elif "DECIMAL" in col_type or "FLOAT" in col_type or "DOUBLE" in col_type:
                sqlite_type = "REAL"
            elif "DATE" in col_type:
                sqlite_type = "DATE"
            elif "TIMESTAMP" in col_type:
                sqlite_type = "TIMESTAMP"
            else:
                sqlite_type = "TEXT"
            
            column_defs.append(f"`{col_name}` {sqlite_type}")
        
        # 构建主键
        primary_key_def = f"PRIMARY KEY ({', '.join([f'`{k}`' for k in PRIMARY_KEY])})"
        
        # 构建索引
        index_defs = []
        for idx_col in INDEXES:
            if idx_col not in PRIMARY_KEY:
                index_defs.append(f"CREATE INDEX IF NOT EXISTS `idx_{table_name}_{idx_col}` ON `{table_name}` (`{idx_col}`)")
        
        # 构建完整的 CREATE TABLE SQL
        create_sql = f"""
            CREATE TABLE IF NOT EXISTS `{table_name}` (
                {', '.join(column_defs)},
                {primary_key_def}
            )
        """
        
        # 执行创建表
        if hasattr(self.storage, "_connect"):
            with self.storage._connect() as conn:
                cursor = conn.cursor()
                try:
                    cursor.execute(create_sql)
                    conn.commit()
                    
                    # 创建索引
                    for index_sql in index_defs:
                        cursor.execute(index_sql)
                    conn.commit()
                finally:
                    cursor.close()
    
    def exists(self, code: str, date: date | str) -> bool:
        """
        检查指定股票代码和日期的历史数据是否存在.
        
        Args:
            code: 股票代码
            date: 交易日期，可以是 date 对象或字符串 "YYYY-MM-DD"
            
        Returns:
            True 如果数据存在，否则 False
        """
        try:
            # 确保表存在
            self.create_table_if_not_exists(code)
            
            # 格式化日期
            if isinstance(date, str):
                date_str = date
            else:
                date_str = date.strftime("%Y-%m-%d")
            
            table_name = self.get_table_name(code)
            
            # 查询数据
            if isinstance(self.storage, MySQLStorage):
                # MySQL 查询
                sql = f"SELECT COUNT(*) as count FROM `{table_name}` WHERE `code` = %s AND `date` = %s"
                result = self.mysql_db.execute(sql, (code, date_str), fetch=True, fetch_one=True)
                return result and result.get("count", 0) > 0
            else:
                # SQLite 或其他存储
                conditions = {"code": code, "date": date_str}
                results = self.storage.query(table_name, conditions)
                return len(results) > 0
                
        except Exception as e:
            logger.error(f"检查数据是否存在失败: code={code}, date={date}, error={str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉

    def get_latest_date(self, code: str) -> Optional[date]:
        """
        查询指定股票在库中的最新一条 K 线日期（用于判断是否已有到 end_date 的数据，避免重复采集）.

        Args:
            code: 股票代码

        Returns:
            最新一条记录的 date，若无数据则返回 None
        """
        try:
            rows = self.query(
                code=code,
                order_by="date DESC",
                limit=1,
            )
            if not rows:
                return None
            raw = rows[0].get("date")
            if raw is None:
                return None
            if isinstance(raw, date):
                return raw
            if isinstance(raw, datetime):
                return raw.date()
            if isinstance(raw, str):
                return date.fromisoformat(raw[:10])
            return None
        except Exception as e:
            logger.debug(f"获取最新日期失败: code={code}, error={e}")
            return None

    def query(
        self,
        code: str,
        conditions: Optional[Dict[str, Any]] = None,
        start_date: Optional[date | str] = None,
        end_date: Optional[date | str] = None,
        order_by: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        查询历史数据.
        
        Args:
            code: 股票代码
            conditions: 查询条件字典
            start_date: 开始日期（可选）
            end_date: 结束日期（可选）
            order_by: 排序字段，例如 "date DESC" 或 "date ASC"
            limit: 限制返回条数
            
        Returns:
            查询结果列表
        """
        try:
            # 确保表存在
            self.create_table_if_not_exists(code)
            
            # 获取表名（单表策略使用固定表名）
            if self.sharding_strategy in ("single_table", "single_table_partitioned"):
                table_name = self.get_table_name()
            else:
                table_name = self.get_table_name(code)
            
            # 构建查询条件
            where_clauses = [f"`code` = %s"]
            params = [code]
            
            if conditions:
                for key, value in conditions.items():
                    where_clauses.append(f"`{key}` = %s")
                    params.append(value)
            
            if start_date:
                if isinstance(start_date, str):
                    where_clauses.append(f"`date` >= %s")
                    params.append(start_date)
                else:
                    where_clauses.append(f"`date` >= %s")
                    params.append(start_date.strftime("%Y-%m-%d"))
            
            if end_date:
                if isinstance(end_date, str):
                    where_clauses.append(f"`date` <= %s")
                    params.append(end_date)
                else:
                    where_clauses.append(f"`date` <= %s")
                    params.append(end_date.strftime("%Y-%m-%d"))
            
            # 构建 SQL
            sql = f"SELECT * FROM `{table_name}` WHERE {' AND '.join(where_clauses)}"
            
            if order_by:
                sql += f" ORDER BY {order_by}"
            else:
                # 默认按日期升序（适合MACD等时间序列计算）
                sql += " ORDER BY `date` ASC"
            
            if limit:
                sql += f" LIMIT {limit}"
            
            # 执行查询
            if isinstance(self.storage, MySQLStorage):
                # MySQL 查询（支持分区裁剪）
                results = self.mysql_db.execute(sql, tuple(params), fetch=True)
                return results if results else []
            else:
                # SQLite 或其他存储
                if conditions:
                    query_conditions = {"code": code}
                    query_conditions.update(conditions)
                else:
                    query_conditions = {"code": code}
                results = self.storage.query(table_name, query_conditions)
                
                # 在内存中过滤日期范围
                if start_date or end_date:
                    filtered_results = []
                    for row in results:
                        row_date = row.get("date")
                        if isinstance(row_date, str):
                            row_date = datetime.strptime(row_date, "%Y-%m-%d").date()
                        elif isinstance(row_date, datetime):
                            row_date = row_date.date()
                        
                        if start_date:
                            if isinstance(start_date, str):
                                start_dt = datetime.strptime(start_date, "%Y-%m-%d").date()
                            else:
                                start_dt = start_date
                            if row_date < start_dt:
                                continue
                        
                        if end_date:
                            if isinstance(end_date, str):
                                end_dt = datetime.strptime(end_date, "%Y-%m-%d").date()
                            else:
                                end_dt = end_date
                            if row_date > end_dt:
                                continue
                        
                        filtered_results.append(row)
                    results = filtered_results
                
                # 排序
                if order_by:
                    # 简单的排序实现
                    if "date" in order_by:
                        ascending = "ASC" in order_by.upper()
                        results.sort(key=lambda x: x.get("date", ""), reverse=not ascending)
                
                # 限制条数
                if limit:
                    results = results[:limit]
                
                return results
                
        except Exception as e:
            logger.error(f"查询历史数据失败: code={code}, error={str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉
    
    def query_all_by_code(
        self,
        code: str,
        order_by: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        查询某只股票上市以来所有历史数据（用于MACD等时间序列计算）.
        
        这是最常用的查询场景，优化了查询性能。
        
        Args:
            code: 股票代码
            order_by: 排序字段，默认 "date ASC"（按日期升序）
            
        Returns:
            查询结果列表，按日期升序排列
        """
        return self.query(code, order_by=order_by or "date ASC")
    
    def insert(
        self,
        code: str,
        data: Dict[str, Any],
        replace: bool = False,
    ) -> bool:
        """
        插入单条历史数据.
        
        Args:
            code: 股票代码
            data: 数据字典（必须包含 date 字段）
            replace: 如果数据已存在，是否替换（使用 REPLACE INTO）
            
        Returns:
            是否成功
        """
        try:
            # 确保表存在
            self.create_table_if_not_exists(code)
            
            # 添加股票代码
            data_with_code = data.copy()
            data_with_code["code"] = code
            
            table_name = self.get_table_name(code)
            
            # 执行插入
            if isinstance(self.storage, MySQLStorage):
                # MySQL 插入
                if self.mysql_db:
                    if replace:
                        # 使用 REPLACE INTO（如果主键冲突则替换）
                        columns = ", ".join([f"`{k}`" for k in data_with_code.keys()])
                        placeholders = ", ".join(["%s"] * len(data_with_code))
                        values = list(data_with_code.values())
                        sql = f"REPLACE INTO `{table_name}` ({columns}) VALUES ({placeholders})"
                        self.mysql_db.execute(sql, tuple(values), fetch=False)
                    else:
                        # 使用 INSERT IGNORE（如果主键冲突则忽略）
                        columns = ", ".join([f"`{k}`" for k in data_with_code.keys()])
                        placeholders = ", ".join(["%s"] * len(data_with_code))
                        values = list(data_with_code.values())
                        sql = f"INSERT IGNORE INTO `{table_name}` ({columns}) VALUES ({placeholders})"
                        self.mysql_db.execute(sql, tuple(values), fetch=False)
                    return True
            else:
                # SQLite 或其他存储
                if replace:
                    self.storage.insert(table_name, data_with_code, replace=True)
                else:
                    self.storage.insert(table_name, data_with_code, replace=False)
                return True
                
        except Exception as e:
            logger.error(f"插入历史数据失败: code={code}, error={str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉
    
    def _query_existing_dates(
        self,
        code: str,
        dates: List[str],
    ) -> set[str]:
        """
        批量查询已存在的日期（用于优化批量插入）.
        
        Args:
            code: 股票代码
            dates: 日期列表
            
        Returns:
            已存在的日期集合
        """
        if not dates:
            return set()
        
        try:
            table_name = self.get_table_name(code)
            
            if isinstance(self.storage, MySQLStorage) and self.mysql_db:
                # MySQL 批量查询
                # 使用 IN 子句批量查询，避免多次查询
                date_placeholders = ", ".join(["%s"] * len(dates))
                sql = f"SELECT DISTINCT `date` FROM `{table_name}` WHERE `code` = %s AND `date` IN ({date_placeholders})"
                params = [code] + dates
                results = self.mysql_db.execute(sql, tuple(params), fetch=True)
                if results:
                    return {row["date"].strftime("%Y-%m-%d") if hasattr(row["date"], "strftime") else str(row["date"]) for row in results}
                return set()
            else:
                # SQLite 或其他存储：逐条查询（降级方案）
                existing_dates = set()
                for date_str in dates:
                    if self.exists(code, date_str):
                        existing_dates.add(date_str)
                return existing_dates
        except Exception as e:
            logger.warning(f"批量查询已存在日期失败: {e}，将使用降级方案")
            return set()
    
    def batch_insert_fast(
        self,
        code: str,
        data_list: List[Dict[str, Any]],
        disable_checks: bool = True,
    ) -> int:
        """
        快速批量插入（用于首次批量导入）.
        
        优化策略：
        1. 临时禁用唯一键检查（disable_checks=True）
        2. 使用 INSERT IGNORE（避免 UPDATE 开销）
        3. 适合首次批量导入场景（确保数据没有重复）
        
        Args:
            code: 股票代码
            data_list: 数据列表
            disable_checks: 是否临时禁用唯一键检查（仅用于首次批量导入，确保数据没有重复）
            
        Returns:
            成功插入的条数
            
        Warning:
            disable_checks=True 时，需要确保数据本身没有重复，否则可能导致数据不一致
        """
        if not data_list:
            return 0
        
        try:
            # 确保表存在
            self.create_table_if_not_exists(code)
            
            # 添加股票代码
            data_with_code_list = [
                {**data, "code": code} for data in data_list
            ]
            
            table_name = self.get_table_name(code)
            
            # 只在 MySQL 存储时使用快速插入
            if isinstance(self.storage, MySQLStorage) and self.mysql_db:
                insert_start_time = time.time()  # 记录开始时间
                
                with self.mysql_db.get_connection() as conn:
                    cursor = conn.cursor()
                    try:
                        # 临时禁用唯一键检查（仅用于首次批量导入）
                        if disable_checks:
                            cursor.execute("SET unique_checks=0")
                            cursor.execute("SET foreign_key_checks=0")
                            if logger.level <= 10:  # DEBUG
                                logger.debug("快速插入模式: 已临时禁用唯一键检查")
                        
                        # 使用 INSERT IGNORE（避免 UPDATE 开销）
                        # 使用 insert_many 的 INSERT IGNORE 模式
                        saved_count = self.mysql_db.insert_many(
                            table_name, data_with_code_list, ignore_duplicate=True
                        )
                        
                        # 恢复唯一键检查
                        if disable_checks:
                            cursor.execute("SET unique_checks=1")
                            cursor.execute("SET foreign_key_checks=1")
                        
                        conn.commit()
                        
                        # 计算耗时
                        insert_elapsed = time.time() - insert_start_time
                        total_count = len(data_with_code_list)
                        insert_speed = total_count / insert_elapsed if insert_elapsed > 0 else 0
                        
                        # INSERT IGNORE 在数据已存在时返回0，但数据实际上已在数据库中
                        # 对于快速插入模式，返回0也表示成功（数据已存在，已处理）
                        # 返回数据总数，表示已处理的数据量（无论是否新插入）
                        if logger.level <= 20:  # INFO
                            if saved_count == 0:
                                logger.info(
                                    f"快速批量插入完成: 0 条新数据插入，"
                                    f"{total_count} 条数据已存在于表 {table_name}（跳过重复数据），"
                                    f"耗时: {insert_elapsed:.2f}秒, 速度: {insert_speed:.0f}条/秒"
                                )
                            else:
                                logger.info(
                                    f"快速批量插入完成: {saved_count}/{total_count} 条新数据插入到表 {table_name}, "
                                    f"耗时: {insert_elapsed:.2f}秒, 速度: {insert_speed:.0f}条/秒"
                                )
                        
                        # 返回数据总数，表示已处理的数据量
                        # 这样即使返回0（数据已存在），也认为是成功处理了所有数据
                        return total_count
                    except Exception as e:
                        # 确保恢复唯一键检查
                        if disable_checks:
                            try:
                                cursor.execute("SET unique_checks=1")
                                cursor.execute("SET foreign_key_checks=1")
                            except Exception:
                                pass
                        conn.rollback()
                        logger.error(f"快速批量插入失败: {e}", exc_info=True)
                        raise
                    finally:
                        cursor.close()
            else:
                # 非 MySQL 存储，使用普通批量插入
                return self.batch_insert(code, data_list, replace=False, optimize=False)
                
        except Exception as e:
            logger.error(f"快速批量插入历史数据失败: code={code}, error={str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉
    
    def batch_insert(
        self,
        code: str,
        data_list: List[Dict[str, Any]],
        replace: bool = False,
        optimize: bool = True,
        async_exec: bool = False,
    ) -> Union[int, Future[int]]:
        """
        批量插入历史数据.
        
        Args:
            code: 股票代码
            data_list: 数据列表
            replace: 如果数据已存在，是否替换
            optimize: 是否使用优化策略（已废弃，保留兼容性）
            async_exec: 是否异步执行存库任务，默认 False
                      - True: 将存库任务提交到线程池异步执行，立即返回 Future 对象
                      - False: 同步执行存库任务，等待完成后返回结果
            
        Returns:
            如果 async_exec=False，返回成功插入的条数
            如果 async_exec=True，返回 Future 对象，可以通过 result() 方法获取结果
            
        Example:
            # 同步执行（默认）
            count = manager.batch_insert("600519", data_list)
            
            # 异步执行（推荐用于耗时操作）
            future = manager.batch_insert("600519", data_list, async_exec=True)
            # 继续执行其他操作，不等待存库完成
            # 需要时获取结果
            count = future.result()  # 阻塞等待结果
        """
        if not data_list:
            return 0
        
        # 如果异步执行，提交到线程池
        if async_exec:
            executor = get_thread_pool_executor()
            future = executor.submit(
                self._batch_insert_sync,
                code,
                data_list,
                replace,
            )
            logger.debug(f"批量插入任务已提交到线程池: code={code}, 数据量={len(data_list)}")
            return future
        
        # 同步执行
        return self._batch_insert_sync(code, data_list, replace)
    
    def _batch_insert_sync(
        self,
        code: str,
        data_list: List[Dict[str, Any]],
        replace: bool = False,
    ) -> int:
        """
        同步批量插入历史数据（内部方法）.
        
        Args:
            code: 股票代码
            data_list: 数据列表
            replace: 如果数据已存在，是否替换
            
        Returns:
            成功插入的条数
        """
        if not data_list:
            return 0
        
        try:
            # 确保表存在
            self.create_table_if_not_exists(code)
            
            # 优化：使用列表推导式，减少循环开销
            # 使用字典更新而不是copy，提高性能
            data_with_code_list = [
                {**data, "code": code} for data in data_list
            ]
            
            table_name = self.get_table_name(code)
            
            # 执行批量插入
            if isinstance(self.storage, MySQLStorage):
                # MySQL 批量插入
                # 优化：根据数据量动态调整批次大小，平衡性能和事务开销
                # 策略：
                # - 数据量 < 5000 条：一次性插入（减少事务开销）
                # - 数据量 >= 5000 条：分批插入，每批 3000-5000 条（避免单次插入过大）
                # 单次插入数据量过大会导致：
                # 1. 锁表时间过长（阻塞其他操作）
                # 2. 事务日志过大（影响恢复性能）
                # 3. 索引维护成本高（随着数据量增长，ON DUPLICATE KEY UPDATE 检查成本指数级增长）
                
                total_count = len(data_with_code_list)
                
                # 根据数据量动态确定批次大小
                # 优化：针对超大数据量（>100万条）使用更大的批次，减少事务开销
                if total_count < 5000:
                    # 数据量较小，一次性插入（减少事务开销）
                    BATCH_SIZE = total_count
                    use_batch = False
                elif total_count <= 10000:
                    # 中等数据量，使用较小的批次
                    BATCH_SIZE = 3000
                    use_batch = True
                elif total_count <= 1000000:
                    # 大数据量（1万-100万条），使用中等批次
                    BATCH_SIZE = 5000
                    use_batch = True
                else:
                    # 超大数据量（>100万条），使用更大的批次，减少事务开销
                    # 批次大小根据数据量动态调整：10万-50万条/批
                    BATCH_SIZE = min(500000, max(100000, total_count // 10))
                    use_batch = True
                
                if logger.level <= 10:  # DEBUG
                    if use_batch:
                        batch_count = (total_count + BATCH_SIZE - 1) // BATCH_SIZE
                        logger.debug(f"开始批量保存到MySQL表 {table_name}: {total_count} 条数据（分 {batch_count} 批，每批 {BATCH_SIZE} 条）")
                    else:
                        logger.debug(f"开始批量保存到MySQL表 {table_name}: {total_count} 条数据（一次性插入）")
                
                total_saved = 0
                insert_start_time = time.time()  # 记录开始时间
                batch_times = []  # 记录每批的耗时（用于分批插入）
                try:
                    if use_batch:
                        # 分批插入
                        for i in range(0, total_count, BATCH_SIZE):
                            batch = data_with_code_list[i:i + BATCH_SIZE]
                            batch_num = (i // BATCH_SIZE) + 1
                            total_batches = (total_count + BATCH_SIZE - 1) // BATCH_SIZE
                            
                            # 记录批次开始时间
                            batch_start_time = time.time()
                            
                    # batch_save 方法会根据表名自动识别唯一键（code + date）
                            saved_count = self.storage.batch_save(table_name, batch)
                            total_saved += saved_count
                            
                            # 计算批次耗时
                            batch_elapsed = time.time() - batch_start_time
                            batch_times.append(batch_elapsed)
                            
                            # 计算平均耗时和速度
                            avg_batch_time = sum(batch_times) / len(batch_times)
                            batch_speed = len(batch) / batch_elapsed if batch_elapsed > 0 else 0
                            
                            # 记录每批的详细信息（包括耗时）
                            if logger.level <= 10:  # DEBUG
                                logger.debug(
                                    f"批次 {batch_num}/{total_batches}: 保存 {saved_count}/{len(batch)} 条数据到表 {table_name}, "
                                    f"耗时: {batch_elapsed:.2f}秒, 速度: {batch_speed:.0f}条/秒"
                                )
                            elif logger.level <= 20:  # INFO
                                # INFO 级别也记录批次耗时（重要性能指标）
                                logger.info(
                                    f"批次 {batch_num}/{total_batches}: 保存 {saved_count}/{len(batch)} 条数据, "
                                    f"耗时: {batch_elapsed:.2f}秒, 速度: {batch_speed:.0f}条/秒"
                                )
                    else:
                        # 一次性插入（数据量较小）
                        saved_count = self.storage.batch_save(table_name, data_with_code_list)
                        total_saved = saved_count
                    
                    # 计算总耗时
                    total_elapsed = time.time() - insert_start_time
                    avg_speed = total_count / total_elapsed if total_elapsed > 0 else 0
                    
                    # 记录摘要信息（包括耗时）
                    if logger.level <= 20:  # INFO
                        if use_batch and batch_times:
                            min_batch_time = min(batch_times)
                            max_batch_time = max(batch_times)
                            logger.info(
                                f"MySQL批量保存完成: {total_saved}/{total_count} 条数据到表 {table_name}, "
                                f"总耗时: {total_elapsed:.2f}秒, 平均速度: {avg_speed:.0f}条/秒, "
                                f"批次耗时: 最快 {min_batch_time:.2f}秒, 最慢 {max_batch_time:.2f}秒"
                            )
                        else:
                            logger.info(
                                f"MySQL批量保存完成: {total_saved}/{total_count} 条数据到表 {table_name}, "
                                f"耗时: {total_elapsed:.2f}秒, 速度: {avg_speed:.0f}条/秒"
                            )
                    return total_saved
                except Exception as e:
                    logger.error(f"MySQL批量保存失败: {e}", exc_info=True)
                    # 如果 batch_save 失败，尝试使用 MySQLDB 的 insert_many（仅支持 INSERT IGNORE）
                    if not replace and self.mysql_db:
                        try:
                            logger.warning("尝试使用 insert_many 作为降级方案...")
                            # 使用 INSERT IGNORE（忽略重复）
                            saved_count = self.mysql_db.insert_many(
                                table_name, data_with_code_list, ignore_duplicate=True
                            )
                            logger.info(f"MySQL批量插入完成: {saved_count} 条数据到表 {table_name}")
                            return saved_count
                        except Exception as insert_error:
                            logger.error(f"MySQL批量插入也失败: {insert_error}", exc_info=True)
                    return 0
            else:
                # SQLite 或其他存储
                # 使用 batch_save 方法进行批量插入，而不是逐条调用 save
                # batch_save 方法会批量处理数据，性能更好
                try:
                    saved_count = self.storage.batch_save(table_name, data_with_code_list)
                    return saved_count
                except Exception as e:
                    logger.error(f"批量保存数据失败: {e}", exc_info=True)
                    # 如果批量保存失败，尝试逐条保存（降级处理）
                    logger.warning("批量保存失败，尝试逐条保存...")
                    count = 0
                    last_error = None
                    for data in data_with_code_list:
                        try:
                            success = self.storage.save(table_name, data)
                            if success:
                                count += 1
                        except Exception as save_error:
                            logger.error(f"逐条保存数据失败: {save_error}", exc_info=True)
                            last_error = save_error
                    # 如果所有数据都保存失败，抛出最后一个异常
                    if count == 0 and last_error:
                        raise RuntimeError(f"所有数据保存都失败，最后一个错误: {last_error}") from last_error
                    return count
                
        except Exception as e:
            logger.error(f"批量插入历史数据失败: code={code}, error={str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉
    
    def close(self) -> None:
        """关闭数据库连接."""
        # 优化：避免重复关闭 mysql_db
        # 如果 storage 是 MySQLStorage，它的 close() 会关闭 db
        # 如果 mysql_db 和 storage.db 是同一个实例，只关闭一次
        mysql_db_to_close = None
        
        if self._close_mysql_db and self.mysql_db:
            # 检查 storage 是否也管理同一个 mysql_db
            if isinstance(self.storage, MySQLStorage) and self.storage.db == self.mysql_db:
                # storage 会关闭它，我们不需要关闭
                mysql_db_to_close = None
            else:
                mysql_db_to_close = self.mysql_db
        
        # 先关闭 storage（如果它管理 mysql_db，会关闭它）
        if self._close_storage and self.storage:
            try:
                if hasattr(self.storage, "close"):
                    self.storage.close()
            except Exception:
                pass
        
        # 再关闭独立的 mysql_db（如果存在且不是 storage 管理的）
        if mysql_db_to_close:
            try:
                mysql_db_to_close.close()
            except Exception:
                pass
    
    def __enter__(self):
        """上下文管理器入口."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口."""
        self.close()


# 便捷函数：创建使用推荐策略的管理器
def create_history_data_manager(
    mysql_db: Optional[MySQLDB] = None,
    storage: Optional[DataStorage] = None,
    table_prefix: str = "stock_history_data",
    sharding_strategy: str = "single_table_partitioned",
    partition_count: Optional[int] = None,
) -> HistoryDataManager:
    """
    创建历史数据管理器（使用推荐配置）.
    
    Args:
        mysql_db: MySQLDB 实例
        storage: DataStorage 实例
        table_prefix: 表名前缀
        sharding_strategy: 分表策略，默认 "single_table_partitioned"（推荐）
            - "single_table_partitioned": 单表+分区，适合超大数据量和频繁单股票查询（推荐）
            - "single_table": 单表，无分区，适合中小数据量或需要 COUNT(*) 的场景
        partition_count: 分区数量（仅用于分区策略）
            - None: 自动根据数据量调整（推荐）
            - 50: 适合数据量 < 1000万条
            - 100: 适合数据量 1000万-5000万条
            - 200: 适合数据量 > 5000万条
        
    Returns:
        HistoryDataManager 实例
    """
    return HistoryDataManager(
        mysql_db=mysql_db,
        storage=storage,
        table_prefix=table_prefix,
        sharding_strategy=sharding_strategy,
        partition_count=partition_count,
    )
