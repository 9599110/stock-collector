#!/usr/bin/env python3
"""
MACD计算工具脚本
从stock_history_data表读取股票日K线数据，计算MACD指标
"""

from __future__ import annotations

import sys
import time
from typing import Optional

import pandas as pd

# 项目路径设置（必须在最前面）
from stock_collector.utils.script_utils import setup_project_path

setup_project_path()

from stock_collector.data.history_data_manager import HistoryDataManager
from stock_collector.data.dividend_data_manager import DividendDataManager
from stock_collector.utils.Logger import get_logger
from stock_collector.utils.price_adjustment import apply_forward_adjustment

logger = get_logger(__name__)


def calculate_macd(
    prices: pd.Series,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
    use_ths_algorithm: bool = True,
    debug: bool = False,
) -> pd.DataFrame:
    """
    计算MACD指标（使用pandas ewm方法，最高效简洁）
    
    MACD计算公式：
    - DIF = EMA(12) - EMA(26)
    - DEA = EMA(DIF, 9)
    - MACD = 2 × (DIF - DEA) [同花顺算法] 或 (DIF - DEA) [标准算法]
    
    初始化方式（上市首日）：
    - EMA12初始值 = 上市首日收盘价
    - EMA26初始值 = 上市首日收盘价
    - DIF初始值 = EMA12 - EMA26 = 0
    - DEA初始值 = 0（因为DIF的第一个值是0）
    - 从次日开始严格按照公式进行迭代计算
    
    这种"从头开始"的方式确保了结果的长期一致性，但需要完整的上市以来历史数据支持。
    
    Args:
        prices: 价格序列（通常是收盘价，建议使用前复权价格以对齐同花顺）
        fast_period: 快线周期，默认12
        slow_period: 慢线周期，默认26
        signal_period: 信号线周期，默认9
        use_ths_algorithm: 是否使用同花顺算法（MACD柱乘以2），默认True
        debug: 是否输出调试信息，默认False
    
    Returns:
        包含DIF、DEA、MACD的DataFrame
        列说明：
        - DIF: 差离值 = EMA(12) - EMA(26)
        - DEA: 讯号线 = EMA(DIF, 9)
        - MACD: MACD柱状图
          - 同花顺算法: 2 × (DIF - DEA)
          - 标准算法: DIF - DEA
    
    Note:
        - 同花顺默认使用前复权价格，如果使用不复权价格会有偏差
        - 建议数据按日期升序排列，确保计算正确
        - 如果数据不完整（缺少上市初期的数据），计算结果会与同花顺不一致
    """
    # 确保价格序列是数值类型
    prices_clean = pd.to_numeric(prices, errors='coerce')
    
    # 检查数据量
    valid_count = prices_clean.notna().sum()
    if valid_count < slow_period:
        raise ValueError(
            f"价格数据不足：至少需要 {slow_period} 条有效数据，"
            f"当前只有 {valid_count} 条（总共 {len(prices_clean)} 条）"
        )
    
    if debug:
        logger.debug(f"计算MACD: 数据量={len(prices_clean)}, 有效数据={valid_count}")
        logger.debug(f"价格范围: {prices_clean.min():.4f} ~ {prices_clean.max():.4f}")
    
    # 使用 pandas ewm 计算EMA（最高效简洁的方法）
    # 计算DIF = EMA12 - EMA26
    ema_fast = prices_clean.ewm(span=fast_period, min_periods=fast_period, adjust=False, ignore_na=False).mean()
    ema_slow = prices_clean.ewm(span=slow_period, min_periods=slow_period, adjust=False, ignore_na=False).mean()
    DIF = ema_fast - ema_slow
    
    # 计算DEA = DIF的9日EMA
    DEA = DIF.ewm(span=signal_period, min_periods=signal_period, adjust=False, ignore_na=False).mean()
    
    # 计算MACD柱
    if use_ths_algorithm:
        # 同花顺算法：MACD = 2 × (DIF - DEA)
        MACD = 2 * (DIF - DEA)
    else:
        # 标准算法：MACD = DIF - DEA
        MACD = DIF - DEA
    
    # 调试信息
    if debug:
        debug_df = pd.DataFrame({
            'close': prices_clean,
            'ema12': ema_fast,
            'ema26': ema_slow,
            'DIF': DIF,
            'DEA': DEA,
            'MACD': MACD
        })
        logger.debug("MACD计算前5行（调试）:")
        logger.debug(f"\n{debug_df.head().to_string()}")
        logger.debug("\nMACD计算后5行（调试）:")
        logger.debug(f"\n{debug_df.tail().to_string()}")
    
    result = pd.DataFrame({
        'DIF': DIF,
        'DEA': DEA,
        'MACD': MACD
    })
    
    return result


