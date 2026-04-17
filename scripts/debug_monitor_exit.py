#!/usr/bin/env python3
"""
量化趋势分析工具 - 专业交易员优化版
聚焦真正有价值的核心指标

核心分析策略（专业交易员视角）：
1. 大单流向分析：识别主力资金真实动向（核心指标）
2. 价格位置分析：判断当前价格在今日价格区间的位置（高/中/低）
3. 成交量趋势分析：识别放量/缩量，判断趋势强度
4. 价段分析：识别关键支撑/阻力位和成交密集区
5. 盘口压力分析：五档盘口真实反映买卖压力

新增功能：
6. 快速拉升阶段分析：分析秒成交中有快速拉升大幅上涨阶段的成交量与均价
"""

import sys
import traceback
import math
from pathlib import Path
from typing import Optional, Dict, List, Any, Tuple
from datetime import datetime, time
from concurrent.futures import ThreadPoolExecutor, as_completed

# 设置项目路径
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from stock_collector.providers.eastmoney.utils import is_trading_time
from stock_collector.core.http_client import HttpClient
from stock_collector.utils.interval import Interval
from datetime import datetime, time

# 导入通用分析模块
from scripts.analyze.quantitative_trend_analyzer import (
    QuantitativeTrendAnalyzer
)
from scripts.analyze.pattern_analyzer import analyze_trading_patterns
from scripts.analyze.fund_classification_analyzer import analyze_fund_classification
from scripts.analyze.volume_prediction import predict_daily_volume
from scripts.collect.quantitative_data_collector import (
    collect_all_data
)
from stock_collector.utils.stock_code import get_market_code, get_sec_id
import pandas as pd


def parse_time(time_str: str) -> int:
    """将时间字符串转换为秒数（从00:00:00开始）
    
    Args:
        time_str: 时间字符串，格式为 "HH:MM:SS"
    
    Returns:
        从00:00:00开始的秒数
    """
    try:
        parts = time_str.split(':')
        if len(parts) == 3:
            hours = int(parts[0])
            minutes = int(parts[1])
            seconds = int(parts[2])
            return hours * 3600 + minutes * 60 + seconds
        return 0
    except (ValueError, IndexError):
        return 0


