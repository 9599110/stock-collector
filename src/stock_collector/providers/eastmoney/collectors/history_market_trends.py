"""东方财富-股票历史行情数据采集与存储模块.

迁移自旧项目:
    /Users/cy/myProject/python/stock-spider/collect/eastmoney/history_market_trends.py

在保持原有业务逻辑的基础上，做了以下改进:
- 使用项目统一的 HttpClient 封装
- 使用项目统一的 Logger
- 使用项目的数据存储抽象层（DataStorage/MySQLDB）
- 改进类型提示和错误处理
- 函数式设计，更符合当前项目架构
"""

from __future__ import annotations

from concurrent.futures import Future
from datetime import date, datetime
from typing import Optional, Union

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ....config import load_config
from ....core.http_client import HttpClient
from ....core.storage import DataStorage, MySQLStorage, SQLiteStorage, create_storage
from ....core.mysql_db import MySQLDB
from ....utils.Logger import get_logger
from ....data.history_data_manager import HistoryDataManager, HISTORY_DATA_COLUMNS
from ..api.daily_market_trends import daily_market_trends
from ..utils import convert_stock_code_to_market_code

logger = get_logger(__name__)

# 历史行情数据表名（保留用于兼容性，实际使用分表）
TABLE_NAME = "stock_history_data"

# 历史行情数据表结构定义（从 history_data_manager 导入）
# HISTORY_DATA_COLUMNS 已从 history_data_manager 导入


def is_history_data_exists(
    code: str,
    date: date | str,
    storage: Optional[DataStorage] = None,
    manager: Optional[HistoryDataManager] = None,
) -> bool:
    """
    检查指定股票代码和日期的历史数据是否存在.
    
    Args:
        code: 股票代码，例如 "600519" 或 "300521"
        date: 交易日期，可以是 date 对象或字符串 "YYYY-MM-DD"
        storage: 数据存储实例，如果为 None 则使用默认存储（已废弃，使用 manager）
        manager: HistoryDataManager 实例，如果为 None 则创建新实例
        
    Returns:
        True 如果数据存在，否则 False
    """
    try:
        if manager is None:
            # 创建管理器实例
            if storage is None:
                storage = create_storage()
            
            # 优化：如果 storage 是 MySQLStorage，复用它的 mysql_db，避免重复创建连接池
            mysql_db = None
            if isinstance(storage, MySQLStorage) and hasattr(storage, 'db'):
                mysql_db = storage.db
            
            manager = HistoryDataManager(mysql_db=mysql_db, storage=storage)
        
        return manager.exists(code, date)
        
    except Exception as e:
        logger.error(f"检查历史数据是否存在失败: code={code}, date={date}, error={str(e)}")
        return False