def get_stock_macd(
    stock_code: str,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    use_ths_algorithm: bool = True,
    use_forward_adjusted: bool = False,
) -> pd.DataFrame:
    """
    从数据库读取股票日K线数据并计算MACD
    
    Args:
        stock_code: 股票代码（如 "600519"）
        fast_period: 快线周期，默认12
        slow_period: 慢线周期，默认26
        signal_period: 信号线周期，默认9
        start_date: 开始日期（可选，格式：YYYY-MM-DD）
        end_date: 结束日期（可选，格式：YYYY-MM-DD）
        use_ths_algorithm: 是否使用同花顺算法，默认True
            - True: MACD柱 = 2 * (DIF - DEA)，与同花顺对齐
            - False: MACD柱 = DIF - DEA，标准算法
        use_forward_adjusted: 是否使用前复权数据，默认False
            - True: 从分红表计算前复权数据（与同花顺对齐）
            - False: 使用数据库中的不复权数据（默认）
    
    Returns:
        包含日期、收盘价和MACD指标的DataFrame
        列包括：date, close, DIF, DEA, MACD
    
    Note:
        - 同花顺默认使用前复权价格，建议设置 use_forward_adjusted=True 以对齐
        - 如果 use_forward_adjusted=True，会从分红表计算前复权数据（需要先采集分红信息）
        - 如果 use_forward_adjusted=False，使用数据库中的不复权数据（可能有偏差）
    
    Raises:
        ValueError: 如果无法获取数据或数据为空
    """
    try:
        # 规范化股票代码：去除前后空格，确保是字符串类型
        stock_code = str(stock_code).strip()
        if not stock_code:
            raise ValueError("股票代码不能为空")
        
        logger.info(f"开始查询股票 {stock_code} 的历史数据")
        
        # 默认使用 MySQL 数据库连接
        from stock_collector.core.mysql_db import MySQLDB
        from stock_collector.core.storage import MySQLStorage
        from stock_collector.config import load_config
        
        # 强制使用 MySQL，连接失败则抛出错误
        try:
            mysql_db = MySQLDB()
            logger.info("✓ MySQL 连接成功")
        except Exception as e:
            error_msg = f"MySQL 连接失败: {str(e)}"
            logger.error(f"❌ {error_msg}")
            logger.error("提示：此脚本默认使用 MySQL，请检查 MySQL 配置")
            logger.error("如果确实需要使用 SQLite，请修改代码显式指定 SQLite 存储")
            raise ValueError(error_msg) from e
        
        # 使用 MySQL 存储创建 HistoryDataManager
        config = load_config()
        mysql_storage = MySQLStorage(mysql_config=config.mysql)
        manager = HistoryDataManager(mysql_db=mysql_db, storage=mysql_storage)
        logger.info("✓ 使用 MySQL 存储创建 HistoryDataManager")
        
        # 调试信息：记录表名和查询策略
        table_name = manager.get_table_name(stock_code)
        storage_type = type(manager.storage).__name__ if hasattr(manager, 'storage') else 'Unknown'
        logger.info(f"查询配置: 表名={table_name}, 分表策略={manager.sharding_strategy}, 存储类型={storage_type}, code类型={type(stock_code).__name__}, code值='{stock_code}'")
        
        # 验证使用的是 MySQL（应该总是 MySQL，因为前面已经强制检查）
        using_mysql = mysql_db is not None and hasattr(manager, 'mysql_db') and manager.mysql_db is not None
        if not using_mysql:
            logger.error("❌ 未使用 MySQL 存储！这不应该发生，请检查代码")
            logger.error(f"   实际存储类型: {storage_type}")
            raise RuntimeError("脚本要求使用 MySQL 存储，但实际使用了其他存储类型")
        
        # 先检查表是否存在（优先使用 mysql_db）
        check_mysql_db = mysql_db if mysql_db else (manager.mysql_db if hasattr(manager, 'mysql_db') and manager.mysql_db else None)
        if check_mysql_db:
            table_exists = check_mysql_db.table_exists(table_name)
            logger.info(f"表 {table_name} 是否存在: {table_exists}")
            
            if table_exists:
                # 先尝试查询数据量，用于调试
                # 使用二进制比较确保字符串精确匹配
                count_sql = f"SELECT COUNT(*) as count FROM `{table_name}` WHERE `code` = %s COLLATE utf8mb4_bin"
                count_result = check_mysql_db.execute(count_sql, (stock_code,), fetch=True, fetch_one=True)
                if count_result:
                    count_value = count_result.get('count', 0)
                    logger.info(f"直接查询: 表 {table_name} 中股票 '{stock_code}' 的数据量: {count_value}")
                    
                    # 如果数据量为0，尝试多种查询方式
                    if count_value == 0:
                        # 方式1: 查询是否存在相似代码（可能有格式问题）
                        sample_sql = f"SELECT DISTINCT `code`, CHAR_LENGTH(`code`) as len FROM `{table_name}` WHERE `code` LIKE %s LIMIT 10"
                        sample_results = check_mysql_db.execute(sample_sql, (f"%{stock_code}%",), fetch=True)
                        if sample_results:
                            sample_codes = [(r['code'], r['len']) for r in sample_results[:5]]
                            logger.warning(f"表中包含相似代码的样本: {sample_codes}")
                            logger.warning(f"当前查询的代码: '{stock_code}' (长度: {len(stock_code)})")
                        
                        # 方式2: 尝试去除前导零（如果是数字代码）
                        if stock_code.isdigit():
                            code_no_leading_zero = str(int(stock_code))
                            if code_no_leading_zero != stock_code:
                                count_sql2 = f"SELECT COUNT(*) as count FROM `{table_name}` WHERE `code` = %s COLLATE utf8mb4_bin"
                                count_result2 = check_mysql_db.execute(count_sql2, (code_no_leading_zero,), fetch=True, fetch_one=True)
                                if count_result2 and count_result2.get('count', 0) > 0:
                                    logger.warning(f"发现：使用去除前导零的代码 '{code_no_leading_zero}' 有数据")
                        
                        # 方式3: 查看表中所有不同的code格式
                        all_codes_sql = f"SELECT DISTINCT `code`, CHAR_LENGTH(`code`) as len FROM `{table_name}` LIMIT 20"
                        all_codes = check_mysql_db.execute(all_codes_sql, (), fetch=True)
                        if all_codes:
                            unique_lengths = set(r['len'] for r in all_codes)
                            logger.warning(f"表中代码长度分布: {sorted(unique_lengths)}")
                            logger.warning(f"表中的代码示例（前10个）: {[r['code'] for r in all_codes[:10]]}")
                        
                        # 方式4: 尝试使用BINARY比较（严格区分大小写和空格）
                        binary_sql = f"SELECT COUNT(*) as count FROM `{table_name}` WHERE BINARY `code` = %s"
                        binary_result = check_mysql_db.execute(binary_sql, (stock_code,), fetch=True, fetch_one=True)
                        if binary_result:
                            binary_count = binary_result.get('count', 0)
                            logger.info(f"BINARY比较查询结果: {binary_count}")
        
        # 查询股票历史数据（使用规范化后的代码）
        logger.info(f"执行查询: code='{stock_code}'")
        
        # 优先使用直接SQL查询（因为已经验证可以查到数据）
        # 必须使用 MySQL 数据库连接，不能使用 SQLite
        kline_data = None
        if check_mysql_db and table_exists:
            try:
                # 构建直接查询SQL（使用简单的字符串匹配，不使用COLLATE）
                # 因为用户已经验证 SELECT * FROM stock_history_data WHERE code='002905' 可以查到数据
                where_clauses = [f"`code` = %s"]
                params = [stock_code]
                
                if start_date:
                    where_clauses.append(f"`date` >= %s")
                    if isinstance(start_date, str):
                        params.append(start_date)
                    else:
                        from datetime import date as date_type
                        if isinstance(start_date, date_type):
                            params.append(start_date.strftime("%Y-%m-%d"))
                        else:
                            params.append(str(start_date))
                
                if end_date:
                    where_clauses.append(f"`date` <= %s")
                    if isinstance(end_date, str):
                        params.append(end_date)
                    else:
                        from datetime import date as date_type
                        if isinstance(end_date, date_type):
                            params.append(end_date.strftime("%Y-%m-%d"))
                        else:
                            params.append(str(end_date))
                
                direct_query_sql = f"SELECT * FROM `{table_name}` WHERE {' AND '.join(where_clauses)} ORDER BY `date` ASC"
                logger.info(f"使用直接MySQL查询: {direct_query_sql[:200]}... (参数: {params})")
                
                start_time = time.time()
                kline_data = check_mysql_db.execute(direct_query_sql, tuple(params), fetch=True)
                elapsed_time = time.time() - start_time
                
                if kline_data:
                    logger.info(f"✓ 直接SQL查询成功: 获取到 {len(kline_data)} 条记录，耗时 {elapsed_time:.4f} 秒")
                else:
                    logger.warning(f"直接SQL查询返回空结果")
            except Exception as e:
                logger.warning(f"直接SQL查询失败，将尝试manager.query()方法: {str(e)}")
                kline_data = None
        
        # 如果直接SQL查询失败或没有数据，使用manager的方法
        if not kline_data:
            logger.info("使用manager.query()方法查询")
            try:
                if start_date or end_date:
                    # 指定日期范围
                    kline_data = manager.query(
                        code=stock_code,
                        start_date=start_date,
                        end_date=end_date,
                        order_by="date ASC"
                    )
                else:
                    # 查询所有数据
                    kline_data = manager.query_all_by_code(
                        code=stock_code,
                        order_by="date ASC"
                    )
                
                if kline_data:
                    logger.info(f"✓ manager.query()查询成功: 获取到 {len(kline_data)} 条记录")
                else:
                    logger.warning(f"manager.query()查询返回空结果")
            except Exception as e:
                logger.error(f"manager.query()查询失败: {str(e)}")
                kline_data = None
        
        if not kline_data:
            # 提供更详细的错误信息和诊断建议
            error_msg = f"股票 {stock_code} 在数据库中无数据"
            suggestions = []
            
            if hasattr(manager, 'mysql_db') and manager.mysql_db:
                error_msg += f"（表名: {table_name}）"
                
                # 检查表是否存在
                if not manager.mysql_db.table_exists(table_name):
                    suggestions.append(f"表 {table_name} 不存在，请先采集数据")
                else:
                    # 检查是否有其他股票数据
                    all_count_sql = f"SELECT COUNT(*) as count FROM `{table_name}` LIMIT 1"
                    all_count_result = manager.mysql_db.execute(all_count_sql, (), fetch=True, fetch_one=True)
                    if all_count_result and all_count_result.get('count', 0) == 0:
                        suggestions.append(f"表 {table_name} 存在但为空，请先采集数据")
                    else:
                        # 表有数据但该股票无数据，检查代码格式
                        sample_sql = f"SELECT DISTINCT `code` FROM `{table_name}` LIMIT 10"
                        sample_results = manager.mysql_db.execute(sample_sql, (), fetch=True)
                        if sample_results:
                            sample_codes = [r['code'] for r in sample_results[:5]]
                            suggestions.append(f"表中存在数据，但股票 {stock_code} 无数据")
                            suggestions.append(f"表中代码格式示例: {sample_codes}")
                            suggestions.append("请检查股票代码格式是否正确（可能需要包含市场后缀，如 .SZ 或 .SH）")
            
            if suggestions:
                error_msg += "\n" + "\n".join(f"  • {s}" for s in suggestions)
            
            raise ValueError(error_msg)
        
        # 转换为DataFrame
        df = pd.DataFrame(kline_data)
        
        # 确保日期列是日期类型
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])
        elif '日期' in df.columns:
            df['date'] = pd.to_datetime(df['日期'])
            df = df.rename(columns={'日期': 'date'})
        else:
            raise ValueError("数据中未找到日期列")
        
        # 确保收盘价列存在
        if 'close' not in df.columns:
            if '收盘' in df.columns:
                df['close'] = df['收盘']
            elif '收盘价' in df.columns:
                df['close'] = df['收盘价']
            else:
                raise ValueError("数据中未找到收盘价列")
        
        # 确保最低价列存在（用于趋势准确率统计）
        if 'low' not in df.columns:
            if '最低' in df.columns:
                df['low'] = df['最低']
            elif '最低价' in df.columns:
                df['low'] = df['最低价']
            elif 'low_price' in df.columns:
                df['low'] = df['low_price']
            else:
                # 如果没有最低价，使用收盘价作为最低价（保守估计）
                logger.warning("未找到最低价列，将使用收盘价作为最低价进行趋势准确率统计")
                df['low'] = df['close']
        
        # 按日期排序（确保顺序正确）
        df = df.sort_values('date').reset_index(drop=True)
        
        # 如果需要前复权数据，从分红表计算（与同花顺对齐）
        if use_forward_adjusted:
            logger.info("✓ 使用前复权数据（从分红表计算）")
            try:
                # 从分红表获取分红数据（只查询有实际分红的记录）
                dividend_manager = DividendDataManager()
                dividend_df = dividend_manager.get_by_code(stock_code, only_has_dividend=True)
                dividend_manager.close()
                
                if not dividend_df.empty:
                    logger.info(f"从分红表获取到 {len(dividend_df)} 条有实际分红的记录")
                    
                    # 确保分红数据中的数值列都是正确的类型（避免decimal.Decimal类型错误）
                    numeric_columns = ['cash_per_10', 'stock_bonus_per_10', 'transfer_per_10', 
                                      'rights_ratio', 'rights_price', 'total_dividend', 'total_dividend_a']
                    for col in numeric_columns:
                        if col in dividend_df.columns:
                            dividend_df[col] = pd.to_numeric(dividend_df[col], errors='coerce').fillna(0)
                    
                    # 保存复权前的价格用于对比
                    close_before = df['close'].copy() if 'close' in df.columns else None
                    
                    # 应用前复权
                    df = apply_forward_adjustment(df, dividend_df)
                    
                    # 验证复权是否生效
                    if close_before is not None and 'close' in df.columns:
                        # 确保close_before和close_after都是float类型（避免decimal.Decimal类型错误）
                        close_before_float = pd.to_numeric(close_before, errors='coerce').astype(float)
                        close_after = df['close']
                        close_after_float = pd.to_numeric(close_after, errors='coerce').astype(float)
                        
                        # 检查是否有价格变化（复权后价格应该与不复权价格不同）
                        price_changed = not close_before_float.equals(close_after_float)
                        if price_changed:
                            # 显示前5条和后5条的价格变化
                            logger.info("✓ 前复权计算完成，价格已调整")
                            logger.info("复权前后价格对比（前5条）:")
                            for i in range(min(5, len(df))):
                                date_str = df.iloc[i]['date'].strftime('%Y-%m-%d') if hasattr(df.iloc[i]['date'], 'strftime') else str(df.iloc[i]['date'])
                                diff = float(close_after_float.iloc[i]) - float(close_before_float.iloc[i])
                                logger.info(f"  {date_str}: 不复权={close_before_float.iloc[i]:.4f}, 复权后={close_after_float.iloc[i]:.4f}, 差异={diff:.4f}")
                            logger.info("复权前后价格对比（后5条）:")
                            for i in range(max(0, len(df)-5), len(df)):
                                date_str = df.iloc[i]['date'].strftime('%Y-%m-%d') if hasattr(df.iloc[i]['date'], 'strftime') else str(df.iloc[i]['date'])
                                diff = float(close_after_float.iloc[i]) - float(close_before_float.iloc[i])
                                logger.info(f"  {date_str}: 不复权={close_before_float.iloc[i]:.4f}, 复权后={close_after_float.iloc[i]:.4f}, 差异={diff:.4f}")
                        else:
                            logger.warning("⚠ 前复权计算后价格未发生变化，可能复权因子都是1.0或没有有效的除权除息日")
                    else:
                        logger.warning("⚠ 无法验证前复权是否生效（缺少close列）")
                else:
                    logger.warning(f"分红表中无数据，使用不复权数据计算MACD")
            except Exception as e:
                logger.warning(f"从分红表计算前复权失败: {str(e)}，将使用不复权数据")
        else:
            logger.info("使用数据库中的不复权数据")
        
        # 检查数据量
        if len(df) < slow_period:
            raise ValueError(
                f"数据量不足：需要至少 {slow_period} 条数据，但只有 {len(df)} 条"
            )
        
        # 计算MACD（使用pandas ewm方法，类似history_trends_analysis.py）
        # 验证：确保使用的是复权后的价格
        if use_forward_adjusted and 'close' in df.columns:
            logger.info(f"使用前复权价格计算MACD（价格范围: {df['close'].min():.4f} ~ {df['close'].max():.4f}）")
        else:
            logger.info(f"使用不复权价格计算MACD（价格范围: {df['close'].min():.4f} ~ {df['close'].max():.4f}）")
        
        logger.info("开始计算MACD指标...")
        macd_data = calculate_macd(
            prices=df['close'],  # 使用df['close']，如果应用了前复权，这里就是复权后的价格
            fast_period=fast_period,
            slow_period=slow_period,
            signal_period=signal_period,
            use_ths_algorithm=use_ths_algorithm,
            debug=True  # 启用调试，输出详细的中间计算值
        )
        logger.info("MACD计算完成")
        
        # 输出最新一日的详细计算值，用于对比同花顺
        if len(df) > 0 and len(macd_data) > 0:
            latest_idx = len(df) - 1
            latest_date = df.iloc[latest_idx]['date']
            latest_close = df.iloc[latest_idx]['close']
            latest_DIF = macd_data.iloc[latest_idx]['DIF']
            latest_DEA = macd_data.iloc[latest_idx]['DEA']
            latest_MACD = macd_data.iloc[latest_idx]['MACD']
            
            logger.info(f"\n{'='*80}")
            logger.info(f"最新一日（{latest_date}）的MACD详细计算值：")
            logger.info(f"  收盘价: {latest_close:.4f}")
            logger.info(f"  DIF: {latest_DIF:.6f}")
            logger.info(f"  DEA: {latest_DEA:.6f}")
            logger.info(f"  MACD: {latest_MACD:.6f}")
            logger.info(f"  DIF - DEA: {latest_DIF - latest_DEA:.6f}")
            logger.info(f"  2 * (DIF - DEA): {2 * (latest_DIF - latest_DEA):.6f}")
            logger.info(f"{'='*80}")
            logger.info("提示：如果与同花顺不一致，可能是数据源不同（复权/不复权）")
            logger.info("      可以尝试使用 --no-adjust 参数使用不复权数据计算")
            logger.info(f"{'='*80}\n")
        
        # 输出第15日（如果存在）的详细计算值，用于对比同花顺
        if len(df) >= 15 and len(macd_data) >= 15:
            idx_15 = 14  # 第15日（索引从0开始）
            date_15 = df.iloc[idx_15]['date']
            close_15 = df.iloc[idx_15]['close']
            logger.info(f"\n{'='*80}")
            logger.info(f"第15日（{date_15}）的MACD详细计算值：")
            logger.info(f"  收盘价: {close_15:.4f}")
            logger.info(f"  DIF: {macd_data.iloc[idx_15]['DIF']:.6f}")
            logger.info(f"  DEA: {macd_data.iloc[idx_15]['DEA']:.6f}")
            logger.info(f"  MACD: {macd_data.iloc[idx_15]['MACD']:.6f}")
            logger.info(f"  DIF - DEA: {macd_data.iloc[idx_15]['DIF'] - macd_data.iloc[idx_15]['DEA']:.6f}")
            logger.info(f"  2 * (DIF - DEA): {2 * (macd_data.iloc[idx_15]['DIF'] - macd_data.iloc[idx_15]['DEA']):.6f}")
            logger.info(f"{'='*80}\n")
        
        # 合并数据（包含最低价用于趋势准确率统计）
        result_df = pd.concat([
            df[['date', 'close', 'low']],
            macd_data
        ], axis=1)
        
        # 确保日期列是日期时间类型（合并后可能需要重新转换）
        if not pd.api.types.is_datetime64_any_dtype(result_df['date']):
            result_df['date'] = pd.to_datetime(result_df['date'])
        
        # 移除NaN值（前slow_period+signal_period-1行可能为NaN）
        # 保留所有数据，但标记前N行为计算不足
        result_df['is_valid'] = ~result_df['DIF'].isna()
        
        logger.info(
            f"成功计算股票 {stock_code} 的MACD指标："
            f"共 {len(result_df)} 条记录，有效记录 {result_df['is_valid'].sum()} 条"
        )
        
        # 如果使用前复权数据，提示用户可能的不一致原因
        if use_forward_adjusted:
            logger.info(f"\n{'='*80}")
            logger.info("提示：当前使用前复权数据计算MACD")
            logger.info("如果与同花顺不一致，可能的原因：")
            logger.info("  1. 同花顺可能使用不复权数据（尝试使用 --no-adjust 参数）")
            logger.info("  2. 同花顺的MACD柱可能未乘以2（标准算法 vs 同花顺算法）")
            logger.info("  3. EMA计算初始化方式可能不同")
            logger.info(f"{'='*80}\n")
        
        return result_df
        
    except Exception as e:
        logger.error(f"计算股票 {stock_code} 的MACD失败: {str(e)}", exc_info=True)
        raise