def find_rapid_increase_stages(
    trading_data: List[Dict[str, Any]],
    window_seconds: int = 60,  # 保留参数但不使用，用于兼容性
    min_price_increase_pct: float = 1.0,
    min_continuous_increase: int = 5,  # 保留参数但不使用，用于兼容性
    max_pullback_ratio: float = 0.3  # 允许的最大回调比例（相对于涨幅）
) -> List[Dict[str, Any]]:
    """识别快速拉升大幅上涨阶段
    
    新逻辑：从低点追踪到最高点，不使用固定时间窗口
    例如：002905在10:55～11:01从11.01拉到11.35这种成交特征
    
    Args:
        trading_data: 秒成交数据列表，每个元素包含 time, price, volume, trade_type
        window_seconds: 时间窗口大小（秒），已废弃，保留用于兼容性
        min_price_increase_pct: 最小价格涨幅（百分比），默认1.0%
        min_continuous_increase: 最小连续上涨笔数，已废弃，保留用于兼容性
        max_pullback_ratio: 允许的最大回调比例（相对于涨幅），默认0.3（30%）
    
    Returns:
        快速拉升阶段列表，每个阶段包含：
        - start_time: 开始时间
        - end_time: 结束时间
        - start_price: 起始价格（低点）
        - end_price: 结束价格（最高点）
        - price_increase_pct: 价格涨幅百分比
        - total_volume: 总成交量（手）
        - avg_price: 加权平均价格
        - trade_count: 成交笔数
    """
    if not trading_data or len(trading_data) < 2:
        return []
    
    # 过滤有效数据（价格和成交量都大于0）
    valid_trades = [
        t for t in trading_data
        if t.get('price', 0) > 0 and t.get('volume', 0) > 0
    ]
    
    if len(valid_trades) < 2:
        return []
    
    # 按时间排序（确保顺序正确）
    valid_trades.sort(key=lambda x: parse_time(x.get('time', '00:00:00')))
    
    stages = []
    i = 0
    
    while i < len(valid_trades) - 1:
        # 从当前位置开始，寻找低点
        start_idx = i
        start_trade = valid_trades[start_idx]
        start_price = start_trade['price']
        start_time = start_trade['time']
        
        # 向前查找局部低点（如果后续价格更高，说明当前可能是低点）
        # 检查前几个点，如果当前点比前面低，则认为是低点
        is_low_point = True
        lookback = min(3, start_idx)  # 向前看3个点
        for j in range(start_idx - lookback, start_idx):
            if j >= 0 and valid_trades[j]['price'] < start_price:
                is_low_point = False
                break
        
        # 如果不是明显的低点，跳过
        if not is_low_point and start_idx > 0:
            i += 1
            continue
        
        # 从低点开始追踪到最高点
        max_price = start_price
        max_price_idx = start_idx
        stage_trades = [start_trade]
        j = start_idx + 1
        
        # 追踪价格上涨过程，允许小幅回调
        while j < len(valid_trades):
            current_trade = valid_trades[j]
            current_price = current_trade['price']
            
            # 如果价格创新高，更新最高点
            if current_price > max_price:
                max_price = current_price
                max_price_idx = j
                stage_trades.append(current_trade)
            else:
                # 价格下跌，检查回调幅度
                price_increase = max_price - start_price
                current_pullback = max_price - current_price
                
                # 如果回调幅度超过允许范围（相对于涨幅），结束阶段
                if price_increase > 0:
                    pullback_ratio = current_pullback / price_increase
                    if pullback_ratio > max_pullback_ratio:
                        # 回调过大，结束阶段
                        break
                
                # 允许小幅回调，继续追踪
                stage_trades.append(current_trade)
            
            j += 1
        
        # 检查是否形成有效的快速拉升阶段
        if len(stage_trades) > 1:
            # 使用最高点作为结束点
            end_trade = valid_trades[max_price_idx]
            end_price = max_price
            end_time = end_trade['time']
            
            # 计算涨幅
            price_increase_pct = (end_price - start_price) / start_price * 100
            
            # 如果涨幅超过阈值，记录为快速拉升阶段
            if price_increase_pct >= min_price_increase_pct:
                # 只统计到最高点的交易（不包括回调部分）
                stage_trades_to_max = valid_trades[start_idx:max_price_idx + 1]
                
                # 计算总成交量和加权平均价格
                total_volume = sum(t['volume'] for t in stage_trades_to_max)
                total_amount = sum(t['price'] * t['volume'] for t in stage_trades_to_max)
                avg_price = total_amount / total_volume if total_volume > 0 else 0.0
                
                # 计算阶段持续时间（秒）
                duration_seconds = parse_time(end_time) - parse_time(start_time)
                if duration_seconds < 0:
                    duration_seconds = 0
                
                stages.append({
                    'start_time': start_time,
                    'end_time': end_time,
                    'duration_seconds': duration_seconds,
                    'start_price': start_price,
                    'end_price': end_price,
                    'price_increase': end_price - start_price,
                    'price_increase_pct': price_increase_pct,
                    'total_volume': total_volume,
                    'avg_price': avg_price,
                    'trade_count': len(stage_trades_to_max),
                    'trades': stage_trades_to_max
                })
                
                # 移动到最高点之后，继续寻找下一个阶段
                i = max_price_idx + 1
            else:
                # 涨幅不够，继续下一个点
                i += 1
        else:
            i += 1
    
    return stages


def print_rapid_increase_analysis(
    stock_code: str,
    stages: List[Dict[str, Any]],
    pre_price: float = 0.0,
    daily_total_volume: float = 0.0
) -> None:
    """打印快速拉升阶段分析结果（简化版，只显示关键信息）
    
    Args:
        stock_code: 股票代码
        stages: 快速拉升阶段列表
        pre_price: 前收盘价（用于计算涨跌幅）
        daily_total_volume: 从开盘到现在的总成交量（手），用于计算占比
    """
    if not stages:
        return
    
    # 计算关键统计信息
    total_volume_all = sum(s['total_volume'] for s in stages)
    max_increase_pct = max(s['price_increase_pct'] for s in stages)
    total_amount_all = sum(s['avg_price'] * s['total_volume'] for s in stages)
    weighted_avg_price = total_amount_all / total_volume_all if total_volume_all > 0 else 0.0
    
    # 找出涨幅最大的阶段（用于显示关键信息）
    max_stage = max(stages, key=lambda x: x['price_increase_pct'])
    
    # 计算最强阶段的成交量占比（占从开盘到现在总成交量的百分比）
    if daily_total_volume > 0:
        max_stage_volume_ratio = min(100.0, (max_stage['total_volume'] / daily_total_volume * 100))
    else:
        # 如果没有提供当日总成交量，使用所有快速拉升阶段的总成交量作为后备
        if total_volume_all > 0:
            max_stage_volume_ratio = min(100.0, (max_stage['total_volume'] / total_volume_all * 100))
            # 如果只有一个阶段，占比应该是100%
            if len(stages) == 1:
                max_stage_volume_ratio = 100.0
        else:
            max_stage_volume_ratio = 0.0
    
    # 简化输出：只显示关键信息
    print(f"  🚀 快速拉升: {len(stages)}个阶段 | "
          f"最大涨幅{max_increase_pct:.2f}% | "
          f"总成交量{total_volume_all:,}手 | "
          f"加权均价{weighted_avg_price:.2f} | "
          f"最强阶段[{max_stage['start_time']}-{max_stage['end_time']}] "
          f"{max_stage['start_price']:.2f}→{max_stage['end_price']:.2f}(+{max_stage['price_increase_pct']:.2f}%) "
          f"成交量占比{max_stage_volume_ratio:.1f}% 均价{max_stage['avg_price']:.2f}")


