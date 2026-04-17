#!/usr/bin/env python3
"""
从 stock_code 表读取股票代码并分析一定时期内股价涨幅统计脚本.

此脚本用于分析指定时期内所有股票的涨幅情况：
1. 从 stock_code 表读取股票代码，筛选出上证、深证、创业板股票
2. 使用异步任务并发执行，对每个股票查询周期内的日K线数据
3. 分析周期内股票从最低点到最高点涨幅（最低点时间要在最高点时间前）
4. 输出统计结果到缓存文件

输出格式：股票ID,股票名称,当前价,涨跌幅,平均涨跌幅

使用方式：
    python scripts/tools/analyze_stock_price_gain_from_stock_list.py --start 20240924 --end 20260118
"""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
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

logger = get_logger(__name__)


def parse_date(date_str: str) -> str:
    """
    解析日期字符串，转换为 YYYY-MM-DD 格式.
    
    Args:
        date_str: 日期字符串，格式为 YYYYMMDD
        
    Returns:
        YYYY-MM-DD 格式的日期字符串
        
    Raises:
        ValueError: 日期格式不正确
    """
    if len(date_str) != 8 or not date_str.isdigit():
        raise ValueError(f"日期格式错误: {date_str}，请使用 YYYYMMDD 格式")
    
    try:
        date_obj = datetime.strptime(date_str, "%Y%m%d")
        return date_obj.strftime("%Y-%m-%d")
    except ValueError as e:
        raise ValueError(f"日期格式错误: {date_str}，请使用 YYYYMMDD 格式") from e


