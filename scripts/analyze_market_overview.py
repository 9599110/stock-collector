#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票交易行情采集与分析工具

使用 today_market_overview.py 中的 fetch_today_market_overview_page 函数采集当前股票交易行情信息，
并对采集的数据进行多维度分析，包括：
- 市场整体情况分析
- 涨跌幅分布分析
- 成交量分析
- 涨速分析
- 行业分析
- 重点关注股票筛选

注意：本脚本仅用于数据分析和展示，采集的数据不会保存到数据库。

使用方法:
    python scripts/analyze_market_overview.py [选项]

示例:
    # 采集并分析所有股票
    python scripts/analyze_market_overview.py

    # 只分析涨幅前100的股票
    python scripts/analyze_market_overview.py --top 100 --sort-field f3

    # 按涨速排序，分析涨速最快的股票
    python scripts/analyze_market_overview.py --sort-field f22 --order 1 --top 50
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Optional

import pandas as pd

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from stock_collector.core.http_client import HttpClient
from stock_collector.core.table_meta import TABLE_TODAY_MARKET_OVERVIEW
from stock_collector.providers.eastmoney import (
    fetch_today_market_overview_page,
)
from stock_collector.utils.Logger import get_logger
from stock_collector.utils.interval import Interval

logger = get_logger(__name__)

# 字段映射：API字段 -> 统一字段名（仅用于分析，不会入库）
# 注意：本脚本仅用于数据分析和展示，采集的数据不会保存到数据库
FIELD_NAME_MAPPING: dict[str, str] = {}
columns = TABLE_TODAY_MARKET_OVERVIEW.get("columns", {})
for db_field, field_meta in columns.items():
    api_field = field_meta.get("api_field")
    if api_field:
        FIELD_NAME_MAPPING[api_field] = db_field


def get_field_name(df: pd.DataFrame, db_name: str, api_name: str) -> Optional[str]:
    """获取字段名（优先使用数据库字段名，如果不存在则使用API字段名）.
    
    Args:
        df: DataFrame
        db_name: 数据库字段名
        api_name: API字段名
    
    Returns:
        字段名，如果都不存在则返回None
    """
    if db_name in df.columns:
        return db_name
    if api_name in df.columns:
        return api_name
    return None


def collect_market_data(
    client: HttpClient,
    page_num: int = 1,
    page_size: int = 100,
    sort_field: str = "f22",
    order: str = "1",
    max_pages: Optional[int] = None,
) -> pd.DataFrame:
    """采集股票交易行情数据（支持多页）.
    
    Args:
        client: HttpClient实例
        page_num: 起始页码
        page_size: 每页大小
        sort_field: 排序字段
        order: 排序方向，"1"为降序，"0"为升序
        max_pages: 最大采集页数，None表示采集所有页（根据第一次采集结果确定）
    
    Returns:
        包含股票数据的DataFrame
    """
    logger.info(f"开始采集股票交易行情数据（第{page_num}页，每页{page_size}条）")
    
    # 创建固定间隔2秒的时间间隔对象（固定时间模式，variance=0表示完全固定）
    interval = Interval(base_interval=2.0, incremental=False, variance=0.0)
    
    all_data = []
    current_page = page_num
    pages_collected = 0
    total_pages = None  # 总页数，将在第一次采集后确定
    
    while True:
        result = fetch_today_market_overview_page(
            client=client,
            page_num=current_page,
            page_size=page_size,
            sort_field=sort_field,
            order=order,
        )
        
        df = result["data"]
        
        if df.empty:
            logger.warning(f"第{current_page}页未获取到任何数据")
            break
        
        # 应用字段映射
        if FIELD_NAME_MAPPING:
            rename_dict = {k: v for k, v in FIELD_NAME_MAPPING.items() if k in df.columns}
            df = df.rename(columns=rename_dict)
        
        all_data.append(df)
        pages_collected += 1
        
        # 第一次采集后，根据总记录数计算总页数
        if pages_collected == 1 and max_pages is None:
            total = result.get("total", 0)
            if total > 0:
                total_pages = math.ceil(total / page_size)
                logger.info(f"总记录数: {total}，计算得出总页数: {total_pages}")
                max_pages = total_pages  # 设置最大页数为总页数
            else:
                # 如果total为0，则根据has_more判断
                if not result.get("has_more", False):
                    logger.info("只有1页数据")
                    break
        
        logger.info(f"第{current_page}页：获取 {len(df)} 条数据，总计 {sum(len(d) for d in all_data)} 条")
        
        # 检查是否还有更多页
        if not result.get("has_more", False):
            logger.info("已采集所有可用页")
            break
        
        # 检查是否达到最大页数限制
        if max_pages is not None and pages_collected >= max_pages:
            logger.info(f"已达到最大页数限制: {max_pages}")
            break
        
        # 在采集下一页之前，等待固定间隔2秒
        interval.sleep()
        
        current_page += 1
    
    if not all_data:
        logger.warning("未获取到任何数据")
        return pd.DataFrame()
    
    # 合并所有页的数据
    combined_df = pd.concat(all_data, ignore_index=True)
    
    # 去重（按代码）
    code_field = get_field_name(combined_df, "code", "f12")
    if code_field:
        combined_df = combined_df.drop_duplicates(subset=[code_field], keep="first")
    
    logger.info(f"采集完成：共获取 {len(combined_df)} 条数据（去重后）")
    
    return combined_df