def analyze_enhanced_trading_metrics(
        trading_data: List[Dict[str, Any]],
        current_price: float,
        price_df: Any = None,
        fund_flow_df: Any = None
) -> Dict[str, Any]:
    """专业交易员视角的核心交易指标分析
    
    核心指标（聚焦真正有价值的指标）：
    1. 价格相对位置（在今日价格区间的位置）- 判断买入时机
    2. 成交量强度（基于时间窗口的成交量对比）- 识别放量/缩量
    3. 大单净流入（识别主力资金真实动向）- 核心指标
    4. 大单平均成交价格（大幅流入/流出时显示）- 判断主力成本
    
    Args:
        trading_data: 分时成交数据列表
        current_price: 当前价格
        price_df: 价格数据DataFrame（可选）
        fund_flow_df: 资金流数据DataFrame（可选，用于统一大单流向计算）
    
    Returns:
        核心交易指标字典
    """
    if not trading_data:
        return {}
    
    valid_trades = [
        t for t in trading_data
        if t.get('price', 0) > 0 and t.get('volume', 0) > 0
    ]
    
    if not valid_trades:
        return {}
    
    prices = [t['price'] for t in valid_trades]
    volumes = [t['volume'] for t in valid_trades]
    
    # 1. 价格相对位置（当前价格在今日价格区间的位置）- 核心指标
    if current_price > 0:
        all_prices = prices + [current_price]
    else:
        all_prices = prices
    
    if not all_prices:
        price_position = 50.0
        position_level = '中'
    else:
        min_price = min(all_prices)
        max_price = max(all_prices)
        price_range = max_price - min_price
        
        if price_range > 0:
            price_position = (current_price - min_price) / price_range * 100  # 0-100%
            price_position = max(0.0, min(100.0, price_position))
            if price_position < 30:
                position_level = '低'
            elif price_position < 70:
                position_level = '中'
            else:
                position_level = '高'
        else:
            price_position = 50.0
            position_level = '中'
    
    # 2. 成交量强度（基于时间窗口，更可靠）
    if len(volumes) >= 120:
        recent_volumes = volumes[-60:]
        earlier_volumes = volumes[-120:-60]
        recent_avg = sum(recent_volumes) / len(recent_volumes)
        earlier_avg = sum(earlier_volumes) / len(earlier_volumes)
    elif len(volumes) >= 40:
        recent_volumes = volumes[-20:]
        earlier_volumes = volumes[-40:-20]
        recent_avg = sum(recent_volumes) / len(recent_volumes)
        earlier_avg = sum(earlier_volumes) / len(earlier_volumes)
    else:
        avg_volume = sum(volumes) / len(volumes)
        recent_avg = avg_volume
        earlier_avg = avg_volume
    
    if earlier_avg > 0:
        volume_ratio = recent_avg / earlier_avg
        if volume_ratio > 1.5:
            volume_trend = '放量'
        elif volume_ratio > 1.2:
            volume_trend = '温和放量'
        elif volume_ratio < 0.7:
            volume_trend = '缩量'
        elif volume_ratio < 0.85:
            volume_trend = '温和缩量'
        else:
            volume_trend = '平量'
    elif recent_avg > 0:
        volume_ratio = 999.0
        volume_trend = '放量'
    elif recent_avg == 0 and earlier_avg == 0:
        volume_ratio = 1.0
        volume_trend = '平量'
    else:
        volume_ratio = 0.0
        volume_trend = '极度缩量'
    
    # 3. 大单净流入分析（核心指标）
    large_net_ratio = 0
    large_order_ratio = 0
    large_flow = '平衡'
    large_order_avg_price = None
    
    if fund_flow_df is not None and not fund_flow_df.empty:
        try:
            row = fund_flow_df.iloc[0]
            
            def safe_get(key: str, default: float = 0.0) -> float:
                val = row.get(key, default)
                if val is None:
                    return default
                try:
                    val_float = float(val)
                    if math.isnan(val_float):
                        return default
                    return val_float
                except (ValueError, TypeError):
                    return default
            
            large_net_ratio = safe_get('大单净比', 0.0)
            
            large_buy_amount = safe_get('大单流入', 0.0)
            large_sell_amount = safe_get('大单流出', 0.0)
            total_amount = safe_get('总成交', 1.0)
            
            if total_amount > 0:
                large_order_ratio = (large_buy_amount + large_sell_amount) / total_amount * 100
            
            if large_net_ratio > 5:
                large_flow = '大入'
            elif large_net_ratio > 2:
                large_flow = '偏入'
            elif large_net_ratio < -5:
                large_flow = '大出'
            elif large_net_ratio < -2:
                large_flow = '偏出'
            else:
                large_flow = '平衡'
            
            if large_flow in ['大入', '大出']:
                avg_volume = sum(volumes) / len(volumes) if volumes else 0
                if avg_volume > 0:
                    base_threshold = avg_volume * 3
                    large_order_threshold = max(20, min(200, int(base_threshold)))
                else:
                    large_order_threshold = 50
                
                if large_flow == '大入':
                    large_buy_orders = [t for t in valid_trades 
                                      if t.get('trade_type') == 2 and t.get('volume', 0) >= large_order_threshold]
                    if large_buy_orders:
                        total_amount = sum(t['price'] * t['volume'] for t in large_buy_orders)
                        total_vol = sum(t['volume'] for t in large_buy_orders)
                        if total_vol > 0:
                            large_order_avg_price = total_amount / total_vol
                elif large_flow == '大出':
                    large_sell_orders = [t for t in valid_trades 
                                        if t.get('trade_type') == 1 and t.get('volume', 0) >= large_order_threshold]
                    if large_sell_orders:
                        total_amount = sum(t['price'] * t['volume'] for t in large_sell_orders)
                        total_vol = sum(t['volume'] for t in large_sell_orders)
                        if total_vol > 0:
                            large_order_avg_price = total_amount / total_vol
        except Exception as e:
            pass
    
    if large_net_ratio == 0 and large_flow == '平衡':
        avg_volume = sum(volumes) / len(volumes) if volumes else 0
        if avg_volume > 0:
            base_threshold = avg_volume * 3
            large_order_threshold = max(20, min(200, int(base_threshold)))
        else:
            large_order_threshold = 50
        
        large_buy_orders = [t for t in valid_trades if t.get('trade_type') == 2 and t.get('volume', 0) >= large_order_threshold]
        large_sell_orders = [t for t in valid_trades if t.get('trade_type') == 1 and t.get('volume', 0) >= large_order_threshold]
        
        large_buy_volume = sum(t['volume'] for t in large_buy_orders)
        large_sell_volume = sum(t['volume'] for t in large_sell_orders)
        total_volume = sum(volumes)
        
        large_net_volume = large_buy_volume - large_sell_volume
        
        if total_volume > 0:
            large_order_ratio = (large_buy_volume + large_sell_volume) / total_volume * 100
            if large_buy_volume + large_sell_volume > 0:
                large_net_ratio = large_net_volume / (large_buy_volume + large_sell_volume) * 100
            else:
                large_net_ratio = 0
        else:
            large_order_ratio = 0
            large_net_ratio = 0
        
        if large_net_ratio > 20:
            large_flow = '大入'
        elif large_net_ratio > 10:
            large_flow = '偏入'
        elif large_net_ratio < -20:
            large_flow = '大出'
        elif large_net_ratio < -10:
            large_flow = '偏出'
        else:
            large_flow = '平衡'
        
        if large_flow in ['大入', '大出']:
            if large_flow == '大入' and large_buy_orders:
                total_amount = sum(t['price'] * t['volume'] for t in large_buy_orders)
                total_vol = sum(t['volume'] for t in large_buy_orders)
                if total_vol > 0:
                    large_order_avg_price = total_amount / total_vol
            elif large_flow == '大出' and large_sell_orders:
                total_amount = sum(t['price'] * t['volume'] for t in large_sell_orders)
                total_vol = sum(t['volume'] for t in large_sell_orders)
                if total_vol > 0:
                    large_order_avg_price = total_amount / total_vol
    
    return {
        'price_position': price_position,
        'position_level': position_level,
        'volume_ratio': volume_ratio,
        'volume_trend': volume_trend,
        'large_order_ratio': large_order_ratio,
        'large_net_ratio': large_net_ratio,
        'large_flow': large_flow,
        'large_order_avg_price': large_order_avg_price
    }


