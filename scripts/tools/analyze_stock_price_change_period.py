#!/usr/bin/env python3
"""
分析一定时期内股价涨幅统计脚本.

此脚本用于分析指定时期内所有股票的涨幅情况，包括：
1. 读取 stock_code 表中的所有股票代码
2. 查询每只股票在指定时期开始和结束的收盘价
3. 计算涨幅百分比
4. 统计涨幅分布情况
5. 输出统计结果和排名

使用方式：
    python scripts/tools/analyze_stock_price_change_period.py --start 20240924 --end 20260118
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from typing import Dict, List, Optional

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

# 标准库
# 第三方库
# （此脚本不需要第三方库）

# 核心模块
from stock_collector.core.mysql_db import MySQLDB
from stock_collector.data.history_data_manager import HistoryDataManager
from stock_collector.core.storage import MySQLStorage
from stock_collector.config import load_config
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


def get_stock_codes(mysql_db: MySQLDB, limit: Optional[int] = None) -> List[Dict[str, str]]:
    """
    从 stock_code 表读取股票代码列表.
    
    Args:
        mysql_db: MySQLDB 实例
        limit: 限制返回的股票数量，None 表示返回所有
        
    Returns:
        股票信息列表，每个元素包含 code (代码), name (名称), jys (交易所)
    """
    try:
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


def get_price_on_date(
    manager: HistoryDataManager,
    stock_code: str,
    target_date: str,
) -> Optional[float]:
    """
    获取指定日期股票的收盘价.
    
    如果指定日期没有数据，会查找最近的交易日数据（向前查找）。
    
    Args:
        manager: HistoryDataManager 实例
        stock_code: 股票代码
        target_date: 目标日期（YYYY-MM-DD 格式）
        
    Returns:
        收盘价，如果找不到数据则返回 None
    """
    try:
        # 先尝试查询指定日期当天的数据
        data = manager.query(
            code=stock_code,
            start_date=target_date,
            end_date=target_date,
        )
        
        if data and len(data) > 0:
            # 找到当天数据，返回收盘价
            close_price = data[0].get("close")
            if close_price is not None:
                return float(close_price)
        
        # 如果当天没有数据，查找最近的交易日（向前查找）
        # 查询目标日期之前的数据，按日期倒序排列，限制1条
        data_before = manager.query(
            code=stock_code,
            end_date=target_date,
            order_by="date DESC",
            limit=1,
        )
        
        if data_before and len(data_before) > 0:
            close_price = data_before[0].get("close")
            if close_price is not None:
                return float(close_price)
        
        return None
    
    except Exception as e:
        logger.debug(f"获取股票 {stock_code} 在 {target_date} 的价格失败: {str(e)}")
        return None


def calculate_change_percentage(
    start_price: float,
    end_price: float,
) -> float:
    """
    计算涨幅百分比.
    
    Args:
        start_price: 起始价格
        end_price: 结束价格
        
    Returns:
        涨幅百分比（正数表示上涨，负数表示下跌）
    """
    if start_price is None or end_price is None or start_price == 0:
        return None
    
    return ((end_price - start_price) / start_price) * 100.0


def analyze_stock_price_change(
    manager: HistoryDataManager,
    stock_code: str,
    stock_name: str,
    start_date: str,
    end_date: str,
) -> Optional[Dict]:
    """
    分析单只股票在指定时期内的涨幅.
    
    Args:
        manager: HistoryDataManager 实例
        stock_code: 股票代码
        stock_name: 股票名称
        start_date: 起始日期（YYYY-MM-DD 格式）
        end_date: 结束日期（YYYY-MM-DD 格式）
        
    Returns:
        包含分析结果的字典，如果失败则返回 None
    """
    try:
        # 获取起始日期收盘价
        start_price = get_price_on_date(manager, stock_code, start_date)
        if start_price is None:
            logger.debug(f"股票 {stock_code} ({stock_name}) 在 {start_date} 没有价格数据")
            return None
        
        # 获取结束日期收盘价
        end_price = get_price_on_date(manager, stock_code, end_date)
        if end_price is None:
            logger.debug(f"股票 {stock_code} ({stock_name}) 在 {end_date} 没有价格数据")
            return None
        
        # 计算涨幅
        change_pct = calculate_change_percentage(start_price, end_price)
        
        result = {
            "code": stock_code,
            "name": stock_name,
            "start_date": start_date,
            "end_date": end_date,
            "start_price": round(start_price, 4),
            "end_price": round(end_price, 4),
            "change_pct": round(change_pct, 2) if change_pct is not None else None,
        }
        
        return result
    
    except Exception as e:
        logger.warning(f"分析股票 {stock_code} ({stock_name}) 失败: {str(e)}")
        return None


def calculate_statistics_by_ranges(results: List[Dict]) -> Dict[str, int]:
    """
    按区间统计涨幅分布.
    
    Args:
        results: 结果列表
        
    Returns:
        包含各区间统计的字典
    """
    valid_results = [r for r in results if r.get("change_pct") is not None]
    
    # 定义区间
    ranges = {
        "<-50%": 0,      # 下跌超过50%
        "-50% to -30%": 0,  # 下跌30%-50%
        "-30% to -20%": 0,  # 下跌20%-30%
        "-20% to -10%": 0,  # 下跌10%-20%
        "-10% to 0%": 0,    # 下跌0%-10%
        "0% to 10%": 0,     # 上涨0%-10%
        "10% to 20%": 0,    # 上涨10%-20%
        "20% to 30%": 0,    # 上涨20%-30%
        "30% to 50%": 0,    # 上涨30%-50%
        "50% to 100%": 0,   # 上涨50%-100%
        ">100%": 0,         # 上涨超过100%
    }
    
    for r in valid_results:
        change_pct = r.get("change_pct")
        if change_pct < -50:
            ranges["<-50%"] += 1
        elif change_pct < -30:
            ranges["-50% to -30%"] += 1
        elif change_pct < -20:
            ranges["-30% to -20%"] += 1
        elif change_pct < -10:
            ranges["-20% to -10%"] += 1
        elif change_pct < 0:
            ranges["-10% to 0%"] += 1
        elif change_pct < 10:
            ranges["0% to 10%"] += 1
        elif change_pct < 20:
            ranges["10% to 20%"] += 1
        elif change_pct < 30:
            ranges["20% to 30%"] += 1
        elif change_pct < 50:
            ranges["30% to 50%"] += 1
        elif change_pct < 100:
            ranges["50% to 100%"] += 1
        else:
            ranges[">100%"] += 1
    
    return ranges


def main():
    """主函数."""
    parser = argparse.ArgumentParser(
        description="分析一定时期内股价涨幅统计"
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
        "--limit",
        type=int,
        default=None,
        help="限制分析的股票数量（测试用），默认None表示分析所有",
    )
    
    args = parser.parse_args()
    
    try:
        # 解析日期
        start_date = parse_date(args.start)
        end_date = parse_date(args.end)
        
        logger.info("=" * 80)
        logger.info("股价涨幅统计分析")
        logger.info("=" * 80)
        logger.info(f"起始日期: {start_date}")
        logger.info(f"结束日期: {end_date}")
        logger.info("=" * 80)
        
        # 初始化数据库连接池
        mysql_db = None
        logger.info("初始化数据库连接池...")
        mysql_db = MySQLDB()
        logger.info("✓ MySQL 连接成功，连接池已初始化")
        
        # 创建 HistoryDataManager（复用数据库连接）
        config = load_config()
        mysql_storage = MySQLStorage(mysql_config=config.mysql)
        history_manager = HistoryDataManager(mysql_db=mysql_db, storage=mysql_storage)
        logger.info("✓ HistoryDataManager 已创建")
        
        # 打印连接池统计信息
        pool_stats = mysql_db.get_pool_stats()
        if pool_stats:
            logger.info(f"连接池统计: {pool_stats}")
        
        # 从 stock_code 表读取股票代码
        stocks = get_stock_codes(mysql_db, limit=args.limit)
        
        if not stocks:
            logger.error("未找到任何股票代码，退出")
            sys.exit(1)
        
        logger.info(f"共 {len(stocks)} 只股票需要分析")
        logger.info("=" * 80)
        
        # 分析每只股票的涨幅
        results: List[Dict] = []
        success_count = 0
        failed_count = 0
        
        for idx, stock in enumerate(stocks, 1):
            stock_code = stock["code"]
            stock_name = stock["name"]
            
            logger.debug(f"[{idx}/{len(stocks)}] 分析股票 {stock_code} ({stock_name})...")
            
            result = analyze_stock_price_change(
                manager=history_manager,
                stock_code=stock_code,
                stock_name=stock_name,
                start_date=start_date,
                end_date=end_date,
            )
            
            if result:
                results.append(result)
                success_count += 1
                change_pct = result.get("change_pct")
                if change_pct is not None:
                    logger.info(
                        f"[{idx}/{len(stocks)}] ✓ {stock_code} ({stock_name}): "
                        f"{start_date} {result['start_price']:.4f} -> "
                        f"{end_date} {result['end_price']:.4f}, "
                        f"涨幅: {change_pct:+.2f}%"
                    )
                else:
                    logger.warning(
                        f"[{idx}/{len(stocks)}] ✗ {stock_code} ({stock_name}): "
                        f"无法计算涨幅"
                    )
                    failed_count += 1
            else:
                failed_count += 1
                logger.warning(
                    f"[{idx}/{len(stocks)}] ✗ {stock_code} ({stock_name}): 分析失败"
                )
            
            # 每处理10只股票输出一次进度
            if idx % 10 == 0:
                logger.info(
                    f"进度: {idx}/{len(stocks)} ({idx/len(stocks)*100:.1f}%), "
                    f"成功: {success_count}, 失败: {failed_count}"
                )
        
        # 统计涨幅分布
        ranges = calculate_statistics_by_ranges(results)
        
        # 按涨幅排序
        valid_results = [r for r in results if r.get("change_pct") is not None]
        valid_results.sort(key=lambda x: x.get("change_pct", 0))
        
        # 输出统计结果
        logger.info("")
        logger.info("=" * 80)
        logger.info("统计分析结果")
        logger.info("=" * 80)
        logger.info(f"总股票数: {len(stocks)}")
        logger.info(f"成功分析: {success_count}")
        logger.info(f"失败: {failed_count}")
        logger.info(f"有效数据: {len(valid_results)}")
        logger.info("")
        logger.info("涨幅区间分布:")
        logger.info(f"  <-50%:        {ranges['<-50%']:4d} 只")
        logger.info(f"  -50% to -30%: {ranges['-50% to -30%']:4d} 只")
        logger.info(f"  -30% to -20%: {ranges['-30% to -20%']:4d} 只")
        logger.info(f"  -20% to -10%: {ranges['-20% to -10%']:4d} 只")
        logger.info(f"  -10% to 0%:   {ranges['-10% to 0%']:4d} 只")
        logger.info(f"  0% to 10%:    {ranges['0% to 10%']:4d} 只")
        logger.info(f"  10% to 20%:   {ranges['10% to 20%']:4d} 只")
        logger.info(f"  20% to 30%:   {ranges['20% to 30%']:4d} 只")
        logger.info(f"  30% to 50%:   {ranges['30% to 50%']:4d} 只")
        logger.info(f"  50% to 100%:  {ranges['50% to 100%']:4d} 只")
        logger.info(f"  >100%:        {ranges['>100%']:4d} 只")
        logger.info("")
        
        # 输出涨幅排名
        if valid_results:
            logger.info("=" * 80)
            logger.info("涨幅排名（涨幅从低到高）")
            logger.info("=" * 80)
            logger.info(f"前10名（跌幅最大）:")
            for i, result in enumerate(valid_results[:10], 1):
                change_pct = result.get("change_pct", 0)
                logger.info(
                    f"  {i:2d}. {result['code']:6s} {result['name']:10s} "
                    f"{change_pct:7.2f}% "
                    f"({result['start_price']:.4f} -> {result['end_price']:.4f})"
                )
            
            logger.info("")
            logger.info(f"后10名（涨幅最大）:")
            for i, result in enumerate(valid_results[-10:][::-1], 1):
                change_pct = result.get("change_pct", 0)
                logger.info(
                    f"  {i:2d}. {result['code']:6s} {result['name']:10s} "
                    f"{change_pct:7.2f}% "
                    f"({result['start_price']:.4f} -> {result['end_price']:.4f})"
                )
        
        logger.info("")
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