def collect_history_market_trends(
    code: str,
    start_date: date | str,
    end_date: date | str,
    period: str = "daily",
    adjust: str = "",
    client: Optional[HttpClient] = None,
    storage: Optional[DataStorage] = None,
    manager: Optional[HistoryDataManager] = None,
    use_proxy: Optional[bool] = None,
    replace_existing: bool = True,
    fast_insert: bool = False,
    async_exec: bool = False,
) -> Union[pd.DataFrame, tuple[pd.DataFrame, Optional[Future[int]]]]:
    """
    采集股票历史行情数据并保存到数据库.
    
    Args:
        code: 股票代码，例如 "600519" 或 "300521"
        start_date: 开始日期，可以是 date 对象或字符串 "YYYYMMDD"
        end_date: 结束日期，可以是 date 对象或字符串 "YYYYMMDD"
        period: 周期类型，可选值: {'daily', 'weekly', 'monthly'}，默认 'daily'
        adjust: 复权类型，可选值: {"qfq": "前复权", "hfq": "后复权", "": "不复权"}，默认 ""
        client: HttpClient 实例，如果为 None 则创建新实例（建议复用）
        storage: 数据存储实例，如果为 None 则使用默认存储（建议复用）
        manager: HistoryDataManager 实例，如果为 None 则创建新实例（建议复用以提高性能）
        use_proxy: 是否使用代理，如果为 None 则根据 HttpClient 配置决定
        replace_existing: 是否替换已存在的数据，默认 True
        fast_insert: 是否使用快速插入（首次批量导入时推荐使用），默认 False
                    - True: 使用 batch_insert_fast()，临时禁用唯一键检查，速度提升2-3倍
                    - False: 使用 batch_insert()，使用优化策略（先查询后插入）
        async_exec: 是否异步执行存库任务，默认 False
                   - True: 将存库任务提交到线程池异步执行，立即返回 (DataFrame, Future) 元组
                   - False: 同步执行存库任务，等待完成后返回 DataFrame
        
    Returns:
        如果 async_exec=False，返回采集到的历史行情数据 DataFrame
        如果 async_exec=True，返回 (DataFrame, Future) 元组，Future 可以通过 result() 获取保存的条数
        
    Raises:
        ValueError: 如果采集失败或数据为空
    """
    # 格式化日期
    if isinstance(start_date, date):
        start_date_str = start_date.strftime("%Y%m%d")
    else:
        start_date_str = str(start_date)
    
    if isinstance(end_date, date):
        end_date_str = end_date.strftime("%Y%m%d")
    else:
        end_date_str = str(end_date)
    
    # 采集数据
    logger.info(f"开始采集历史行情数据: code={code}, start_date={start_date_str}, end_date={end_date_str}")
    
    data = daily_market_trends(
        symbol=code,
        period=period,
        start_date=start_date_str,
        end_date=end_date_str,
        adjust=adjust,
        client=client,
        use_proxy=use_proxy,
    )
    
    if data is None or len(data) == 0:
        raise ValueError(f"采集历史行情数据失败或数据为空: code={code}, start_date={start_date_str}, end_date={end_date_str}")
    
    logger.info(f"成功采集到 {len(data)} 条历史行情数据: code={code}")
    
    # 准备存储数据和管理器（优化：支持复用实例）
    manager_created = False
    if manager is None:
        # 如果没有传入 manager，创建新的
        if storage is None:
            storage = create_storage()
        
        # 优化：如果 storage 是 MySQLStorage，复用它的 mysql_db，避免重复创建连接池
        mysql_db = None
        if isinstance(storage, MySQLStorage) and hasattr(storage, 'db'):
            mysql_db = storage.db
        
        manager = HistoryDataManager(mysql_db=mysql_db, storage=storage)
        manager_created = True
    
    # 优化：使用更高效的数据转换方式，减少不必要的复制
    # 添加股票代码列（使用 assign 而不是 copy + insert，性能更好）
    data_with_code = data.assign(code=code)
    
    # 重命名列名以匹配数据库表结构（一次性重命名，避免多次操作）
    column_mapping = {
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "成交额": "amount",
        "振幅": "amplitude",
        "涨跌幅": "change_pct",
        "涨跌额": "change_amount",
        "换手率": "turnover_rate",
    }
    data_with_code = data_with_code.rename(columns=column_mapping)
    
    # 确保只包含数据库表需要的列（优化：使用列表推导式，减少内存分配）
    db_columns = [col for col in HISTORY_DATA_COLUMNS.keys() 
                  if col not in ("created_at", "updated_at")]
    
    # 只保留需要的列（优化：避免不必要的 copy）
    available_columns = [col for col in db_columns if col in data_with_code.columns]
    data_for_db = data_with_code[available_columns]
    
    # 如果启用替换，先删除该股票代码的现有数据
    if replace_existing:
        try:
            # 使用管理器删除数据（删除整个日期范围）
            # 注意：这里只删除指定日期范围的数据，不是全部删除
            # 如果需要全部删除，可以查询所有日期然后逐个删除
            logger.debug(f"准备替换股票代码 {code} 的现有历史数据")
        except Exception as e:
            logger.warning(f"删除现有数据失败（可能表不存在）: {str(e)}")
    
    # 保存数据到数据库（使用分表管理器）
    try:
        # 转换为字典列表
        data_list = data_for_db.to_dict("records")
        
        # 使用分表管理器批量保存
        logger.debug(f"准备保存 {len(data_list)} 条数据到数据库: code={code}")
        
        # 根据 fast_insert 和 async_exec 参数选择插入方式
        if async_exec:
            # 异步执行存库任务
            if fast_insert:
                # 快速插入不支持异步，降级为普通异步插入
                logger.warning(f"快速插入模式不支持异步执行，使用普通异步插入: code={code}")
                future = manager.batch_insert(
                    code, data_list, replace=replace_existing, optimize=True, async_exec=True
                )
            else:
                # 普通异步插入
                future = manager.batch_insert(
                    code, data_list, replace=replace_existing, optimize=True, async_exec=True
                )
            
            logger.debug(f"存库任务已提交到线程池（异步执行）: code={code}, 数据量={len(data_list)}")
            
            # 异步模式下，返回数据和 Future 对象
            # 调用者需要等待 Future 完成以确保数据完整性
            if manager_created:
                # 如果创建了管理器，需要延迟关闭（等待 Future 完成）
                # 这里不关闭，由调用者负责管理
                pass
            
            return (data, future)
        else:
            # 同步执行存库任务
            if fast_insert:
                # 快速插入（首次批量导入推荐）
                # 临时禁用唯一键检查 + 使用 INSERT IGNORE，速度提升2-3倍
                logger.debug(f"使用快速插入模式（首次批量导入优化）: code={code}")
                saved_count = manager.batch_insert_fast(code, data_list, disable_checks=True)
                
                # 快速插入模式下，返回数据总数表示已处理（无论是否新插入）
                # 如果数据已存在，也会返回数据总数，不应该报错
                if saved_count > 0:
                    logger.info(f"成功保存 {saved_count}/{len(data_list)} 条历史行情数据到数据库: code={code}")
                else:
                    # 快速插入模式下返回0可能是异常情况，记录警告但不报错
                    logger.warning(f"快速插入返回0: code={code}, 采集到 {len(data_list)} 条数据，可能数据已存在或插入失败")
            else:
                # 普通插入（使用优化策略：先查询后插入）
                saved_count = manager.batch_insert(code, data_list, replace=replace_existing, optimize=True)
                
                # 普通插入模式下，返回0才认为是失败
                if saved_count > 0:
                    logger.info(f"成功保存 {saved_count}/{len(data_list)} 条历史行情数据到数据库: code={code}")
                else:
                    logger.error(f"保存历史行情数据失败: code={code}, 采集到 {len(data_list)} 条数据，但保存数量为 0")
                    logger.error(f"请检查：1) 表是否存在 2) 数据库连接是否正常 3) 数据格式是否正确")
            
            # 同步模式下，只关闭我们创建的管理器
            if manager_created:
                manager.close()
            
            return data
            
    except Exception as e:
        logger.error(f"保存历史行情数据到数据库失败: code={code}, error={str(e)}", exc_info=True)
        # 即使保存失败，也返回采集到的数据
        if manager_created:
            try:
                manager.close()
            except Exception:
                pass
        
        # 异步模式下返回 (data, None)，同步模式下返回 data
        if async_exec:
            return (data, None)
        return data