def analyze_price_segment_trading(
        trading_data: List[Dict[str, Any]],
        current_price: float,
        num_segments: int = 10
) -> Dict[str, Any]:
    """分析分时成交信息，根据价格震荡区间动态划分，找出成交最多的价段"""
    if not trading_data:
        return {
            'top_segment': None,
            'top_segment_price_range': None,
            'top_segment_volume': 0,
            'top_segment_buy_volume': 0,
            'top_segment_sell_volume': 0,
            'top_segment_amount': 0.0,
            'flow_direction': '未知'
        }
    
    valid_trades = [
        t for t in trading_data
        if t.get('price', 0) > 0 and t.get('volume', 0) > 0
    ]
    
    if not valid_trades:
        return {
            'top_segment': None,
            'top_segment_price_range': None,
            'top_segment_volume': 0,
            'top_segment_buy_volume': 0,
            'top_segment_sell_volume': 0,
            'top_segment_amount': 0.0,
            'flow_direction': '未知'
        }
    
    prices = [t['price'] for t in valid_trades]
    
    sorted_prices = sorted(prices)
    n = len(sorted_prices)
    
    if n < 4:
        main_range_start = min(prices)
        main_range_end = max(prices)
    else:
        q25_idx = max(0, int(n * 0.25))
        q75_idx = min(n - 1, int(n * 0.75))
        main_range_start = sorted_prices[q25_idx]
        main_range_end = sorted_prices[q75_idx]
    
    main_range = main_range_end - main_range_start
    
    if main_range < current_price * 0.005:
        q10_idx = int(n * 0.1) if n >= 10 else 0
        q90_idx = int(n * 0.9) if n >= 10 else n - 1
        main_range_start = sorted_prices[q10_idx]
        main_range_end = sorted_prices[q90_idx]
        main_range = main_range_end - main_range_start
    
    if main_range < current_price * 0.001:
        main_range_start = min(prices)
        main_range_end = max(prices)
        main_range = main_range_end - main_range_start
    
    price_volume_map = {}
    for trade in valid_trades:
        price = trade['price']
        volume = trade['volume']
        if main_range_start <= price <= main_range_end:
            price_key = round(price, 2)
            if price_key not in price_volume_map:
                price_volume_map[price_key] = 0
            price_volume_map[price_key] += volume
    
    if not price_volume_map:
        return {
            'top_segment': None,
            'top_segment_price_range': None,
            'top_segment_volume': 0,
            'top_segment_buy_volume': 0,
            'top_segment_sell_volume': 0,
            'top_segment_amount': 0.0,
            'flow_direction': '未知'
        }
    
    price_center = (main_range_start + main_range_end) / 2
    price_volatility = main_range / price_center * 100 if price_center > 0 else 0
    
    if price_volatility > 5:
        dynamic_segments = min(num_segments, 8)
    elif price_volatility > 2:
        dynamic_segments = min(num_segments, 6)
    elif price_volatility > 1:
        dynamic_segments = min(num_segments, 4)
    else:
        dynamic_segments = min(num_segments, 4)
    
    segment_size = main_range / dynamic_segments if dynamic_segments > 0 else main_range
    segment_stats = {}
    
    for idx in range(dynamic_segments):
        seg_start = main_range_start + idx * segment_size
        seg_end = main_range_start + (idx + 1) * segment_size if idx < dynamic_segments - 1 else main_range_end
        
        segment_stats[idx] = {
            'index': idx,
            'start_price': seg_start,
            'end_price': seg_end,
            'total_volume': 0,
            'buy_volume': 0,
            'sell_volume': 0,
            'total_amount': 0.0
        }
    
    for trade in valid_trades:
        price = trade['price']
        volume = trade['volume']
        trade_type = trade.get('trade_type', 0)
        
        if main_range_start <= price <= main_range_end:
            if segment_size > 0:
                segment_idx = int((price - main_range_start) / segment_size)
                if price >= main_range_end:
                    segment_idx = dynamic_segments - 1
                else:
                    segment_idx = min(segment_idx, dynamic_segments - 1)
            else:
                segment_idx = 0
            
            if segment_idx in segment_stats:
                seg = segment_stats[segment_idx]
                seg['total_volume'] += volume
                seg['total_amount'] += price * volume
                
                if trade_type == 2:
                    seg['buy_volume'] += volume
                elif trade_type == 1:
                    seg['sell_volume'] += volume
    
    price_tolerance = current_price * 0.005
    
    nearby_segments = []
    for key, seg in segment_stats.items():
        seg_center = (seg['start_price'] + seg['end_price']) / 2
        if abs(seg_center - current_price) <= price_tolerance:
            nearby_segments.append((key, seg))
    
    if nearby_segments:
        top_nearby_segment = max(nearby_segments, key=lambda x: x[1]['total_volume'])[1]
        top_segment = top_nearby_segment
    else:
        if not segment_stats:
            return {
                'top_segment': None,
                'top_segment_price_range': None,
                'top_segment_volume': 0,
                'top_segment_buy_volume': 0,
                'top_segment_sell_volume': 0,
                'top_segment_amount': 0.0,
                'flow_direction': '未知'
            }
        top_segment_key = max(segment_stats.keys(), key=lambda k: segment_stats[k]['total_volume'])
        top_segment = segment_stats[top_segment_key]
    
    buy_vol = top_segment['buy_volume']
    sell_vol = top_segment['sell_volume']
    total_seg_vol = buy_vol + sell_vol
    
    if total_seg_vol > 0:
        buy_ratio = buy_vol / total_seg_vol
        if buy_ratio > 0.65:
            flow_direction = '入'
        elif buy_ratio < 0.35:
            flow_direction = '出'
        else:
            flow_direction = '平'
    else:
        flow_direction = '平'


    return {
        'top_segment': top_segment['index'],
        'top_segment_price_range': f"{top_segment['start_price']:.2f}-{top_segment['end_price']:.2f}",
        'top_segment_volume': top_segment['total_volume'],
        'top_segment_buy_volume': top_segment['buy_volume'],
        'top_segment_sell_volume': top_segment['sell_volume'],
        'top_segment_amount': top_segment['total_amount'],
        'flow_direction': flow_direction
    }


