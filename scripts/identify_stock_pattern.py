#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票交易模式识别脚本

根据交易日志文件识别股票的交易特征，包括：
- 涨停模式
- 开盘跳涨模式
- 成交量异常模式
- 资金流向模式
- 集合竞价特征

用法:
    python scripts/identify_stock_pattern.py <log_file>
    python scripts/identify_stock_pattern.py 300189.log
"""

import argparse
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from stock_collector.data import (
    parse_log_file,
    split_auction_and_trading_data,
)


@dataclass
class StockPattern:
    """股票交易模式识别结果"""
    code: str
    pre_price: float
    opening_price: float
    closing_price: float
    highest_price: float
    lowest_price: float
    
    # 涨停相关
    is_limit_up: bool
    limit_up_price: float
    limit_up_ratio: float
    
    # 开盘跳涨
    opening_jump_pct: float
    is_opening_jump: bool
    
    # 成交量特征
    total_volume: int
    early_volume: int  # 早盘成交量（9:30-10:00）
    late_volume: int  # 尾盘成交量（11:00-11:30）
    volume_concentration: float  # 成交量集中度
    
    # 资金流向
    buy_count: int
    sell_count: int
    buy_volume: int
    sell_volume: int
    net_inflow: int
    net_inflow_ratio: float
    
    # 集合竞价特征
    auction_price_range: Tuple[float, float]
    auction_volume: int
    auction_price_change_pct: float
    
    # 模式标签
    patterns: List[str]
    confidence: float  # 模式识别置信度（0-1）


# 使用工具箱中的函数，已移除本地实现
# parse_log_file 和 split_auction_and_trading_data 从 stock_collector.trading.utils 导入


def identify_limit_up_pattern(
    pre_price: float,
    highest_price: float,
    market: int = 0
) -> Tuple[bool, float, float]:
    """识别涨停模式
    
    Args:
        pre_price: 前收盘价
        highest_price: 最高价
        market: 市场代码（0=创业板/科创板，1=主板）
        
    Returns:
        (是否涨停, 涨停价, 涨停幅度)
    """
    # 创业板/科创板：20%涨停
    # 主板：10%涨停
    limit_ratio = 0.20 if market == 0 else 0.10
    limit_up_price = pre_price * (1 + limit_ratio)
    
    # 允许0.01的误差
    is_limit_up = highest_price >= limit_up_price * 0.999
    
    return is_limit_up, limit_up_price, limit_ratio


def identify_opening_jump_pattern(
    pre_price: float,
    opening_price: float,
    threshold: float = 0.02
) -> Tuple[bool, float]:
    """识别开盘跳涨模式
    
    Args:
        pre_price: 前收盘价
        opening_price: 开盘价
        threshold: 跳涨阈值（默认2%）
        
    Returns:
        (是否跳涨, 跳涨幅度)
    """
    jump_pct = (opening_price - pre_price) / pre_price
    is_jump = jump_pct >= threshold
    
    return is_jump, jump_pct * 100


def calculate_volume_features(trading_data: List[Dict]) -> Dict[str, Any]:
    """计算成交量特征"""
    if not trading_data:
        return {
            'total_volume': 0,
            'early_volume': 0,
            'late_volume': 0,
            'volume_concentration': 0.0,
        }
    
    total_volume = sum(t['volume'] for t in trading_data)
    
    # 早盘成交量（9:30-10:00）
    early_volume = sum(
        t['volume'] for t in trading_data
        if t['time'] >= '09:30:00' and t['time'] < '10:00:00'
    )
    
    # 尾盘成交量（11:00-11:30）
    late_volume = sum(
        t['volume'] for t in trading_data
        if t['time'] >= '11:00:00' and t['time'] <= '11:30:00'
    )
    
    # 成交量集中度（早盘成交量占总成交量的比例）
    volume_concentration = early_volume / total_volume if total_volume > 0 else 0.0
    
    return {
        'total_volume': total_volume,
        'early_volume': early_volume,
        'late_volume': late_volume,
        'volume_concentration': volume_concentration,
    }


def calculate_fund_flow(trading_data: List[Dict]) -> Dict[str, Any]:
    """计算资金流向特征"""
    if not trading_data:
        return {
            'buy_count': 0,
            'sell_count': 0,
            'buy_volume': 0,
            'sell_volume': 0,
            'net_inflow': 0,
            'net_inflow_ratio': 0.0,
        }
    
    buy_data = [t for t in trading_data if t['trade_type'] == 2]
    sell_data = [t for t in trading_data if t['trade_type'] == 1]
    
    buy_count = len(buy_data)
    sell_count = len(sell_data)
    buy_volume = sum(t['volume'] for t in buy_data)
    sell_volume = sum(t['volume'] for t in sell_data)
    net_inflow = buy_volume - sell_volume
    
    total_volume = buy_volume + sell_volume
    net_inflow_ratio = (net_inflow / total_volume * 100) if total_volume > 0 else 0.0
    
    return {
        'buy_count': buy_count,
        'sell_count': sell_count,
        'buy_volume': buy_volume,
        'sell_volume': sell_volume,
        'net_inflow': net_inflow,
        'net_inflow_ratio': net_inflow_ratio,
    }


def analyze_auction_pattern(auction_data: List[Dict], pre_price: float) -> Dict[str, Any]:
    """分析集合竞价特征"""
    if not auction_data:
        return {
            'price_range': (0.0, 0.0),
            'volume': 0,
            'price_change_pct': 0.0,
        }
    
    prices = [a['price'] for a in auction_data]
    volumes = [a['volume'] for a in auction_data]
    
    price_min = min(prices)
    price_max = max(prices)
    total_volume = sum(volumes)
    
    # 集合竞价最后价格
    last_price = auction_data[-1]['price']
    price_change_pct = (last_price - pre_price) / pre_price * 100
    
    return {
        'price_range': (price_min, price_max),
        'volume': total_volume,
        'price_change_pct': price_change_pct,
    }


def identify_patterns(pattern: StockPattern) -> Tuple[List[str], float]:
    """识别交易模式并计算置信度"""
    patterns = []
    confidence_scores = []
    
    # 1. 涨停模式
    if pattern.is_limit_up:
        patterns.append("涨停")
        confidence_scores.append(0.9)
    
    # 2. 开盘跳涨模式
    if pattern.is_opening_jump:
        patterns.append("开盘跳涨")
        confidence_scores.append(0.8)
    
    # 3. 成交量集中模式（早盘成交量占比高）
    if pattern.volume_concentration > 0.4:
        patterns.append("成交量集中")
        confidence_scores.append(0.7)
    
    # 4. 资金大幅流入模式
    if pattern.net_inflow_ratio > 15:
        patterns.append("资金大幅流入")
        confidence_scores.append(0.85)
    
    # 5. 涨停+资金流入组合
    if pattern.is_limit_up and pattern.net_inflow_ratio > 10:
        patterns.append("涨停吸筹")
        confidence_scores.append(0.95)
    
    # 6. 开盘跳涨+成交量集中组合
    if pattern.is_opening_jump and pattern.volume_concentration > 0.3:
        patterns.append("开盘抢筹")
        confidence_scores.append(0.85)
    
    # 7. 集合竞价异动
    if abs(pattern.auction_price_change_pct) > 2:
        patterns.append("集合竞价异动")
        confidence_scores.append(0.75)
    
    # 计算平均置信度
    avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.5
    
    return patterns, avg_confidence


def analyze_stock_pattern(log_file: str, market: int = 0) -> StockPattern:
    """分析股票交易模式"""
    # 解析日志文件
    data = parse_log_file(log_file)
    code = data['data']['code']
    pre_price = data['data']['prePrice']
    market_code = data['data'].get('market', market)
    
    # 解析交易明细
    details = data['data']['details']
    auction_data, trading_data = split_auction_and_trading_data(details)
    
    if not trading_data:
        raise ValueError("没有找到连续交易数据")
    
    # 计算价格特征
    prices = [t['price'] for t in trading_data]
    opening_price = trading_data[0]['price']
    closing_price = trading_data[-1]['price']
    highest_price = max(prices)
    lowest_price = min(prices)
    
    # 识别涨停
    is_limit_up, limit_up_price, limit_up_ratio = identify_limit_up_pattern(
        pre_price, highest_price, market_code
    )
    
    # 识别开盘跳涨
    is_opening_jump, opening_jump_pct = identify_opening_jump_pattern(
        pre_price, opening_price
    )
    
    # 计算成交量特征
    volume_features = calculate_volume_features(trading_data)
    
    # 计算资金流向
    fund_flow = calculate_fund_flow(trading_data)
    
    # 分析集合竞价
    auction_features = analyze_auction_pattern(auction_data, pre_price)
    
    # 构建模式对象
    pattern = StockPattern(
        code=code,
        pre_price=pre_price,
        opening_price=opening_price,
        closing_price=closing_price,
        highest_price=highest_price,
        lowest_price=lowest_price,
        is_limit_up=is_limit_up,
        limit_up_price=limit_up_price,
        limit_up_ratio=limit_up_ratio * 100,
        opening_jump_pct=opening_jump_pct,
        is_opening_jump=is_opening_jump,
        total_volume=volume_features['total_volume'],
        early_volume=volume_features['early_volume'],
        late_volume=volume_features['late_volume'],
        volume_concentration=volume_features['volume_concentration'],
        buy_count=fund_flow['buy_count'],
        sell_count=fund_flow['sell_count'],
        buy_volume=fund_flow['buy_volume'],
        sell_volume=fund_flow['sell_volume'],
        net_inflow=fund_flow['net_inflow'],
        net_inflow_ratio=fund_flow['net_inflow_ratio'],
        auction_price_range=auction_features['price_range'],
        auction_volume=auction_features['volume'],
        auction_price_change_pct=auction_features['price_change_pct'],
        patterns=[],
        confidence=0.0,
    )
    
    # 识别模式
    patterns, confidence = identify_patterns(pattern)
    pattern.patterns = patterns
    pattern.confidence = confidence
    
    return pattern


def print_pattern_report(pattern: StockPattern):
    """打印模式识别报告"""
    print("=" * 80)
    print(f"股票代码: {pattern.code}")
    print("=" * 80)
    print()
    
    print("【价格特征】")
    print(f"  前收盘价: {pattern.pre_price:.2f}元")
    print(f"  开盘价: {pattern.opening_price:.2f}元")
    print(f"  收盘价: {pattern.closing_price:.2f}元")
    print(f"  最高价: {pattern.highest_price:.2f}元")
    print(f"  最低价: {pattern.lowest_price:.2f}元")
    print()
    
    print("【涨停分析】")
    print(f"  是否涨停: {'是' if pattern.is_limit_up else '否'}")
    if pattern.is_limit_up:
        print(f"  涨停价: {pattern.limit_up_price:.2f}元")
        print(f"  涨停幅度: {pattern.limit_up_ratio:.2f}%")
    print()
    
    print("【开盘跳涨】")
    print(f"  是否跳涨: {'是' if pattern.is_opening_jump else '否'}")
    print(f"  跳涨幅度: {pattern.opening_jump_pct:.2f}%")
    print()
    
    print("【成交量特征】")
    print(f"  总成交量: {pattern.total_volume:,}手")
    print(f"  早盘成交量: {pattern.early_volume:,}手 ({pattern.volume_concentration*100:.1f}%)")
    print(f"  尾盘成交量: {pattern.late_volume:,}手")
    print()
    
    print("【资金流向】")
    print(f"  买入次数: {pattern.buy_count}次")
    print(f"  卖出次数: {pattern.sell_count}次")
    print(f"  买入总量: {pattern.buy_volume:,}手")
    print(f"  卖出总量: {pattern.sell_volume:,}手")
    print(f"  净流入: {pattern.net_inflow:,}手 ({pattern.net_inflow_ratio:.2f}%)")
    print()
    
    print("【集合竞价】")
    print(f"  价格范围: {pattern.auction_price_range[0]:.2f} - {pattern.auction_price_range[1]:.2f}元")
    print(f"  总成交量: {pattern.auction_volume:,}手")
    print(f"  价格变化: {pattern.auction_price_change_pct:.2f}%")
    print()
    
    print("【识别模式】")
    if pattern.patterns:
        print(f"  模式标签: {', '.join(pattern.patterns)}")
        print(f"  置信度: {pattern.confidence:.2%}")
    else:
        print("  未识别到明显模式")
    print()
    
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description='股票交易模式识别工具')
    parser.add_argument('log_file', help='日志文件路径')
    parser.add_argument('--market', type=int, default=0, 
                       help='市场代码（0=创业板/科创板，1=主板），默认0')
    
    args = parser.parse_args()
    
    try:
        pattern = analyze_stock_pattern(args.log_file, market=args.market)
        print_pattern_report(pattern)
    except Exception as e:
        print(f"错误: {e}")
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())