def analyze_market_overview(df: pd.DataFrame) -> None:
    """分析市场整体情况.
    
    Args:
        df: 包含股票数据的DataFrame
    """
    if df.empty:
        print("【市场整体情况】")
        print("  无数据")
        return
    
    total_stocks = len(df)
    
    # 获取关键字段
    code_field = get_field_name(df, "code", "f12")
    name_field = get_field_name(df, "name", "f14")
    price_field = get_field_name(df, "new_price", "f2")
    change_rate_field = get_field_name(df, "change_rate", "f3")
    volume_field = get_field_name(df, "volume", "f5")
    deal_amount_field = get_field_name(df, "deal_amount", "f6")
    speed_field = get_field_name(df, "speed_increase", "f22")
    
    print("=" * 80)
    print("【市场整体情况】")
    print("=" * 80)
    print(f"股票总数: {total_stocks:,} 只")
    print()
    
    # 涨跌幅分析
    if change_rate_field:
        df[change_rate_field] = pd.to_numeric(df[change_rate_field], errors="coerce")
        
        up_count = len(df[df[change_rate_field] > 0])
        down_count = len(df[df[change_rate_field] < 0])
        flat_count = len(df[df[change_rate_field] == 0])
        limit_up_count = len(df[df[change_rate_field] >= 9.8])
        limit_down_count = len(df[df[change_rate_field] <= -9.8])
        
        avg_change = df[change_rate_field].mean()
        max_change = df[change_rate_field].max()
        min_change = df[change_rate_field].min()
        
        print("【涨跌幅分析】")
        print(f"  上涨: {up_count:,} 只 ({up_count/total_stocks*100:.2f}%)")
        print(f"  下跌: {down_count:,} 只 ({down_count/total_stocks*100:.2f}%)")
        print(f"  平盘: {flat_count:,} 只 ({flat_count/total_stocks*100:.2f}%)")
        print(f"  涨停: {limit_up_count:,} 只")
        print(f"  跌停: {limit_down_count:,} 只")
        print(f"  平均涨跌幅: {avg_change:.2f}%")
        print(f"  最大涨幅: {max_change:.2f}%")
        print(f"  最大跌幅: {min_change:.2f}%")
        print()
    
    # 成交量分析
    if volume_field:
        df[volume_field] = pd.to_numeric(df[volume_field], errors="coerce")
        total_volume = df[volume_field].sum()
        avg_volume = df[volume_field].mean()
        max_volume = df[volume_field].max()
        
        print("【成交量分析】")
        print(f"  总成交量: {total_volume:,.0f} 手")
        print(f"  平均成交量: {avg_volume:,.0f} 手")
        print(f"  最大成交量: {max_volume:,.0f} 手")
        print()
    
    # 成交额分析
    if deal_amount_field:
        df[deal_amount_field] = pd.to_numeric(df[deal_amount_field], errors="coerce")
        total_amount = df[deal_amount_field].sum()
        avg_amount = df[deal_amount_field].mean()
        max_amount = df[deal_amount_field].max()
        
        print("【成交额分析】")
        print(f"  总成交额: {total_amount/1e8:.2f} 亿元")
        print(f"  平均成交额: {avg_amount/1e8:.2f} 亿元")
        print(f"  最大成交额: {max_amount/1e8:.2f} 亿元")
        print()
    
    # 涨速分析
    if speed_field:
        df[speed_field] = pd.to_numeric(df[speed_field], errors="coerce")
        fast_increase_count = len(df[df[speed_field] > 2])
        fast_decrease_count = len(df[df[speed_field] < -2])
        avg_speed = df[speed_field].mean()
        max_speed = df[speed_field].max()
        min_speed = df[speed_field].min()
        
        print("【涨速分析】")
        print(f"  快速上涨(>2%): {fast_increase_count:,} 只")
        print(f"  快速下跌(<-2%): {fast_decrease_count:,} 只")
        print(f"  平均涨速: {avg_speed:.2f}%")
        print(f"  最大涨速: {max_speed:.2f}%")
        print(f"  最小涨速: {min_speed:.2f}%")
        print()