def print_quantitative_analysis(
        result: Dict[str, Any]
):
    """打印量化分析结果 - 聚焦核心指标的单行格式"""
    if not result or 'error' in result:
        code = result.get('code', 'UNKNOWN') if result else 'UNKNOWN'
        error = result.get('error', '未知错误') if result else '结果为空'
        print(f"{code:<6} | {'⚠️ 分析失败':<12} | 错误: {error}")
        return

    code = result['code']
    current_price = result['current_price']
    price_change_pct = result['price_change_pct']
    enhanced_feature = result['enhanced_feature']
    price_segment_analysis = result.get('price_segment_analysis', {})
    enhanced_metrics = result.get('enhanced_metrics', {})

    price_str = f"{current_price:>5.2f}({price_change_pct * 100:>+4.1f}%)"
    
    pressure_score = enhanced_feature.pressure_score
    
    main_force_net_ratio = enhanced_feature.main_force_net_ratio * 100
    
    segment_info = ""
    if price_segment_analysis and price_segment_analysis.get('top_segment') is not None:
        price_range = price_segment_analysis.get('top_segment_price_range', 'N/A')
        flow_dir = price_segment_analysis.get('flow_direction', '?')
        amount = price_segment_analysis.get('top_segment_amount', 0.0)
        amount_wan = amount / 10000
        segment_info = f"|价段:{price_range:<10}{flow_dir} {amount_wan:>6.1f}万"
    
    metrics_info = ""
    if enhanced_metrics:
        position = enhanced_metrics.get('position_level', '')
        volume_trend = enhanced_metrics.get('volume_trend', '')
        large_net_ratio = enhanced_metrics.get('large_net_ratio', 0.0)
        large_order_avg_price = enhanced_metrics.get('large_order_avg_price')
        
        if abs(large_net_ratio) > 0.1:
            large_flow_pct = f"{large_net_ratio:+.1f}%"
        else:
            large_flow_pct = "0.0%"
        
        if abs(large_net_ratio) > 5 and large_order_avg_price is not None:
            metrics_info = f"|{position}{volume_trend[:2]}{large_flow_pct}{large_order_avg_price:.2f}"
        else:
            metrics_info = f"|{position}{volume_trend[:2]}{large_flow_pct}"

    line = (
        f"{code:<6}|"
        f"{price_str:<9}|"
        f"压{pressure_score:<+4.2f}|"
        f"主{main_force_net_ratio:<+5.1f}%|"
        f"{segment_info}"
        f"{metrics_info}"
    )

    print(line)
    
    trading_pattern = result.get('trading_pattern')
    if trading_pattern and trading_pattern.implied_info:
        key_info = trading_pattern.implied_info[:2]
        for info in key_info:
            print(f"  💡 {info}")
    
    fund_classification = result.get('fund_classification')
    if fund_classification and fund_classification.get('intents'):
        intents = fund_classification['intents']
        main_force_intents = [
            intent for intent in intents
            if intent.fund_type in ['超大单', '大单']
        ]
        if main_force_intents:
            main_force_intents.sort(key=lambda x: x.confidence, reverse=True)
            top_intent = main_force_intents[0]
            if top_intent.confidence > 0.6:
                print(f"  🎯 {top_intent.fund_type}: {top_intent.intent} "
                      f"(置信度: {top_intent.confidence * 100:.0f}%, "
                      f"价格区间: {top_intent.price_range})")
    
    volume_prediction = result.get('volume_prediction')
    if volume_prediction:
        completion = volume_prediction.completion_percentage
        predicted_volume = volume_prediction.predicted_total_volume
        current_volume = volume_prediction.current_volume
        elapsed = volume_prediction.elapsed_seconds
        total_seconds = volume_prediction.total_trading_seconds
        
        predicted_volume_wan = predicted_volume / 10000
        current_volume_wan = current_volume / 10000
        
        print(f"  📊 成交量预测: 当前{current_volume_wan:.1f}万手 / 预测{predicted_volume_wan:.1f}万手 "
              f"({completion:.1f}%, 已交易{elapsed}/{total_seconds}秒)")
        
        if volume_prediction.alert_messages:
            for alert in volume_prediction.alert_messages:
                print(f"  {alert}")


