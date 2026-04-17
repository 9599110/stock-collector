#!/usr/bin/env python3
"""
从 stock_code 表读取股票代码并批量分析MACD趋势判断准确率脚本.

此脚本用于从 stock_code 表中读取股票代码，筛选出上证、深证、创业板股票，
然后使用异步任务并发遍历筛选的股票，实现 calculate_macd.py 文件中的《趋势判断准确率统计》功能，
并将向上趋势（仅收盘价）的股票ID存入缓存文件。

向上趋势（仅收盘价）的判断标准：
- 针对最后一个交易时间，判断MACD趋势是否向上（MACD柱大于前一日）
- 基于此预判下周一（下一个交易日）收盘价会继续向上
- 将符合条件的股票ID存入缓存文件

功能特点：
1. 从 stock_code 表读取所有股票代码（code, name, jys 字段）
2. 筛选出上证（60开头）、深证（00开头）、创业板（300开头）股票
3. 使用异步任务并发处理，对每个股票计算MACD并统计趋势判断准确率
4. 判断最后一个交易日是否处于向上趋势（仅收盘价）
5. 将向上趋势（仅收盘价）的股票ID存入缓存文件

使用方式：
1. 直接运行（手动执行）:
   python scripts/tools/analyze_macd_trend_from_stock_list.py

2. 指定只分析前10只股票（测试用）:
   python scripts/tools/analyze_macd_trend_from_stock_list.py --limit 10

3. 指定并发数:
   python scripts/tools/analyze_macd_trend_from_stock_list.py --concurrency 20

4. 指定缓存文件路径:
   python scripts/tools/analyze_macd_trend_from_stock_list.py --cache-file cache/up_trend_stocks.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

# 标准库
# 第三方库
import pandas as pd

# 核心模块
from stock_collector.core.mysql_db import MySQLDB
from stock_collector.utils.Logger import get_logger

# 导入calculate_macd模块中的函数
# 使用 sys.path 添加当前目录，然后导入模块
tools_dir = Path(__file__).parent
if str(tools_dir) not in sys.path:
    sys.path.insert(0, str(tools_dir))

from calculate_macd import calculate_macd, calculate_trend_accuracy

# 导入HistoryDataManager用于直接查询数据
from stock_collector.data.history_data_manager import HistoryDataManager
from stock_collector.core.storage import MySQLStorage
from stock_collector.config import load_config

logger = get_logger(__name__)


def filter_stock_codes(stocks: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    筛选出上证、深证、创业板股票.
    
    筛选规则：
    - 上证：60开头（6位数字，前两位是60）
    - 深证：00开头（6位数字，前两位是00）
    - 创业板：300开头（6位数字，前三位是300）
    
    Args:
        stocks: 股票信息列表，每个元素包含 code, name, jys
    
    Returns:
        筛选后的股票信息列表
    """
    filtered = []
    for stock in stocks:
        code = stock.get("code", "").strip()
        
        # 确保是6位数字
        if not code or len(code) != 6 or not code.isdigit():
            continue
        
        # 筛选：60开头（上证）、00开头（深证）、300开头（创业板）
        if code.startswith("60") or code.startswith("00") or code.startswith("300"):
            filtered.append(stock)
    
    logger.info(f"筛选结果: 总股票数={len(stocks)}, 筛选后={len(filtered)} (上证/深证/创业板)")
    return filtered


def get_stock_codes_from_stock_code(
    mysql_db: MySQLDB, limit: Optional[int] = None
) -> List[Dict[str, str]]:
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


