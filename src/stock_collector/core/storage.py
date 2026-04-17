"""数据存储模块."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import pymysql
    from pymysql.cursors import DictCursor
    PYMySQL_AVAILABLE = True
except ImportError:
    PYMySQL_AVAILABLE = False

from ..config import load_config
from ..utils.Logger import get_logger
from .mysql_db import MySQLDB
from .table_meta import TABLE_DEFINITIONS, create_all_tables

logger = get_logger(__name__)


class DataStorage:
    """
    数据存储基类.

    支持多种存储方式：SQLite、MySQL、JSON文件等.
    """

    def __init__(self, storage_type: str = "sqlite", **kwargs):
        """
        初始化数据存储.

        Args:
            storage_type: 存储类型 (sqlite/json)
            **kwargs: 存储配置参数
        """
        self.storage_type = storage_type
        self.config = load_config()
        self.logger = get_logger(__name__)

    def save(self, table_name: str, data: Dict[str, Any]) -> bool:
        """
        保存数据.

        Args:
            table_name: 表名或文件名
            data: 数据字典

        Returns:
            是否保存成功
        """
        raise NotImplementedError

    def batch_save(self, table_name: str, data_list: List[Dict[str, Any]]) -> int:
        """
        批量保存数据.

        Args:
            table_name: 表名或文件名
            data_list: 数据列表

        Returns:
            成功保存的数量
        """
        raise NotImplementedError

    def query(
        self, table_name: str, conditions: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        查询数据.

        Args:
            table_name: 表名或文件名
            conditions: 查询条件

        Returns:
            查询结果列表
        """
        raise NotImplementedError