def analyze_top_stocks(df: pd.DataFrame, top_n: int = 20) -> None:
    """分析排名靠前的股票.
    
    Args:
        df: 包含股票数据的DataFrame
        top_n: 显示前N只股票
    """
    if df.empty:
        return
    
    code_field = get_field_name(df, "code", "f12")
    name_field = get_field_name(df, "name", "f14")
    price_field = get_field_name(df, "new_price", "f2")
    change_rate_field = get_field_name(df, "change_rate", "f3")
    volume_field = get_field_name(df, "volume", "f5")
    deal_amount_field = get_field_name(df, "deal_amount", "f6")
    speed_field = get_field_name(df, "speed_increase", "f22")
    
    print("=" * 80)
    print(f"【涨幅前{top_n}名】")
    print("=" * 80)
    
    if change_rate_field:
        df[change_rate_field] = pd.to_numeric(df[change_rate_field], errors="coerce")
        top_stocks = df.nlargest(top_n, change_rate_field)
        
        print(f"{'代码':<10} {'名称':<15} {'最新价':<10} {'涨跌幅':<10} {'成交量':<15} {'成交额(亿)':<12} {'涨速':<10}")
        print("-" * 80)
        
        for _, row in top_stocks.iterrows():
            code = row[code_field] if code_field else "-"
            name = row[name_field] if name_field else "-"
            price = f"{row[price_field]:.2f}" if price_field and pd.notna(row[price_field]) else "-"
            change_rate = f"{row[change_rate_field]:.2f}%" if pd.notna(row[change_rate_field]) else "-"
            volume = f"{row[volume_field]:,.0f}" if volume_field and pd.notna(row[volume_field]) else "-"
            amount = f"{row[deal_amount_field]/1e8:.2f}" if deal_amount_field and pd.notna(row[deal_amount_field]) else "-"
            speed = f"{row[speed_field]:.2f}%" if speed_field and pd.notna(row[speed_field]) else "-"
            
            print(f"{str(code):<10} {str(name):<15} {price:<10} {change_rate:<10} {volume:<15} {amount:<12} {speed:<10}")
        print()
    
    print("=" * 80)
    print(f"【涨速前{top_n}名】")
    print("=" * 80)
    
    if speed_field:
        df[speed_field] = pd.to_numeric(df[speed_field], errors="coerce")
        top_speed = df.nlargest(top_n, speed_field)
        
        print(f"{'代码':<10} {'名称':<15} {'最新价':<10} {'涨跌幅':<10} {'涨速':<10} {'成交量':<15}")
        print("-" * 80)
        
        for _, row in top_speed.iterrows():
            code = row[code_field] if code_field else "-"
            name = row[name_field] if name_field else "-"
            price = f"{row[price_field]:.2f}" if price_field and pd.notna(row[price_field]) else "-"
            change_rate = f"{row[change_rate_field]:.2f}%" if change_rate_field and pd.notna(row[change_rate_field]) else "-"
            speed = f"{row[speed_field]:.2f}%" if pd.notna(row[speed_field]) else "-"
            volume = f"{row[volume_field]:,.0f}" if volume_field and pd.notna(row[volume_field]) else "-"
            
            print(f"{str(code):<10} {str(name):<15} {price:<10} {change_rate:<10} {speed:<10} {volume:<15}")
        print()


