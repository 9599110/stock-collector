"""股票分红数据管理类.

提供统一的分红数据管理接口，用于前复权计算。
"""

from __future__ import annotations

from concurrent.futures import Future
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Union

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ..core.mysql_db import MySQLDB
from ..core.storage import DataStorage, MySQLStorage, create_storage
from ..core.thread_pool_executor import get_thread_pool_executor
from ..utils.Logger import get_logger
from ..utils.stock_code import get_market_code, get_sec_id

logger = get_logger(__name__)

# 分红数据表结构定义
DIVIDEND_DATA_COLUMNS = {
    "id": {"type": "BIGINT AUTO_INCREMENT", "cn": "主键ID", "size": 0},
    "code": {"type": "VARCHAR(6) NOT NULL", "cn": "证券代码", "size": 6},
    "market": {"type": "ENUM('SZ','SH') NOT NULL", "cn": "交易所", "size": 0},
    "info_code": {"type": "VARCHAR(64) NOT NULL", "cn": "信息代码（唯一标识）", "size": 64},
    "security_name": {"type": "VARCHAR(64)", "cn": "证券简称", "size": 64},
    "notice_date": {"type": "DATE NOT NULL", "cn": "公告日期", "size": 0},
    "report_date": {"type": "VARCHAR(32)", "cn": "报告期（如2025半年报）", "size": 32},
    "report_time": {"type": "DATE", "cn": "报告期时间", "size": 0},
    "plan_year": {"type": "INT", "cn": "分红方案所属年度", "size": 0},
    "assign_progress": {"type": "VARCHAR(32)", "cn": "分配进度（如董事会预案）", "size": 32},
    "equity_record_date": {"type": "DATE", "cn": "股权登记日", "size": 0},
    "ex_date": {"type": "DATE", "cn": "除权除息日（可能为null）", "size": 0},
    "pay_cash_date": {"type": "DATE", "cn": "派息日", "size": 0},
    "is_unassign": {"type": "TINYINT(1) DEFAULT 0", "cn": "是否不分配（1=不分配）", "size": 0},
    "total_dividend": {"type": "DECIMAL(20,4) DEFAULT 0", "cn": "总分红", "size": 0},
    "total_dividend_a": {"type": "DECIMAL(20,4) DEFAULT 0", "cn": "总分红A", "size": 0},
    "cash_per_10": {"type": "DECIMAL(12,4) DEFAULT 0", "cn": "每10股派现(元)", "size": 0},
    "stock_bonus_per_10": {"type": "DECIMAL(12,4) DEFAULT 0", "cn": "每10股送股(股)", "size": 0},
    "transfer_per_10": {"type": "DECIMAL(12,4) DEFAULT 0", "cn": "每10股转增(股)", "size": 0},
    "impl_plan_profile": {"type": "VARCHAR(255)", "cn": "分配方案（中文描述）", "size": 255},
    "new_profile": {"type": "VARCHAR(255)", "cn": "新分配方案", "size": 255},
    "assign_object": {"type": "VARCHAR(64)", "cn": "分配对象", "size": 64},
    "rights_ratio": {"type": "DECIMAL(12,6) DEFAULT 0", "cn": "配股比例", "size": 0},
    "rights_price": {"type": "DECIMAL(12,4) DEFAULT 0", "cn": "配股价(元)", "size": 0},
    "progress": {"type": "VARCHAR(32)", "cn": "方案进度/实施状态（兼容字段）", "size": 32},
    "remark": {"type": "VARCHAR(255)", "cn": "备注（兼容字段）", "size": 255},
    "src": {"type": "VARCHAR(32)", "cn": "数据来源标识", "size": 32},
    "fetch_time": {"type": "DATETIME DEFAULT CURRENT_TIMESTAMP", "cn": "抓取时间", "size": 0},
}

# 唯一键定义（使用info_code作为唯一标识，因为ex_date可能为null）
UNIQUE_KEY = ["info_code"]

# 索引定义
INDEXES = ["idx_code_year", "idx_exdate"]


