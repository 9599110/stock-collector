#!/usr/bin/env python3
"""直接运行股票概览（避免导入问题）

使用方法:
    python scripts/run_stock_overview_direct.py [股票代码1] [股票代码2] ...
    
示例:
    python scripts/run_stock_overview_direct.py 600410 300420
"""

from __future__ import annotations

import sys
from typing import Optional

import pandas as pd

from stock_collector.utils.script_utils import setup_project_path


setup_project_path()

from stock_collector.utils.interval import sleep_interval

from stock_collector.config import load_config
from stock_collector.core.http_client import HttpClient
from stock_collector.providers.eastmoney.api.real_time_fund_flow import (
    fetch_real_time_fund_flow,
)
from stock_collector.providers.eastmoney.api.real_time_prices import fetch_real_time_prices
from stock_collector.providers.eastmoney.utils import format_number_with_separator

# 价格列名
PRICES_COLUMN_NAMES = [
    "最新价", "最高", "最低", "今开", "总手", "金额", "外盘", "量比", "涨停", "跌停",
    "代码", "名称", "-", "昨收", "均价", "-", "-", "-", "-", "-", "-", "-", "市值",
    "流通", "-", "内盘", "市赢", "-", "-", "市净", "换手", "涨跌", "涨幅", "-", "-",
    "委比", "委差", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-",
    "-", "-", "-", "-", "-", "卖五价", "卖五量", "卖四价", "卖四量", "卖三价",
    "卖三量", "卖二价", "卖二量", "卖一价", "卖一量", "买一价", "买一量", "买二价",
    "买二量", "买三价", "买三量", "买四价", "买四量", "买五价", "买五量", "-", "-", "-"
]

# 资金流列名
FUND_FLOW_COLUMN_NAMES = [
    "总成交", "主力流入", "超大单流入", "超大单流出", "超大单净流入", "超大单净比",
    "大单流入", "大单流出", "大单净流入", "大单净比", "中单流入", "中单流出",
    "中单净流入", "中单净比", "小单流入", "小单流出", "小单净流入", "小单净比",
    "f124", "f164", "f166", "f168", "f170", "f172", "主力净比", "f252", "f253",
    "f254", "f255", "f256", "f278", "f279", "f280", "f281", "f282"
]


def fetch_prices_direct(code: str, *, client: HttpClient, use_proxy: bool) -> pd.DataFrame:
    """获取实时价格数据（通过项目统一 HttpClient + provider API）."""
    try:
        return fetch_real_time_prices(code=code, client=client, use_proxy=use_proxy)
    except Exception as e:
        print(f"获取价格数据失败: {e}")
        return pd.DataFrame()


def fetch_fund_flow_direct(code: str, *, client: HttpClient, use_proxy: bool) -> pd.DataFrame:
    """获取实时资金流数据（通过项目统一 HttpClient + provider API）."""
    try:
        return fetch_real_time_fund_flow(code=code, client=client, use_proxy=use_proxy)
    except Exception as e:
        print(f"获取资金流数据失败: {e}")
        return pd.DataFrame()


def format_prices(df: pd.DataFrame) -> str:
    """格式化价格数据"""
    if df.empty:
        return "无数据"
    
    result_lines = []
    for index, row in df.iterrows():
        def safe_get(key: str, default: float = 0.0) -> float:
            val = row.get(key, default)
            if pd.isna(val):
                return default
            return float(val)
        
        buy_volume = (
            safe_get("买一量") + safe_get("买二量") + safe_get("买三量") +
            safe_get("买四量") + safe_get("买五量")
        )
        sell_volume = (
            safe_get("卖一量") + safe_get("卖二量") + safe_get("卖三量") +
            safe_get("卖四量") + safe_get("卖五量")
        )
        
        info_line = (
            f"{row.get('代码', 'N/A')}: {safe_get('最新价', 0.0):.2f}\t"
            f"{safe_get('内盘', 0.0):.0f}\t{safe_get('外盘', 0.0):.0f}\t"
            f"{safe_get('委比', 0.0)/100:.2f}\t{buy_volume:.0f}\t{sell_volume:.0f}"
        )
        result_lines.append(info_line)
        
        sell_line = (
            f"{safe_get('卖五价', 0.0):.2f}: {safe_get('卖五量', 0.0):.0f}\t"
            f"{safe_get('卖四价', 0.0):.2f}: {safe_get('卖四量', 0.0):.0f}\t"
            f"{safe_get('卖三价', 0.0):.2f}: {safe_get('卖三量', 0.0):.0f}\t"
            f"{safe_get('卖二价', 0.0):.2f}: {safe_get('卖二量', 0.0):.0f}\t"
            f"{safe_get('卖一价', 0.0):.2f}: {safe_get('卖一量', 0.0):.0f}"
        )
        result_lines.append(sell_line)
        
        buy_line = (
            f"{safe_get('买一价', 0.0):.2f}: {safe_get('买一量', 0.0):.0f}\t"
            f"{safe_get('买二价', 0.0):.2f}: {safe_get('买二量', 0.0):.0f}\t"
            f"{safe_get('买三价', 0.0):.2f}: {safe_get('买三量', 0.0):.0f}\t"
            f"{safe_get('买四价', 0.0):.2f}: {safe_get('买四量', 0.0):.0f}\t"
            f"{safe_get('买五价', 0.0):.2f}: {safe_get('买五量', 0.0):.0f}"
        )
        result_lines.append(buy_line)
    
    return "\n".join(result_lines)


