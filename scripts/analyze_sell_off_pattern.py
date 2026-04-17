#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
出货模式识别脚本

分析股票交易日志，判断是否存在出货行为。

出货特征标准：
1. 资金大幅流出（通常>5%或>10%）
2. 大单卖出明显多于买入
3. 持续的资金流出
4. 价格下跌伴随大量卖出
5. 卖出量明显大于买入量

用法:
    python scripts/analyze_sell_off_pattern.py <log_file>
    python scripts/analyze_sell_off_pattern.py 600977.log
"""

import argparse
from typing import Dict, List

from identify_stock_pattern import analyze_stock_pattern, StockPattern
from stock_collector.data import parse_log_file, split_auction_and_trading_data


def analyze_sell_off_intensity(trading_data: List[Dict], pattern: StockPattern) -> Dict:
    """分析出货强度
    
    Args:
        trading_data: 交易数据
        pattern: 股票模式数据
    
    Returns:
        出货强度分析结果
    """
    # 整体资金流出比例
    net_outflow_ratio = abs(pattern.net_inflow_ratio) if pattern.net_inflow_ratio < 0 else 0
    
    # 判断出货强度等级
    if net_outflow_ratio >= 10:
        intensity_level = "严重出货"
        intensity_score = 5
    elif net_outflow_ratio >= 7:
        intensity_level = "明显出货"
        intensity_score = 4
    elif net_outflow_ratio >= 5:
        intensity_level = "中等出货"
        intensity_score = 3
    elif net_outflow_ratio >= 3:
        intensity_level = "轻微出货"
        intensity_score = 2
    elif net_outflow_ratio >= 1:
        intensity_level = "小幅流出"
        intensity_score = 1
    else:
        intensity_level = "无明显流出"
        intensity_score = 0
    
    # 分析大单卖出情况
    large_buy_orders = [t for t in trading_data if t['trade_type'] == 2 and t['volume'] >= 1000]
    large_sell_orders = [t for t in trading_data if t['trade_type'] == 1 and t['volume'] >= 1000]
    
    large_buy_volume = sum(t['volume'] for t in large_buy_orders)
    large_sell_volume = sum(t['volume'] for t in large_sell_orders)
    large_buy_amount = sum(t['price'] * t['volume'] * 100 for t in large_buy_orders)
    large_sell_amount = sum(t['price'] * t['volume'] * 100 for t in large_sell_orders)
    
    # 大单卖出占比
    large_sell_ratio = (large_sell_volume / pattern.sell_volume * 100) if pattern.sell_volume > 0 else 0
    large_buy_ratio = (large_buy_volume / pattern.buy_volume * 100) if pattern.buy_volume > 0 else 0
    
    # 大单卖出/买入比例
    large_order_ratio = (large_sell_volume / large_buy_volume) if large_buy_volume > 0 else float('inf')
    
    # 分析持续流出情况
    # 将交易数据分成多个时间段，统计流出时间段占比
    time_windows = []
    window_size = 50  # 每50笔交易为一个窗口
    for i in range(0, len(trading_data), window_size):
        window_data = trading_data[i:i + window_size]
        if not window_data:
            continue
        
        buy_vol = sum(t['volume'] for t in window_data if t['trade_type'] == 2)
        sell_vol = sum(t['volume'] for t in window_data if t['trade_type'] == 1)
        net_flow = buy_vol - sell_vol
        
        time_windows.append({
            'start_time': window_data[0]['time'],
            'end_time': window_data[-1]['time'],
            'net_flow': net_flow,
            'is_outflow': net_flow < 0,
        })
    
    outflow_windows = sum(1 for w in time_windows if w['is_outflow'])
    outflow_window_ratio = (outflow_windows / len(time_windows) * 100) if time_windows else 0
    
    # 分析价格下跌与卖出的关系
    price_change = (pattern.closing_price - pattern.opening_price) / pattern.opening_price * 100
    price_drop_with_sell = price_change < -0.5 and pattern.sell_volume > pattern.buy_volume
    
    return {
        'net_outflow_ratio': net_outflow_ratio,
        'intensity_level': intensity_level,
        'intensity_score': intensity_score,
        'is_sell_off': net_outflow_ratio >= 5,  # 流出比例>=5%认为是出货
        'large_buy_count': len(large_buy_orders),
        'large_sell_count': len(large_sell_orders),
        'large_buy_volume': large_buy_volume,
        'large_sell_volume': large_sell_volume,
        'large_buy_amount': large_buy_amount,
        'large_sell_amount': large_sell_amount,
        'large_sell_ratio': large_sell_ratio,
        'large_buy_ratio': large_buy_ratio,
        'large_order_ratio': large_order_ratio,
        'outflow_window_ratio': outflow_window_ratio,
        'price_change': price_change,
        'price_drop_with_sell': price_drop_with_sell,
        'sell_volume_ratio': (pattern.sell_volume / (pattern.buy_volume + pattern.sell_volume) * 100) if (pattern.buy_volume + pattern.sell_volume) > 0 else 0,
    }


def analyze_sell_off_by_period(trading_data: List[Dict]) -> Dict[str, Dict]:
    """按时间段分析出货情况"""
    periods = {
        '早盘(9:30-10:00)': ('09:30:00', '10:00:00'),
        '上午(10:00-11:00)': ('10:00:00', '11:00:00'),
        '中午(11:00-13:00)': ('11:00:00', '13:00:00'),
        '下午(13:00-14:30)': ('13:00:00', '14:30:00'),
        '尾盘(14:30-15:00)': ('14:30:00', '15:00:00'),
    }
    
    period_analysis = {}
    
    for period_name, (start_time, end_time) in periods.items():
        period_data = [
            t for t in trading_data
            if start_time <= t['time'] < end_time
        ]
        
        if not period_data:
            continue
        
        buy_volume = sum(t['volume'] for t in period_data if t['trade_type'] == 2)
        sell_volume = sum(t['volume'] for t in period_data if t['trade_type'] == 1)
        net_flow = buy_volume - sell_volume
        total_volume = buy_volume + sell_volume
        net_flow_ratio = (net_flow / total_volume * 100) if total_volume > 0 else 0
        
        # 大单分析
        large_buy = [t for t in period_data if t['trade_type'] == 2 and t['volume'] >= 1000]
        large_sell = [t for t in period_data if t['trade_type'] == 1 and t['volume'] >= 1000]
        large_buy_vol = sum(t['volume'] for t in large_buy)
        large_sell_vol = sum(t['volume'] for t in large_sell)
        
        period_analysis[period_name] = {
            'buy_volume': buy_volume,
            'sell_volume': sell_volume,
            'net_flow': net_flow,
            'net_flow_ratio': net_flow_ratio,
            'large_buy_count': len(large_buy),
            'large_sell_count': len(large_sell),
            'large_buy_volume': large_buy_vol,
            'large_sell_volume': large_sell_vol,
            'is_outflow': net_flow < 0,
            'outflow_intensity': abs(net_flow_ratio) if net_flow_ratio < 0 else 0,
        }
    
    return period_analysis


def print_sell_off_analysis(pattern: StockPattern, trading_data: List[Dict]):
    """打印出货分析报告"""
    print("=" * 80)
    print(f"股票代码: {pattern.code} - 出货模式识别分析")
    print("=" * 80)
    print()
    
    # 基本信息
    print("【基本信息】")
    print(f"  前收盘价: {pattern.pre_price:.2f}元")
    print(f"  开盘价: {pattern.opening_price:.2f}元")
    print(f"  收盘价: {pattern.closing_price:.2f}元")
    price_change = (pattern.closing_price - pattern.opening_price) / pattern.opening_price * 100
    print(f"  日内涨跌: {price_change:+.2f}%")
    print()
    
    # 资金流向总览
    print("【资金流向总览】")
    print(f"  买入总量: {pattern.buy_volume:,}手")
    print(f"  卖出总量: {pattern.sell_volume:,}手")
    print(f"  净流入: {pattern.net_inflow:,}手")
    print(f"  净流入比例: {pattern.net_inflow_ratio:+.2f}%")
    sell_volume_ratio = (pattern.sell_volume / (pattern.buy_volume + pattern.sell_volume) * 100) if (pattern.buy_volume + pattern.sell_volume) > 0 else 0
    print(f"  卖出量占比: {sell_volume_ratio:.2f}%")
    print()
    
    # 出货强度分析
    print("【出货强度分析】")
    sell_off_analysis = analyze_sell_off_intensity(trading_data, pattern)
    
    print(f"  资金流出比例: {sell_off_analysis['net_outflow_ratio']:.2f}%")
    print(f"  出货强度等级: {sell_off_analysis['intensity_level']} (评分: {sell_off_analysis['intensity_score']}/5)")
    print()
    
    print(f"  大单买入: {sell_off_analysis['large_buy_count']}笔 ({sell_off_analysis['large_buy_volume']:,}手, "
          f"金额: {sell_off_analysis['large_buy_amount']:,.0f}元)")
    print(f"  大单卖出: {sell_off_analysis['large_sell_count']}笔 ({sell_off_analysis['large_sell_volume']:,}手, "
          f"金额: {sell_off_analysis['large_sell_amount']:,.0f}元)")
    print(f"  大单卖出/买入比: {sell_off_analysis['large_order_ratio']:.2f}")
    print(f"  大单卖出占比: {sell_off_analysis['large_sell_ratio']:.2f}%")
    print(f"  大单买入占比: {sell_off_analysis['large_buy_ratio']:.2f}%")
    print()
    
    print(f"  持续流出窗口占比: {sell_off_analysis['outflow_window_ratio']:.1f}%")
    print(f"  价格下跌伴随卖出: {'是' if sell_off_analysis['price_drop_with_sell'] else '否'}")
    print()
    
    # 分时段分析
    print("【分时段出货情况】")
    period_analysis = analyze_sell_off_by_period(trading_data)
    for period_name, stats in period_analysis.items():
        flow_direction = "流出" if stats['is_outflow'] else "流入"
        intensity = ""
        if stats['outflow_intensity'] >= 10:
            intensity = " [严重出货]"
        elif stats['outflow_intensity'] >= 5:
            intensity = " [明显出货]"
        elif stats['outflow_intensity'] >= 3:
            intensity = " [中等出货]"
        
        print(f"  {period_name}:")
        print(f"    资金流向: {flow_direction} {abs(stats['net_flow']):,}手 ({stats['net_flow_ratio']:+.2f}%){intensity}")
        print(f"    大单卖出: {stats['large_sell_count']}笔 ({stats['large_sell_volume']:,}手)")
        print(f"    大单买入: {stats['large_buy_count']}笔 ({stats['large_buy_volume']:,}手)")
    print()
    
    # 判断结果
    print("=" * 80)
    print("【出货判断结果】")
    
    is_sell_off = sell_off_analysis['is_sell_off']
    intensity_score = sell_off_analysis['intensity_score']
    
    if is_sell_off and intensity_score >= 4:
        print("  ✓✓✓ 确认存在严重出货行为")
        print(f"  判断依据:")
        print(f"    - 资金流出比例 {sell_off_analysis['net_outflow_ratio']:.2f}% >= 5% (出货标准)")
        print(f"    - 出货强度等级: {sell_off_analysis['intensity_level']}")
        if sell_off_analysis['large_order_ratio'] > 1.5:
            print(f"    - 大单卖出明显多于买入 (比例: {sell_off_analysis['large_order_ratio']:.2f})")
        if sell_off_analysis['outflow_window_ratio'] > 60:
            print(f"    - 持续流出窗口占比 {sell_off_analysis['outflow_window_ratio']:.1f}% (持续出货)")
        print("  建议: 谨慎操作，可能存在主力出货，后续可能继续下跌")
        
    elif is_sell_off and intensity_score >= 3:
        print("  ✓✓ 确认存在明显出货行为")
        print(f"  判断依据:")
        print(f"    - 资金流出比例 {sell_off_analysis['net_outflow_ratio']:.2f}% >= 5% (出货标准)")
        print(f"    - 出货强度等级: {sell_off_analysis['intensity_level']}")
        print("  建议: 注意风险，资金流出明显，可能存在出货行为")
        
    elif sell_off_analysis['net_outflow_ratio'] >= 3:
        print("  ✓ 存在中等程度出货")
        print(f"  判断依据:")
        print(f"    - 资金流出比例 {sell_off_analysis['net_outflow_ratio']:.2f}% (3-5%区间)")
        print(f"    - 出货强度等级: {sell_off_analysis['intensity_level']}")
        print("  建议: 保持警惕，资金流出较为明显")
        
    elif sell_off_analysis['net_outflow_ratio'] >= 1:
        print("  ⚠ 存在轻微出货或正常调整")
        print(f"  判断依据:")
        print(f"    - 资金流出比例 {sell_off_analysis['net_outflow_ratio']:.2f}% (1-3%区间)")
        print(f"    - 出货强度等级: {sell_off_analysis['intensity_level']}")
        print("  建议: 可能是正常调整，需结合其他指标判断")
        
    else:
        print("  ✗ 无明显出货行为")
        print(f"  判断依据:")
        print(f"    - 资金流出比例 {sell_off_analysis['net_outflow_ratio']:.2f}% < 1%")
        print("  建议: 资金流向正常，无明显出货迹象")
    
    # 补充判断
    print()
    print("【补充判断】")
    if sell_off_analysis['large_order_ratio'] > 1.5:
        print(f"  ⚠ 大单卖出明显多于买入 (比例: {sell_off_analysis['large_order_ratio']:.2f})，可能存在大资金出货")
    if sell_off_analysis['outflow_window_ratio'] > 60:
        print(f"  ⚠ 持续流出窗口占比 {sell_off_analysis['outflow_window_ratio']:.1f}%，资金持续流出")
    if sell_off_analysis['price_drop_with_sell']:
        print(f"  ⚠ 价格下跌 {sell_off_analysis['price_change']:.2f}% 且卖出量大于买入量，符合出货特征")
    if sell_off_analysis['large_sell_ratio'] > 20:
        print(f"  ⚠ 大单卖出占比 {sell_off_analysis['large_sell_ratio']:.2f}%，大资金参与卖出")
    
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description='出货模式识别工具')
    parser.add_argument('log_file', help='日志文件路径')
    parser.add_argument('--market', type=int, default=0, 
                       help='市场代码（0=创业板/科创板，1=主板），默认0')
    
    args = parser.parse_args()
    
    try:
        # 分析股票模式
        pattern = analyze_stock_pattern(args.log_file, market=args.market)
        
        # 解析交易数据
        data = parse_log_file(args.log_file)
        details = data['data']['details']
        _, trading_data = split_auction_and_trading_data(details)
        
        # 打印出货分析
        print_sell_off_analysis(pattern, trading_data)
        
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())

