#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
盘中资金流向详细分析脚本

分析股票交易日志文件中的资金流入流出情况，提供详细的分时段、分价格区间分析。

用法:
    python scripts/analyze_fund_flow_detail.py <log_file>
    python scripts/analyze_fund_flow_detail.py 600977.log
"""

import argparse
from collections import defaultdict
from typing import Dict, List, Tuple

from identify_stock_pattern import analyze_stock_pattern, StockPattern
from stock_collector.data import parse_log_file, split_auction_and_trading_data


def analyze_fund_flow_by_time_period(trading_data: List[Dict]) -> Dict[str, Dict]:
    """按时间段分析资金流向
    
    Returns:
        各时间段的资金流向统计
    """
    time_periods = {
        '早盘(9:30-10:00)': ('09:30:00', '10:00:00'),
        '上午(10:00-11:00)': ('10:00:00', '11:00:00'),
        '中午(11:00-13:00)': ('11:00:00', '13:00:00'),
        '下午(13:00-14:30)': ('13:00:00', '14:30:00'),
        '尾盘(14:30-15:00)': ('14:30:00', '15:00:00'),
    }
    
    period_stats = {}
    
    for period_name, (start_time, end_time) in time_periods.items():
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
        net_flow_ratio = (net_flow / total_volume * 100) if total_volume > 0 else 0.0
        
        # 计算平均价格
        prices = [t['price'] for t in period_data]
        avg_price = sum(prices) / len(prices) if prices else 0
        
        period_stats[period_name] = {
            'buy_volume': buy_volume,
            'sell_volume': sell_volume,
            'net_flow': net_flow,
            'net_flow_ratio': net_flow_ratio,
            'total_volume': total_volume,
            'count': len(period_data),
            'avg_price': avg_price,
            'min_price': min(prices) if prices else 0,
            'max_price': max(prices) if prices else 0,
        }
    
    return period_stats


def analyze_fund_flow_by_price_range(trading_data: List[Dict], price_ranges: int = 5) -> Dict[str, Dict]:
    """按价格区间分析资金流向
    
    Args:
        trading_data: 交易数据
        price_ranges: 价格区间数量
    
    Returns:
        各价格区间的资金流向统计
    """
    if not trading_data:
        return {}
    
    prices = [t['price'] for t in trading_data]
    min_price = min(prices)
    max_price = max(prices)
    price_step = (max_price - min_price) / price_ranges if max_price > min_price else 0
    
    range_stats = {}
    
    for i in range(price_ranges):
        range_min = min_price + i * price_step
        range_max = min_price + (i + 1) * price_step if i < price_ranges - 1 else max_price
        
        range_data = [
            t for t in trading_data
            if range_min <= t['price'] < range_max or (i == price_ranges - 1 and t['price'] == range_max)
        ]
        
        if not range_data:
            continue
        
        buy_volume = sum(t['volume'] for t in range_data if t['trade_type'] == 2)
        sell_volume = sum(t['volume'] for t in range_data if t['trade_type'] == 1)
        net_flow = buy_volume - sell_volume
        total_volume = buy_volume + sell_volume
        net_flow_ratio = (net_flow / total_volume * 100) if total_volume > 0 else 0.0
        
        range_name = f"{range_min:.2f}-{range_max:.2f}元"
        range_stats[range_name] = {
            'buy_volume': buy_volume,
            'sell_volume': sell_volume,
            'net_flow': net_flow,
            'net_flow_ratio': net_flow_ratio,
            'total_volume': total_volume,
            'count': len(range_data),
            'price_range': (range_min, range_max),
        }
    
    return range_stats


def analyze_large_orders(trading_data: List[Dict], threshold: int = 1000) -> Dict[str, List]:
    """分析大单交易情况
    
    Args:
        trading_data: 交易数据
        threshold: 大单阈值（手）
    
    Returns:
        大单买入和卖出统计
    """
    large_buy_orders = []
    large_sell_orders = []
    
    for t in trading_data:
        if t['volume'] >= threshold:
            order_info = {
                'time': t['time'],
                'price': t['price'],
                'volume': t['volume'],
                'amount': t['price'] * t['volume'] * 100,  # 成交金额（元）
            }
            
            if t['trade_type'] == 2:  # 买入
                large_buy_orders.append(order_info)
            elif t['trade_type'] == 1:  # 卖出
                large_sell_orders.append(order_info)
    
    # 按成交量排序
    large_buy_orders.sort(key=lambda x: x['volume'], reverse=True)
    large_sell_orders.sort(key=lambda x: x['volume'], reverse=True)
    
    return {
        'large_buy_orders': large_buy_orders[:20],  # 前20笔大单买入
        'large_sell_orders': large_sell_orders[:20],  # 前20笔大单卖出
    }


def analyze_fund_flow_trend(trading_data: List[Dict], window_size: int = 10) -> List[Dict]:
    """分析资金流向趋势（滑动窗口）
    
    Args:
        trading_data: 交易数据
        window_size: 窗口大小（交易笔数）
    
    Returns:
        趋势数据列表
    """
    trends = []
    
    for i in range(0, len(trading_data), window_size):
        window_data = trading_data[i:i + window_size]
        
        if not window_data:
            continue
        
        buy_volume = sum(t['volume'] for t in window_data if t['trade_type'] == 2)
        sell_volume = sum(t['volume'] for t in window_data if t['trade_type'] == 1)
        net_flow = buy_volume - sell_volume
        
        start_time = window_data[0]['time']
        end_time = window_data[-1]['time']
        avg_price = sum(t['price'] for t in window_data) / len(window_data)
        
        trends.append({
            'start_time': start_time,
            'end_time': end_time,
            'buy_volume': buy_volume,
            'sell_volume': sell_volume,
            'net_flow': net_flow,
            'avg_price': avg_price,
            'count': len(window_data),
        })
    
    return trends


def print_detailed_analysis(pattern: StockPattern, trading_data: List[Dict]):
    """打印详细分析报告"""
    print("=" * 80)
    print(f"股票代码: {pattern.code} - 盘中资金流向详细分析")
    print("=" * 80)
    print()
    
    # 基本信息
    print("【基本信息】")
    print(f"  前收盘价: {pattern.pre_price:.2f}元")
    print(f"  开盘价: {pattern.opening_price:.2f}元")
    print(f"  收盘价: {pattern.closing_price:.2f}元")
    print(f"  最高价: {pattern.highest_price:.2f}元")
    print(f"  最低价: {pattern.lowest_price:.2f}元")
    price_change = (pattern.closing_price - pattern.opening_price) / pattern.opening_price * 100
    print(f"  日内涨跌: {price_change:+.2f}%")
    print()
    
    # 资金流向总览
    print("【资金流向总览】")
    print(f"  买入总量: {pattern.buy_volume:,}手")
    print(f"  卖出总量: {pattern.sell_volume:,}手")
    print(f"  净流入: {pattern.net_inflow:,}手")
    print(f"  净流入比例: {pattern.net_inflow_ratio:.2f}%")
    print(f"  买入次数: {pattern.buy_count}次")
    print(f"  卖出次数: {pattern.sell_count}次")
    avg_buy_volume = pattern.buy_volume / pattern.buy_count if pattern.buy_count > 0 else 0
    avg_sell_volume = pattern.sell_volume / pattern.sell_count if pattern.sell_count > 0 else 0
    print(f"  平均买入量: {avg_buy_volume:.0f}手/次")
    print(f"  平均卖出量: {avg_sell_volume:.0f}手/次")
    print()
    
    # 分时段分析
    print("【分时段资金流向】")
    period_stats = analyze_fund_flow_by_time_period(trading_data)
    for period_name, stats in period_stats.items():
        flow_direction = "流入" if stats['net_flow'] > 0 else "流出"
        print(f"  {period_name}:")
        print(f"    资金流向: {flow_direction} {abs(stats['net_flow']):,}手 ({stats['net_flow_ratio']:+.2f}%)")
        print(f"    买入: {stats['buy_volume']:,}手, 卖出: {stats['sell_volume']:,}手")
        print(f"    价格区间: {stats['min_price']:.2f} - {stats['max_price']:.2f}元 (均价: {stats['avg_price']:.2f}元)")
        print(f"    交易笔数: {stats['count']}笔")
    print()
    
    # 按价格区间分析
    print("【按价格区间资金流向】")
    price_range_stats = analyze_fund_flow_by_price_range(trading_data, price_ranges=5)
    for range_name, stats in sorted(price_range_stats.items(), key=lambda x: x[1]['price_range'][0]):
        flow_direction = "流入" if stats['net_flow'] > 0 else "流出"
        print(f"  {range_name}:")
        print(f"    资金流向: {flow_direction} {abs(stats['net_flow']):,}手 ({stats['net_flow_ratio']:+.2f}%)")
        print(f"    买入: {stats['buy_volume']:,}手, 卖出: {stats['sell_volume']:,}手")
        print(f"    交易笔数: {stats['count']}笔")
    print()
    
    # 大单分析
    print("【大单交易分析（≥1000手）】")
    large_orders = analyze_large_orders(trading_data, threshold=1000)
    print(f"  大单买入: {len(large_orders['large_buy_orders'])}笔")
    print(f"  大单卖出: {len(large_orders['large_sell_orders'])}笔")
    
    if large_orders['large_buy_orders']:
        total_large_buy = sum(o['volume'] for o in large_orders['large_buy_orders'])
        print(f"  大单买入总量: {total_large_buy:,}手")
        print(f"  前5笔大单买入:")
        for i, order in enumerate(large_orders['large_buy_orders'][:5], 1):
            print(f"    {i}. {order['time']} | 价格: {order['price']:.2f}元 | "
                  f"成交量: {order['volume']:,}手 | 金额: {order['amount']:,.0f}元")
    
    if large_orders['large_sell_orders']:
        total_large_sell = sum(o['volume'] for o in large_orders['large_sell_orders'])
        print(f"  大单卖出总量: {total_large_sell:,}手")
        print(f"  前5笔大单卖出:")
        for i, order in enumerate(large_orders['large_sell_orders'][:5], 1):
            print(f"    {i}. {order['time']} | 价格: {order['price']:.2f}元 | "
                  f"成交量: {order['volume']:,}手 | 金额: {order['amount']:,.0f}元")
    print()
    
    # 资金流向趋势
    print("【资金流向趋势（每10笔交易）】")
    trends = analyze_fund_flow_trend(trading_data, window_size=10)
    print(f"  共 {len(trends)} 个时间窗口")
    
    # 统计趋势方向
    inflow_windows = sum(1 for t in trends if t['net_flow'] > 0)
    outflow_windows = sum(1 for t in trends if t['net_flow'] < 0)
    neutral_windows = sum(1 for t in trends if t['net_flow'] == 0)
    
    print(f"  资金流入窗口: {inflow_windows}个 ({inflow_windows/len(trends)*100:.1f}%)")
    print(f"  资金流出窗口: {outflow_windows}个 ({outflow_windows/len(trends)*100:.1f}%)")
    print(f"  资金平衡窗口: {neutral_windows}个 ({neutral_windows/len(trends)*100:.1f}%)")
    
    # 显示前10个窗口
    print(f"\n  前10个时间窗口详情:")
    for i, trend in enumerate(trends[:10], 1):
        flow_direction = "流入" if trend['net_flow'] > 0 else "流出" if trend['net_flow'] < 0 else "平衡"
        print(f"    {i}. {trend['start_time']} - {trend['end_time']} | "
              f"{flow_direction} {abs(trend['net_flow']):,}手 | "
              f"均价: {trend['avg_price']:.2f}元")
    print()
    
    # 总结
    print("=" * 80)
    print("【分析总结】")
    if pattern.net_inflow_ratio > 5:
        print("  ✓ 资金大幅流入，市场看好")
    elif pattern.net_inflow_ratio > 0:
        print("  ✓ 资金小幅流入，市场偏乐观")
    elif pattern.net_inflow_ratio > -5:
        print("  ⚠ 资金小幅流出，市场偏谨慎")
    else:
        print("  ✗ 资金大幅流出，市场看空")
    
    # 判断主要流出时段
    if period_stats:
        max_outflow_period = min(period_stats.items(), key=lambda x: x[1]['net_flow'])
        if max_outflow_period[1]['net_flow'] < 0:
            print(f"  ⚠ 主要流出时段: {max_outflow_period[0]} (流出 {abs(max_outflow_period[1]['net_flow']):,}手)")
    
    # 判断价格区间资金流向
    if price_range_stats:
        max_inflow_range = max(price_range_stats.items(), key=lambda x: x[1]['net_flow'])
        max_outflow_range = min(price_range_stats.items(), key=lambda x: x[1]['net_flow'])
        if max_inflow_range[1]['net_flow'] > 0:
            print(f"  ✓ 资金流入最多价格区间: {max_inflow_range[0]} (流入 {max_inflow_range[1]['net_flow']:,}手)")
        if max_outflow_range[1]['net_flow'] < 0:
            print(f"  ✗ 资金流出最多价格区间: {max_outflow_range[0]} (流出 {abs(max_outflow_range[1]['net_flow']):,}手)")
    
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description='盘中资金流向详细分析工具')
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
        
        # 打印详细分析
        print_detailed_analysis(pattern, trading_data)
        
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())