def format_fund_flow(df: pd.DataFrame) -> str:
    """格式化资金流数据"""
    if df.empty:
        return "无数据"
    
    result_lines = []
    for index, row in df.iterrows():
        def safe_get(key: str, default: float = 0.0) -> float:
            val = row.get(key, default)
            if pd.isna(val):
                return default
            return float(val)
        
        total_line = (
            f"total: {format_number_with_separator(safe_get('总成交'))}\t"
            f"in: {format_number_with_separator(safe_get('主力流入'))}, "
            f"ratio: {safe_get('主力净比'):.2f}"
        )
        result_lines.append(total_line)
        
        large_line = (
            f"in: {format_number_with_separator(safe_get('超大单流入'))}, "
            f"out: {format_number_with_separator(safe_get('超大单流出'))}, "
            f"diff: {format_number_with_separator(safe_get('超大单净流入'))}, "
            f"ratio: {safe_get('超大单净比'):.2f}\t"
            f"in: {format_number_with_separator(safe_get('大单流入'))}, "
            f"out: {format_number_with_separator(safe_get('大单流出'))}, "
            f"diff: {format_number_with_separator(safe_get('大单净流入'))}, "
            f"ratio: {safe_get('大单净比'):.2f}"
        )
        result_lines.append(large_line)
        
        small_line = (
            f"in: {format_number_with_separator(safe_get('中单流入'))}, "
            f"out: {format_number_with_separator(safe_get('中单流出'))}, "
            f"diff: {format_number_with_separator(safe_get('中单净流入'))}, "
            f"ratio: {safe_get('中单净比'):.2f}\t"
            f"in: {format_number_with_separator(safe_get('小单流入'))}, "
            f"out: {format_number_with_separator(safe_get('小单流出'))}, "
            f"diff: {format_number_with_separator(safe_get('小单净流入'))}, "
            f"ratio: {safe_get('小单净比'):.2f}"
        )
        result_lines.append(small_line)
    
    return "\n".join(result_lines)


if __name__ == "__main__":
    # 如果没有提供股票代码，使用默认值
    if len(sys.argv) > 1:
        codes = sys.argv[1:]
    else:
        codes = ["600410"]  # 默认测试代码
    
    print("=" * 60)
    print("股票概览 - 实时价格和资金流数据（直接运行版）")
    print("=" * 60)
    print(f"股票代码: {', '.join(codes)}")
    print()
    
    config = load_config()
    use_proxy: bool = bool(config.eastmoney.use_proxy)
    client_kwargs: dict[str, object] = {}
    if use_proxy:
        client_kwargs["load_proxies_from_file"] = True
    client = HttpClient(**client_kwargs)

    for code in codes:
        print(f"\n正在获取股票 {code} 的数据...")
        try:
            # 获取价格数据
            print("  获取实时价格数据...")
            price_df = fetch_prices_direct(code, client=client, use_proxy=use_proxy)
            sleep_interval(1.0, variance=0.0)
            
            # 获取资金流数据
            print("  获取实时资金流数据...")
            fund_flow_df = fetch_fund_flow_direct(code, client=client, use_proxy=use_proxy)
            
            # 格式化输出
            print("\n" + "=" * 60)
            print("实时价格数据:")
            print("=" * 60)
            print(format_prices(price_df))
            
            print("\n" + "=" * 60)
            print("实时资金流数据:")
            print("=" * 60)
            print(format_fund_flow(fund_flow_df))
            
        except Exception as e:
            print(f"✗ 获取股票 {code} 的数据失败: {e}")
            import traceback
            traceback.print_exc()
        
        print("\n" + "=" * 60 + "\n")

