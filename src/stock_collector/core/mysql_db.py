"""MySQL数据库连接和CRUD操作封装类."""

from __future__ import annotations

import queue
import threading
import time
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    import pymysql
    from pymysql.cursors import DictCursor, Cursor
    from pymysql.err import Error as PyMySQLError
    PYMySQL_AVAILABLE = True
except ImportError:
    PYMySQL_AVAILABLE = False

from ..config import load_config, MySQLConfig
from ..utils.Logger import get_logger

logger = get_logger(__name__)


class ConnectionPool:
    """
    MySQL连接池类.
    
    提供线程安全的连接池管理，支持连接复用、健康检查和自动回收。
    """
    
    def __init__(
        self,
        mysql_config: MySQLConfig,
        pool_size: int = 5,
        max_overflow: int = 10,
        pool_recycle: int = 3600,
    ):
        """
        初始化连接池.
        
        Args:
            mysql_config: MySQL配置对象
            pool_size: 连接池大小（核心连接数）
            max_overflow: 最大溢出连接数（超过pool_size后可以创建的额外连接数）
            pool_recycle: 连接回收时间（秒），超过此时间的连接会被回收
        """
        self.mysql_config = mysql_config
        self.pool_size = pool_size
        self.max_overflow = max_overflow
        self.pool_recycle = pool_recycle
        
        # 连接池队列（存储可用连接）
        self._pool: queue.Queue = queue.Queue(maxsize=pool_size + max_overflow)
        
        # 当前连接数（包括正在使用的和池中的）
        self._current_size = 0
        
        # 线程锁（保护连接数统计）
        self._lock = threading.Lock()
        
        # 连接创建时间记录（用于连接回收）
        self._connection_times: Dict[int, float] = {}
        
        logger.info(
            f"MySQL连接池初始化: pool_size={pool_size}, max_overflow={max_overflow}, "
            f"pool_recycle={pool_recycle}秒"
        )
    
    def _create_connection(self) -> pymysql.Connection:
        """创建新的数据库连接."""
        try:
            conn = pymysql.connect(
                host=self.mysql_config.host,
                port=self.mysql_config.port,
                user=self.mysql_config.user,
                password=self.mysql_config.password,
                database=self.mysql_config.database,
                charset=self.mysql_config.charset,
                autocommit=self.mysql_config.autocommit,
                cursorclass=DictCursor,
            )
            
            # 记录连接创建时间
            conn_id = id(conn)
            self._connection_times[conn_id] = time.time()
            
            if logger.level <= 10:  # DEBUG
                logger.debug(f"创建新连接: conn_id={conn_id}, current_size={self._current_size}")
            
            return conn
        except PyMySQLError as e:
            logger.error(f"创建数据库连接失败: {str(e)}")
            raise
    
    def _is_connection_alive(self, conn: pymysql.Connection) -> bool:
        """检查连接是否存活."""
        try:
            conn.ping(reconnect=False)
            return True
        except Exception:
            return False
    
    def _should_recycle_connection(self, conn: pymysql.Connection) -> bool:
        """检查连接是否应该被回收."""
        conn_id = id(conn)
        if conn_id not in self._connection_times:
            return True
        
        create_time = self._connection_times[conn_id]
        elapsed_time = time.time() - create_time
        
        return elapsed_time > self.pool_recycle
    
    def get_connection(self, timeout: float = 5.0) -> pymysql.Connection:
        """
        从连接池获取连接.
        
        Args:
            timeout: 获取连接的超时时间（秒）
            
        Returns:
            数据库连接对象
        """
        try:
            # 尝试从池中获取连接
            try:
                conn = self._pool.get(timeout=timeout)
                
                # 检查连接是否存活
                if not self._is_connection_alive(conn):
                    logger.warning("从池中获取的连接已断开，创建新连接")
                    old_conn_id = id(conn)
                    try:
                        conn.close()
                    except Exception:
                        pass
                    # 移除旧连接的记录
                    with self._lock:
                        if old_conn_id in self._connection_times:
                            del self._connection_times[old_conn_id]
                    conn = self._create_connection()
                
                # 检查连接是否需要回收
                elif self._should_recycle_connection(conn):
                    logger.debug("连接已过期，回收并创建新连接")
                    old_conn_id = id(conn)
                    try:
                        conn.close()
                    except Exception:
                        pass
                    # 移除旧连接的记录
                    with self._lock:
                        if old_conn_id in self._connection_times:
                            del self._connection_times[old_conn_id]
                    conn = self._create_connection()
                
                return conn
                
            except queue.Empty:
                # 池中没有可用连接，尝试创建新连接
                with self._lock:
                    if self._current_size < self.pool_size + self.max_overflow:
                        # 可以创建新连接
                        conn = self._create_connection()
                        self._current_size += 1
                        return conn
                    else:
                        # 已达到最大连接数，等待池中的连接
                        logger.warning(
                            f"连接池已满（{self._current_size}/{self.pool_size + self.max_overflow}），"
                            f"等待可用连接..."
                        )
                        # 再次尝试从池中获取（等待更长时间）
                        try:
                            conn = self._pool.get(timeout=timeout * 2)
                            if not self._is_connection_alive(conn):
                                old_conn_id = id(conn)
                                try:
                                    conn.close()
                                except Exception:
                                    pass
                                with self._lock:
                                    if old_conn_id in self._connection_times:
                                        del self._connection_times[old_conn_id]
                                conn = self._create_connection()
                            return conn
                        except queue.Empty:
                            raise RuntimeError(
                                f"无法获取数据库连接：连接池已满且超时（{timeout * 2}秒）"
                            )
                        
        except Exception as e:
            logger.error(f"从连接池获取连接失败: {str(e)}")
            raise
    
    def return_connection(self, conn: pymysql.Connection) -> None:
        """
        将连接返回到连接池.
        
        Args:
            conn: 数据库连接对象
        """
        if conn is None:
            return
        
        # 检查连接是否存活
        if not self._is_connection_alive(conn):
            logger.warning("连接已断开，不返回到池中")
            conn_id = id(conn)
            try:
                conn.close()
            except Exception:
                pass
            with self._lock:
                if conn_id in self._connection_times:
                    del self._connection_times[conn_id]
                self._current_size -= 1
            return
        
        # 检查连接是否需要回收
        if self._should_recycle_connection(conn):
            logger.debug("连接已过期，回收连接")
            conn_id = id(conn)
            try:
                conn.close()
            except Exception:
                pass
            with self._lock:
                if conn_id in self._connection_times:
                    del self._connection_times[conn_id]
                self._current_size -= 1
            return
        
        # 回滚未提交的事务
        try:
            conn.rollback()
        except Exception:
            pass
        
        # 返回到池中
        try:
            self._pool.put_nowait(conn)
        except queue.Full:
            # 池已满，关闭连接
            logger.warning("连接池已满，关闭连接")
            conn_id = id(conn)
            try:
                conn.close()
            except Exception:
                pass
            with self._lock:
                if conn_id in self._connection_times:
                    del self._connection_times[conn_id]
                self._current_size -= 1
        except Exception as e:
            logger.error(f"返回连接到池失败: {str(e)}")
            # 出错时关闭连接
            conn_id = id(conn)
            try:
                conn.close()
            except Exception:
                pass
            with self._lock:
                if conn_id in self._connection_times:
                    del self._connection_times[conn_id]
                self._current_size -= 1
    
    def close_all(self) -> None:
        """关闭所有连接."""
        logger.info("关闭连接池中的所有连接...")
        
        closed_count = 0
        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
                try:
                    conn.close()
                    closed_count += 1
                except Exception:
                    pass
            except queue.Empty:
                break
        
        with self._lock:
            self._current_size = 0
            self._connection_times.clear()
        
        logger.info(f"已关闭 {closed_count} 个连接")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取连接池统计信息."""
        with self._lock:
            return {
                "pool_size": self.pool_size,
                "max_overflow": self.max_overflow,
                "current_size": self._current_size,
                "available": self._pool.qsize(),
                "in_use": self._current_size - self._pool.qsize(),
            }


class MySQLDB:
    """
    MySQL数据库操作封装类.

    提供连接管理、增删改查等基本功能，支持连接池和事务.
    """

    def __init__(
        self,
        mysql_config: Optional[MySQLConfig] = None,
        use_pool: bool = True,
        **kwargs,
    ):
        """
        初始化MySQL数据库连接.

        Args:
            mysql_config: MySQL配置对象，如果为None则从配置文件加载
            use_pool: 是否使用连接池，默认True（推荐使用，提升性能）
            **kwargs: 其他配置参数，会覆盖mysql_config中的设置
        """
        if not PYMySQL_AVAILABLE:
            raise ImportError("pymysql未安装，请运行: pip install pymysql")

        if mysql_config is None:
            config = load_config()
            mysql_config = config.mysql

        # 允许通过kwargs覆盖配置
        if kwargs:
            config_dict = mysql_config.model_dump()
            config_dict.update(kwargs)
            self.mysql_config = MySQLConfig(**config_dict)
        else:
            self.mysql_config = mysql_config

        self.use_pool = use_pool
        self._lock = threading.Lock()
        
        # 初始化连接池（如果启用）
        self._pool: Optional[ConnectionPool] = None
        if self.use_pool:
            self._pool = ConnectionPool(
                mysql_config=self.mysql_config,
                pool_size=self.mysql_config.pool_size,
                max_overflow=self.mysql_config.max_overflow,
                pool_recycle=self.mysql_config.pool_recycle,
            )

        logger.info(
            f"MySQL数据库初始化: {self.mysql_config.host}:{self.mysql_config.port}/"
            f"{self.mysql_config.database}, use_pool={use_pool}"
        )

    def create_database(self, database: Optional[str] = None, charset: str = "utf8mb4") -> bool:
        """
        创建数据库（如果不存在）.

        Args:
            database: 数据库名称，如果为None则使用配置中的数据库名
            charset: 字符集，默认为utf8mb4

        Returns:
            是否成功
        """
        db_name = database or self.mysql_config.database
        
        try:
            # 先连接到MySQL服务器（不指定数据库）
            conn = pymysql.connect(
                host=self.mysql_config.host,
                port=self.mysql_config.port,
                user=self.mysql_config.user,
                password=self.mysql_config.password,
                charset=charset,
                cursorclass=DictCursor,
            )
            
            try:
                with conn.cursor() as cursor:
                    # 检查数据库是否存在
                    cursor.execute(
                        "SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = %s",
                        (db_name,)
                    )
                    exists = cursor.fetchone()
                    
                    if not exists:
                        # 创建数据库
                        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}` DEFAULT CHARACTER SET {charset}")
                        conn.commit()
                        logger.info(f"数据库 {db_name} 创建成功")
                    else:
                        logger.debug(f"数据库 {db_name} 已存在")
                    
                return True
            finally:
                conn.close()
                
        except PyMySQLError as e:
            logger.error(f"创建数据库失败: {str(e)}")
            raise

    def _get_connection(self, auto_create_db: bool = True) -> pymysql.Connection:
        """
        获取MySQL连接.

        Args:
            auto_create_db: 如果数据库不存在，是否自动创建

        Returns:
            MySQL连接对象
        """
        try:
            conn = pymysql.connect(
                host=self.mysql_config.host,
                port=self.mysql_config.port,
                user=self.mysql_config.user,
                password=self.mysql_config.password,
                database=self.mysql_config.database,
                charset=self.mysql_config.charset,
                autocommit=self.mysql_config.autocommit,
                cursorclass=DictCursor,
            )
            return conn
        except PyMySQLError as e:
            error_code = e.args[0] if e.args else 0
            error_msg = str(e)
            
            # 检查是否是数据库不存在的错误 (1049)
            if auto_create_db and error_code == 1049 and "Unknown database" in error_msg:
                logger.warning(f"数据库 {self.mysql_config.database} 不存在，尝试自动创建...")
                try:
                    self.create_database()
                    # 重新尝试连接
                    conn = pymysql.connect(
                        host=self.mysql_config.host,
                        port=self.mysql_config.port,
                        user=self.mysql_config.user,
                        password=self.mysql_config.password,
                        database=self.mysql_config.database,
                        charset=self.mysql_config.charset,
                        autocommit=self.mysql_config.autocommit,
                        cursorclass=DictCursor,
                    )
                    logger.info(f"数据库 {self.mysql_config.database} 创建成功，连接已建立")
                    return conn
                except Exception as create_error:
                    logger.error(f"自动创建数据库失败: {str(create_error)}")
                    raise
            
            logger.error(f"MySQL连接失败: {error_msg}")
            raise

    @contextmanager
    def get_connection(self):
        """
        获取连接的上下文管理器.

        使用示例:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM table")
                results = cursor.fetchall()
        """
        conn = None
        try:
            if self.use_pool and self._pool:
                # 从连接池获取连接
                conn = self._pool.get_connection()
            else:
                # 直接创建新连接
                conn = self._get_connection()
            
            yield conn
        except Exception as e:
            if conn:
                try:
                    conn.rollback()
                except Exception:
                    pass
            logger.error(f"数据库操作失败: {str(e)}")
            raise
        finally:
            if conn:
                if self.use_pool and self._pool:
                    # 返回到连接池
                    self._pool.return_connection(conn)
                else:
                    # 直接关闭连接
                    conn.close()

    def execute(
        self,
        sql: str,
        params: Optional[Union[Tuple, List, Dict]] = None,
        fetch: bool = False,
        fetch_one: bool = False,
    ) -> Optional[Union[List[Dict[str, Any]], Dict[str, Any], int]]:
        """
        执行SQL语句.

        Args:
            sql: SQL语句
            params: 参数（元组、列表或字典）
            fetch: 是否获取结果（用于SELECT）
            fetch_one: 是否只获取一条结果

        Returns:
            如果fetch=True，返回查询结果列表或字典
            如果fetch=False，返回受影响的行数
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                affected_rows = cursor.execute(sql, params)
                if fetch:
                    if fetch_one:
                        result = cursor.fetchone()
                        return dict(result) if result else None
                    else:
                        results = cursor.fetchall()
                        return [dict(row) for row in results]
                else:
                    conn.commit()
                    return affected_rows
            except PyMySQLError as e:
                conn.rollback()
                logger.error(f"SQL执行失败: {sql[:100]}, 错误: {str(e)}")
                raise
            finally:
                cursor.close()

    def insert(
        self,
        table: str,
        data: Dict[str, Any],
        ignore_duplicate: bool = False,
    ) -> int:
        """
        插入单条数据.

        Args:
            table: 表名
            data: 数据字典
            ignore_duplicate: 是否忽略重复键错误

        Returns:
            插入的行数
        """
        if not data:
            return 0

        columns = ", ".join(data.keys())
        placeholders = ", ".join(["%s"] * len(data))
        values = list(data.values())

        insert_type = "INSERT IGNORE" if ignore_duplicate else "INSERT"
        sql = f"{insert_type} INTO {table} ({columns}) VALUES ({placeholders})"

        try:
            return self.execute(sql, values) or 0
        except PyMySQLError as e:
            logger.error(f"插入数据失败: {str(e)}")
            raise

    def insert_many(
        self,
        table: str,
        data_list: List[Dict[str, Any]],
        ignore_duplicate: bool = False,
    ) -> int:
        """
        批量插入数据.
        
        使用真正的批量 VALUES 插入，一次性插入多条记录，性能比 executemany 更好。
        对于大数据量，会自动分批处理，避免单次 SQL 过大。

        Args:
            table: 表名
            data_list: 数据字典列表
            ignore_duplicate: 是否忽略重复键错误

        Returns:
            插入的行数
        """
        if not data_list:
            return 0

        # 确保所有字典的键相同（优化：快速检查）
        keys = list(data_list[0].keys())
        if len(data_list) > 1:
            # 快速检查：只检查第二个字典，如果不同再完整检查
            if list(data_list[1].keys()) != keys:
                # 完整检查所有字典
                for i, data in enumerate(data_list[1:], 1):
                    if list(data.keys()) != keys:
                        raise ValueError(f"所有数据字典的键必须相同，第 {i+1} 个字典的键不同")

        # 预构建列名
        columns = ", ".join([f"`{k}`" for k in keys])
        
        insert_type = "INSERT IGNORE" if ignore_duplicate else "INSERT"
        
        insert_start_time = time.time()  # 记录开始时间
        
        # 根据数据量动态调整批次大小
        # 小数据量（<5000条）：一次性插入
        # 大数据量（>=5000条）：分批插入，每批5000条
        batch_size = 5000 if len(data_list) >= 5000 else len(data_list)
        total_affected_rows = 0
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                # 分批处理，避免单次 SQL 过大
                for i in range(0, len(data_list), batch_size):
                    batch = data_list[i:i + batch_size]
                    
                    # 构建批量 VALUES 插入 SQL
                    # 格式: INSERT INTO table (col1, col2) VALUES (val1, val2), (val3, val4), ...
                    values_list = []
                    params = []
                    for data in batch:
                        # 构建 VALUES 占位符: (%s, %s, ...)
                        placeholders = ", ".join(["%s"] * len(keys))
                        values_list.append(f"({placeholders})")
                        # 添加参数值
                        params.extend([data[k] for k in keys])
                    
                    # 构建完整的 SQL
                    values_sql = ", ".join(values_list)
                    sql = f"{insert_type} INTO `{table}` ({columns}) VALUES {values_sql}"
                    
                    # 执行批量插入
                    affected_rows = cursor.execute(sql, params)
                    total_affected_rows += affected_rows
                
                conn.commit()
                
                # 计算耗时
                insert_elapsed = time.time() - insert_start_time
                insert_speed = len(data_list) / insert_elapsed if insert_elapsed > 0 else 0
                
                # 记录耗时日志
                if logger.level <= 20:  # INFO
                    logger.info(
                        f"批量插入 {total_affected_rows}/{len(data_list)} 条数据到表 {table}, "
                        f"耗时: {insert_elapsed:.2f}秒, 速度: {insert_speed:.0f}条/秒"
                    )
                elif logger.level <= 10:  # DEBUG
                    logger.debug(
                        f"批量插入 {total_affected_rows} 条数据到表 {table}, "
                        f"耗时: {insert_elapsed:.2f}秒, 速度: {insert_speed:.0f}条/秒"
                    )
                
                return total_affected_rows
            except PyMySQLError as e:
                conn.rollback()
                logger.error(f"批量插入数据失败: {str(e)}")
                raise
            finally:
                cursor.close()

    def update(
        self,
        table: str,
        data: Dict[str, Any],
        where: Dict[str, Any],
    ) -> int:
        """
        更新数据.

        Args:
            table: 表名
            data: 要更新的数据字典
            where: WHERE条件字典

        Returns:
            受影响的行数
        """
        if not data or not where:
            return 0

        set_clauses = [f"{k} = %s" for k in data.keys()]
        where_clauses = [f"{k} = %s" for k in where.keys()]

        sql = (
            f"UPDATE {table} SET {', '.join(set_clauses)} "
            f"WHERE {' AND '.join(where_clauses)}"
        )
        params = list(data.values()) + list(where.values())

        try:
            return self.execute(sql, params) or 0
        except PyMySQLError as e:
            logger.error(f"更新数据失败: {str(e)}")
            raise

    def delete(
        self,
        table: str,
        where: Dict[str, Any],
    ) -> int:
        """
        删除数据.

        Args:
            table: 表名
            where: WHERE条件字典

        Returns:
            受影响的行数
        """
        if not where:
            raise ValueError("删除操作必须提供WHERE条件")

        where_clauses = [f"{k} = %s" for k in where.keys()]
        sql = f"DELETE FROM {table} WHERE {' AND '.join(where_clauses)}"
        params = list(where.values())

        try:
            return self.execute(sql, params) or 0
        except PyMySQLError as e:
            logger.error(f"删除数据失败: {str(e)}")
            raise

    def select(
        self,
        table: str,
        columns: Optional[List[str]] = None,
        where: Optional[Dict[str, Any]] = None,
        order_by: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        查询数据.

        Args:
            table: 表名
            columns: 要查询的列（None表示所有列）
            where: WHERE条件字典
            order_by: ORDER BY子句（如 "id DESC"）
            limit: 限制返回行数
            offset: 偏移量

        Returns:
            查询结果列表
        """
        select_columns = ", ".join(columns) if columns else "*"
        sql = f"SELECT {select_columns} FROM `{table}`"

        params = []
        if where:
            where_clauses = [f"`{k}` = %s" for k in where.keys()]
            sql += " WHERE " + " AND ".join(where_clauses)
            params.extend(where.values())
            
            # DEBUG 日志：记录查询条件（对于 stock_code 表的查询，降低日志频率，避免重复打印）
            if logger.level <= 10:  # DEBUG
                # 对于 stock_code 表的简单查询（只有 code 条件），使用更低的日志级别或跳过
                if table == "stock_code" and where and len(where) == 1 and "code" in where:
                    # stock_code 表的 code 查询很频繁，不打印详细日志
                    pass  # 跳过日志，避免重复打印
                else:
                    logger.debug(f"查询条件: table={table}, where={where}, sql={sql}")

        if order_by:
            sql += f" ORDER BY {order_by}"

        if limit is not None:
            sql += f" LIMIT {limit}"
            if offset is not None:
                sql += f" OFFSET {offset}"

        try:
            result = self.execute(sql, params, fetch=True)
            return result if result else []
        except PyMySQLError as e:
            logger.error(f"查询数据失败: {str(e)}")
            raise

    def select_one(
        self,
        table: str,
        columns: Optional[List[str]] = None,
        where: Optional[Dict[str, Any]] = None,
        order_by: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        查询单条数据.

        Args:
            table: 表名
            columns: 要查询的列（None表示所有列）
            where: WHERE条件字典
            order_by: ORDER BY子句

        Returns:
            查询结果字典，如果不存在则返回None
        """
        select_columns = ", ".join(columns) if columns else "*"
        sql = f"SELECT {select_columns} FROM {table}"

        params = []
        if where:
            where_clauses = [f"{k} = %s" for k in where.keys()]
            sql += " WHERE " + " AND ".join(where_clauses)
            params.extend(where.values())

        if order_by:
            sql += f" ORDER BY {order_by}"

        sql += " LIMIT 1"

        try:
            result = self.execute(sql, params, fetch=True, fetch_one=True)
            return result
        except PyMySQLError as e:
            logger.error(f"查询单条数据失败: {str(e)}")
            raise

    def count(
        self,
        table: str,
        where: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        统计记录数.

        Args:
            table: 表名
            where: WHERE条件字典

        Returns:
            记录数
        """
        sql = f"SELECT COUNT(*) as count FROM {table}"

        params = []
        if where:
            where_clauses = [f"{k} = %s" for k in where.keys()]
            sql += " WHERE " + " AND ".join(where_clauses)
            params.extend(where.values())

        try:
            result = self.execute(sql, params, fetch=True, fetch_one=True)
            return result["count"] if result else 0
        except PyMySQLError as e:
            logger.error(f"统计记录数失败: {str(e)}")
            raise

    def upsert(
        self,
        table: str,
        data: Dict[str, Any],
        unique_keys: List[str],
    ) -> int:
        """
        插入或更新数据（如果存在则更新，不存在则插入）.

        Args:
            table: 表名
            data: 数据字典
            unique_keys: 唯一键列表（用于判断是否存在）

        Returns:
            受影响的行数
        """
        if not data:
            return 0

        # 构建ON DUPLICATE KEY UPDATE子句
        update_clauses = [
            f"{k} = VALUES({k})" for k in data.keys() if k not in unique_keys
        ]

        columns = ", ".join(data.keys())
        placeholders = ", ".join(["%s"] * len(data))
        values = list(data.values())

        if update_clauses:
            sql = (
                f"INSERT INTO {table} ({columns}) VALUES ({placeholders}) "
                f"ON DUPLICATE KEY UPDATE {', '.join(update_clauses)}"
            )
        else:
            sql = f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"

        try:
            return self.execute(sql, values) or 0
        except PyMySQLError as e:
            logger.error(f"Upsert数据失败: {str(e)}")
            raise

    def upsert_many(
        self,
        table: str,
        data_list: List[Dict[str, Any]],
        unique_keys: List[str],
        batch_size: int = 5000,
    ) -> int:
        """
        批量插入或更新数据.

        使用真正的批量 VALUES 插入，一次性插入多条记录，性能比 executemany 更好。
        对于大数据量，会自动分批处理，避免单次 SQL 过大。

        Args:
            table: 表名
            data_list: 数据字典列表
            unique_keys: 唯一键列表
            batch_size: 每批插入的记录数，默认5000条（避免单次SQL过大）

        Returns:
            受影响的行数
        """
        if not data_list:
            return 0

        # 确保所有字典的键相同
        keys = list(data_list[0].keys())
        for data in data_list[1:]:
            if list(data.keys()) != keys:
                raise ValueError("所有数据字典的键必须相同")

        # 优化：使用集合操作，提高查找效率
        unique_keys_set = set(unique_keys)
        
        # 构建 ON DUPLICATE KEY UPDATE 子句
        update_clauses = [
            f"{k} = VALUES({k})" for k in keys if k not in unique_keys_set
        ]

        # 预构建列名
        columns = ", ".join([f"`{k}`" for k in keys])
        
        # 构建 UPDATE 子句
        if update_clauses:
            update_sql = f"ON DUPLICATE KEY UPDATE {', '.join(update_clauses)}"
        else:
            update_sql = ""

        total_affected_rows = 0
        upsert_start_time = time.time()  # 记录开始时间
        
        try:
            # 只在DEBUG级别记录详细日志，减少日志开销
            if logger.level <= 10:  # DEBUG
                logger.debug(f"批量Upsert准备: 表={table}, 数据量={len(data_list)}, 唯一键={unique_keys}, 批次大小={batch_size}")
            
            with self.get_connection() as conn:
                cursor = conn.cursor()
                try:
                    # 分批处理，避免单次 SQL 过大
                    for i in range(0, len(data_list), batch_size):
                        batch = data_list[i:i + batch_size]
                        
                        # 构建批量 VALUES 插入 SQL
                        # 格式: INSERT INTO table (col1, col2) VALUES (val1, val2), (val3, val4), ...
                        values_list = []
                        params = []
                        for data in batch:
                            # 构建 VALUES 占位符: (%s, %s, ...)
                            placeholders = ", ".join(["%s"] * len(keys))
                            values_list.append(f"({placeholders})")
                            # 添加参数值
                            params.extend([data[k] for k in keys])
                        
                        # 构建完整的 SQL
                        values_sql = ", ".join(values_list)
                        sql = f"INSERT INTO `{table}` ({columns}) VALUES {values_sql}"
                        if update_sql:
                            sql += f" {update_sql}"
                        
                        # 执行批量插入
                        affected_rows = cursor.execute(sql, params)
                        total_affected_rows += affected_rows
                    
                    # 确保事务提交（如果 autocommit=False）
                    conn.commit()
                    
                    # 计算耗时
                    upsert_elapsed = time.time() - upsert_start_time
                    upsert_speed = len(data_list) / upsert_elapsed if upsert_elapsed > 0 else 0
                    
                    # 记录耗时日志
                    if logger.level <= 20:  # INFO
                        logger.info(
                            f"批量Upsert完成: affected_rows={total_affected_rows}, 提交了 {len(data_list)} 条记录到表 {table}, "
                            f"耗时: {upsert_elapsed:.2f}秒, 速度: {upsert_speed:.0f}条/秒"
                        )
                    
                    # 对于 ON DUPLICATE KEY UPDATE，affected_rows 的含义：
                    # - 插入新行：affected_rows = 1
                    # - 更新已存在行：affected_rows = 2
                    # - 数据无变化：affected_rows = 0
                    # 如果 affected_rows == 0 但数据已提交，说明数据已存在（更新但无变化）
                    return total_affected_rows if total_affected_rows > 0 else len(data_list)
                except PyMySQLError as e:
                    conn.rollback()
                    logger.error(f"批量Upsert数据失败: SQL错误码={e.args[0] if e.args else 'N/A'}, 错误信息={str(e)}")
                    logger.error(f"失败的SQL: {sql[:500] if 'sql' in locals() else 'N/A'}")
                    logger.error(f"数据示例: {data_list[0] if data_list else 'None'}")
                    raise
                finally:
                    cursor.close()
        except PyMySQLError as e:
            logger.error(f"批量Upsert数据失败: {str(e)}", exc_info=True)
            raise

    def execute_transaction(self, operations: List[Tuple[str, Tuple]]) -> bool:
        """
        执行事务操作.

        Args:
            operations: 操作列表，每个元素为 (sql, params) 元组

        Returns:
            是否成功
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                for sql, params in operations:
                    cursor.execute(sql, params)
                conn.commit()
                logger.debug(f"事务执行成功: {len(operations)} 个操作")
                return True
            except PyMySQLError as e:
                conn.rollback()
                logger.error(f"事务执行失败: {str(e)}")
                raise
            finally:
                cursor.close()

    def create_table(
        self,
        table: str,
        columns: Dict[str, str],
        primary_key: Optional[str] = None,
        indexes: Optional[List[str]] = None,
        engine: str = "InnoDB",
        charset: str = "utf8mb4",
    ) -> bool:
        """
        创建表.

        Args:
            table: 表名
            columns: 列定义字典，格式为 {列名: 列定义}
            primary_key: 主键列名
            indexes: 索引列表，格式为 ["column1", "column2"] 或 ["INDEX idx_name (col1, col2)"]
            engine: 存储引擎
            charset: 字符集

        Returns:
            是否成功
        """
        column_defs = [f"{name} {definition}" for name, definition in columns.items()]

        if primary_key:
            column_defs.append(f"PRIMARY KEY ({primary_key})")

        # 处理所有索引（唯一键和普通索引都放在 CREATE TABLE 语句中）
        if indexes:
            for index in indexes:
                if isinstance(index, str):
                    if index.startswith("UNIQUE KEY"):
                        # 唯一键直接添加
                        column_defs.append(index)
                    elif index.startswith("INDEX"):
                        # 普通索引，去掉 "INDEX " 前缀后添加
                        # 例如: "INDEX idx_code_notice_date (code, notice_date)" 
                        # -> "KEY idx_code_notice_date (code, notice_date)"
                        index_def = index[6:].strip()  # 去掉 "INDEX " 前缀（6个字符）
                        column_defs.append(f"KEY {index_def}")
                    else:
                        # 简单索引（只有列名）
                        # 例如: "trade_date" -> "KEY idx_trade_date (trade_date)"
                        column_defs.append(f"KEY idx_{index} ({index})")
                else:
                    # 非字符串类型，记录警告但继续
                    logger.warning(f"跳过非字符串类型的索引定义: {index}")

        sql = f"CREATE TABLE IF NOT EXISTS {table} ({', '.join(column_defs)}) "
        sql += f"ENGINE={engine} DEFAULT CHARSET={charset}"

        try:
            self.execute(sql)
            logger.info(f"表 {table} 创建成功（包含所有索引）")
            return True
        except PyMySQLError as e:
            logger.error(f"创建表失败: {str(e)}")
            raise

    def drop_table(self, table: str, if_exists: bool = True) -> bool:
        """
        删除表.

        Args:
            table: 表名
            if_exists: 如果表不存在是否忽略错误

        Returns:
            是否成功
        """
        if_exists_clause = "IF EXISTS" if if_exists else ""
        sql = f"DROP TABLE {if_exists_clause} {table}"

        try:
            self.execute(sql)
            logger.info(f"表 {table} 删除成功")
            return True
        except PyMySQLError as e:
            logger.error(f"删除表失败: {str(e)}")
            raise

    def table_exists(self, table: str) -> bool:
        """
        检查表是否存在.

        Args:
            table: 表名

        Returns:
            表是否存在

        Raises:
            PyMySQLError: 数据库操作失败时抛出异常
        """
        sql = (
            "SELECT COUNT(*) as count FROM information_schema.tables "
            "WHERE table_schema = %s AND table_name = %s"
        )
        params = (self.mysql_config.database, table)

        try:
            result = self.execute(sql, params, fetch=True, fetch_one=True)
            return result["count"] > 0 if result else False
        except PyMySQLError as e:
            logger.error(f"检查表是否存在失败: {str(e)}")
            raise  # 重新抛出异常，不吞掉

    def close(self):
        """关闭连接（如果使用连接池，关闭连接池）."""
        if self.use_pool and self._pool:
            self._pool.close_all()
            logger.debug("MySQLDB连接池已关闭")
        else:
            logger.debug("MySQLDB关闭")
    
    def get_pool_stats(self) -> Optional[Dict[str, Any]]:
        """
        获取连接池统计信息.
        
        Returns:
            连接池统计信息字典，如果未使用连接池则返回None
        """
        if self.use_pool and self._pool:
            return self._pool.get_stats()
        return None

    def __enter__(self):
        """上下文管理器入口."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口."""
        self.close()