def get_stock_macd_with_manager(
    stock_code: str,
    manager: HistoryDataManager,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
    use_ths_algorithm: bool = True,
) -> pd.DataFrame:
    """
    使用已创建的HistoryDataManager获取股票数据并计算MACD.
    
    此函数避免重复创建数据库连接和管理器，直接使用已创建的实例。
    
    Args:
        stock_code: 股票代码
        manager: 已创建的HistoryDataManager实例
        fast_period: 快线周期，默认12
        slow_period: 慢线周期，默认26
        signal_period: 信号线周期，默认9
        use_ths_algorithm: 是否使用同花顺算法，默认True
    
    Returns:
        包含日期、收盘价和MACD指标的DataFrame
    """
    # 规范化股票代码
    stock_code = str(stock_code).strip()
    if not stock_code:
        raise ValueError("股票代码不能为空")
    
    # 查询股票历史数据（使用已创建的管理器，避免重复创建连接）
    kline_data = manager.query_all_by_code(
        code=stock_code,
        order_by="date ASC"
    )
    
    if not kline_data:
        raise ValueError(f"股票 {stock_code} 在数据库中无数据")
    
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
            df['low'] = df['close']
    
    # 按日期排序
    df = df.sort_values('date').reset_index(drop=True)
    
    # 检查数据量
    if len(df) < slow_period:
        raise ValueError(
            f"数据量不足：需要至少 {slow_period} 条数据，但只有 {len(df)} 条"
        )
    
    # 计算MACD
    macd_data = calculate_macd(
        prices=df['close'],
        fast_period=fast_period,
        slow_period=slow_period,
        signal_period=signal_period,
        use_ths_algorithm=use_ths_algorithm,
        debug=False
    )
    
    # 合并数据
    result_df = pd.concat([
        df[['date', 'close', 'low']],
        macd_data
    ], axis=1)
    
    # 确保日期列是日期时间类型
    if not pd.api.types.is_datetime64_any_dtype(result_df['date']):
        result_df['date'] = pd.to_datetime(result_df['date'])
    
    # 标记有效数据
    result_df['is_valid'] = ~result_df['DIF'].isna()
    
    return result_df


def analyze_stock_trend(
    stock_code: str,
    stock_name: str,
    manager: HistoryDataManager,
) -> Tuple[str, Optional[Dict], Optional[Exception]]:
    """
    分析单只股票的趋势判断准确率，并判断最后一个交易日是否处于向上趋势.
    
    向上趋势（仅收盘价）的判断标准：
    - 最后一个交易日的MACD柱大于前一日（MACD趋势向上）
    - 基于此预判下周一（下一个交易日）收盘价会继续向上
    
    Args:
        stock_code: 股票代码
        stock_name: 股票名称
        manager: 已创建的HistoryDataManager实例（避免重复创建连接）
    
    Returns:
        (stock_code, result_dict, error) 元组
        - result_dict: 包含趋势分析结果的字典，如果失败则为None
        - error: 异常对象，如果成功则为None
    """
    try:
        logger.debug(f"开始分析股票 {stock_code} ({stock_name}) 的MACD趋势")
        
        # 使用已创建的管理器获取股票MACD数据（避免重复创建连接）
        macd_df = get_stock_macd_with_manager(
            stock_code=stock_code,
            manager=manager,
            use_ths_algorithm=True,
        )
        
        # 计算趋势判断准确率（用于统计和参考）
        accuracy_stats = calculate_trend_accuracy(macd_df)
        
        # 判断最后一个交易日是否处于向上趋势（仅收盘价）
        # 判断标准：最后一个交易日的MACD柱大于前一日（MACD趋势向上）
        # 基于此预判下周一（下一个交易日）收盘价会继续向上
        is_up_trend_close = False
        latest_date = None
        latest_macd = None
        prev_macd = None
        
        # 检查当前趋势：最新一日的MACD柱是否大于前一日
        if len(macd_df) >= 2:
            valid_df = macd_df[macd_df['is_valid']].copy()
            if len(valid_df) >= 2:
                latest_row = valid_df.iloc[-1]
                prev_row = valid_df.iloc[-2]
                
                latest_date = latest_row['date']
                latest_macd = latest_row['MACD']
                prev_macd = prev_row['MACD']
                
                # 判断：最后一个交易日的MACD柱大于前一日（趋势向上）
                is_up_trend_close = latest_macd > prev_macd
        
        result = {
            "stock_code": stock_code,
            "stock_name": stock_name,
            "latest_date": latest_date.strftime("%Y-%m-%d") if latest_date is not None else None,
            "latest_macd": float(latest_macd) if latest_macd is not None else None,
            "prev_macd": float(prev_macd) if prev_macd is not None else None,
            "accuracy_stats": accuracy_stats,
            "is_up_trend_close": is_up_trend_close,
        }
        
        if is_up_trend_close:
            date_str = latest_date.strftime("%Y-%m-%d") if latest_date is not None else "N/A"
            logger.debug(
                f"✓ 股票 {stock_code} ({stock_name}) 分析完成: "
                f"最后一个交易日({date_str}) MACD趋势向上，预判下周一收盘价继续向上"
            )
        else:
            logger.debug(
                f"  股票 {stock_code} ({stock_name}) 分析完成: "
                f"最后一个交易日MACD趋势非向上"
            )
        
        return (stock_code, result, None)
    
    except Exception as e:
        logger.warning(f"✗ 股票 {stock_code} ({stock_name}) 分析失败: {str(e)}")
        return (stock_code, None, e)


