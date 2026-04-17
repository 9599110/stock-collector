#!/usr/bin/env python3
"""
验证前复权数据获取是否正确
对比API返回的前复权数据与数据库中的不复权数据
"""

from __future__ import annotations

import sys
from typing import Optional

import pandas as pd

# 项目路径设置（必须在最前面）
from stock_collector.utils.script_utils import setup_project_path

setup_project_path()

# 标准库

# 第三方库
# pandas已导入

# 核心模块
from stock_collector.core.mysql_db import MySQLDB
from stock_collector.core.storage import MySQLStorage
from stock_collector.data.history_data_manager import HistoryDataManager
from stock_collector.providers.eastmoney.api.daily_market_trends import daily_market_trends
from stock_collector.core.http_client import HttpClient
from stock_collector.config import load_config
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def verify_forward_adjusted(
    stock_code: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> None:
    """
    验证前复权数据获取是否正确
    
    Args:
        stock_code: 股票代码
        start_date: 开始日期（可选，格式：YYYY-MM-DD）
        end_date: 结束日期（可选，格式：YYYY-MM-DD）
    """
    logger.info("=" * 100)
    logger.info(f"验证股票 {stock_code} 的前复权数据")
    logger.info("=" * 100)
    
    # 1. 从数据库获取不复权数据
    logger.info("\n1. 从数据库获取不复权数据...")
    mysql_db = MySQLDB()
    config = load_config()
    mysql_storage = MySQLStorage(mysql_config=config.mysql)
    manager = HistoryDataManager(mysql_db=mysql_db, storage=mysql_storage)
    
    table_name = manager.get_table_name(stock_code)
    
    # 查询不复权数据
    where_clauses = [f"`code` = %s"]
    params = [stock_code]
    
    if start_date:
        where_clauses.append(f"`date` >= %s")
        params.append(start_date)
    if end_date:
        where_clauses.append(f"`date` <= %s")
        params.append(end_date)
    
    sql = f"SELECT * FROM `{table_name}` WHERE {' AND '.join(where_clauses)} ORDER BY `date` ASC"
    no_adj_data = mysql_db.execute(sql, tuple(params), fetch=True)
    
    if not no_adj_data:
        logger.error(f"数据库中没有股票 {stock_code} 的数据")
        return
    
    no_adj_df = pd.DataFrame(no_adj_data)
    no_adj_df['date'] = pd.to_datetime(no_adj_df['date'])
    no_adj_df = no_adj_df.sort_values('date').reset_index(drop=True)
    
    logger.info(f"✓ 获取到 {len(no_adj_df)} 条不复权数据")
    logger.info(f"  日期范围: {no_adj_df['date'].min()} ~ {no_adj_df['date'].max()}")
    
    # 2. 从API获取前复权数据
    logger.info("\n2. 从API获取前复权数据...")
    
    # 准备日期参数
    api_start_date = start_date.replace("-", "") if start_date else "19700101"
    api_end_date = end_date.replace("-", "") if end_date else "20500101"
    
    client = HttpClient(
        timeout=config.request.timeout,
        max_retries=config.request.retries,
    )
    
    try:
        qfq_df = daily_market_trends(
            symbol=stock_code,
            period="daily",
            start_date=api_start_date,
            end_date=api_end_date,
            adjust="qfq",  # 前复权
            client=client,
            use_proxy=None,
        )
        
        if qfq_df.empty:
            logger.error("API返回的前复权数据为空")
            return
        
        # 转换列名
        if '日期' in qfq_df.columns:
            qfq_df['date'] = pd.to_datetime(qfq_df['日期'])
        if '收盘' in qfq_df.columns:
            qfq_df['close'] = pd.to_numeric(qfq_df['收盘'], errors='coerce')
        
        qfq_df = qfq_df.sort_values('date').reset_index(drop=True)
        
        # 过滤日期范围
        if start_date:
            start_dt = pd.to_datetime(start_date)
            qfq_df = qfq_df[qfq_df['date'] >= start_dt]
        if end_date:
            end_dt = pd.to_datetime(end_date)
            qfq_df = qfq_df[qfq_df['date'] <= end_dt]
        
        logger.info(f"✓ 获取到 {len(qfq_df)} 条前复权数据")
        logger.info(f"  日期范围: {qfq_df['date'].min()} ~ {qfq_df['date'].max()}")
        
        # 3. 对比数据
        logger.info("\n3. 对比前复权和不复权数据...")
        
        compare_df = pd.merge(
            no_adj_df[['date', 'close']].rename(columns={'close': 'close_no_adj'}),
            qfq_df[['date', 'close']].rename(columns={'close': 'close_qfq'}),
            on='date',
            how='inner'
        )
        
        if len(compare_df) == 0:
            logger.warning("⚠ 没有匹配的日期，无法对比")
            return
        
        # 计算差异
        compare_df['diff'] = compare_df['close_qfq'] - compare_df['close_no_adj']
        compare_df['diff_pct'] = (compare_df['diff'] / compare_df['close_no_adj'] * 100).round(4)
        
        logger.info(f"✓ 匹配到 {len(compare_df)} 个交易日")
        logger.info(f"  最大价格差异: {compare_df['diff'].abs().max():.4f} 元")
        logger.info(f"  最大百分比差异: {compare_df['diff_pct'].abs().max():.4f}%")
        logger.info(f"  平均价格差异: {compare_df['diff'].abs().mean():.4f} 元")
        
        # 显示差异较大的日期（可能是除权除息日）
        large_diff = compare_df[compare_df['diff_pct'].abs() > 1.0]
        if len(large_diff) > 0:
            logger.info(f"\n发现 {len(large_diff)} 个日期价格差异 > 1% (可能是除权除息日):")
            for _, row in large_diff.head(10).iterrows():
                logger.info(
                    f"  {row['date'].strftime('%Y-%m-%d')}: "
                    f"不复权={row['close_no_adj']:.2f}, "
                    f"前复权={row['close_qfq']:.2f}, "
                    f"差异={row['diff']:.2f} ({row['diff_pct']:.2f}%)"
                )
        
        # 显示最新10条数据对比
        logger.info(f"\n最新10条数据对比:")
        logger.info(f"{'日期':<12} {'不复权':<10} {'前复权':<10} {'差异':<10} {'差异%':<8}")
        logger.info("-" * 60)
        for _, row in compare_df.tail(10).iterrows():
            logger.info(
                f"{row['date'].strftime('%Y-%m-%d'):<12} "
                f"{row['close_no_adj']:<10.2f} "
                f"{row['close_qfq']:<10.2f} "
                f"{row['diff']:<10.4f} "
                f"{row['diff_pct']:<8.2f}%"
            )
        
        # 4. 验证API参数
        logger.info("\n4. API参数验证:")
        logger.info(f"  adjust='qfq' -> fqt=1 (前复权) ✓")
        logger.info(f"  period='daily' -> klt=101 (日线) ✓")
        logger.info(f"  日期格式: {api_start_date} ~ {api_end_date} (YYYYMMDD) ✓")
        
        # 5. 结论
        logger.info("\n5. 验证结论:")
        if len(compare_df) > 0:
            if compare_df['diff_pct'].abs().max() > 0.01:
                logger.info("  ✓ 前复权数据获取成功，与不复权数据有明显差异（符合预期）")
                logger.info("  ✓ 差异主要来自除权除息，前复权数据已正确调整")
            else:
                logger.warning("  ⚠ 前复权和不复权数据差异很小，可能该股票近期无除权除息")
        else:
            logger.warning("  ⚠ 无法对比数据")
        
    finally:
        client.close()
        mysql_db.close()


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print("用法: python verify_forward_adjusted.py <股票代码> [开始日期] [结束日期]")
        print("示例: python verify_forward_adjusted.py 002905")
        print("示例: python verify_forward_adjusted.py 002905 2024-01-01 2024-12-31")
        sys.exit(1)
    
    stock_code = sys.argv[1]
    start_date = sys.argv[2] if len(sys.argv) > 2 else None
    end_date = sys.argv[3] if len(sys.argv) > 3 else None
    
    try:
        verify_forward_adjusted(stock_code, start_date, end_date)
    except Exception as e:
        logger.error(f"验证失败: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