def get_history_market_trends(
    code: str,
    start_date: Optional[date | str] = None,
    end_date: Optional[date | str] = None,
    period: str = "daily",
    adjust: str = "",
    client: Optional[HttpClient] = None,
    storage: Optional[DataStorage] = None,
    use_proxy: Optional[bool] = None,
    auto_collect: bool = True,
) -> pd.DataFrame:
    """
    获取股票历史行情数据.
    
    如果数据不存在且 auto_collect=True，则自动采集数据.
    
    Args:
        code: 股票代码，例如 "600519" 或 "300521"
        start_date: 开始日期，可以是 date 对象或字符串 "YYYYMMDD" 或 "YYYY-MM-DD"
        end_date: 结束日期，可以是 date 对象或字符串 "YYYYMMDD" 或 "YYYY-MM-DD"
        period: 周期类型，可选值: {'daily', 'weekly', 'monthly'}，默认 'daily'
        adjust: 复权类型，可选值: {"qfq": "前复权", "hfq": "后复权", "": "不复权"}，默认 ""
        client: HttpClient 实例，如果为 None 则创建新实例
        storage: 数据存储实例，如果为 None 则使用默认存储
        use_proxy: 是否使用代理，如果为 None 则根据 HttpClient 配置决定
        auto_collect: 如果数据不存在是否自动采集，默认 True
        
    Returns:
        历史行情数据 DataFrame，如果数据不存在且 auto_collect=False，返回空 DataFrame
    """
    if storage is None:
        storage = create_storage()
    
    # 格式化日期
    if start_date is None:
        start_date = date(1970, 1, 1)
    if end_date is None:
        end_date = date.today()
    
    # 统一日期格式为字符串 "YYYY-MM-DD"（用于数据库查询）
    if isinstance(start_date, date):
        start_date_str = start_date.strftime("%Y-%m-%d")
        start_date_for_api = start_date.strftime("%Y%m%d")
    elif isinstance(start_date, str):
        # 尝试解析不同格式
        if len(start_date) == 8:  # YYYYMMDD
            start_date_str = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:8]}"
            start_date_for_api = start_date
        else:  # YYYY-MM-DD
            start_date_str = start_date
            start_date_for_api = start_date.replace("-", "")
    
    if isinstance(end_date, date):
        end_date_str = end_date.strftime("%Y-%m-%d")
        end_date_for_api = end_date.strftime("%Y%m%d")
    elif isinstance(end_date, str):
        # 尝试解析不同格式
        if len(end_date) == 8:  # YYYYMMDD
            end_date_str = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:8]}"
            end_date_for_api = end_date
        else:  # YYYY-MM-DD
            end_date_str = end_date
            end_date_for_api = end_date.replace("-", "")
    
    # 检查结束日期的数据是否存在
    end_date_obj = datetime.strptime(end_date_str, "%Y-%m-%d").date()
    data_exists = is_history_data_exists(code, end_date_obj, storage)
    
    if not data_exists and auto_collect:
        # 数据不存在，自动采集
        logger.info(f"数据不存在，开始自动采集: code={code}, start_date={start_date_for_api}, end_date={end_date_for_api}")
        return collect_history_market_trends(
            code=code,
            start_date=start_date_for_api,
            end_date=end_date_for_api,
            period=period,
            adjust=adjust,
            client=client,
            storage=storage,
            use_proxy=use_proxy,
        )
    elif not data_exists:
        # 数据不存在且不自动采集
        logger.warning(f"数据不存在且未启用自动采集: code={code}, end_date={end_date_str}")
        return pd.DataFrame()
    
    # 从数据库查询数据（使用分表管理器）
    try:
        # 创建分表管理器
        # 优化：如果 storage 是 MySQLStorage，复用它的 mysql_db，避免重复创建连接池
        mysql_db = None
        if isinstance(storage, MySQLStorage) and hasattr(storage, 'db'):
            mysql_db = storage.db
        
        manager = HistoryDataManager(mysql_db=mysql_db, storage=storage)
        
        # 使用管理器查询数据（自动处理分表逻辑）
        df = manager.get_dataframe(
            code=code,
            start_date=start_date_str if start_date_str else None,
            end_date=end_date_str if end_date_str else None,
            order_by="date ASC",
        )
        
        if df.empty:
            logger.warning(f"未查询到历史行情数据: code={code}")
        else:
            logger.info(f"成功从数据库获取 {len(df)} 条历史行情数据: code={code}")
        
        # 关闭管理器
        manager.close()
        
        return df
        
    except Exception as e:
        logger.error(f"从数据库获取历史行情数据失败: code={code}, error={str(e)}", exc_info=True)
        return pd.DataFrame()


if __name__ == "__main__":
    # 测试代码
    from stock_collector.core.http_client import HttpClient
    from stock_collector.core.storage import create_storage
    
    # 创建 HttpClient 和 Storage
    client = HttpClient()
    storage = create_storage()
    
    try:
        # 测试采集历史行情数据
        code = "300521"
        start_date = "20160701"
        end_date = "20241129"
        
        print(f"测试采集历史行情数据: code={code}, start_date={start_date}, end_date={end_date}")
        data = collect_history_market_trends(
            code=code,
            start_date=start_date,
            end_date=end_date,
            client=client,
            storage=storage,
        )
        
        print(f"成功采集到 {len(data)} 条记录")
        if not data.empty:
            print("\n前5条记录:")
            print(data.head())
    finally:
        client.close()