def analyze_industry(df: pd.DataFrame, top_n: int = 10) -> None:
    """分析行业表现.
    
    Args:
        df: 包含股票数据的DataFrame
        top_n: 显示前N个行业
    """
    if df.empty:
        return
    
    industry_field = get_field_name(df, "industry", "f100")
    change_rate_field = get_field_name(df, "change_rate", "f3")
    
    if not industry_field or not change_rate_field:
        return
    
    df[change_rate_field] = pd.to_numeric(df[change_rate_field], errors="coerce")
    
    # 按行业分组统计
    industry_stats = df.groupby(industry_field).agg({
        change_rate_field: ['mean', 'count']
    }).reset_index()
    
    industry_stats.columns = ['industry', 'avg_change_rate', 'stock_count']
    industry_stats = industry_stats.sort_values('avg_change_rate', ascending=False)
    
    print("=" * 80)
    print(f"【行业表现分析（前{top_n}名）】")
    print("=" * 80)
    print(f"{'行业':<30} {'平均涨跌幅':<15} {'股票数量':<10}")
    print("-" * 80)
    
    for _, row in industry_stats.head(top_n).iterrows():
        industry = str(row['industry']) if pd.notna(row['industry']) else "未知"
        avg_change = f"{row['avg_change_rate']:.2f}%" if pd.notna(row['avg_change_rate']) else "-"
        count = int(row['stock_count']) if pd.notna(row['stock_count']) else 0
        print(f"{industry:<30} {avg_change:<15} {count:<10}")
    print()


def filter_focus_stocks(df: pd.DataFrame) -> pd.DataFrame:
    """筛选重点关注股票.
    
    筛选条件：
    - 涨跌幅 > 3%
    - 涨速 > 1%
    - 成交量 > 10000手
    
    Args:
        df: 包含股票数据的DataFrame
    
    Returns:
        筛选后的DataFrame
    """
    if df.empty:
        return df
    
    change_rate_field = get_field_name(df, "change_rate", "f3")
    speed_field = get_field_name(df, "speed_increase", "f22")
    volume_field = get_field_name(df, "volume", "f5")
    
    mask = pd.Series([True] * len(df))
    
    if change_rate_field:
        df[change_rate_field] = pd.to_numeric(df[change_rate_field], errors="coerce")
        mask = mask & (df[change_rate_field] > 3)
    
    if speed_field:
        df[speed_field] = pd.to_numeric(df[speed_field], errors="coerce")
        mask = mask & (df[speed_field] > 1)
    
    if volume_field:
        df[volume_field] = pd.to_numeric(df[volume_field], errors="coerce")
        mask = mask & (df[volume_field] > 10000)
    
    return df[mask].copy()


def main():
    """主函数."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="股票交易行情采集与分析工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    parser.add_argument(
        "--page-size",
        type=int,
        default=100,
        help="每页数据量(默认: 100)"
    )
    
    parser.add_argument(
        "--sort-field",
        type=str,
        default="f22",
        help="排序字段(默认: f22, 涨速)"
    )
    
    parser.add_argument(
        "--order",
        type=str,
        default="1",
        choices=["0", "1"],
        help="排序方向: 1=降序, 0=升序(默认: 1)"
    )
    
    parser.add_argument(
        "--top",
        type=int,
        default=20,
        help="显示前N名股票(默认: 20)"
    )
    
    parser.add_argument(
        "--industry-top",
        type=int,
        default=10,
        help="显示前N个行业(默认: 10)"
    )
    
    parser.add_argument(
        "--focus",
        action="store_true",
        help="显示重点关注股票(涨跌幅>3%%, 涨速>1%%, 成交量>10000手)"
    )
    
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="最大采集页数(默认: None，采集所有页，根据第一次采集结果确定)"
    )
    
    args = parser.parse_args()
    
    # 创建HttpClient
    client = HttpClient()
    
    try:
        # 采集数据
        df = collect_market_data(
            client=client,
            page_num=1,
            page_size=args.page_size,
            sort_field=args.sort_field,
            order=args.order,
            max_pages=args.max_pages,
        )
        
        if df.empty:
            print("未获取到任何数据，请检查网络连接或API状态")
            return 1
        
        # 市场整体分析
        analyze_market_overview(df)
        
        # 排名分析
        analyze_top_stocks(df, top_n=args.top)
        
        # 行业分析
        analyze_industry(df, top_n=args.industry_top)
        
        # 重点关注股票
        if args.focus:
            focus_stocks = filter_focus_stocks(df)
            if not focus_stocks.empty:
                print("=" * 80)
                print("【重点关注股票】")
                print("=" * 80)
                print("筛选条件：涨跌幅>3%，涨速>1%，成交量>10000手")
                print()
                analyze_top_stocks(focus_stocks, top_n=min(len(focus_stocks), args.top))
            else:
                print("=" * 80)
                print("【重点关注股票】")
                print("=" * 80)
                print("未找到符合条件的股票")
                print()
        
        print("=" * 80)
        print("分析完成")
        print("=" * 80)
        
        return 0
        
    except Exception as e:
        logger.error(f"分析过程中发生错误: {e}", exc_info=True)
        print(f"错误: {e}")
        return 1
        
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())

