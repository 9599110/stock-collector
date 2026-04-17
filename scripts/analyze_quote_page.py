#!/usr/bin/env python3
"""
东方财富股票详情页面分析工具
分析股票详情页面，提取预测关键信息和MACD指标（日、周、月）

使用方法:
    python scripts/analyze_quote_page.py 688456
    python scripts/analyze_quote_page.py 688456 --period day
"""

import sys
import argparse
from typing import Optional, Dict, Any
from datetime import datetime

import pandas as pd

from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from stock_collector.core.http_client import HttpClient
from stock_collector.providers.eastmoney.api.kline_technical_indicators import (
    fetch_all_macd,
    fetch_macd_data
)
from stock_collector.providers.eastmoney.api.real_time_prices import (
    fetch_real_time_prices
)
from stock_collector.providers.eastmoney.api.real_time_fund_flow import (
    fetch_real_time_fund_flow
)


def format_macd_info(macd_data: Dict[str, Any], period_name: str) -> str:
    """格式化MACD信息"""
    if not macd_data.get("success"):
        error = macd_data.get("error", "未知错误")
        return f"\n【{period_name}MACD】\n  获取失败: {error}\n"
    
    combined_data = macd_data.get("combined_data")
    if combined_data is None or combined_data.empty:
        return f"\n【{period_name}MACD】\n  无数据\n"
    
    # 获取最新数据
    latest = combined_data.iloc[-1]
    
    # 获取最近几天的数据用于分析
    recent_data = combined_data.tail(10)
    
    # 计算MACD趋势
    dif = latest.get("DIF", 0)
    dea = latest.get("DEA", 0)
    macd = latest.get("MACD", 0)
    
    # 判断MACD状态
    if macd > 0 and dif > dea:
        status = "多头排列（看涨）"
    elif macd < 0 and dif < dea:
        status = "空头排列（看跌）"
    elif dif > dea:
        status = "金叉（看涨信号）"
    elif dif < dea:
        status = "死叉（看跌信号）"
    else:
        status = "震荡"
    
    # 计算MACD变化趋势
    prev_macd = recent_data.iloc[-2].get("MACD", 0) if len(recent_data) > 1 else 0
    macd_change = macd - prev_macd
    macd_trend = "上升" if macd_change > 0 else "下降" if macd_change < 0 else "持平"
    
    result = f"""
【{period_name}MACD】
  最新值:
    DIF:  {dif:>8.4f}
    DEA:  {dea:>8.4f}
    MACD: {macd:>8.4f}
  
  状态: {status}
  趋势: {macd_trend} ({macd_change:+.4f})
  
  最近10期数据:
"""
    # 显示最近10期数据
    for idx, row in recent_data.iterrows():
        date_str = row.get("日期", "")
        if isinstance(date_str, datetime):
            date_str = date_str.strftime("%Y-%m-%d")
        elif isinstance(date_str, str):
            date_str = date_str[:10] if len(date_str) >= 10 else date_str
        
        result += f"    {date_str} | DIF:{row.get('DIF', 0):>7.4f} DEA:{row.get('DEA', 0):>7.4f} MACD:{row.get('MACD', 0):>7.4f}\n"
    
    return result


def extract_key_predictive_info(
    code: str,
    price_df: Any,
    fund_flow_df: Any
) -> Dict[str, Any]:
    """提取预测关键信息"""
    info = {
        "code": code,
        "basic_info": {},
        "price_info": {},
        "fund_flow_info": {},
        "signals": [],
    }
    
    # 基础价格信息
    if price_df is not None and not price_df.empty:
        row = price_df.iloc[0]
        
        def safe_get(key: str, default: Any = None):
            val = row.get(key, default)
            if val is None or (isinstance(val, float) and pd.isna(val)):
                return default
            return val
        
        info["price_info"] = {
            "最新价": safe_get("最新价", 0.0),
            "涨跌幅": safe_get("涨幅", 0.0),
            "涨跌额": safe_get("涨跌", 0.0),
            "今开": safe_get("今开", 0.0),
            "最高": safe_get("最高", 0.0),
            "最低": safe_get("最低", 0.0),
            "昨收": safe_get("昨收", 0.0),
            "成交量": safe_get("总手", 0),
            "成交额": safe_get("金额", 0.0),
            "换手率": safe_get("换手", 0.0),
            "量比": safe_get("量比", 0.0),
            "市盈率": safe_get("市赢", 0.0),
            "市净率": safe_get("市净", 0.0),
        }
        
        # 生成价格信号
        price_change = safe_get("涨幅", 0.0)
        if price_change > 5:
            info["signals"].append("⚠️ 涨幅超过5%，注意回调风险")
        elif price_change < -5:
            info["signals"].append("⚠️ 跌幅超过5%，可能超跌反弹")
        
        volume_ratio = safe_get("量比", 0.0)
        if volume_ratio > 2:
            info["signals"].append("📈 量比>2，成交量放大，关注突破")
        elif volume_ratio < 0.5:
            info["signals"].append("📉 量比<0.5，成交量萎缩，可能横盘")
    
    # 资金流信息
    if fund_flow_df is not None and not fund_flow_df.empty:
        row = fund_flow_df.iloc[0]
        
        def safe_get(key: str, default: Any = None):
            val = row.get(key, default)
            if val is None or (isinstance(val, float) and pd.isna(val)):
                return default
            return val
        
        info["fund_flow_info"] = {
            "主力净流入": safe_get("主力净流入", 0.0),
            "主力净比": safe_get("主力净比", 0.0),
            "超大单净流入": safe_get("超大单净流入", 0.0),
            "超大单净比": safe_get("超大单净比", 0.0),
            "大单净流入": safe_get("大单净流入", 0.0),
            "大单净比": safe_get("大单净比", 0.0),
            "中单净流入": safe_get("中单净流入", 0.0),
            "中单净比": safe_get("中单净比", 0.0),
            "小单净流入": safe_get("小单净流入", 0.0),
            "小单净比": safe_get("小单净比", 0.0),
        }
        
        # 生成资金流信号
        main_force_net = safe_get("主力净比", 0.0)
        if main_force_net > 5:
            info["signals"].append("💰 主力净流入>5%，资金看好")
        elif main_force_net < -5:
            info["signals"].append("💸 主力净流出>5%，资金看空")
    
    return info