def calculate_trend_accuracy(df: pd.DataFrame) -> dict:
    """
    计算趋势判断准确率
    
    判断规则：
    - 趋势向上：次日收盘价高于当日 或 次日最低价高于当日最低价
    - 趋势向下：次日收盘价低于当日 或 次日最低价低于当日最低价
    
    新增统计：
    - 趋势向上（仅收盘价）：次日收盘价高于当日
    - 趋势向下（仅收盘价）：次日收盘价低于当日
    
    Args:
        df: 包含date, close, low, MACD等列的DataFrame
    
    Returns:
        包含统计信息的字典，包括：
        - total_signals: 总信号数
        - correct_signals: 正确判断数
        - accuracy: 总体准确率
        - up_signals: 向上趋势信号数
        - up_correct: 向上趋势正确判断数
        - up_accuracy: 向上趋势准确率
        - up_close_correct: 向上趋势（仅收盘价）正确判断数
        - up_close_accuracy: 向上趋势（仅收盘价）准确率
        - down_signals: 向下趋势信号数
        - down_correct: 向下趋势正确判断数
        - down_accuracy: 向下趋势准确率
        - down_close_correct: 向下趋势（仅收盘价）正确判断数
        - down_close_accuracy: 向下趋势（仅收盘价）准确率
    """
    valid_df = df[df['is_valid']].copy().reset_index(drop=True)
    
    if len(valid_df) < 2:
        return {
            'total_signals': 0,
            'correct_signals': 0,
            'accuracy': 0.0,
            'up_signals': 0,
            'up_correct': 0,
            'up_accuracy': 0.0,
            'up_close_correct': 0,
            'up_close_accuracy': 0.0,
            'down_signals': 0,
            'down_correct': 0,
            'down_accuracy': 0.0,
            'down_close_correct': 0,
            'down_close_accuracy': 0.0,
        }
    
    # 计算MACD变化趋势
    valid_df['MACD_prev'] = valid_df['MACD'].shift(1)
    valid_df['trend'] = None
    valid_df.loc[valid_df['MACD'] > valid_df['MACD_prev'], 'trend'] = '向上'
    valid_df.loc[valid_df['MACD'] < valid_df['MACD_prev'], 'trend'] = '向下'
    valid_df.loc[valid_df['MACD'] == valid_df['MACD_prev'], 'trend'] = '横盘'
    
    # 获取前一日和后一日数据
    valid_df['close_prev'] = valid_df['close'].shift(1)
    valid_df['low_prev'] = valid_df['low'].shift(1)
    valid_df['close_next'] = valid_df['close'].shift(-1)
    valid_df['low_next'] = valid_df['low'].shift(-1)
    
    # 只统计有趋势变化且有下一日数据的记录
    trend_changes = valid_df[
        (valid_df['trend'].isin(['向上', '向下'])) & 
        (valid_df['close_next'].notna())
    ].copy()
    
    if len(trend_changes) == 0:
        return {
            'total_signals': 0,
            'correct_signals': 0,
            'accuracy': 0.0,
            'up_signals': 0,
            'up_correct': 0,
            'up_accuracy': 0.0,
            'up_close_correct': 0,
            'up_close_accuracy': 0.0,
            'down_signals': 0,
            'down_correct': 0,
            'down_accuracy': 0.0,
            'down_close_correct': 0,
            'down_close_accuracy': 0.0,
        }
    
    # 判断准确率
    # 趋势向上：次日收盘价高于当日 或 次日最低价高于当日最低价
    up_mask = trend_changes['trend'] == '向上'
    up_data = trend_changes.loc[up_mask]
    # 原有判断：次日收盘价高于当日 或 次日最低价高于当日最低价
    up_correct = (
        (up_data['close_next'] > up_data['close']) |
        (up_data['low_next'] > up_data['low'])
    ).sum()
    # 新增统计：仅统计次日收盘价高于当日的情况
    up_close_correct = (up_data['close_next'] > up_data['close']).sum()
    
    # 趋势向下：次日收盘价低于当日 或 次日最低价低于当日最低价
    down_mask = trend_changes['trend'] == '向下'
    down_data = trend_changes.loc[down_mask]
    # 原有判断：次日收盘价低于当日 或 次日最低价低于当日最低价
    down_correct = (
        (down_data['close_next'] < down_data['close']) |
        (down_data['low_next'] < down_data['low'])
    ).sum()
    # 新增统计：仅统计次日收盘价低于当日的情况
    down_close_correct = (down_data['close_next'] < down_data['close']).sum()
    
    up_signals = up_mask.sum()
    down_signals = down_mask.sum()
    total_signals = len(trend_changes)
    correct_signals = up_correct + down_correct
    
    return {
        'total_signals': total_signals,
        'correct_signals': correct_signals,
        'accuracy': (correct_signals / total_signals * 100) if total_signals > 0 else 0.0,
        'up_signals': up_signals,
        'up_correct': up_correct,
        'up_accuracy': (up_correct / up_signals * 100) if up_signals > 0 else 0.0,
        'up_close_correct': up_close_correct,
        'up_close_accuracy': (up_close_correct / up_signals * 100) if up_signals > 0 else 0.0,
        'down_signals': down_signals,
        'down_correct': down_correct,
        'down_accuracy': (down_correct / down_signals * 100) if down_signals > 0 else 0.0,
        'down_close_correct': down_close_correct,
        'down_close_accuracy': (down_close_correct / down_signals * 100) if down_signals > 0 else 0.0,
    }