def save_up_trend_stocks(
    up_trend_stocks: List[str], cache_file: Path
) -> None:
    """
    将向上趋势（仅收盘价）的股票ID存入缓存文件.
    
    Args:
        up_trend_stocks: 向上趋势的股票代码列表
        cache_file: 缓存文件路径（应该是绝对路径）
    """
    try:
        # 确保缓存目录存在
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        logger.debug(f"缓存目录已创建或已存在: {cache_file.parent}")
        
        # 准备数据
        data = {
            "trade_date": date.today().isoformat(),
            "created_at": datetime.now().isoformat(),
            "count": len(up_trend_stocks),
            "stock_codes": sorted(up_trend_stocks),  # 排序后保存
        }
        
        # 保存到文件
        cache_file_str = str(cache_file)
        with open(cache_file_str, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        # 验证文件是否成功创建
        if cache_file.exists():
            file_size = cache_file.stat().st_size
            logger.info(
                f"✓ 已保存 {len(up_trend_stocks)} 只向上趋势（仅收盘价）股票到缓存文件: {cache_file}"
            )
            logger.info(f"  文件大小: {file_size} 字节")
        else:
            logger.error(f"✗ 缓存文件保存失败: 文件不存在 {cache_file}")
    
    except Exception as e:
        logger.error(f"保存缓存文件失败: {str(e)}", exc_info=True)
        logger.error(f"  缓存文件路径: {cache_file}")
        logger.error(f"  缓存文件绝对路径: {cache_file.resolve()}")
        raise


def main():
    """主函数."""
    parser = argparse.ArgumentParser(
        description="从 stock_code 表读取股票代码并批量分析MACD趋势判断准确率"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="限制分析的股票数量（测试用），默认None表示分析所有",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=10,
        help="并发数，默认10",
    )
    parser.add_argument(
        "--cache-file",
        type=str,
        default="cache/macd_trend/up_trend_stocks.json",
        help="缓存文件路径，默认 cache/macd_trend/up_trend_stocks.json",
    )
    
    args = parser.parse_args()
    
    try:
        logger.info("=" * 80)
        logger.info("开始从 stock_code 表分析MACD趋势判断准确率")
        logger.info("=" * 80)
        
        # 预先初始化数据库连接和管理器（避免后续重复创建）
        logger.info("初始化数据库连接和管理器...")
        mysql_db = MySQLDB()
        logger.info("✓ MySQL 连接成功，连接池已初始化")
        
        # 创建HistoryDataManager（只创建一次，后续复用）
        config = load_config()
        mysql_storage = MySQLStorage(mysql_config=config.mysql)
        history_manager = HistoryDataManager(mysql_db=mysql_db, storage=mysql_storage)
        logger.info("✓ HistoryDataManager 已创建，将复用此实例避免重复创建连接")
        
        # 从 stock_code 表读取股票代码
        stocks = get_stock_codes_from_stock_code(mysql_db, limit=args.limit)
        
        if not stocks:
            logger.error("未找到任何股票代码，退出")
            sys.exit(1)
        
        # 筛选出上证、深证、创业板股票
        filtered_stocks = filter_stock_codes(stocks)
        
        if not filtered_stocks:
            logger.error("筛选后没有符合条件的股票，退出")
            sys.exit(1)
        
        logger.info(f"总股票数: {len(stocks)}, 筛选后: {len(filtered_stocks)}")
        logger.info(f"并发数: {args.concurrency}")
        logger.info(f"缓存文件: {args.cache_file}")
        logger.info("判断标准: 最后一个交易日MACD趋势向上，预判下周一收盘价继续向上")
        logger.info("=" * 80)
        
        # 使用线程池并发处理
        up_trend_stocks: List[str] = []
        total_analyzed = 0
        total_success = 0
        total_failed = 0
        
        # 用于汇总趋势判断准确率统计
        all_accuracy_stats: List[Dict] = []
        
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
            # 提交所有任务（传入已创建的manager，避免重复创建连接）
            future_to_stock = {
                executor.submit(
                    analyze_stock_trend, stock["code"], stock["name"], history_manager
                ): stock
                for stock in filtered_stocks
            }
            
            # 处理完成的任务
            for future in as_completed(future_to_stock):
                stock = future_to_stock[future]
                stock_code = stock["code"]
                stock_name = stock["name"]
                
                total_analyzed += 1
                
                try:
                    code, result, error = future.result()
                    
                    if error is None and result is not None:
                        total_success += 1
                        
                        # 获取准确率统计信息
                        accuracy_stats = result.get("accuracy_stats", {})
                        # 保存准确率统计信息用于汇总
                        if accuracy_stats:
                            all_accuracy_stats.append(accuracy_stats)
                        
                        # 如果是向上趋势（仅收盘价），添加到列表
                        if result.get("is_up_trend_close", False):
                            up_trend_stocks.append(stock_code)
                            latest_date = result.get("latest_date", "N/A")
                            latest_macd = result.get("latest_macd", 0.0)
                            prev_macd = result.get("prev_macd", 0.0)
                            
                            # 打印趋势判断准确率统计信息
                            up_close_accuracy = accuracy_stats.get("up_close_accuracy", 0.0)
                            up_signals = accuracy_stats.get("up_signals", 0)
                            up_close_correct = accuracy_stats.get("up_close_correct", 0)
                            
                            logger.info(
                                f"✓ [{total_analyzed}/{len(filtered_stocks)}] "
                                f"{stock_code} ({stock_name}): 最后一个交易日({latest_date}) "
                                f"MACD趋势向上 (MACD: {prev_macd:.4f} -> {latest_macd:.4f})，"
                                f"预判下周一收盘价继续向上"
                            )
                            logger.info(
                                f"  趋势判断准确率统计: 向上趋势信号={up_signals}次, "
                                f"向上趋势（仅收盘价）正确={up_close_correct}次, "
                                f"准确率={up_close_accuracy:.2f}%"
                            )
                        else:
                            # 即使不是向上趋势，也打印准确率统计信息（用于参考）
                            up_close_accuracy = accuracy_stats.get("up_close_accuracy", 0.0)
                            up_signals = accuracy_stats.get("up_signals", 0)
                            total_signals = accuracy_stats.get("total_signals", 0)
                            overall_accuracy = accuracy_stats.get("accuracy", 0.0)
                            
                            logger.debug(
                                f"  [{total_analyzed}/{len(filtered_stocks)}] "
                                f"{stock_code} ({stock_name}): 非向上趋势（仅收盘价）"
                            )
                            logger.debug(
                                f"  趋势判断准确率统计: 总信号={total_signals}次, "
                                f"总体准确率={overall_accuracy:.2f}%, "
                                f"向上趋势信号={up_signals}次, "
                                f"向上趋势（仅收盘价）准确率={up_close_accuracy:.2f}%"
                            )
                    else:
                        total_failed += 1
                        logger.warning(
                            f"✗ [{total_analyzed}/{len(filtered_stocks)}] "
                            f"{stock_code} ({stock_name}): 分析失败"
                        )
                
                except Exception as e:
                    total_failed += 1
                    logger.error(
                        f"✗ [{total_analyzed}/{len(filtered_stocks)}] "
                        f"{stock_code} ({stock_name}): 处理异常 - {str(e)}",
                        exc_info=True,
                    )
                
                # 每处理10只股票输出一次进度
                if total_analyzed % 10 == 0:
                    elapsed_time = time.time() - start_time
                    progress = (total_analyzed / len(filtered_stocks)) * 100
                    logger.info(
                        f"进度: {total_analyzed}/{len(filtered_stocks)} ({progress:.1f}%), "
                        f"成功: {total_success}, 失败: {total_failed}, "
                        f"向上趋势: {len(up_trend_stocks)}, "
                        f"耗时: {elapsed_time:.1f}秒"
                    )
        
        # 保存向上趋势（仅收盘价）的股票ID到缓存文件
        # 确保路径是相对于项目根目录的绝对路径
        cache_file_path = Path(args.cache_file)
        if not cache_file_path.is_absolute():
            # 如果是相对路径，则相对于项目根目录
            from stock_collector.config import PROJECT_ROOT
            cache_file = PROJECT_ROOT / cache_file_path
        else:
            cache_file = cache_file_path
        
        if up_trend_stocks:
            save_up_trend_stocks(up_trend_stocks, cache_file)
            logger.info(f"已保存 {len(up_trend_stocks)} 只预判下周一收盘价继续向上的股票到缓存文件: {cache_file}")
        else:
            logger.warning("未找到任何向上趋势（仅收盘价）的股票（最后一个交易日MACD趋势向上）")
            # 即使没有向上趋势的股票，也创建一个空的缓存文件（可选）
            # 如果需要，可以取消下面的注释
            # save_up_trend_stocks([], cache_file)
        
        # 计算汇总的趋势判断准确率统计
        if all_accuracy_stats:
            total_signals_sum = sum(s.get("total_signals", 0) for s in all_accuracy_stats)
            correct_signals_sum = sum(s.get("correct_signals", 0) for s in all_accuracy_stats)
            up_signals_sum = sum(s.get("up_signals", 0) for s in all_accuracy_stats)
            up_close_correct_sum = sum(s.get("up_close_correct", 0) for s in all_accuracy_stats)
            down_signals_sum = sum(s.get("down_signals", 0) for s in all_accuracy_stats)
            down_close_correct_sum = sum(s.get("down_close_correct", 0) for s in all_accuracy_stats)
            
            overall_accuracy = (correct_signals_sum / total_signals_sum * 100) if total_signals_sum > 0 else 0.0
            up_close_accuracy = (up_close_correct_sum / up_signals_sum * 100) if up_signals_sum > 0 else 0.0
            down_close_accuracy = (down_close_correct_sum / down_signals_sum * 100) if down_signals_sum > 0 else 0.0
        
        # 输出统计信息
        elapsed_time = time.time() - start_time
        logger.info("=" * 80)
        logger.info("分析完成")
        logger.info(f"总股票数: {len(filtered_stocks)}")
        logger.info(f"成功分析: {total_success}")
        logger.info(f"失败: {total_failed}")
        logger.info(f"向上趋势（仅收盘价）股票数: {len(up_trend_stocks)} (预判下周一收盘价继续向上)")
        logger.info(f"总耗时: {elapsed_time:.1f}秒")
        logger.info(f"平均速度: {len(filtered_stocks) / elapsed_time:.2f} 只/秒")
        logger.info(f"缓存文件: {cache_file}")
        
        # 输出汇总的趋势判断准确率统计
        if all_accuracy_stats:
            logger.info("")
            logger.info("=" * 80)
            logger.info("趋势判断准确率统计汇总（所有股票）:")
            logger.info(f"  总信号数: {total_signals_sum}")
            logger.info(f"  正确判断数: {correct_signals_sum}")
            logger.info(f"  总体准确率: {overall_accuracy:.2f}%")
            logger.info("")
            logger.info(f"  向上趋势信号: {up_signals_sum} 次")
            logger.info(f"  向上趋势（仅收盘价）正确: {up_close_correct_sum} 次")
            logger.info(f"  向上趋势（仅收盘价）准确率: {up_close_accuracy:.2f}%")
            logger.info("")
            logger.info(f"  向下趋势信号: {down_signals_sum} 次")
            logger.info(f"  向下趋势（仅收盘价）正确: {down_close_correct_sum} 次")
            logger.info(f"  向下趋势（仅收盘价）准确率: {down_close_accuracy:.2f}%")
            logger.info("")
            logger.info("  判断规则：")
            logger.info("    - 趋势向上：MACD柱大于前一日，预判次日收盘价高于当日")
            logger.info("    - 趋势向下：MACD柱小于前一日，预判次日收盘价低于当日")
            logger.info("=" * 80)
        
        logger.info("=" * 80)
        
    except KeyboardInterrupt:
        logger.info("用户中断，退出")
        sys.exit(1)
    except Exception as e:
        logger.error(f"执行失败: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