def print_predictive_info(info: Dict[str, Any]):
    """打印预测关键信息"""
    print("=" * 80)
    print(f"股票代码: {info['code']}")
    print("=" * 80)
    
    # 价格信息
    if info["price_info"]:
        print("\n【价格信息】")
        price_info = info["price_info"]
        print(f"  最新价: {price_info.get('最新价', 0):.2f}")
        print(f"  涨跌幅: {price_info.get('涨跌幅', 0):+.2f}%")
        print(f"  涨跌额: {price_info.get('涨跌额', 0):+.2f}")
        print(f"  今开: {price_info.get('今开', 0):.2f}")
        print(f"  最高: {price_info.get('最高', 0):.2f}")
        print(f"  最低: {price_info.get('最低', 0):.2f}")
        print(f"  昨收: {price_info.get('昨收', 0):.2f}")
        print(f"  成交量: {price_info.get('成交量', 0):,.0f} 手")
        print(f"  成交额: {price_info.get('成交额', 0):,.0f} 元")
        print(f"  换手率: {price_info.get('换手率', 0):.2f}%")
        print(f"  量比: {price_info.get('量比', 0):.2f}")
        print(f"  市盈率: {price_info.get('市盈率', 0):.2f}")
        print(f"  市净率: {price_info.get('市净率', 0):.2f}")
    
    # 资金流信息
    if info["fund_flow_info"]:
        print("\n【资金流向】")
        flow_info = info["fund_flow_info"]
        print(f"  主力净流入: {flow_info.get('主力净流入', 0):,.0f} 元 ({flow_info.get('主力净比', 0):+.2f}%)")
        print(f"  超大单净流入: {flow_info.get('超大单净流入', 0):,.0f} 元 ({flow_info.get('超大单净比', 0):+.2f}%)")
        print(f"  大单净流入: {flow_info.get('大单净流入', 0):,.0f} 元 ({flow_info.get('大单净比', 0):+.2f}%)")
        print(f"  中单净流入: {flow_info.get('中单净流入', 0):,.0f} 元 ({flow_info.get('中单净比', 0):+.2f}%)")
        print(f"  小单净流入: {flow_info.get('小单净流入', 0):,.0f} 元 ({flow_info.get('小单净比', 0):+.2f}%)")
    
    # 关键信号
    if info["signals"]:
        print("\n【关键信号】")
        for signal in info["signals"]:
            print(f"  {signal}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="分析东方财富股票详情页面")
    parser.add_argument("code", help="股票代码（如 688456）")
    parser.add_argument(
        "--period",
        choices=["day", "week", "month", "all"],
        default="all",
        help="MACD周期（默认：all，显示所有周期）"
    )
    parser.add_argument(
        "--proxy",
        action="store_true",
        help="使用代理"
    )
    
    args = parser.parse_args()
    
    code = args.code
    period = args.period
    use_proxy = args.proxy
    
    print(f"\n开始分析股票: {code}")
    print(f"分析时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    # 创建HttpClient
    client = HttpClient(load_proxies_from_file=True)
    
    try:
        # 1. 获取实时价格和资金流数据
        print("正在获取实时数据...")
        price_df = fetch_real_time_prices(
            code=code,
            client=client,
            use_proxy=use_proxy
        )
        fund_flow_df = fetch_real_time_fund_flow(
            code=code,
            client=client,
            use_proxy=use_proxy
        )
        
        # 2. 提取预测关键信息
        predictive_info = extract_key_predictive_info(code, price_df, fund_flow_df)
        print_predictive_info(predictive_info)
        
        # 3. 获取MACD数据
        print("\n" + "=" * 80)
        print("MACD技术指标分析")
        print("=" * 80)
        
        if period == "all":
            # 获取所有周期的MACD
            print("\n正在获取MACD数据（日、周、月）...")
            all_macd = fetch_all_macd(
                code=code,
                client=client,
                use_proxy=use_proxy
            )
            
            # 打印日MACD
            if all_macd.get("day"):
                print(format_macd_info(all_macd["day"], "日"))
            
            # 打印周MACD
            if all_macd.get("week"):
                print(format_macd_info(all_macd["week"], "周"))
            
            # 打印月MACD
            if all_macd.get("month"):
                print(format_macd_info(all_macd["month"], "月"))
        else:
            # 获取指定周期的MACD
            print(f"\n正在获取{period}MACD数据...")
            macd_data = fetch_macd_data(
                code=code,
                period=period,
                client=client,
                use_proxy=use_proxy
            )
            
            period_name_map = {
                "day": "日",
                "week": "周",
                "month": "月"
            }
            period_name = period_name_map.get(period, period)
            print(format_macd_info(macd_data, period_name))
        
        print("\n" + "=" * 80)
        print("分析完成")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n❌ 分析失败: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