def analyze_single_stock(
        client: HttpClient,
        stock_code: str,
        use_proxy: Optional[bool] = None,
        request_interval: float = 2.0
) -> Optional[Dict[str, Any]]:
    """分析单只股票（支持并发调用）
    
    优化版：只提取核心特征，不进行预测（符合设计意图）
    
    Args:
        client: HttpClient实例
        stock_code: 股票代码
        use_proxy: 是否使用代理
        request_interval: 每次请求之间的间隔（秒）
    
    Returns:
        分析结果字典（不包含预测数据）
    """
    try:
        # 1. 收集数据
        data_result = collect_all_data(
            client=client,
            stock_code=stock_code,
            use_proxy=use_proxy,
            request_interval=request_interval
        )

        if not data_result['success']:
            return {
                'code': stock_code,
                'error': data_result.get('error', '数据收集失败')
            }

        # 2. 提取增强特征（不进行预测，符合设计意图）
        analyzer = QuantitativeTrendAnalyzer(lookback_seconds=300)
        enhanced_feature = analyzer.extract_enhanced_features(
            trading_data=data_result['per_second_data'],
            price_df=data_result['price_df'],
            fund_flow_df=data_result['fund_flow_df'],
            pre_price=data_result['pre_price'],
        )
        
        # 3. 构建分析结果（只包含核心数据）
        analysis_result = {
            'code': stock_code,
            'current_price': enhanced_feature.base_feature.current_price,
            'price_change_pct': enhanced_feature.base_feature.price_change_pct,
            'enhanced_feature': enhanced_feature,
        }

        # 4. 核心分析：价段分析
        if data_result['per_second_data']:
            price_segment_analysis = analyze_price_segment_trading(
                trading_data=data_result['per_second_data'],
                current_price=analysis_result['current_price'],
                num_segments=10
            )
            analysis_result['price_segment_analysis'] = price_segment_analysis
            
            # 5. 核心分析：增强交易指标（大单流向、价格位置、成交量趋势）
            enhanced_metrics = analyze_enhanced_trading_metrics(
                trading_data=data_result['per_second_data'],
                current_price=analysis_result['current_price'],
                price_df=data_result.get('price_df'),
                fund_flow_df=data_result.get('fund_flow_df')
            )
            analysis_result['enhanced_metrics'] = enhanced_metrics
            
            # 6. 核心分析：秒成交数据规律分析（找出隐含信息）
            trading_pattern = analyze_trading_patterns(
                trading_data=data_result['per_second_data'],
                large_order_threshold=100
            )
            analysis_result['trading_pattern'] = trading_pattern
            
            # 7. 核心分析：资金分类分析（拆解主力、超大单、大单、中单、小单分布，推断意图）
            fund_classification_result = analyze_fund_classification(
                trading_data=data_result['per_second_data'],
                current_price=analysis_result['current_price'],
                num_price_segments=10
            )
            analysis_result['fund_classification'] = fund_classification_result
            
            # 8. 核心分析：成交量预测和预警（使用专业交易员优化版预测算法）
            volume_prediction = predict_daily_volume(
                trading_data=data_result['per_second_data'],
                current_volume=None,
                total_trading_seconds=14400,
                use_flush_style=True,
                current_price=analysis_result['current_price'],
                pre_price=data_result.get('pre_price')
            )
            analysis_result['volume_prediction'] = volume_prediction
            
            # 9. 新增：快速拉升阶段分析（使用统一的分析器）
            from stock_collector.analyzers.volume.rapid_increase import RapidIncreaseAnalyzer
            rapid_increase_analyzer = RapidIncreaseAnalyzer(
                min_price_increase_pct=1.0,
                max_pullback_ratio=0.3
            )
            rapid_increase_result = rapid_increase_analyzer.analyze({
                'trading_data': data_result['per_second_data']
            })
            rapid_increase_stages = rapid_increase_result.get('stages', [])
            analysis_result['rapid_increase_stages'] = rapid_increase_stages
            analysis_result['pre_price'] = data_result.get('pre_price', 0)

            # 计算从开盘到现在的总成交量（手）
            daily_total_volume = sum(t.get('volume', 0) for t in data_result.get('per_second_data', []))
            analysis_result['daily_total_volume'] = daily_total_volume

        return analysis_result

    except Exception as e:
        return {
            'code': stock_code,
            'error': str(e),
            'traceback': traceback.format_exc()
        }