def filter_stock_codes(stocks: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    筛选出上证、深证、创业板股票.
    
    筛选规则：
    - 上证：60开头（6位数字，前两位是60）
    - 深证：00开头（6位数字，前两位是00）
    - 创业板：300开头（6位数字，前三位是300）
    
    Args:
        stocks: 股票信息列表，每个元素包含 code (代码), name (名称), jys (交易所)
    
    Returns:
        筛选后的股票信息列表，每个元素包含 code, name
    """
    filtered = []
    for stock in stocks:
        code = stock.get("code", "").strip()
        
        # 确保是6位数字
        if not code or len(code) != 6 or not code.isdigit():
            continue
        
        # 筛选：60开头（上证）、00开头（深证）、300开头（创业板）
        if code.startswith("60") or code.startswith("00") or code.startswith("300"):
            filtered.append(
                {
                    "code": code,
                    "name": stock.get("name", "未知") or "未知",
                }
            )
    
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


def get_kline_data_from_market_overview(
    mysql_db: MySQLDB,
    stock_code: str,
    start_date: str,
    end_date: str,
) -> List[Dict]:
    """
    从 market_overview 表读取周期内的股票日K线数据.
    
    Args:
        mysql_db: MySQLDB 实例
        stock_code: 股票代码
        start_date: 起始日期（YYYY-MM-DD 格式）
        end_date: 结束日期（YYYY-MM-DD 格式）
    
    Returns:
        日K线数据列表，每个元素包含 date, code, name, new_price, high_price, low_price, change_rate
    """
    try:
        sql = """
            SELECT 
                date,
                code,
                name,
                new_price,
                high_price,
                low_price,
                change_rate
            FROM market_overview
            WHERE code = %s
                AND date >= %s
                AND date <= %s
            ORDER BY date ASC
        """
        
        result = mysql_db.execute(sql, (stock_code, start_date, end_date), fetch=True)
        
        if not result:
            return []
        
        return result
    
    except Exception as e:
        logger.debug(f"查询股票 {stock_code} 的K线数据失败: {str(e)}")
        return []


def analyze_stock_price_gain(
    mysql_db: MySQLDB,
    stock_code: str,
    stock_name: str,
    start_date: str,
    end_date: str,
) -> Optional[Dict]:
    """
    分析单只股票在指定时期内从最低点到最高点的涨幅.
    
    Args:
        mysql_db: MySQLDB 实例
        stock_code: 股票代码
        stock_name: 股票名称
        start_date: 起始日期（YYYY-MM-DD 格式）
        end_date: 结束日期（YYYY-MM-DD 格式）
    
    Returns:
        包含分析结果的字典，如果失败则返回 None
        格式：{
            "code": 股票代码,
            "name": 股票名称,
            "current_price": 当前价（周期结束时的价格）,
            "gain_rate": 涨跌幅（最低点到最高点的涨幅百分比）,
            "avg_change_rate": 平均涨跌幅（周期内每日涨跌幅的平均值）
        }
    """
    try:
        # 查询周期内的日K线数据
        kline_data = get_kline_data_from_market_overview(
            mysql_db=mysql_db,
            stock_code=stock_code,
            start_date=start_date,
            end_date=end_date,
        )
        
        if not kline_data or len(kline_data) < 2:
            logger.debug(f"股票 {stock_code} ({stock_name}) 在周期内数据不足")
            return None
        
        # 转换为DataFrame便于分析
        df = pd.DataFrame(kline_data)
        
        # 确保日期列是日期类型
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date').reset_index(drop=True)
        
        # 获取当前价（周期结束时的最新价）
        current_price = None
        if len(df) > 0:
            last_row = df.iloc[-1]
            current_price = last_row.get('new_price')
            if current_price is None or pd.isna(current_price):
                current_price = None
            else:
                # 确保转换为 float（处理 decimal.Decimal 类型）
                try:
                    current_price = float(current_price)
                except (ValueError, TypeError):
                    current_price = None
        
        if current_price is None or current_price <= 0:
            logger.debug(f"股票 {stock_code} ({stock_name}) 当前价无效")
            return None
        
        # 找到最低点和最高点（最低点时间要在最高点时间前）
        # 使用收盘价（new_price）计算涨幅，更符合实际交易场景
        # 遍历所有可能的（最低点，最高点）组合，找到涨幅最大的组合
        best_min_price = None
        best_min_date = None
        best_max_price = None
        best_max_date = None
        best_gain_rate = None
        
        # 遍历所有日期，对于每个可能的"最低点"（收盘价），在其后找"最高点"（收盘价）
        for i in range(len(df)):
            row_i = df.iloc[i]
            close_price_i = row_i.get('new_price')
            if close_price_i is None or pd.isna(close_price_i):
                continue
            
            # 确保转换为 float（处理 decimal.Decimal 类型）
            try:
                close_price_i = float(close_price_i)
            except (ValueError, TypeError):
                continue
            
            if close_price_i <= 0:
                continue
            
            # 在i之后找最高点（收盘价）
            for j in range(i + 1, len(df)):
                row_j = df.iloc[j]
                close_price_j = row_j.get('new_price')
                if close_price_j is None or pd.isna(close_price_j):
                    continue
                
                # 确保转换为 float（处理 decimal.Decimal 类型）
                try:
                    close_price_j = float(close_price_j)
                except (ValueError, TypeError):
                    continue
                
                if close_price_j <= 0:
                    continue
                
                # 计算涨幅：从最低收盘价到最高收盘价的涨幅
                gain_rate = ((close_price_j - close_price_i) / close_price_i) * 100.0
                
                # 如果这是更好的组合（涨幅更大），记录下来
                if best_gain_rate is None or gain_rate > best_gain_rate:
                    best_min_price = close_price_i
                    best_min_date = row_i['date']
                    best_max_price = close_price_j
                    best_max_date = row_j['date']
                    best_gain_rate = gain_rate
        
        min_price = best_min_price
        min_date = best_min_date
        max_price = best_max_price
        max_date = best_max_date
        
        # 使用已计算的最佳涨幅
        if best_gain_rate is None:
            logger.debug(f"股票 {stock_code} ({stock_name}) 无法计算涨幅（无法找到有效的低点-高点组合）")
            return None
        
        gain_rate = best_gain_rate
        
        # 计算平均涨跌幅（周期内每日涨跌幅的平均值）
        avg_change_rate = None
        change_rates = []
        for _, row in df.iterrows():
            change_rate = row.get('change_rate')
            if change_rate is not None and not pd.isna(change_rate):
                # 确保转换为 float（处理 decimal.Decimal 类型）
                try:
                    change_rate = float(change_rate)
                    change_rates.append(change_rate)
                except (ValueError, TypeError):
                    continue
        
        if change_rates:
            avg_change_rate = sum(change_rates) / len(change_rates)
        else:
            avg_change_rate = 0.0
        
        result = {
            "code": stock_code,
            "name": stock_name,
            "current_price": round(float(current_price), 4),
            "gain_rate": round(float(gain_rate), 2),
            "avg_change_rate": round(float(avg_change_rate), 4),
            "min_price": round(float(min_price), 4) if min_price else None,
            "max_price": round(float(max_price), 4) if max_price else None,
            "min_date": min_date.strftime("%Y-%m-%d") if min_date else None,
            "max_date": max_date.strftime("%Y-%m-%d") if max_date else None,
        }
        
        return result
    
    except Exception as e:
        logger.warning(f"分析股票 {stock_code} ({stock_name}) 失败: {str(e)}")
        return None


def analyze_stock_task(
    mysql_db: MySQLDB,
    stock_code: str,
    stock_name: str,
    start_date: str,
    end_date: str,
) -> Tuple[str, Optional[Dict], Optional[Exception]]:
    """
    分析单只股票的任务函数（用于异步执行）.
    
    Args:
        mysql_db: MySQLDB 实例
        stock_code: 股票代码
        stock_name: 股票名称
        start_date: 起始日期
        end_date: 结束日期
    
    Returns:
        (stock_code, result_dict, error) 元组
    """
    try:
        result = analyze_stock_price_gain(
            mysql_db=mysql_db,
            stock_code=stock_code,
            stock_name=stock_name,
            start_date=start_date,
            end_date=end_date,
        )
        return stock_code, result, None
    except Exception as e:
        return stock_code, None, e


def save_results_to_cache(
    results: List[Dict],
    cache_file: Path,
) -> None:
    """
    保存结果到缓存文件.
    
    输出格式：股票ID,股票名称,当前价,涨跌幅,平均涨跌幅
    
    Args:
        results: 结果列表
        cache_file: 缓存文件路径
    """
    try:
        # 确保目录存在
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        
        # 写入文件，每行一条记录
        with open(cache_file, 'w', encoding='utf-8') as f:
            for result in results:
                line = (
                    f"{result['code']},"
                    f"{result['name']},"
                    f"{result['current_price']},"
                    f"{result['gain_rate']},"
                    f"{result['avg_change_rate']}"
                )
                f.write(line + '\n')
        
        logger.info(f"已保存 {len(results)} 条结果到缓存文件: {cache_file}")
    
    except Exception as e:
        logger.error(f"保存缓存文件失败: {str(e)}", exc_info=True)
        raise


def main():
    """主函数."""
    parser = argparse.ArgumentParser(
        description="从 stock_code 表读取股票代码并分析一定时期内股价涨幅统计"
    )
    parser.add_argument(
        "--start",
        type=str,
        required=True,
        help="起始日期，格式：YYYYMMDD，例如：20240924",
    )
    parser.add_argument(
        "--end",
        type=str,
        required=True,
        help="结束日期，格式：YYYYMMDD，例如：20260118",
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
        default="cache/stock_price_gain/price_gain_results.csv",
        help="缓存文件路径，默认 cache/stock_price_gain/price_gain_results.csv",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="限制分析的股票数量（测试用），默认None表示分析所有",
    )
    
    args = parser.parse_args()
    
    mysql_db = None
    
    try:
        # 解析日期
        start_date = parse_date(args.start)
        end_date = parse_date(args.end)
        
        logger.info("=" * 80)
        logger.info("股价涨幅统计分析")
        logger.info("=" * 80)
        logger.info(f"起始日期: {start_date}")
        logger.info(f"结束日期: {end_date}")
        logger.info(f"并发数: {args.concurrency}")
        logger.info("=" * 80)
        
        # 初始化数据库连接池
        logger.info("初始化数据库连接池...")
        mysql_db = MySQLDB()
        logger.info("✓ MySQL 连接成功，连接池已初始化")
        
        # 打印连接池统计信息
        pool_stats = mysql_db.get_pool_stats()
        if pool_stats:
            logger.info(f"连接池统计: {pool_stats}")
        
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
        logger.info("=" * 80)
        
        # 使用线程池并发处理
        results: List[Dict] = []
        total_analyzed = 0
        total_success = 0
        total_failed = 0
        
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
            # 提交所有任务
            future_to_stock = {
                executor.submit(
                    analyze_stock_task,
                    mysql_db,
                    stock["code"],
                    stock["name"],
                    start_date,
                    end_date,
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
                        results.append(result)
                        
                        logger.info(
                            f"✓ [{total_analyzed}/{len(filtered_stocks)}] "
                            f"{stock_code} ({stock_name}): "
                            f"当前价={result['current_price']:.4f}, "
                            f"涨跌幅={result['gain_rate']:.2f}%, "
                            f"平均涨跌幅={result['avg_change_rate']:.4f}%"
                        )
                        if result.get('min_date') and result.get('max_date'):
                            logger.debug(
                                f"  最低点: {result['min_date']} {result['min_price']:.4f}, "
                                f"最高点: {result['max_date']} {result['max_price']:.4f}"
                            )
                    else:
                        total_failed += 1
                        if error:
                            logger.warning(
                                f"✗ [{total_analyzed}/{len(filtered_stocks)}] "
                                f"{stock_code} ({stock_name}): 分析失败 - {str(error)}"
                            )
                        else:
                            logger.warning(
                                f"✗ [{total_analyzed}/{len(filtered_stocks)}] "
                                f"{stock_code} ({stock_name}): 分析失败（无结果）"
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
                        f"耗时: {elapsed_time:.1f}秒"
                    )
        
        # 保存结果到缓存文件
        if results:
            # 确保路径是相对于项目根目录的绝对路径
            cache_file_path = Path(args.cache_file)
            if not cache_file_path.is_absolute():
                from stock_collector.config import PROJECT_ROOT
                cache_file = PROJECT_ROOT / cache_file_path
            else:
                cache_file = cache_file_path
            
            save_results_to_cache(results, cache_file)
        else:
            logger.warning("未找到任何有效结果，不保存缓存文件")
        
        # 输出统计信息
        elapsed_time = time.time() - start_time
        logger.info("")
        logger.info("=" * 80)
        logger.info("分析完成")
        logger.info(f"总股票数: {len(filtered_stocks)}")
        logger.info(f"成功分析: {total_success}")
        logger.info(f"失败: {total_failed}")
        logger.info(f"有效结果: {len(results)}")
        logger.info(f"总耗时: {elapsed_time:.1f}秒")
        if len(filtered_stocks) > 0:
            logger.info(f"平均速度: {len(filtered_stocks) / elapsed_time:.2f} 只/秒")
        if results:
            logger.info(f"缓存文件: {cache_file}")
        logger.info("=" * 80)
        
    except KeyboardInterrupt:
        logger.info("用户中断，退出")
        sys.exit(1)
    except Exception as e:
        logger.error(f"执行失败: {str(e)}", exc_info=True)
        sys.exit(1)
    finally:
        # 关闭数据库连接池
        if mysql_db:
            mysql_db.close()
            logger.info("数据库连接池已关闭")


if __name__ == "__main__":
    main()