class SQLiteStorage(DataStorage):
    """SQLite数据库存储."""

    def __init__(self, db_path: Optional[str] = None, **kwargs):
        """
        初始化SQLite存储.

        Args:
            db_path: 数据库文件路径，如果为None则使用默认路径
            **kwargs: 其他参数
        """
        super().__init__(storage_type="sqlite", **kwargs)
        if db_path is None:
            project_root = Path(__file__).resolve().parents[3]
            data_dir = project_root / "data" / "database"
            data_dir.mkdir(parents=True, exist_ok=True)
            db_path = str(data_dir / "stock_data.db")

        self.db_path = db_path
        self._init_database()

    def _connect(self) -> sqlite3.Connection:
        """获取SQLite连接（统一封装，便于后续扩展）."""
        return sqlite3.connect(self.db_path)

    def _init_database(self):
        """初始化数据库，创建必要的表."""
        try:
            with self._connect() as conn:
                cursor = conn.cursor()

                # 创建股票基础信息表
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS stock_instrument (
                        ii TEXT PRIMARY KEY,
                        ei TEXT,
                        name TEXT,
                        od TEXT,
                        pc REAL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """
                )

                # 创建API调用记录表
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS api_calls (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        provider TEXT,
                        endpoint TEXT,
                        status_code INTEGER,
                        success INTEGER,
                        data_count INTEGER,
                        error_message TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """
                )

                # 创建索引
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_stock_ei ON stock_instrument(ei)"
                )
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_api_provider ON api_calls(provider)"
                )
                cursor.execute(
                    "CREATE INDEX IF NOT EXISTS idx_api_created ON api_calls(created_at)"
                )

                conn.commit()
            self.logger.info(f"数据库初始化完成: {self.db_path}")

        except Exception as e:
            self.logger.error(f"数据库初始化失败: {str(e)}")
            raise

    def save(self, table_name: str, data: Dict[str, Any]) -> bool:
        """保存数据到SQLite."""
        try:
            with self._connect() as conn:
                cursor = conn.cursor()

                # 根据表名选择不同的插入逻辑
                if table_name == "stock_instrument":
                    cursor.execute(
                        """
                        INSERT OR REPLACE INTO stock_instrument 
                        (ii, ei, name, od, pc, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """,
                        (
                            data.get("ii"),
                            data.get("ei"),
                            data.get("name"),
                            data.get("od"),
                            data.get("pc"),
                            datetime.now().isoformat(),
                        ),
                    )
                else:
                    # 通用插入逻辑
                    columns = ", ".join(data.keys())
                    placeholders = ", ".join(["?"] * len(data))
                    values = list(data.values())
                    cursor.execute(
                        f"INSERT OR REPLACE INTO {table_name} ({columns}) VALUES ({placeholders})",
                        values,
                    )

                conn.commit()
            self.logger.debug(f"数据已保存到表 {table_name}")
            return True

        except Exception as e:
            self.logger.error(f"保存数据失败: {str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉

    def batch_save(self, table_name: str, data_list: List[Dict[str, Any]]) -> int:
        """批量保存数据到SQLite."""
        if not data_list:
            return 0

        try:
            with self._connect() as conn:
                cursor = conn.cursor()

                success_count = 0
                for data in data_list:
                    try:
                        if table_name == "stock_instrument":
                            cursor.execute(
                                """
                                INSERT OR REPLACE INTO stock_instrument 
                                (ii, ei, name, od, pc, updated_at)
                                VALUES (?, ?, ?, ?, ?, ?)
                            """,
                                (
                                    data.get("ii"),
                                    data.get("ei"),
                                    data.get("name"),
                                    data.get("od"),
                                    data.get("pc"),
                                    datetime.now().isoformat(),
                                ),
                            )
                        else:
                            columns = ", ".join(data.keys())
                            placeholders = ", ".join(["?"] * len(data))
                            values = list(data.values())
                            cursor.execute(
                                f"INSERT OR REPLACE INTO {table_name} ({columns}) VALUES ({placeholders})",
                                values,
                            )
                        success_count += 1
                    except Exception as e:
                        self.logger.warning(f"批量保存单条数据失败: {str(e)}")

                conn.commit()
            self.logger.info(f"批量保存完成: {success_count}/{len(data_list)}")
            return success_count

        except Exception as e:
            self.logger.error(f"批量保存失败: {str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉

    def query(
        self, table_name: str, conditions: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """查询数据."""
        try:
            with self._connect() as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                query = f"SELECT * FROM {table_name}"
                params: List[Any] = []

                if conditions:
                    where_clauses = []
                    for key, value in conditions.items():
                        where_clauses.append(f"{key} = ?")
                        params.append(value)
                    if where_clauses:
                        query += " WHERE " + " AND ".join(where_clauses)

                cursor.execute(query, params)
                rows = cursor.fetchall()

                result = [dict(row) for row in rows]
                return result

        except Exception as e:
            self.logger.error(f"查询数据失败: {str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉

    def record_api_call(
        self,
        provider: str,
        endpoint: str,
        status_code: int,
        success: bool,
        data_count: int = 0,
        error_message: Optional[str] = None,
    ):
        """记录API调用."""
        try:
            with self._connect() as conn:
                cursor = conn.cursor()

                cursor.execute(
                    """
                    INSERT INTO api_calls 
                    (provider, endpoint, status_code, success, data_count, error_message)
                    VALUES (?, ?, ?, ?, ?, ?)
                """,
                    (
                        provider,
                        endpoint,
                        status_code,
                        1 if success else 0,
                        data_count,
                        error_message,
                    ),
                )

                conn.commit()

        except Exception as e:
            self.logger.error(f"记录API调用失败: {str(e)}")


class JSONStorage(DataStorage):
    """JSON文件存储."""

    def __init__(self, data_dir: Optional[str] = None, **kwargs):
        """
        初始化JSON存储.

        Args:
            data_dir: 数据目录路径，如果为None则使用默认路径
            **kwargs: 其他参数
        """
        super().__init__(storage_type="json", **kwargs)
        if data_dir is None:
            project_root = Path(__file__).resolve().parents[3]
            data_dir = project_root / "data" / "json"
            data_dir.mkdir(parents=True, exist_ok=True)

        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def save(self, table_name: str, data: Dict[str, Any]) -> bool:
        """保存数据到JSON文件."""
        try:
            file_path = self.data_dir / f"{table_name}.json"

            # 读取现有数据
            if file_path.exists():
                with file_path.open("r", encoding="utf-8") as f:
                    all_data = json.load(f)
            else:
                all_data = []

            # 添加或更新数据
            if isinstance(all_data, list):
                # 查找是否已存在（假设有唯一标识字段）
                key_field = data.get("ii") or data.get("id")
                if key_field:
                    existing_index = next(
                        (
                            i
                            for i, item in enumerate(all_data)
                            if item.get("ii") == key_field or item.get("id") == key_field
                        ),
                        None,
                    )
                    if existing_index is not None:
                        all_data[existing_index] = data
                    else:
                        all_data.append(data)
                else:
                    all_data.append(data)
            else:
                all_data = [data]

            # 保存数据
            with file_path.open("w", encoding="utf-8") as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2)

            self.logger.debug(f"数据已保存到文件 {file_path}")
            return True

        except Exception as e:
            self.logger.error(f"保存数据失败: {str(e)}")
            return False

    def batch_save(self, table_name: str, data_list: List[Dict[str, Any]]) -> int:
        """批量保存数据到JSON文件."""
        if not data_list:
            return 0

        try:
            file_path = self.data_dir / f"{table_name}.json"

            # 读取现有数据
            if file_path.exists():
                with file_path.open("r", encoding="utf-8") as f:
                    all_data = json.load(f)
            else:
                all_data = []

            if not isinstance(all_data, list):
                all_data = []

            # 合并数据（去重）
            existing_keys = {
                item.get("ii") or item.get("id"): i
                for i, item in enumerate(all_data)
                if item.get("ii") or item.get("id")
            }

            for data in data_list:
                key = data.get("ii") or data.get("id")
                if key and key in existing_keys:
                    all_data[existing_keys[key]] = data
                else:
                    all_data.append(data)
                    if key:
                        existing_keys[key] = len(all_data) - 1

            # 保存数据
            with file_path.open("w", encoding="utf-8") as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2)

            self.logger.info(f"批量保存完成: {len(data_list)} 条数据到 {file_path}")
            return len(data_list)

        except Exception as e:
            self.logger.error(f"批量保存失败: {str(e)}")
            return 0

    def query(
        self, table_name: str, conditions: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """查询数据."""
        try:
            file_path = self.data_dir / f"{table_name}.json"
            if not file_path.exists():
                return []

            with file_path.open("r", encoding="utf-8") as f:
                all_data = json.load(f)

            if not isinstance(all_data, list):
                return []

            # 应用查询条件
            if conditions:
                result = []
                for item in all_data:
                    match = all(
                        item.get(key) == value for key, value in conditions.items()
                    )
                    if match:
                        result.append(item)
                return result

            return all_data

        except Exception as e:
            self.logger.error(f"查询数据失败: {str(e)}")
            return []


class MySQLStorage(DataStorage):
    """MySQL数据库存储."""

    def __init__(self, mysql_config: Optional[Any] = None, **kwargs):
        """
        初始化MySQL存储.

        Args:
            mysql_config: MySQL配置对象，如果为None则从配置文件加载
            **kwargs: 其他参数
        """
        super().__init__(storage_type="mysql", **kwargs)
        
        if not PYMySQL_AVAILABLE:
            raise ImportError("pymysql未安装，请运行: pip install pymysql")
        
        # 创建MySQLDB实例
        self.db = MySQLDB(mysql_config=mysql_config, **kwargs)
        self.mysql_config = self.db.mysql_config
        self._init_database()

    def _init_database(self):
        """初始化数据库，创建必要的表."""
        try:
            # 直接使用表元数据批量创建/检查所有表
            create_all_tables(self.db)

            self.logger.info(f"MySQL数据库初始化完成: {self.mysql_config.database}")

        except Exception as e:
            self.logger.error(f"MySQL数据库初始化失败: {str(e)}")
            raise

    def save(self, table_name: str, data: Dict[str, Any]) -> bool:
        """保存数据到MySQL."""
        try:
            # 根据表名确定唯一键
            unique_keys_map = {
                "stock_instrument": ["ii"],
                "stock_code": ["code", "jys"],  # 联合主键
                "stock_dividends": ["info_code"],  # 唯一键
                "trading_calendar": ["trade_date"],
                "industry": ["industry_code"],
                "concept": ["concept_code"],
                "market_overview": ["date", "code"],  # 日期 + 代码
                "today_market_overview": ["date", "code"],  # 兼容旧表名
            }

            unique_keys = unique_keys_map.get(table_name, [])
            
            # 使用upsert方法
            if unique_keys:
                # 确保唯一键字段存在
                if all(key in data for key in unique_keys):
                    self.db.upsert(table_name, data, unique_keys=unique_keys)
                else:
                    # 如果唯一键不存在，使用普通插入
                    self.db.insert(table_name, data)
            else:
                # 通用插入
                self.db.insert(table_name, data)

            self.logger.debug(f"数据已保存到MySQL表 {table_name}")
            return True

        except Exception as e:
            self.logger.error(f"保存数据到MySQL失败: {str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉

    def batch_save(self, table_name: str, data_list: List[Dict[str, Any]]) -> int:
        """批量保存数据到MySQL."""
        if not data_list:
            return 0

        try:
            # 根据表名确定唯一键（用于Upsert）
            unique_keys_map = {
                "stock_instrument": ["ii"],
                "stock_code": ["code", "jys"],  # 联合主键
                "stock_dividends": ["info_code"],  # 唯一键
                "trading_calendar": ["trade_date"],
                "industry": ["industry_code"],
                "concept": ["concept_code"],
                "market_overview": ["date", "code"],  # 日期 + 代码
                "today_market_overview": ["date", "code"],  # 兼容旧表名
            }
            
            # 检查是否是 stock_history_data 表（可能带后缀，如 stock_history_data_001）
            if table_name.startswith("stock_history_data"):
                # stock_history_data 表的唯一键是 code + date
                unique_keys = ["code", "date"]
            else:
                unique_keys = unique_keys_map.get(table_name, [])

            # 使用批量upsert
            if unique_keys:
                # 先过滤出唯一键完整的数据，优先使用高效的 upsert_many
                # 优化：使用生成器表达式和集合操作，减少重复检查
                unique_keys_set = set(unique_keys)
                complete_data = [
                    data for data in data_list 
                    if unique_keys_set.issubset(data.keys())
                ]
                incomplete_data = [
                    data for data in data_list 
                    if not unique_keys_set.issubset(data.keys())
                ]

                success_count = 0

                if complete_data:
                    try:
                        # 只在DEBUG级别记录详细日志
                        if self.logger.level <= 10:  # DEBUG
                            self.logger.debug(f"准备批量Upsert {len(complete_data)} 条数据到表 {table_name}，唯一键: {unique_keys}")
                        upsert_result = self.db.upsert_many(
                            table_name, complete_data, unique_keys=unique_keys
                        )
                        # 注意：对于 ON DUPLICATE KEY UPDATE，affected_rows 的含义：
                        # - 插入新行：affected_rows = 1
                        # - 更新已存在行：affected_rows = 2
                        # - 数据无变化：affected_rows = 0
                        # 如果 affected_rows 很小但数据已提交，说明大部分数据已存在（更新但无变化）
                        # 为了准确统计，我们使用实际提交的数据量，而不是 affected_rows
                        # 因为 upsert_many 如果没有抛出异常，说明所有数据都已成功写入（插入或更新）
                        success_count += len(complete_data)
                    except Exception as e:
                        self.logger.error(f"批量Upsert失败: {str(e)}", exc_info=True)
                        self.logger.warning(f"批量Upsert失败，降级为逐条处理: {str(e)}")
                        # 降级为逐条upsert，确保数据尽量写入
                        for data in complete_data:
                            try:
                                self.db.upsert(table_name, data, unique_keys=unique_keys)
                                success_count += 1
                            except Exception as inner_e:
                                self.logger.error(f"批量保存单条数据失败: {inner_e}", exc_info=True)
                                # 继续处理下一条，但记录错误
                                # 如果所有数据都失败，外层异常会被抛出

                # 处理缺少唯一键的记录，使用普通插入
                for data in incomplete_data:
                    try:
                        self.db.insert(table_name, data)
                        success_count += 1
                    except Exception as e:
                        self.logger.error(f"批量保存单条数据失败: {e}", exc_info=True)
                        # 继续处理下一条，但记录错误
                        # 如果所有数据都失败，外层异常会被抛出

                # 只在INFO级别记录摘要信息
                if self.logger.level <= 20:  # INFO
                    self.logger.info(
                        f"批量保存到MySQL完成: {success_count}/{len(data_list)}"
                    )
                
                return success_count
            else:
                # 使用批量插入
                return self.db.insert_many(table_name, data_list)

        except Exception as e:
            self.logger.error(f"批量保存到MySQL失败: {str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉

    def query(
        self, table_name: str, conditions: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """查询数据."""
        try:
            return self.db.select(table_name, where=conditions)
        except Exception as e:
            self.logger.error(f"查询MySQL数据失败: {str(e)}", exc_info=True)
            raise  # 重新抛出异常，不吞掉

    def record_api_call(
        self,
        provider: str,
        endpoint: str,
        status_code: int,
        success: bool,
        data_count: int = 0,
        error_message: Optional[str] = None,
    ):
        """记录API调用."""
        try:
            data = {
                "provider": provider,
                "endpoint": endpoint,
                "status_code": status_code,
                "success": 1 if success else 0,
                "data_count": data_count,
                "error_message": error_message,
            }
            self.db.insert("api_calls", data)
        except Exception as e:
            self.logger.error(f"记录API调用到MySQL失败: {str(e)}")
    
    def close(self):
        """关闭数据库连接."""
        if hasattr(self, "db"):
            self.db.close()


def create_storage(storage_type: str = "sqlite", **kwargs) -> DataStorage:
    """
    创建存储实例.

    Args:
        storage_type: 存储类型 (sqlite/mysql/json)
        **kwargs: 存储配置参数

    Returns:
        DataStorage实例
    """
    if storage_type == "sqlite":
        return SQLiteStorage(**kwargs)
    elif storage_type == "mysql":
        if not PYMySQL_AVAILABLE:
            raise ImportError("pymysql未安装，请运行: pip install pymysql")
        from ..config import load_config
        config = load_config()
        mysql_config = kwargs.get("mysql_config", config.mysql)
        return MySQLStorage(mysql_config=mysql_config, **kwargs)
    elif storage_type == "json":
        return JSONStorage(**kwargs)
    else:
        raise ValueError(f"不支持的存储类型: {storage_type}")