def analyze_stocks_concurrent(
        client: HttpClient,
        stock_codes: List[str],
        max_workers: int = 3,
        use_proxy: Optional[bool] = None,
        request_interval: float = 2.0,
        print_immediately: bool = True
) -> List[Dict[str, Any]]:
    """并发分析多只股票
    
    Args:
        client: HttpClient实例
        stock_codes: 股票代码列表
        max_workers: 最大并发数
        use_proxy: 是否使用代理
        request_interval: 每次请求之间的间隔（秒）
        print_immediately: 是否分析完一只立即输出，默认True
    
    Returns:
        分析结果列表（按完成顺序）
    """
    results = []
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_code = {
            executor.submit(
                analyze_single_stock,
                client,
                code,
                use_proxy,
                request_interval
            ): code
            for code in stock_codes
        }
        
        for future in as_completed(future_to_code):
            code = future_to_code[future]
            try:
                result = future.result()
                results.append(result)

                if print_immediately:
                    print_quantitative_analysis(result)
                    # 打印快速拉升阶段分析
                    if result and 'rapid_increase_stages' in result:
                        print_rapid_increase_analysis(
                            stock_code=result['code'],
                            stages=result['rapid_increase_stages'],
                            pre_price=result.get('pre_price', 0),
                            daily_total_volume=result.get('daily_total_volume', 0)
                         )
            except Exception as e:
                error_result = {
                    'code': code,
                    'error': str(e),
                    'traceback': traceback.format_exc()
                }
                results.append(error_result)
                
                if print_immediately:
                    print_quantitative_analysis(error_result)


