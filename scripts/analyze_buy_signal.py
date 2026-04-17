#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基于资金流向分析股票购买信号

根据资金流入流出情况，结合其他技术指标，判断今日是否可购买。

用法:
    python scripts/analyze_buy_signal.py <log_file>
    python scripts/analyze_buy_signal.py 600977.log
"""

import argparse
from typing import Dict, Any, List, Tuple
from datetime import datetime

from identify_stock_pattern import (
    analyze_stock_pattern,
    StockPattern
)
from stock_collector.data import (
    parse_log_file,
    split_auction_and_trading_data,
)


def analyze_fund_flow_trend(trading_data: List[Dict]) -> Dict[str, Any]:
    """分析资金流向趋势
    
    将交易时间分为多个时段，分析每个时段的资金流向变化
    """
    if not trading_data:
        return {}
    
    # 定义时段
    time_periods = {
        'early_morning': ('09:30:00', '10:00:00'),  # 早盘
        'morning': ('10:00:00', '11:00:00'),        # 上午
        'midday': ('11:00:00', '13:00:00'),         # 中午
        'afternoon': ('13:00:00', '14:30:00'),      # 下午
        'late_afternoon': ('14:30:00', '15:00:00'), # 尾盘
    }
    
    period_flows = {}
    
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
        
        period_flows[period_name] = {
            'buy_volume': buy_volume,
            'sell_volume': sell_volume,
            'net_flow': net_flow,
            'net_flow_ratio': net_flow_ratio,
            'count': len(period_data)
        }
    
    return period_flows


def calculate_buy_signal_score(pattern: StockPattern, period_flows: Dict[str, Any]) -> Tuple[float, List[str]]:
    """计算购买信号得分
    
    Returns:
        (得分, 理由列表)
        得分范围: 0-100，越高越建议购买
    """
    score = 50.0  # 基础分
    reasons = []
    
    # 1. 资金净流入分析（权重：30分）
    if pattern.net_inflow_ratio > 10:
        score += 25
        reasons.append(f"资金大幅流入（净流入{pattern.net_inflow_ratio:.2f}%）")
    elif pattern.net_inflow_ratio > 5:
        score += 15
        reasons.append(f"资金明显流入（净流入{pattern.net_inflow_ratio:.2f}%）")
    elif pattern.net_inflow_ratio > 0:
        score += 5
        reasons.append(f"资金小幅流入（净流入{pattern.net_inflow_ratio:.2f}%）")
    elif pattern.net_inflow_ratio > -5:
        score -= 10
        reasons.append(f"资金小幅流出（净流出{abs(pattern.net_inflow_ratio):.2f}%）")
    else:
        score -= 25
        reasons.append(f"资金明显流出（净流出{abs(pattern.net_inflow_ratio):.2f}%）")
    
    # 2. 价格走势分析（权重：20分）
    price_change = (pattern.closing_price - pattern.opening_price) / pattern.opening_price * 100
    if price_change > 2:
        score += 15
        reasons.append(f"价格强势上涨（涨幅{price_change:.2f}%）")
    elif price_change > 0:
        score += 5
        reasons.append(f"价格小幅上涨（涨幅{price_change:.2f}%）")
    elif price_change > -2:
        score -= 5
        reasons.append(f"价格小幅下跌（跌幅{abs(price_change):.2f}%）")
    else:
        score -= 15
        reasons.append(f"价格明显下跌（跌幅{abs(price_change):.2f}%）")
    
    # 3. 开盘跳涨分析（权重：15分）
    if pattern.is_opening_jump:
        score += 10
        reasons.append(f"开盘跳涨（跳涨{pattern.opening_jump_pct:.2f}%）")
    elif pattern.opening_jump_pct < -2:
        score -= 10
        reasons.append(f"开盘大幅低开（低开{abs(pattern.opening_jump_pct):.2f}%）")
    
    # 4. 成交量分析（权重：15分）
    if pattern.volume_concentration > 0.5:
        score += 10
        reasons.append(f"成交量集中（早盘占比{pattern.volume_concentration*100:.1f}%）")
    elif pattern.total_volume > 100000:  # 假设10万手为较大成交量
        score += 5
        reasons.append(f"成交量较大（{pattern.total_volume:,}手）")
    
    # 5. 资金流向趋势分析（权重：20分）
    if period_flows:
        # 分析最近时段的资金流向
        recent_periods = ['afternoon', 'late_afternoon', 'morning']
        recent_flows = []
        for period in recent_periods:
            if period in period_flows:
                recent_flows.append(period_flows[period]['net_flow_ratio'])
        
        if recent_flows:
            avg_recent_flow = sum(recent_flows) / len(recent_flows)
            if avg_recent_flow > 5:
                score += 15
                reasons.append(f"近期资金持续流入（平均{avg_recent_flow:.2f}%）")
            elif avg_recent_flow > 0:
                score += 5
                reasons.append(f"近期资金小幅流入（平均{avg_recent_flow:.2f}%）")
            elif avg_recent_flow < -5:
                score -= 15
                reasons.append(f"近期资金持续流出（平均{abs(avg_recent_flow):.2f}%）")
            else:
                score -= 5
                reasons.append(f"近期资金小幅流出（平均{abs(avg_recent_flow):.2f}%）")
    
    # 6. 涨停分析（权重：10分）
    if pattern.is_limit_up:
        score += 10
        reasons.append("触及涨停板")
    
    # 限制得分范围
    score = max(0, min(100, score))
    
    return score, reasons


def generate_buy_recommendation(score: float, pattern: StockPattern) -> Tuple[str, str]:
    """生成购买建议
    
    Returns:
        (建议等级, 详细说明)
    """
    if score >= 75:
        level = "强烈建议购买"
        detail = "资金大幅流入，价格走势强劲，技术指标良好，建议积极买入。"
    elif score >= 60:
        level = "建议购买"
        detail = "资金流入明显，价格走势较好，可以考虑买入。"
    elif score >= 45:
        level = "谨慎购买"
        detail = "资金流向中性，价格走势一般，建议谨慎观察后再决定。"
    elif score >= 30:
        level = "不建议购买"
        detail = "资金流出明显，价格走势较弱，建议观望。"
    else:
        level = "强烈不建议购买"
        detail = "资金大幅流出，价格走势疲弱，建议避免买入。"
    
    return level, detail


def print_buy_analysis_report(pattern: StockPattern, period_flows: Dict[str, Any], 
                              score: float, reasons: List[str], recommendation: Tuple[str, str]):
    """打印购买分析报告"""
    print("=" * 80)
    print(f"股票代码: {pattern.code} - 购买信号分析")
    print("=" * 80)
    print()
    
    print("【资金流向总览】")
    print(f"  买入总量: {pattern.buy_volume:,}手")
    print(f"  卖出总量: {pattern.sell_volume:,}手")
    print(f"  净流入: {pattern.net_inflow:,}手")
    print(f"  净流入比例: {pattern.net_inflow_ratio:.2f}%")
    print()
    
    if period_flows:
        print("【分时段资金流向】")
        period_names = {
            'early_morning': '早盘(9:30-10:00)',
            'morning': '上午(10:00-11:00)',
            'midday': '中午(11:00-13:00)',
            'afternoon': '下午(13:00-14:30)',
            'late_afternoon': '尾盘(14:30-15:00)',
        }
        for period_key, period_name in period_names.items():
            if period_key in period_flows:
                flow = period_flows[period_key]
                flow_direction = "流入" if flow['net_flow'] > 0 else "流出"
                print(f"  {period_name}: {flow_direction} {abs(flow['net_flow']):,}手 "
                      f"({flow['net_flow_ratio']:+.2f}%)")
        print()
    
    print("【价格走势】")
    print(f"  前收盘价: {pattern.pre_price:.2f}元")
    print(f"  开盘价: {pattern.opening_price:.2f}元")
    print(f"  收盘价: {pattern.closing_price:.2f}元")
    price_change = (pattern.closing_price - pattern.opening_price) / pattern.opening_price * 100
    print(f"  日内涨跌: {price_change:+.2f}%")
    print()
    
    print("【购买信号评分】")
    print(f"  综合得分: {score:.1f}/100")
    print()
    print("  评分理由:")
    for i, reason in enumerate(reasons, 1):
        print(f"    {i}. {reason}")
    print()
    
    print("=" * 80)
    print("【购买建议】")
    print(f"  建议等级: {recommendation[0]}")
    print(f"  详细说明: {recommendation[1]}")
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description='基于资金流向分析股票购买信号')
    parser.add_argument('log_file', help='日志文件路径')
    parser.add_argument('--market', type=int, default=0, 
                       help='市场代码（0=创业板/科创板，1=主板），默认0')
    
    args = parser.parse_args()
    
    try:
        # 分析股票模式
        pattern = analyze_stock_pattern(args.log_file, market=args.market)
        
        # 解析交易数据用于趋势分析
        data = parse_log_file(args.log_file)
        details = data['data']['details']
        _, trading_data = split_auction_and_trading_data(details)
        
        # 分析资金流向趋势
        period_flows = analyze_fund_flow_trend(trading_data)
        
        # 计算购买信号得分
        score, reasons = calculate_buy_signal_score(pattern, period_flows)
        
        # 生成购买建议
        recommendation = generate_buy_recommendation(score, pattern)
        
        # 打印报告
        print_buy_analysis_report(pattern, period_flows, score, reasons, recommendation)
        
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())

