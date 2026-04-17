#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
开盘砸盘+横盘吸筹模式识别脚本

分析股票交易日志，识别"开盘砸到低位，然后横盘吸筹"的交易特征。

特征识别标准：
1. 开盘后快速下跌（砸盘）
   - 开盘后30分钟内价格下跌超过一定幅度（如2%）
   - 或价格快速跌至当日最低价附近
   
2. 低位横盘
   - 下跌后价格在一定区间内震荡
   - 价格波动幅度较小（如±1%）
   
3. 横盘期间吸筹
   - 横盘期间资金净流入
   - 买入量大于卖出量
   - 大单买入较多

用法:
    python scripts/analyze_opening_pattern.py <log_file>
    python scripts/analyze_opening_pattern.py 600977.log
"""

import argparse
from typing import Dict, List, Tuple

from identify_stock_pattern import analyze_stock_pattern, StockPattern
from stock_collector.data import parse_log_file, split_auction_and_trading_data


def analyze_opening_drop(trading_data: List[Dict], pre_price: float, opening_price: float) -> Dict:
    """分析开盘砸盘特征
    
    Args:
        trading_data: 交易数据
        pre_price: 前收盘价
        opening_price: 开盘价
    
    Returns:
        开盘砸盘分析结果
    """
    if not trading_data:
        return {}
    
    # 分析开盘后30分钟内的价格走势
    opening_30min_data = [
        t for t in trading_data
        if t['time'] >= '09:30:00' and t['time'] < '10:00:00'
    ]
    
    if not opening_30min_data:
        return {}
    
    prices = [t['price'] for t in opening_30min_data]
    times = [t['time'] for t in opening_30min_data]
    
    min_price = min(prices)
    min_price_time = times[prices.index(min_price)]
    max_price = max(prices)
    
    # 计算最大跌幅
    max_drop_pct = (min_price - opening_price) / opening_price * 100
    max_drop_from_pre = (min_price - pre_price) / pre_price * 100
    
    # 找到最低价出现的时间点
    min_price_index = prices.index(min_price)
    first_30min_data = opening_30min_data[:min_price_index + 1] if min_price_index < len(opening_30min_data) else opening_30min_data
    
    # 分析砸盘期间的成交量
    drop_buy_volume = sum(t['volume'] for t in first_30min_data if t['trade_type'] == 2)
    drop_sell_volume = sum(t['volume'] for t in first_30min_data if t['trade_type'] == 1)
    drop_net_flow = drop_buy_volume - drop_sell_volume
    
    return {
        'has_drop': max_drop_pct < -1.0,  # 跌幅超过1%认为有砸盘
        'max_drop_pct': max_drop_pct,
        'max_drop_from_pre_pct': max_drop_from_pre,
        'min_price': min_price,
        'min_price_time': min_price_time,
        'opening_price': opening_price,
        'drop_buy_volume': drop_buy_volume,
        'drop_sell_volume': drop_sell_volume,
        'drop_net_flow': drop_net_flow,
        'drop_period_data': first_30min_data,
    }


def analyze_consolidation_phase(trading_data: List[Dict], low_price: float, start_time: str = None) -> Dict:
    """分析横盘整理阶段
    
    Args:
        trading_data: 交易数据
        low_price: 低位价格（通常是最低价）
        start_time: 横盘开始时间，如果为None则从最低价出现后开始
    
    Returns:
        横盘分析结果
    """
    if not trading_data:
        return {}
    
    # 找到最低价出现的时间
    if start_time is None:
        prices = [t['price'] for t in trading_data]
        min_price = min(prices)
        min_price_index = prices.index(min_price)
        if min_price_index < len(trading_data):
            start_time = trading_data[min_price_index]['time']
    
    # 分析最低价出现后的交易数据（横盘阶段）
    consolidation_data = [
        t for t in trading_data
        if t['time'] >= start_time
    ]
    
    if not consolidation_data:
        return {}
    
    consolidation_prices = [t['price'] for t in consolidation_data]
    consolidation_min = min(consolidation_prices)
    consolidation_max = max(consolidation_prices)
    consolidation_avg = sum(consolidation_prices) / len(consolidation_prices)
    
    # 计算价格波动幅度
    price_range = consolidation_max - consolidation_min
    price_volatility = (price_range / consolidation_avg * 100) if consolidation_avg > 0 else 0
    
    # 分析横盘期间的资金流向
    consolidation_buy_volume = sum(t['volume'] for t in consolidation_data if t['trade_type'] == 2)
    consolidation_sell_volume = sum(t['volume'] for t in consolidation_data if t['trade_type'] == 1)
    consolidation_net_flow = consolidation_buy_volume - consolidation_sell_volume
    consolidation_total_volume = consolidation_buy_volume + consolidation_sell_volume
    consolidation_net_flow_ratio = (consolidation_net_flow / consolidation_total_volume * 100) if consolidation_total_volume > 0 else 0
    
    # 分析大单情况
    large_buy_orders = [t for t in consolidation_data if t['trade_type'] == 2 and t['volume'] >= 1000]
    large_sell_orders = [t for t in consolidation_data if t['trade_type'] == 1 and t['volume'] >= 1000]
    large_buy_volume = sum(t['volume'] for t in large_buy_orders)
    large_sell_volume = sum(t['volume'] for t in large_sell_orders)
    
    # 判断是否横盘（价格波动小于2%）
    is_consolidation = price_volatility < 2.0
    
    # 判断是否吸筹（资金净流入且买入量大于卖出量）
    is_accumulating = consolidation_net_flow > 0 and consolidation_net_flow_ratio > 3.0
    
    return {
        'is_consolidation': is_consolidation,
        'is_accumulating': is_accumulating,
        'start_time': start_time,
        'end_time': consolidation_data[-1]['time'] if consolidation_data else None,
        'price_range': (consolidation_min, consolidation_max),
        'price_avg': consolidation_avg,
        'price_volatility': price_volatility,
        'buy_volume': consolidation_buy_volume,
        'sell_volume': consolidation_sell_volume,
        'net_flow': consolidation_net_flow,
        'net_flow_ratio': consolidation_net_flow_ratio,
        'total_volume': consolidation_total_volume,
        'large_buy_count': len(large_buy_orders),
        'large_sell_count': len(large_sell_orders),
        'large_buy_volume': large_buy_volume,
        'large_sell_volume': large_sell_volume,
        'consolidation_data': consolidation_data,
    }


def analyze_price_action_by_period(trading_data: List[Dict], low_price: float) -> List[Dict]:
    """按时间段分析价格行为
    
    Args:
        trading_data: 交易数据
        low_price: 低位价格
    
    Returns:
        各时间段的价格行为分析
    """
    periods = [
        ('09:30:00', '10:00:00', '早盘'),
        ('10:00:00', '11:00:00', '上午'),
        ('11:00:00', '13:00:00', '中午'),
        ('13:00:00', '14:30:00', '下午'),
        ('14:30:00', '15:00:00', '尾盘'),
    ]
    
    period_analysis = []
    
    for start_time, end_time, period_name in periods:
        period_data = [
            t for t in trading_data
            if start_time <= t['time'] < end_time
        ]
        
        if not period_data:
            continue
        
        prices = [t['price'] for t in period_data]
        period_min = min(prices)
        period_max = max(prices)
        period_avg = sum(prices) / len(prices)
        
        # 计算相对低位的距离
        distance_from_low = ((period_avg - low_price) / low_price * 100) if low_price > 0 else 0
        
        # 资金流向
        buy_volume = sum(t['volume'] for t in period_data if t['trade_type'] == 2)
        sell_volume = sum(t['volume'] for t in period_data if t['trade_type'] == 1)
        net_flow = buy_volume - sell_volume
        
        period_analysis.append({
            'period': period_name,
            'start_time': start_time,
            'end_time': end_time,
            'price_range': (period_min, period_max),
            'price_avg': period_avg,
            'distance_from_low_pct': distance_from_low,
            'buy_volume': buy_volume,
            'sell_volume': sell_volume,
            'net_flow': net_flow,
            'count': len(period_data),
        })
    
    return period_analysis


def print_pattern_analysis(pattern: StockPattern, trading_data: List[Dict]):
    """打印模式分析报告"""
    print("=" * 80)
    print(f"股票代码: {pattern.code} - 开盘砸盘+横盘吸筹模式识别")
    print("=" * 80)
    print()
    
    # 基本信息
    print("【基本信息】")
    print(f"  前收盘价: {pattern.pre_price:.2f}元")
    print(f"  开盘价: {pattern.opening_price:.2f}元")
    print(f"  收盘价: {pattern.closing_price:.2f}元")
    print(f"  最低价: {pattern.lowest_price:.2f}元")
    print(f"  最高价: {pattern.highest_price:.2f}元")
    print()
    
    # 分析开盘砸盘
    print("【开盘砸盘分析】")
    drop_analysis = analyze_opening_drop(trading_data, pattern.pre_price, pattern.opening_price)
    
    if drop_analysis:
        print(f"  开盘价: {drop_analysis['opening_price']:.2f}元")
        print(f"  最低价: {drop_analysis['min_price']:.2f}元 (时间: {drop_analysis['min_price_time']})")
        print(f"  最大跌幅: {drop_analysis['max_drop_pct']:.2f}% (相对开盘价)")
        print(f"  相对前收盘跌幅: {drop_analysis['max_drop_from_pre_pct']:.2f}%")
        print(f"  砸盘期间买入: {drop_analysis['drop_buy_volume']:,}手")
        print(f"  砸盘期间卖出: {drop_analysis['drop_sell_volume']:,}手")
        print(f"  砸盘期间净流入: {drop_analysis['drop_net_flow']:,}手")
        
        if drop_analysis['has_drop']:
            print(f"  ✓ 确认存在开盘砸盘特征（跌幅 {abs(drop_analysis['max_drop_pct']):.2f}%）")
        else:
            print(f"  ✗ 未发现明显砸盘特征（跌幅仅 {abs(drop_analysis['max_drop_pct']):.2f}%）")
    else:
        print("  ✗ 无法分析开盘砸盘特征（数据不足）")
    print()
    
    # 分析横盘吸筹
    print("【横盘吸筹分析】")
    if drop_analysis and drop_analysis.get('min_price_time'):
        consolidation = analyze_consolidation_phase(
            trading_data, 
            drop_analysis['min_price'], 
            drop_analysis['min_price_time']
        )
        
        if consolidation:
            print(f"  横盘开始时间: {consolidation['start_time']}")
            print(f"  横盘结束时间: {consolidation['end_time']}")
            print(f"  价格区间: {consolidation['price_range'][0]:.2f} - {consolidation['price_range'][1]:.2f}元")
            print(f"  平均价格: {consolidation['price_avg']:.2f}元")
            print(f"  价格波动幅度: {consolidation['price_volatility']:.2f}%")
            print(f"  横盘期间买入: {consolidation['buy_volume']:,}手")
            print(f"  横盘期间卖出: {consolidation['sell_volume']:,}手")
            print(f"  横盘期间净流入: {consolidation['net_flow']:,}手 ({consolidation['net_flow_ratio']:+.2f}%)")
            print(f"  大单买入: {consolidation['large_buy_count']}笔 ({consolidation['large_buy_volume']:,}手)")
            print(f"  大单卖出: {consolidation['large_sell_count']}笔 ({consolidation['large_sell_volume']:,}手)")
            
            if consolidation['is_consolidation']:
                print(f"  ✓ 确认存在横盘特征（价格波动 {consolidation['price_volatility']:.2f}%）")
            else:
                print(f"  ✗ 未发现明显横盘特征（价格波动 {consolidation['price_volatility']:.2f}%）")
            
            if consolidation['is_accumulating']:
                print(f"  ✓ 确认存在吸筹特征（净流入 {consolidation['net_flow_ratio']:.2f}%）")
            else:
                print(f"  ✗ 未发现明显吸筹特征（净流入 {consolidation['net_flow_ratio']:+.2f}%）")
        else:
            print("  ✗ 无法分析横盘吸筹特征（数据不足）")
    else:
        print("  ✗ 无法分析横盘吸筹特征（需要先确认砸盘阶段）")
    print()
    
    # 按时间段分析
    print("【分时段价格行为分析】")
    if drop_analysis:
        period_analysis = analyze_price_action_by_period(trading_data, drop_analysis['min_price'])
        for period in period_analysis:
            flow_direction = "流入" if period['net_flow'] > 0 else "流出"
            print(f"  {period['period']} ({period['start_time']}-{period['end_time']}):")
            print(f"    价格区间: {period['price_range'][0]:.2f} - {period['price_range'][1]:.2f}元 (均价: {period['price_avg']:.2f}元)")
            print(f"    相对低位距离: {period['distance_from_low_pct']:+.2f}%")
            print(f"    资金流向: {flow_direction} {abs(period['net_flow']):,}手")
            print(f"    交易笔数: {period['count']}笔")
    print()
    
    # 模式判断
    print("=" * 80)
    print("【模式判断结果】")
    
    has_drop = drop_analysis.get('has_drop', False) if drop_analysis else False
    is_consolidation = consolidation.get('is_consolidation', False) if 'consolidation' in locals() and consolidation else False
    is_accumulating = consolidation.get('is_accumulating', False) if 'consolidation' in locals() and consolidation else False
    
    if has_drop and is_consolidation and is_accumulating:
        print("  ✓✓✓ 完全符合'开盘砸盘+横盘吸筹'模式")
        print("  特征:")
        print(f"    - 开盘后快速下跌至低位（跌幅 {abs(drop_analysis['max_drop_pct']):.2f}%）")
        print(f"    - 低位横盘整理（价格波动 {consolidation['price_volatility']:.2f}%）")
        print(f"    - 横盘期间资金净流入（净流入比例 {consolidation['net_flow_ratio']:.2f}%）")
        print("  建议: 该模式通常表示主力在低位吸筹，后续可能有上涨机会")
    elif has_drop and is_consolidation:
        print("  ⚠ 部分符合模式：存在砸盘和横盘，但吸筹特征不明显")
        if 'consolidation' in locals():
            print(f"    横盘期间净流入: {consolidation['net_flow_ratio']:+.2f}%")
    elif has_drop:
        print("  ⚠ 部分符合模式：存在砸盘，但横盘或吸筹特征不明显")
    else:
        print("  ✗ 不符合'开盘砸盘+横盘吸筹'模式")
        if drop_analysis:
            print(f"    开盘跌幅: {drop_analysis['max_drop_pct']:.2f}% (需要<-1.0%)")
    
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description='开盘砸盘+横盘吸筹模式识别工具')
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
        
        # 打印模式分析
        print_pattern_analysis(pattern, trading_data)
        
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())