if __name__ == "__main__":
    print("=" * 130)
    print("量化趋势分析工具 - 专业交易员优化版")
    print("聚焦核心指标：大单流向、价格位置、成交量趋势、价段分析、盘口压力")
    print("新增功能：快速拉升阶段分析（成交量与均价）")
    print("=" * 130)
    print(f"当前时间: {datetime.now()}")
    print(f"是否在交易时间: {is_trading_time()}")
    print()
    
    codes = ["600977", "300345", "600986", "002739", "300427", "002506", "301082", "600875","002032"]
    
    print("开始量化趋势分析监控...")
    print("每轮将获取五档价格、资金流、秒成交三类数据并进行核心指标分析")
    print()

    print("=" * 130)
    print("字段详细解读")
    print("=" * 130)
    print()

    print("【基础信息】")
    print("  代码      : 股票代码（6位数字）")
    print("  价格      : 当前价格(涨跌幅%)")
    print()

    print("【核心指标】")
    print("  压力      : 盘口压力评分 (-1到+1)，正数表示买盘压力大")
    print("  主力      : 主力资金净流入比例 (%)")
    print()

    print("【价段分析】")
    print("  价段      : 当前价格附近的成交密集区价格范围")
    print("  资金流向  : 入/出/平")
    print("  成交金额  : 该价段的成交金额（万元）")
    print()

    print("【核心交易指标】（专业交易员视角）")
    print("  价格位置  : 低/中/高")
    print("  成交量趋势: 放量/温和放量/平量/温和缩量/缩量")
    print("  大单流向  : 显示大单净流入比例（百分比）")
    print()

    print("【快速拉升阶段分析】（新增）")
    print("  识别秒成交数据中快速拉升大幅上涨阶段")
    print("  统计每个阶段的成交量、加权平均价格、持续时间等")
    print()

    print("=" * 130)
    print()

    client = HttpClient(load_proxies_from_file=True)

    interval = Interval(base_interval=5.0, incremental=False, variance=0.1)

    loop_count = 0
    while True:
        loop_count += 1
        
        try:
            if loop_count == 1:
                header = (
                    f"{'代码':<6}|"
                    f"{'价格':<9}|"
                    f"{'压力':<6}|"
                    f"{'主力':<6}|"
                    f"{'价段分析':<25}|"
                    f"{'核心指标':<20}"
                )
                print(header)
                print("-" * 130)
            
            results = analyze_stocks_concurrent(
                client=client,
                stock_codes=codes,
                max_workers=3,
                use_proxy=None,
                request_interval=2.0,
                print_immediately=True
            )
            
            print("-" * 130)
            
            interval.sleep()
            
        except KeyboardInterrupt:
            print("\n\n用户中断，退出程序")
            break
        except Exception as e:
            print(f"\n\n发生错误: {e}")
            traceback.print_exc()
            interval.sleep()