class DividendDataManager:
    """
    股票分红数据管理类.
    
    提供统一的分红数据管理接口，用于前复权计算。
    """
    
    def __init__(
        self,
        mysql_db: Optional[MySQLDB] = None,
        storage: Optional[DataStorage] = None,
        table_name: str = "stock_dividends",
    ):
        """
        初始化分红数据管理器.
        
        Args:
            mysql_db: MySQLDB 实例，如果为 None 则创建新实例
            storage: DataStorage 实例，如果为 None 则使用默认存储（优先MySQL）
            table_name: 表名，默认 "stock_dividends"
        """
        self.table_name = table_name
        
        # 初始化数据库连接
        if mysql_db is None:
            mysql_db = MySQLDB()
        self.mysql_db = mysql_db
        
        # 初始化存储（优先MySQL）
        if storage is None:
            storage = create_storage(prefer_mysql=True)
        self.storage = storage
        
        # 确保表存在
        self._ensure_table_exists()
    
    def _ensure_table_exists(self) -> None:
        """确保分红数据表存在."""
        # 检查表是否存在
        if self.mysql_db.table_exists(self.table_name):
            return
        
        logger.info(f"创建分红数据表 {self.table_name}...")
        
        # 构建列定义（包含所有字段）
        columns = {}
        for col_name, col_def in DIVIDEND_DATA_COLUMNS.items():
            columns[col_name] = col_def["type"]
        
        # 创建表（唯一键通过indexes参数添加）
        self.mysql_db.create_table(
            table=self.table_name,
            columns=columns,
            primary_key="id",
            indexes=[
                f"UNIQUE KEY uk_info_code ({','.join(UNIQUE_KEY)})",
                f"INDEX idx_code_exdate (code, ex_date)",  # 前复权计算核心索引
                f"INDEX idx_code_notice_date (code, notice_date)",
                f"INDEX idx_exdate (ex_date)",
                f"INDEX idx_code_year (code, plan_year)",
            ],
            engine="InnoDB",
            charset="utf8mb4",
        )
        
        logger.info(f"分红数据表 {self.table_name} 创建成功")
    
    def insert(
        self,
        code: str,
        data: Dict[str, Any],
        replace: bool = True,
    ) -> bool:
        """
        插入分红数据.
        
        Args:
            code: 股票代码（6位数字），例如 "600519" 或 "002905"
            data: 分红数据字典，必须包含以下字段:
                - ex_date: 除权除息日（必须）
                - cash_per_10: 每10股派现（元），默认0
                - stock_bonus_per_10: 每10股送股（股），默认0
                - transfer_per_10: 每10股转增（股），默认0
                - 其他字段可选
            replace: 如果数据已存在是否替换，默认True
        
        Returns:
            是否成功
        """
        # 判断市场（SZ或SH）
        market_code = get_market_code(code)
        market = "SH" if market_code == 1 else "SZ"
        
        # 构建插入数据（包含所有新字段）
        insert_data = {
            "code": code,
            "market": market,
            "info_code": data.get("info_code", ""),  # 必需字段，用于唯一标识
            "security_name": data.get("security_name"),
            "notice_date": data.get("notice_date"),  # 必需字段
            "report_date": data.get("report_date"),
            "report_time": data.get("report_time"),
            "plan_year": data.get("plan_year"),
            "assign_progress": data.get("assign_progress"),
            "equity_record_date": data.get("equity_record_date"),
            "ex_date": data.get("ex_date"),
            "pay_cash_date": data.get("pay_cash_date"),
            "is_unassign": data.get("is_unassign", 0),
            "total_dividend": data.get("total_dividend", 0),
            "total_dividend_a": data.get("total_dividend_a", 0),
            "cash_per_10": data.get("cash_per_10", 0),
            "stock_bonus_per_10": data.get("stock_bonus_per_10", 0),
            "transfer_per_10": data.get("transfer_per_10", 0),
            "impl_plan_profile": data.get("impl_plan_profile"),
            "new_profile": data.get("new_profile"),
            "assign_object": data.get("assign_object"),
            "rights_ratio": data.get("rights_ratio", 0),
            "rights_price": data.get("rights_price", 0),
            "progress": data.get("progress") or data.get("assign_progress"),  # 兼容字段
            "remark": data.get("remark") or data.get("impl_plan_profile"),  # 兼容字段
            "src": data.get("src", "datacenter"),
            "fetch_time": data.get("fetch_time") or datetime.now(),
        }
        
        # 执行插入或替换
        if replace:
            # 使用 INSERT ... ON DUPLICATE KEY UPDATE
            columns_str = ",".join(insert_data.keys())
            values_str = ",".join(["%s"] * len(insert_data))
            update_str = ",".join([f"{k}=VALUES({k})" for k in insert_data.keys() if k != "id"])
            
            sql = (
                f"INSERT INTO {self.table_name} ({columns_str}) "
                f"VALUES ({values_str}) "
                f"ON DUPLICATE KEY UPDATE {update_str}"
            )
        else:
            # 使用普通 INSERT
            columns_str = ",".join(insert_data.keys())
            values_str = ",".join(["%s"] * len(insert_data))
            
            sql = f"INSERT INTO {self.table_name} ({columns_str}) VALUES ({values_str})"
        
        try:
            self.mysql_db.execute(sql, tuple(insert_data.values()))
            logger.debug(f"插入分红数据成功: code={code}, ex_date={insert_data['ex_date']}")
            return True
        except Exception as e:
            logger.error(f"插入分红数据失败: code={code}, error={str(e)}")
            return False
    
    def batch_insert(
        self,
        code: str,
        data_list: List[Dict[str, Any]],
        replace: bool = True,
        async_exec: bool = False,
    ) -> Union[int, Future[int]]:
        """
        批量插入分红数据（优化版本：使用真正的批量插入）.
        
        Args:
            code: 股票代码（6位数字）
            data_list: 分红数据列表
            replace: 如果数据已存在是否替换，默认True
            async_exec: 是否异步执行存库任务，默认 False
                      - True: 将存库任务提交到线程池异步执行，立即返回 Future 对象
                      - False: 同步执行存库任务，等待完成后返回结果
        
        Returns:
            如果 async_exec=False，返回成功插入的记录数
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
        if not data_list:
            return 0
        return self._batch_insert_sync(code, data_list, replace)
    
    def _batch_insert_sync(
        self,
        code: str,
        data_list: List[Dict[str, Any]],
        replace: bool = True,
    ) -> int:
        """
        同步批量插入分红数据（内部方法）.
        
        Args:
            code: 股票代码（6位数字）
            data_list: 分红数据列表
            replace: 如果数据已存在是否替换，默认True
        
        Returns:
            成功插入的记录数
        """
        if not data_list:
            return 0
        
        # 判断市场（SZ或SH）
        market_code = get_market_code(code)
        market = "SH" if market_code == 1 else "SZ"
        
        # 批量构建插入数据
        insert_data_list = []
        for data in data_list:
            insert_data = {
                "code": code,
                "market": market,
                "info_code": data.get("info_code", ""),  # 必需字段，用于唯一标识
                "security_name": data.get("security_name"),
                "notice_date": data.get("notice_date"),  # 必需字段
                "report_date": data.get("report_date"),
                "report_time": data.get("report_time"),
                "plan_year": data.get("plan_year"),
                "assign_progress": data.get("assign_progress"),
                "equity_record_date": data.get("equity_record_date"),
                "ex_date": data.get("ex_date"),
                "pay_cash_date": data.get("pay_cash_date"),
                "is_unassign": data.get("is_unassign", 0),
                "total_dividend": data.get("total_dividend", 0),
                "total_dividend_a": data.get("total_dividend_a", 0),
                "cash_per_10": data.get("cash_per_10", 0),
                "stock_bonus_per_10": data.get("stock_bonus_per_10", 0),
                "transfer_per_10": data.get("transfer_per_10", 0),
                "impl_plan_profile": data.get("impl_plan_profile"),
                "new_profile": data.get("new_profile"),
                "assign_object": data.get("assign_object"),
                "rights_ratio": data.get("rights_ratio", 0),
                "rights_price": data.get("rights_price", 0),
                "progress": data.get("progress") or data.get("assign_progress"),  # 兼容字段
                "remark": data.get("remark") or data.get("impl_plan_profile"),  # 兼容字段
                "src": data.get("src", "datacenter"),
                "fetch_time": data.get("fetch_time") or datetime.now(),
            }
            insert_data_list.append(insert_data)
        
        # 使用批量插入（如果 replace=True，使用 upsert_many；否则使用 insert_many）
        try:
            if replace:
                # 使用 upsert_many，支持 ON DUPLICATE KEY UPDATE
                # unique_keys 使用 info_code（因为表中有 UNIQUE KEY uk_info_code）
                affected_rows = self.mysql_db.upsert_many(
                    table=self.table_name,
                    data_list=insert_data_list,
                    unique_keys=["info_code"],
                    batch_size=1000,  # 分红数据通常不会太多，使用较小的批次大小
                )
            else:
                # 使用 insert_many，不支持更新
                affected_rows = self.mysql_db.insert_many(
                    table=self.table_name,
                    data_list=insert_data_list,
                    ignore_duplicate=False,
                )
            
            logger.info(f"批量插入分红数据: code={code}, 总数={len(data_list)}, 受影响行数={affected_rows}")
            return affected_rows
        except Exception as e:
            logger.error(f"批量插入分红数据失败: code={code}, error={str(e)}", exc_info=True)
            # 如果批量插入失败，回退到逐条插入（兼容性处理）
            logger.warning(f"批量插入失败，回退到逐条插入: code={code}")
            success_count = 0
            for data in data_list:
                if self.insert(code, data, replace=replace):
                    success_count += 1
            return success_count
    
    def query(
        self,
        code: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        order_by: str = "ex_date ASC",
        only_has_dividend: bool = False,
    ) -> pd.DataFrame:
        """
        查询分红数据.
        
        Args:
            code: 股票代码（6位数字），如果为None则查询所有股票
            start_date: 开始日期（格式：YYYY-MM-DD），如果为None则不限
            end_date: 结束日期（格式：YYYY-MM-DD），如果为None则不限
            order_by: 排序方式，默认 "ex_date ASC"
            only_has_dividend: 是否只查询有实际分红的记录（ex_date不为null且cash_per_10/stock_bonus_per_10/transfer_per_10至少一个>0），默认False
        
        Returns:
            分红数据 DataFrame
        """
        conditions = []
        params = []
        
        if code:
            conditions.append("code = %s")
            params.append(code)
        
        if start_date:
            conditions.append("ex_date >= %s")
            params.append(start_date)
        
        if end_date:
            conditions.append("ex_date <= %s")
            params.append(end_date)
        
        # 如果只查询有实际分红的记录，添加过滤条件
        if only_has_dividend:
            # ex_date不为null，且至少有一个分红字段>0
            # 使用CAST确保DECIMAL类型正确比较（MySQL中DECIMAL类型比较应该没问题，但为了保险起见）
            conditions.append("ex_date IS NOT NULL")
            conditions.append("(CAST(cash_per_10 AS DECIMAL(12,4)) > 0 OR CAST(stock_bonus_per_10 AS DECIMAL(12,4)) > 0 OR CAST(transfer_per_10 AS DECIMAL(12,4)) > 0)")
        
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        
        sql = f"SELECT * FROM {self.table_name} WHERE {where_clause} ORDER BY {order_by}"
        
        try:
            # 打印实际执行的SQL语句（用于调试）
            logger.debug(f"执行SQL查询: {sql}")
            logger.debug(f"查询参数: {params}")
            
            result = self.mysql_db.execute(sql, tuple(params), fetch=True, fetch_one=False)
            
            if not result:
                logger.debug(f"查询结果为空: code={code}, only_has_dividend={only_has_dividend}")
                # 如果没有结果且使用了过滤，尝试查询所有记录以对比
                if only_has_dividend:
                    test_sql = f"SELECT * FROM {self.table_name} WHERE code = %s ORDER BY {order_by}"
                    test_result = self.mysql_db.execute(test_sql, (code,), fetch=True, fetch_one=False)
                    if test_result:
                        test_df = pd.DataFrame(test_result)
                        logger.info(f"查询所有记录（包含无分红）: {len(test_df)} 条")
                        logger.info(f"所有记录的ex_date和分红字段统计:")
                        if not test_df.empty:
                            logger.info(f"  ex_date为null的记录数: {test_df['ex_date'].isna().sum()}")
                            logger.info(f"  cash_per_10>0的记录数: {(pd.to_numeric(test_df.get('cash_per_10', 0), errors='coerce') > 0).sum()}")
                            logger.info(f"  stock_bonus_per_10>0的记录数: {(pd.to_numeric(test_df.get('stock_bonus_per_10', 0), errors='coerce') > 0).sum()}")
                            logger.info(f"  transfer_per_10>0的记录数: {(pd.to_numeric(test_df.get('transfer_per_10', 0), errors='coerce') > 0).sum()}")
                            # 显示前3条记录的详细信息
                            logger.info(f"前3条记录详情:")
                            for idx, row in test_df.head(3).iterrows():
                                logger.info(f"  记录{idx+1}: ex_date={row.get('ex_date')}, cash_per_10={row.get('cash_per_10')}, stock_bonus_per_10={row.get('stock_bonus_per_10')}, transfer_per_10={row.get('transfer_per_10')}")
                return pd.DataFrame()
            
            df = pd.DataFrame(result)
            logger.info(f"查询分红数据成功: code={code}, only_has_dividend={only_has_dividend}, 记录数={len(df)}")
            if not df.empty and only_has_dividend:
                logger.debug(f"过滤后的记录详情（前3条）:")
                for idx, row in df.head(3).iterrows():
                    logger.debug(f"  记录{idx+1}: ex_date={row.get('ex_date')}, cash_per_10={row.get('cash_per_10')}, stock_bonus_per_10={row.get('stock_bonus_per_10')}, transfer_per_10={row.get('transfer_per_10')}")
            return df
            
        except Exception as e:
            logger.error(f"查询分红数据失败: code={code}, error={str(e)}")
            logger.error(f"SQL: {sql}, Params: {params}")
            return pd.DataFrame()
    
    def get_by_code(self, code: str, only_has_dividend: bool = False) -> pd.DataFrame:
        """
        获取指定股票的所有分红数据.
        
        Args:
            code: 股票代码（6位数字）
            only_has_dividend: 是否只查询有实际分红的记录（ex_date不为null且cash_per_10/stock_bonus_per_10/transfer_per_10至少一个>0），默认False
        
        Returns:
            分红数据 DataFrame，按除权除息日升序排列
        """
        return self.query(code=code, order_by="ex_date ASC", only_has_dividend=only_has_dividend)
    
    def exists(self, code: str, ex_date: str) -> bool:
        """
        检查分红数据是否存在.
        
        Args:
            code: 股票代码（6位数字）
            ex_date: 除权除息日（格式：YYYY-MM-DD）
        
        Returns:
            是否存在
        """
        sql = f"SELECT COUNT(*) as count FROM {self.table_name} WHERE code = %s AND ex_date = %s"
        params = (code, ex_date)
        
        try:
            result = self.mysql_db.execute(sql, params, fetch=True, fetch_one=True)
            return result["count"] > 0 if result else False
        except Exception as e:
            logger.error(f"检查分红数据是否存在失败: code={code}, ex_date={ex_date}, error={str(e)}")
            return False
    
    def delete(self, code: Optional[str] = None, ex_date: Optional[str] = None) -> int:
        """
        删除分红数据.
        
        Args:
            code: 股票代码（6位数字），如果为None则删除所有股票的数据
            ex_date: 除权除息日（格式：YYYY-MM-DD），如果为None则删除指定股票的所有数据
        
        Returns:
            删除的记录数
        """
        conditions = []
        params = []
        
        if code:
            conditions.append("code = %s")
            params.append(code)
        
        if ex_date:
            conditions.append("ex_date = %s")
            params.append(ex_date)
        
        if not conditions:
            logger.warning("删除分红数据时未指定条件，拒绝执行")
            return 0
        
        where_clause = " AND ".join(conditions)
        
        sql = f"DELETE FROM {self.table_name} WHERE {where_clause}"
        
        try:
            result = self.mysql_db.execute(sql, tuple(params))
            logger.info(f"删除分红数据: code={code}, ex_date={ex_date}, 删除数={result.rowcount}")
            return result.rowcount
        except Exception as e:
            logger.error(f"删除分红数据失败: code={code}, ex_date={ex_date}, error={str(e)}")
            return 0
    
    def close(self) -> None:
        """关闭数据库连接."""
        if self.mysql_db:
            self.mysql_db.close()
    
    def __enter__(self):
        """上下文管理器入口."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口."""
        self.close()