def print_macd_result(
    df: pd.DataFrame,
    stock_code: str,
    show_all: bool = True,
) -> None:
    """
    打印MACD计算结果
    
    Args:
        df: MACD计算结果DataFrame
        stock_code: 股票代码
        show_all: 是否显示所有记录（默认True，显示所有有效记录）
    """
    print(f"\n{'='*100}")
    print(f"股票代码: {stock_code} | MACD计算结果")
    print(f"{'='*100}")
    
    # 只显示有效数据
    valid_df = df[df['is_valid']].copy()
    
    if valid_df.empty:
        print("警告：没有有效的MACD数据")
        return
    
    # 确保日期列是日期时间类型，然后格式化日期
    if not pd.api.types.is_datetime64_any_dtype(valid_df['date']):
        valid_df['date'] = pd.to_datetime(valid_df['date'])
    
    # 格式化日期
    valid_df['date_str'] = valid_df['date'].dt.strftime('%Y-%m-%d')
    
    # 选择要显示的数据
    if show_all:
        display_df = valid_df
        print(f"显示所有 {len(display_df)} 条有效记录：")
    else:
        display_df = valid_df.tail(10)
        print(f"显示最近 {len(display_df)} 条记录（共 {len(valid_df)} 条有效记录）：")
    
    print(f"\n{'日期':<12} {'收盘价':<10} {'DIF':<12} {'DEA':<12} {'MACD':<12} {'趋势':<10}")
    print("-" * 100)
    
    prev_MACD = None
    for idx, (_, row) in enumerate(display_df.iterrows()):
        date_str = row['date_str']
        close = row['close']
        DIF = row['DIF']
        DEA = row['DEA']
        MACD = row['MACD']
        
        # 判断趋势：基于MACD柱的变化
        if prev_MACD is None:
            # 第一条记录，无法比较，使用MACD正负值判断
            if MACD > 0:
                trend = "上涨"
            elif MACD < 0:
                trend = "下跌"
            else:
                trend = "横盘"
        else:
            # 比较当前MACD与前一日MACD
            if MACD > prev_MACD:
                trend = "向上"
            elif MACD < prev_MACD:
                trend = "向下"
            else:
                trend = "横盘"
        
        prev_MACD = MACD
        
        print(
            f"{date_str:<12} {close:<10.2f} {DIF:<12.4f} {DEA:<12.4f} "
            f"{MACD:<12.4f} {trend:<10}"
        )
    
    # 显示最新一条的详细信息
    latest = valid_df.iloc[-1]
    print(f"\n{'='*100}")
    print(f"最新数据（{latest['date_str']}）：")
    print(f"  收盘价: {latest['close']:.2f}")
    print(f"  DIF: {latest['DIF']:.4f}")
    print(f"  DEA: {latest['DEA']:.4f}")
    print(f"  MACD: {latest['MACD']:.4f}")
    
    # 判断信号
    if len(valid_df) >= 2:
        prev = valid_df.iloc[-2]
        prev_MACD = prev['MACD']
        curr_MACD = latest['MACD']
        
        # 金叉：MACD柱由负转正
        if prev_MACD <= 0 and curr_MACD > 0:
            print(f"  信号: 🔺 金叉信号（看涨）")
        # 死叉：MACD柱由正转负
        elif prev_MACD >= 0 and curr_MACD < 0:
            print(f"  信号: 🔻 死叉信号（看跌）")
        else:
            print(f"  信号: - 无明确信号")
    
    # 计算并显示趋势准确率统计
    accuracy_stats = calculate_trend_accuracy(df)
    if accuracy_stats['total_signals'] > 0:
        print(f"\n{'='*100}")
        print(f"趋势判断准确率统计（历史复盘）：")
        print(f"  总信号数: {accuracy_stats['total_signals']}")
        print(f"  正确判断: {accuracy_stats['correct_signals']}")
        print(f"  总体准确率: {accuracy_stats['accuracy']:.2f}%")
        print(f"\n  向上趋势信号: {accuracy_stats['up_signals']} 次")
        print(f"  向上趋势正确: {accuracy_stats['up_correct']} 次")
        print(f"  向上趋势准确率: {accuracy_stats['up_accuracy']:.2f}%")
        print(f"  向上趋势（仅收盘价）: 次日收盘价高于当日 {accuracy_stats['up_close_correct']} 次")
        print(f"  向上趋势（仅收盘价）准确率: {accuracy_stats['up_close_accuracy']:.2f}%")
        print(f"\n  向下趋势信号: {accuracy_stats['down_signals']} 次")
        print(f"  向下趋势正确: {accuracy_stats['down_correct']} 次")
        print(f"  向下趋势准确率: {accuracy_stats['down_accuracy']:.2f}%")
        print(f"  向下趋势（仅收盘价）: 次日收盘价低于当日 {accuracy_stats['down_close_correct']} 次")
        print(f"  向下趋势（仅收盘价）准确率: {accuracy_stats['down_close_accuracy']:.2f}%")
        print(f"\n  判断规则：")
        print(f"    - 趋势向上：次日收盘价高于当日 或 次日最低价高于当日最低价")
        print(f"    - 趋势向下：次日收盘价低于当日 或 次日最低价低于当日最低价")
        print(f"    - 新增统计：单独统计收盘价判断的准确率（更严格的判断标准）")
    else:
        print(f"\n{'='*100}")
        print(f"趋势判断准确率统计：数据不足，无法统计（需要至少2条有效记录）")
    
    print(f"{'='*100}\n")


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("用法: python calculate_macd.py <股票代码> [选项]")
        print("示例: python calculate_macd.py 600519")
        print("示例: python calculate_macd.py 600519 --adjust  # 使用前复权数据")
        print("选项:")
        print("  --adjust  使用前复权数据计算MACD（默认使用不复权数据）")
        sys.exit(1)
    
    stock_code = sys.argv[1]
    # 解析参数
    args = sys.argv[2:]
    use_forward_adjusted = False  # 默认使用不复权数据
    
    for arg in args:
        if arg == '--adjust':
            use_forward_adjusted = True
        else:
            print(f"警告: 未知参数 '{arg}'，已忽略")
    
    try:
        # 计算MACD
        result_df = get_stock_macd(
            stock_code=stock_code,
            use_forward_adjusted=use_forward_adjusted
        )
        
        # 打印结果（默认显示所有记录）
        print_macd_result(
            df=result_df,
            stock_code=stock_code,
            show_all=True
        )
        
    except Exception as e:
        logger.error(f"执行失败: {str(e)}", exc_info=True)
        print(f"\n错误: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()

