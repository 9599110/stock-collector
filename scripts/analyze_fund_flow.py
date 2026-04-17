#!/usr/bin/env python3
"""分析股票主力资金流动情况和交易策略

使用方法:
    python scripts/analyze_fund_flow.py <log_file> [--output-format <format>]

示例:
    python scripts/analyze_fund_flow.py 600977.log
    python scripts/analyze_fund_flow.py 600977.log --output-format json
    python scripts/analyze_fund_flow.py 600977.log --output-format markdown
"""

import argparse
import json
import sys
from collections import defaultdict, deque
from datetime import datetime, time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

# 添加项目路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


# 尝试导入项目工具函数
try:
    from stock_collector.trading.utils import (
        extract_auction_data,
        extract_trading_data,
        prepare_trading_dataframe,
    )
except ImportError:
    # 如果导入失败，使用本地实现
    extract_auction_data = None
    extract_trading_data = None
    prepare_trading_dataframe = None


def parse_log_file(file_path: str) -> Dict[str, Any]:
    """解析日志文件
    
    Args:
        file_path: 日志文件路径
        
    Returns:
        解析后的数据字典
        
    Raises:
        FileNotFoundError: 文件不存在
        json.JSONDecodeError: JSON解析失败
    """
    log_path = Path(file_path)
    if not log_path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")
    
    try:
        with open(log_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON解析失败: {e}") from e
    except Exception as e:
        raise RuntimeError(f"读取文件失败: {e}") from e


def parse_trade_details(details: List[str], trade_date: Optional[str] = None) -> pd.DataFrame:
    """解析交易明细数据
    
    Args:
        details: 交易明细列表，格式为 "时间,价格,成交量,未知字段,交易类型"
        trade_date: 交易日期（YYYY-MM-DD格式），如果为None则使用当前日期
        
    Returns:
        DataFrame，包含解析后的交易数据
    """
    if not details:
        return pd.DataFrame(columns=['time', 'price', 'volume', 'field3', 'trade_type', 
                                     'datetime', 'is_sell', 'is_buy', 'is_auction'])
    
    # 如果提供了工具函数，使用它们
    if extract_trading_data and trade_date and prepare_trading_dataframe:
        trading_data = extract_trading_data(details, exclude_auction_before_920=True)
        df = prepare_trading_dataframe(trading_data, trade_date)
        
        # 解析交易类型
        df['is_sell'] = df['trade_type'] == 1
        df['is_buy'] = df['trade_type'] == 2
        df['is_auction'] = df['trade_type'] == 4
        
        # 添加time列
        df['time'] = df['datetime'].dt.strftime('%H:%M:%S')
        
        return df
    
    # 否则使用本地实现
    records = []
    
    for detail in details:
        if not detail or not isinstance(detail, str):
            continue
            
        parts = detail.split(',')
        if len(parts) < 5:
            continue
        
        try:
            time_str = parts[0].strip()
            price = float(parts[1].strip())
            volume = int(parts[2].strip())
            field3 = int(parts[3].strip())
            trade_type = int(parts[4].strip())
            
            records.append({
                'time': time_str,
                'price': price,
                'volume': volume,
                'field3': field3,
                'trade_type': trade_type,
            })
        except (ValueError, IndexError) as e:
            # 跳过无效数据
            continue
    
    if not records:
        return pd.DataFrame(columns=['time', 'price', 'volume', 'field3', 'trade_type',
                                     'datetime', 'is_sell', 'is_buy', 'is_auction'])
    
    df = pd.DataFrame(records)
    
    # 转换时间
    if trade_date:
        df['datetime'] = pd.to_datetime(
            f"{trade_date} {df['time']}", 
            format='%Y-%m-%d %H:%M:%S', 
            errors='coerce'
        )
    else:
        df['datetime'] = pd.to_datetime(df['time'], format='%H:%M:%S', errors='coerce')
    
    # 解析交易类型
    # 1=卖出, 2=买入, 4=集合竞价
    df['is_sell'] = df['trade_type'] == 1
    df['is_buy'] = df['trade_type'] == 2
    df['is_auction'] = df['trade_type'] == 4
    
    # 删除无效的datetime
    df = df.dropna(subset=['datetime'])
    
    # 按时间排序
    df = df.sort_values('datetime')
    
    return df


def calculate_large_order_threshold(df: pd.DataFrame, multiplier: float = 2.0) -> float:
    """计算大单阈值
    
    Args:
        df: 交易数据DataFrame
        multiplier: 倍数，默认2.0（2倍平均成交量）
        
    Returns:
        大单阈值
    """
    if df.empty or 'volume' not in df.columns:
        return 0.0
    avg_volume = df['volume'].mean()
    return avg_volume * multiplier


def analyze_price_movement(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """分析价格变动情况
    
    Args:
        df: 交易数据DataFrame
        
    Returns:
        包含价格上涨、下跌、持平数据的字典
    """
    if df.empty:
        return {
            'price_up': pd.DataFrame(),
            'price_down': pd.DataFrame(),
            'price_flat': pd.DataFrame(),
        }
    
    df = df.copy()
    df['price_change'] = df['price'].diff()
    df['price_change_pct'] = df['price'].pct_change() * 100
    
    price_up = df[df['price_change'] > 0].copy()
    price_down = df[df['price_change'] < 0].copy()
    price_flat = df[df['price_change'] == 0].copy()
    
    return {
        'price_up': price_up,
        'price_down': price_down,
        'price_flat': price_flat,
    }


def analyze_time_periods(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """分析不同时间段的交易数据
    
    Args:
        df: 交易数据DataFrame
        
    Returns:
        包含不同时间段数据的字典
    """
    if df.empty:
        return {
            'morning': pd.DataFrame(),      # 9:30-10:00
            'mid_morning': pd.DataFrame(),  # 10:00-11:30
            'afternoon': pd.DataFrame(),    # 13:00-14:30
            'late_afternoon': pd.DataFrame(),  # 14:30-15:00
        }
    
    df = df.copy()
    df['hour'] = df['datetime'].dt.hour
    df['minute'] = df['datetime'].dt.minute
    df['time_seconds'] = df['datetime'].dt.hour * 3600 + df['datetime'].dt.minute * 60
    
    # 早盘（9:30-10:00）
    morning = df[
        (df['hour'] == 9) & (df['minute'] >= 30)
    ].copy()
    
    # 中盘（10:00-11:30）
    mid_morning = df[
        ((df['hour'] == 10)) |
        ((df['hour'] == 11) & (df['minute'] < 30))
    ].copy()
    
    # 午后（13:00-14:30）
    afternoon = df[
        ((df['hour'] == 13)) |
        ((df['hour'] == 14) & (df['minute'] < 30))
    ].copy()
    
    # 尾盘（14:30-15:00）
    late_afternoon = df[
        ((df['hour'] == 14) & (df['minute'] >= 30)) |
        (df['hour'] == 15)
    ].copy()
    
    return {
        'morning': morning,
        'mid_morning': mid_morning,
        'afternoon': afternoon,
        'late_afternoon': late_afternoon,
    }


def analyze_fund_flow(df: pd.DataFrame, pre_price: float, large_order_multiplier: float = 2.0) -> Dict[str, Any]:
    """分析主力资金流动情况
    
    Args:
        df: 交易数据DataFrame
        pre_price: 前收盘价
        large_order_multiplier: 大单倍数，默认2.0
        
    Returns:
        分析结果字典
    """
    if df.empty:
        return _empty_analysis_result(pre_price)
    
    # 过滤集合竞价数据（只保留最后一笔作为开盘价）
    auction_data = df[df['is_auction']].copy()
    trading_data = df[~df['is_auction']].copy()
    
    # 处理集合竞价：保留最后一笔作为开盘价
    opening_price = None
    if not auction_data.empty:
        last_auction = auction_data.sort_values('datetime').iloc[-1]
        opening_price = last_auction['price']
    
    if opening_price is None and not trading_data.empty:
        opening_price = trading_data.sort_values('datetime').iloc[0]['price']
    
    # 获取收盘价
    closing_price = trading_data.sort_values('datetime').iloc[-1]['price'] if not trading_data.empty else None
    
    # 分析买入卖出
    buy_data = trading_data[trading_data['is_buy']].copy()
    sell_data = trading_data[trading_data['is_sell']].copy()
    
    # 基础统计
    total_buy_volume = buy_data['volume'].sum() if not buy_data.empty else 0
    total_sell_volume = sell_data['volume'].sum() if not sell_data.empty else 0
    net_volume = total_buy_volume - total_sell_volume
    
    total_buy_count = len(buy_data)
    total_sell_count = len(sell_data)
    
    avg_buy_volume = buy_data['volume'].mean() if total_buy_count > 0 else 0
    avg_sell_volume = sell_data['volume'].mean() if total_sell_count > 0 else 0
    
    # 大单分析
    large_order_threshold = calculate_large_order_threshold(trading_data, large_order_multiplier)
    large_buy_orders = buy_data[buy_data['volume'] >= large_order_threshold] if not buy_data.empty else pd.DataFrame()
    large_sell_orders = sell_data[sell_data['volume'] >= large_order_threshold] if not sell_data.empty else pd.DataFrame()
    
    large_buy_volume = large_buy_orders['volume'].sum() if not large_buy_orders.empty else 0
    large_sell_volume = large_sell_orders['volume'].sum() if not large_sell_orders.empty else 0
    large_net_volume = large_buy_volume - large_sell_volume
    
    # 价格变化分析
    price_movement = analyze_price_movement(trading_data)
    price_up = price_movement['price_up']
    price_down = price_movement['price_down']
    
    buy_on_up = price_up[price_up['is_buy']] if not price_up.empty else pd.DataFrame()
    sell_on_up = price_up[price_up['is_sell']] if not price_up.empty else pd.DataFrame()
    buy_on_down = price_down[price_down['is_buy']] if not price_down.empty else pd.DataFrame()
    sell_on_down = price_down[price_down['is_sell']] if not price_down.empty else pd.DataFrame()
    
    # 时间段分析
    time_periods = analyze_time_periods(trading_data)
    morning = time_periods['morning']
    mid_morning = time_periods['mid_morning']
    afternoon = time_periods['afternoon']
    late_afternoon = time_periods['late_afternoon']
    
    def _calc_period_stats(period_df: pd.DataFrame) -> Tuple[float, float, float]:
        """计算时间段统计"""
        if period_df.empty:
            return 0.0, 0.0, 0.0
        buy_vol = period_df[period_df['is_buy']]['volume'].sum()
        sell_vol = period_df[period_df['is_sell']]['volume'].sum()
        net_vol = buy_vol - sell_vol
        return buy_vol, sell_vol, net_vol
    
    morning_buy, morning_sell, morning_net = _calc_period_stats(morning)
    mid_morning_buy, mid_morning_sell, mid_morning_net = _calc_period_stats(mid_morning)
    afternoon_buy, afternoon_sell, afternoon_net = _calc_period_stats(afternoon)
    late_afternoon_buy, late_afternoon_sell, late_afternoon_net = _calc_period_stats(late_afternoon)
    
    # 计算价格波动
    if not trading_data.empty:
        price_volatility = trading_data['price'].std()
        price_amplitude = ((trading_data['price'].max() - trading_data['price'].min()) / 
                          trading_data['price'].min() * 100) if trading_data['price'].min() > 0 else 0
    else:
        price_volatility = 0.0
        price_amplitude = 0.0
    
    # 构建分析结果
    total_volume = total_buy_volume + total_sell_volume
    price_change = closing_price - opening_price if (opening_price and closing_price) else None
    price_change_pct = ((price_change / opening_price * 100) if (opening_price and price_change is not None) else None)
    
    result = {
        'pre_price': pre_price,
        'opening_price': opening_price,
        'closing_price': closing_price,
        'price_change': price_change,
        'price_change_pct': price_change_pct,
        'price_volatility': price_volatility,
        'price_amplitude': price_amplitude,
        'total_records': len(trading_data),
        'buy_count': total_buy_count,
        'sell_count': total_sell_count,
        'buy_count_ratio': (total_buy_count / (total_buy_count + total_sell_count) * 100) if (total_buy_count + total_sell_count) > 0 else 0,
        'sell_count_ratio': (total_sell_count / (total_buy_count + total_sell_count) * 100) if (total_buy_count + total_sell_count) > 0 else 0,
        'total_buy_volume': total_buy_volume,
        'total_sell_volume': total_sell_volume,
        'net_volume': net_volume,
        'net_volume_pct': (net_volume / total_volume * 100) if total_volume > 0 else 0,
        'avg_buy_volume': avg_buy_volume,
        'avg_sell_volume': avg_sell_volume,
        'large_order_threshold': large_order_threshold,
        'large_buy_count': len(large_buy_orders),
        'large_sell_count': len(large_sell_orders),
        'large_buy_volume': large_buy_volume,
        'large_sell_volume': large_sell_volume,
        'large_net_volume': large_net_volume,
        'large_net_volume_ratio': (large_net_volume / total_volume * 100) if total_volume > 0 else 0,
        'buy_on_up_volume': buy_on_up['volume'].sum() if not buy_on_up.empty else 0,
        'sell_on_up_volume': sell_on_up['volume'].sum() if not sell_on_up.empty else 0,
        'buy_on_down_volume': buy_on_down['volume'].sum() if not buy_on_down.empty else 0,
        'sell_on_down_volume': sell_on_down['volume'].sum() if not sell_on_down.empty else 0,
        'morning_buy_volume': morning_buy,
        'morning_sell_volume': morning_sell,
        'morning_net_volume': morning_net,
        'mid_morning_buy_volume': mid_morning_buy,
        'mid_morning_sell_volume': mid_morning_sell,
        'mid_morning_net_volume': mid_morning_net,
        'afternoon_buy_volume': afternoon_buy,
        'afternoon_sell_volume': afternoon_sell,
        'afternoon_net_volume': afternoon_net,
        'late_afternoon_buy_volume': late_afternoon_buy,
        'late_afternoon_sell_volume': late_afternoon_sell,
        'late_afternoon_net_volume': late_afternoon_net,
    }
    
    return result


def _empty_analysis_result(pre_price: float) -> Dict[str, Any]:
    """返回空的分析结果"""
    return {
        'pre_price': pre_price,
        'opening_price': None,
        'closing_price': None,
        'price_change': None,
        'price_change_pct': None,
        'price_volatility': 0.0,
        'price_amplitude': 0.0,
        'total_records': 0,
        'buy_count': 0,
        'sell_count': 0,
        'buy_count_ratio': 0.0,
        'sell_count_ratio': 0.0,
        'total_buy_volume': 0,
        'total_sell_volume': 0,
        'net_volume': 0,
        'net_volume_pct': 0.0,
        'avg_buy_volume': 0.0,
        'avg_sell_volume': 0.0,
        'large_order_threshold': 0.0,
        'large_buy_count': 0,
        'large_sell_count': 0,
        'large_buy_volume': 0,
        'large_sell_volume': 0,
        'large_net_volume': 0,
        'large_net_volume_ratio': 0.0,
        'buy_on_up_volume': 0,
        'sell_on_up_volume': 0,
        'buy_on_down_volume': 0,
        'sell_on_down_volume': 0,
        'morning_buy_volume': 0,
        'morning_sell_volume': 0,
        'morning_net_volume': 0,
        'mid_morning_buy_volume': 0,
        'mid_morning_sell_volume': 0,
        'mid_morning_net_volume': 0,
        'afternoon_buy_volume': 0,
        'afternoon_sell_volume': 0,
        'afternoon_net_volume': 0,
        'late_afternoon_buy_volume': 0,
        'late_afternoon_sell_volume': 0,
        'late_afternoon_net_volume': 0,
    }


class LargeOrderSpanAnalyzer:
    """大单金额跨度分析器
    
    分析增长时购买金额跨度与下跌时出售金额跨度，用于预测涨停或下跌。
    """
    
    def __init__(self, max_history: int = 20):
        """初始化分析器
        
        Args:
            max_history: 最大历史记录数，默认20次
        """
        self.max_history = max_history
        self.history: deque = deque(maxlen=max_history)  # 存储历史大单数据
    
    def add_data(
        self,
        large_inflow: float,
        large_outflow: float,
        large_net_inflow: float,
    ) -> None:
        """添加一次大单数据
        
        Args:
            large_inflow: 大单流入
            large_outflow: 大单流出
            large_net_inflow: 大单净流入
        """
        self.history.append({
            "inflow": large_inflow,
            "outflow": large_outflow,
            "net_inflow": large_net_inflow,
            "timestamp": datetime.now()
        })
    
    def calculate_spans(self) -> Dict[str, Any]:
        """计算增长时购买金额跨度与下跌时出售金额跨度
        
        Returns:
            包含跨度分析结果的字典
        """
        if len(self.history) < 2:
            return {
                "up_buy_span": 0.0,
                "down_sell_span": 0.0,
                "current_trend": "neutral",
                "up_segments": [],
                "down_segments": [],
            }
        
        history_list = list(self.history)
        up_segments = []
        down_segments = []
        
        current_segment_start = 0
        current_segment_type = None
        segment_net_flow = 0.0
        
        for i in range(1, len(history_list)):
            current_net = history_list[i]["net_inflow"]
            previous_net = history_list[i - 1]["net_inflow"]
            
            if current_net > previous_net:
                if current_segment_type != "up":
                    if current_segment_type == "down" and segment_net_flow < 0:
                        down_segments.append((
                            current_segment_start,
                            i - 1,
                            abs(segment_net_flow)
                        ))
                    current_segment_start = i - 1
                    current_segment_type = "up"
                    segment_net_flow = current_net - previous_net
                else:
                    segment_net_flow += (current_net - previous_net)
            elif current_net < previous_net:
                if current_segment_type != "down":
                    if current_segment_type == "up" and segment_net_flow > 0:
                        up_segments.append((
                            current_segment_start,
                            i - 1,
                            segment_net_flow
                        ))
                    current_segment_start = i - 1
                    current_segment_type = "down"
                    segment_net_flow = current_net - previous_net
                else:
                    segment_net_flow += (current_net - previous_net)
        
        if current_segment_type == "up" and segment_net_flow > 0:
            up_segments.append((
                current_segment_start,
                len(history_list) - 1,
                segment_net_flow
            ))
        elif current_segment_type == "down" and segment_net_flow < 0:
            down_segments.append((
                current_segment_start,
                len(history_list) - 1,
                abs(segment_net_flow)
            ))
        
        up_buy_span = sum(seg[2] for seg in up_segments)
        down_sell_span = sum(seg[2] for seg in down_segments)
        
        if len(history_list) >= 2:
            last_net = history_list[-1]["net_inflow"]
            prev_net = history_list[-2]["net_inflow"]
            if last_net > prev_net:
                current_trend = "up"
            elif last_net < prev_net:
                current_trend = "down"
            else:
                current_trend = "neutral"
        else:
            current_trend = "neutral"
        
        return {
            "up_buy_span": up_buy_span,
            "down_sell_span": down_sell_span,
            "current_trend": current_trend,
            "up_segments": up_segments,
            "down_segments": down_segments,
        }
    
    def reset(self) -> None:
        """重置历史数据"""
        self.history.clear()


class TrendAnalyzer:
    """趋势分析器
    
    分析金额持续增加，回调不低于前段上涨的起点，用于预测涨停或下跌。
    """
    
    def __init__(self, max_history: int = 20):
        """初始化分析器"""
        self.max_history = max_history
        self.history: deque = deque(maxlen=max_history)
    
    def add_data(self, net_inflow: float) -> None:
        """添加一次净流入数据"""
        self.history.append({
            "net_inflow": net_inflow,
            "timestamp": datetime.now()
        })
    
    def analyze_trend(self) -> Dict[str, Any]:
        """分析趋势：金额持续增加，回调不低于前段上涨的起点"""
        if len(self.history) < 3:
            return {
                "is_continuous_increase": False,
                "pullback_above_start": False,
                "up_segments": [],
                "current_segment_start": 0.0,
                "prediction": "neutral",
            }
        
        history_list = list(self.history)
        up_segments = []
        
        segment_start_idx = None
        segment_start_value = None
        
        for i in range(1, len(history_list)):
            current_value = history_list[i]["net_inflow"]
            previous_value = history_list[i - 1]["net_inflow"]
            
            if current_value > previous_value:
                if segment_start_idx is None:
                    segment_start_idx = i - 1
                    segment_start_value = previous_value
            else:
                if segment_start_idx is not None:
                    peak_value = max(
                        history_list[j]["net_inflow"]
                        for j in range(segment_start_idx, i)
                    )
                    up_segments.append((
                        segment_start_idx,
                        i - 1,
                        segment_start_value,
                        history_list[i - 1]["net_inflow"],
                        peak_value
                    ))
                    segment_start_idx = None
                    segment_start_value = None
        
        if segment_start_idx is not None:
            peak_value = max(
                history_list[j]["net_inflow"]
                for j in range(segment_start_idx, len(history_list))
            )
            up_segments.append((
                segment_start_idx,
                len(history_list) - 1,
                segment_start_value,
                history_list[-1]["net_inflow"],
                peak_value
            ))
        
        is_continuous_increase = len(up_segments) > 0
        if len(up_segments) >= 2:
            for i in range(1, len(up_segments)):
                if up_segments[i][2] < up_segments[i - 1][2]:
                    is_continuous_increase = False
                    break
        
        pullback_above_start = True
        if len(up_segments) >= 2:
            for i in range(1, len(up_segments)):
                curr_start = up_segments[i][2]
                prev_start = up_segments[i - 1][2]
                if curr_start < prev_start:
                    pullback_above_start = False
                    break
        
        current_segment_start = up_segments[-1][2] if up_segments else 0.0
        
        prediction = "neutral"
        if is_continuous_increase and pullback_above_start:
            prediction = "limit_up"
        elif len(up_segments) > 0:
            last_segment = up_segments[-1]
            if last_segment[3] < last_segment[2]:
                prediction = "limit_down"
        
        return {
            "is_continuous_increase": is_continuous_increase,
            "pullback_above_start": pullback_above_start,
            "up_segments": up_segments,
            "current_segment_start": current_segment_start,
            "prediction": prediction,
        }
    
    def reset(self) -> None:
        """重置历史数据"""
        self.history.clear()


def analyze_large_order_prediction(
    df: pd.DataFrame,
    analysis_result: Optional[Dict[str, Any]] = None,
    span_analyzer: Optional[LargeOrderSpanAnalyzer] = None,
    trend_analyzer: Optional[TrendAnalyzer] = None,
) -> Tuple[Dict[str, Any], LargeOrderSpanAnalyzer, TrendAnalyzer]:
    """分析大单数据，预测涨停或下跌
    
    Args:
        df: 交易数据DataFrame（用于计算大单数据）
        analysis_result: 可选的 analyze_fund_flow 返回的分析结果，如果提供则直接使用其中的大单数据
        span_analyzer: 可选的大单跨度分析器
        trend_analyzer: 可选的趋势分析器
        
    Returns:
        (分析结果字典, 跨度分析器, 趋势分析器) 的元组
    """
    if span_analyzer is None:
        span_analyzer = LargeOrderSpanAnalyzer()
    
    if trend_analyzer is None:
        trend_analyzer = TrendAnalyzer()
    
    # 如果提供了分析结果，直接使用其中的大单数据
    if analysis_result:
        large_buy_volume = analysis_result.get('large_buy_volume', 0)
        large_sell_volume = analysis_result.get('large_sell_volume', 0)
        
        # 计算大单金额（如果有价格数据）
        if 'price' in df.columns and len(df) > 0 and not df.empty:
            avg_price = df['price'].mean()
            large_inflow = large_buy_volume * avg_price
            large_outflow = large_sell_volume * avg_price
        else:
            # 如果没有价格数据，使用成交量作为代理
            large_inflow = large_buy_volume
            large_outflow = large_sell_volume
        
        large_net_inflow = large_inflow - large_outflow
    elif df.empty:
        # 如果没有数据，返回空结果
        span_result = span_analyzer.calculate_spans()
        trend_result = trend_analyzer.analyze_trend()
        return {
            **span_result,
            **trend_result,
            "prediction": "neutral",
            "large_inflow": 0.0,
            "large_outflow": 0.0,
            "large_net_inflow": 0.0,
        }, span_analyzer, trend_analyzer
    else:
        # 从DataFrame中计算大单数据（需要重新计算）
        # 过滤交易数据（排除集合竞价）
        trading_data = df[~df.get('is_auction', pd.Series([False]))].copy() if 'is_auction' in df.columns else df.copy()
        
        if trading_data.empty:
            span_result = span_analyzer.calculate_spans()
            trend_result = trend_analyzer.analyze_trend()
            return {
                **span_result,
                **trend_result,
                "prediction": "neutral",
                "large_inflow": 0.0,
                "large_outflow": 0.0,
                "large_net_inflow": 0.0,
            }, span_analyzer, trend_analyzer
        
        # 计算平均成交量作为大单阈值
        avg_volume = trading_data['volume'].mean() if 'volume' in trading_data.columns else 0
        large_order_threshold = avg_volume * 2.0  # 默认2倍
        
        # 筛选大单
        if 'volume' in trading_data.columns and 'is_buy' in trading_data.columns:
            large_buy_orders = trading_data[
                (trading_data['is_buy']) & 
                (trading_data['volume'] >= large_order_threshold)
            ]
            large_sell_orders = trading_data[
                (trading_data['is_sell']) & 
                (trading_data['volume'] >= large_order_threshold)
            ]
            
            large_buy_volume = large_buy_orders['volume'].sum() if not large_buy_orders.empty else 0
            large_sell_volume = large_sell_orders['volume'].sum() if not large_sell_orders.empty else 0
        else:
            large_buy_volume = 0
            large_sell_volume = 0
        
        # 计算大单金额
        if 'price' in trading_data.columns and len(trading_data) > 0:
            avg_price = trading_data['price'].mean()
            large_inflow = large_buy_volume * avg_price
            large_outflow = large_sell_volume * avg_price
        else:
            large_inflow = large_buy_volume
            large_outflow = large_sell_volume
        
        large_net_inflow = large_inflow - large_outflow
    
    # 添加到分析器
    span_analyzer.add_data(
        float(large_inflow),
        float(large_outflow),
        float(large_net_inflow)
    )
    trend_analyzer.add_data(float(large_net_inflow))
    
    # 计算分析结果
    span_result = span_analyzer.calculate_spans()
    trend_result = trend_analyzer.analyze_trend()
    
    # 综合预测
    prediction = "neutral"
    if trend_result["prediction"] == "limit_up":
        prediction = "limit_up"
    elif trend_result["prediction"] == "limit_down":
        prediction = "limit_down"
    elif span_result["up_buy_span"] > span_result["down_sell_span"] * 2:
        prediction = "limit_up"
    elif span_result["down_sell_span"] > span_result["up_buy_span"] * 2:
        prediction = "limit_down"
    
    return {
        **span_result,
        **trend_result,
        "prediction": prediction,
        "large_inflow": large_inflow,
        "large_outflow": large_outflow,
        "large_net_inflow": large_net_inflow,
    }, span_analyzer, trend_analyzer


def generate_trading_strategy(analysis: Dict[str, Any], custom_thresholds: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """生成交易策略建议
    
    Args:
        analysis: 资金流分析结果
        custom_thresholds: 自定义阈值字典，可以覆盖默认阈值
        
    Returns:
        策略建议字典
    """
    # 默认阈值
    thresholds = {
        'large_net_outflow': -30000,
        'large_net_inflow': 30000,
        'net_outflow_warning': -50000,
        'net_outflow_caution': -20000,
        'net_inflow_strong': 50000,
        'net_inflow_weak': 20000,
        'price_drop_severe': -2.0,
        'price_drop_moderate': -1.0,
        'price_rise_strong': 2.0,
        'morning_outflow_warning': -20000,
    }
    
    if custom_thresholds:
        thresholds.update(custom_thresholds)
    
    strategy = {
        'overall_trend': 'neutral',
        'risk_level': 'medium',
        'recommendations': [],
        'key_indicators': [],
        'trading_suggestions': [],
        'time_period_analysis': [],
    }
    
    # 整体趋势判断
    if analysis['net_volume'] < 0:
        strategy['overall_trend'] = 'bearish'
    elif analysis['net_volume'] > 0:
        strategy['overall_trend'] = 'bullish'
    else:
        strategy['overall_trend'] = 'neutral'
    
    # 价格变化分析
    if analysis['price_change_pct'] is not None:
        if analysis['price_change_pct'] < thresholds['price_drop_severe']:
            strategy['risk_level'] = 'high'
            strategy['key_indicators'].append(f'价格大幅下跌{analysis["price_change_pct"]:.2f}%，风险较高')
        elif analysis['price_change_pct'] < thresholds['price_drop_moderate']:
            strategy['risk_level'] = 'medium-high'
            strategy['key_indicators'].append(f'价格下跌{analysis["price_change_pct"]:.2f}%，需谨慎')
        elif analysis['price_change_pct'] > thresholds['price_rise_strong']:
            strategy['key_indicators'].append(f'价格大幅上涨{analysis["price_change_pct"]:.2f}%，关注持续性')
        
        # 价格波动分析
        if analysis['price_volatility'] > 0:
            strategy['key_indicators'].append(f'价格波动: {analysis["price_volatility"]:.2f}')
        if analysis['price_amplitude'] > 5:
            strategy['key_indicators'].append(f'价格振幅较大: {analysis["price_amplitude"]:.2f}%')
    
    # 主力资金流向
    net_volume = analysis['net_volume']
    if net_volume < thresholds['net_outflow_warning']:
        strategy['recommendations'].append(f'⚠️ 主力资金明显流出，净流出{net_volume:,}手（{analysis["net_volume_pct"]:.2f}%）')
        strategy['trading_suggestions'].append('建议谨慎操作，观望为主')
        strategy['risk_level'] = 'high'
    elif net_volume < thresholds['net_outflow_caution']:
        strategy['recommendations'].append(f'主力资金小幅流出{net_volume:,}手（{analysis["net_volume_pct"]:.2f}%）')
        strategy['trading_suggestions'].append('可考虑减仓或观望')
        if strategy['risk_level'] == 'medium':
            strategy['risk_level'] = 'medium-high'
    elif net_volume > thresholds['net_inflow_strong']:
        strategy['recommendations'].append(f'✅ 主力资金明显流入，净流入{net_volume:,}手（{analysis["net_volume_pct"]:.2f}%）')
        strategy['trading_suggestions'].append('可考虑逢低买入，但需关注持续性')
        strategy['risk_level'] = 'low'
    elif net_volume > thresholds['net_inflow_weak']:
        strategy['recommendations'].append(f'主力资金小幅流入{net_volume:,}手（{analysis["net_volume_pct"]:.2f}%）')
        strategy['trading_suggestions'].append('可考虑轻仓试探')
    
    # 大单分析
    if analysis['large_net_volume'] < -30000:
        strategy['recommendations'].append('⚠️ 大单资金明显流出，主力可能减仓')
        strategy['trading_suggestions'].append('建议减仓或止损')
    elif analysis['large_net_volume'] > 30000:
        strategy['recommendations'].append('✅ 大单资金明显流入，主力可能建仓')
        strategy['trading_suggestions'].append('可关注，等待确认信号')
    
    # 涨跌时的买卖行为
    if analysis['buy_on_up_volume'] > analysis['sell_on_up_volume'] * 10:
        strategy['key_indicators'].append('上涨时追涨买入明显，但需警惕高位风险')
    
    if analysis['sell_on_down_volume'] > analysis['buy_on_down_volume'] * 10:
        strategy['key_indicators'].append('下跌时恐慌卖出明显，需注意风险')
        strategy['trading_suggestions'].append('下跌时不要盲目抄底，等待企稳信号')
    
    # 时间段分析
    if analysis['morning_net_volume'] < thresholds['morning_outflow_warning']:
        strategy['time_period_analysis'].append(f'⚠️ 早盘(9:30-10:00)资金流出明显: {analysis["morning_net_volume"]:,}手')
    
    if analysis['mid_morning_net_volume'] < thresholds['morning_outflow_warning']:
        strategy['time_period_analysis'].append(f'⚠️ 中盘(10:00-11:30)资金流出明显: {analysis["mid_morning_net_volume"]:,}手')
    
    if analysis['afternoon_net_volume'] < thresholds['morning_outflow_warning']:
        strategy['time_period_analysis'].append(f'⚠️ 午后(13:00-14:30)资金流出明显: {analysis["afternoon_net_volume"]:,}手')
    
    if analysis['late_afternoon_net_volume'] < thresholds['morning_outflow_warning']:
        strategy['time_period_analysis'].append(f'⚠️ 尾盘(14:30-15:00)资金流出明显: {analysis["late_afternoon_net_volume"]:,}手')
    
    # 如果某个时间段流入明显，也记录
    for period_name, net_vol in [
        ('早盘', analysis['morning_net_volume']),
        ('中盘', analysis['mid_morning_net_volume']),
        ('午后', analysis['afternoon_net_volume']),
        ('尾盘', analysis['late_afternoon_net_volume']),
    ]:
        if net_vol > thresholds['net_inflow_weak']:
            strategy['time_period_analysis'].append(f'✅ {period_name}资金流入明显: {net_vol:,}手')
    
    # 如果没有任何建议，添加默认建议
    if not strategy['recommendations']:
        strategy['recommendations'].append('主力资金流向相对平衡，建议观望')
    
    if not strategy['trading_suggestions']:
        strategy['trading_suggestions'].append('建议结合技术面和基本面综合判断')
    
    return strategy


def format_number(num: Any, precision: int = 0) -> str:
    """格式化数字，添加千位分隔符"""
    if num is None:
        return "N/A"
    try:
        if isinstance(num, float):
            return f"{num:,.{precision}f}"
        else:
            return f"{int(num):,}"
    except (ValueError, TypeError):
        return str(num)


def print_analysis_report(code: str, analysis: Dict[str, Any], strategy: Dict[str, Any], output_format: str = "text"):
    """打印分析报告
    
    Args:
        code: 股票代码
        analysis: 分析结果
        strategy: 策略建议
        output_format: 输出格式，可选: "text", "json", "markdown"
    """
    if output_format == "json":
        print(json.dumps({
            'code': code,
            'analysis': analysis,
            'strategy': strategy,
        }, indent=2, ensure_ascii=False, default=str))
        return
    
    if output_format == "markdown":
        _print_markdown_report(code, analysis, strategy)
        return
    
    # 默认文本格式
    _print_text_report(code, analysis, strategy)


def _print_text_report(code: str, analysis: Dict[str, Any], strategy: Dict[str, Any]):
    """打印文本格式报告"""
    print("=" * 80)
    print(f"股票代码: {code} - 主力资金流动分析报告")
    print("=" * 80)
    print()
    
    # 价格信息
    print("【价格信息】")
    print(f"  前收盘价: {format_number(analysis['pre_price'], 2)}元")
    if analysis['opening_price']:
        print(f"  开盘价: {format_number(analysis['opening_price'], 2)}元")
    if analysis['closing_price']:
        print(f"  收盘价: {format_number(analysis['closing_price'], 2)}元")
    if analysis['price_change'] is not None:
        change_sign = "+" if analysis['price_change'] >= 0 else ""
        print(f"  价格变化: {change_sign}{format_number(analysis['price_change'], 2)}元 "
              f"({change_sign}{format_number(analysis['price_change_pct'], 2)}%)")
    if analysis['price_volatility'] > 0:
        print(f"  价格波动: {format_number(analysis['price_volatility'], 2)}")
    if analysis['price_amplitude'] > 0:
        print(f"  价格振幅: {format_number(analysis['price_amplitude'], 2)}%")
    print()
    
    # 资金流向
    print("【主力资金流向】")
    total_count = analysis['buy_count'] + analysis['sell_count']
    if total_count > 0:
        print(f"  买入次数: {format_number(analysis['buy_count'])}次 ({analysis['buy_count_ratio']:.1f}%)")
        print(f"  卖出次数: {format_number(analysis['sell_count'])}次 ({analysis['sell_count_ratio']:.1f}%)")
    print(f"  买入总量: {format_number(analysis['total_buy_volume'])}手")
    print(f"  卖出总量: {format_number(analysis['total_sell_volume'])}手")
    net_sign = "+" if analysis['net_volume'] >= 0 else ""
    print(f"  净流入量: {net_sign}{format_number(analysis['net_volume'])}手 "
          f"({net_sign}{format_number(analysis['net_volume_pct'], 2)}%)")
    print()
    
    # 大单分析
    print("【大单分析】")
    print(f"  大单阈值: {format_number(analysis['large_order_threshold'], 0)}手")
    print(f"  大单买入: {analysis['large_buy_count']}笔, {format_number(analysis['large_buy_volume'])}手")
    print(f"  大单卖出: {analysis['large_sell_count']}笔, {format_number(analysis['large_sell_volume'])}手")
    large_net_sign = "+" if analysis['large_net_volume'] >= 0 else ""
    print(f"  大单净流入: {large_net_sign}{format_number(analysis['large_net_volume'])}手 "
          f"({large_net_sign}{format_number(analysis['large_net_volume_ratio'], 2)}%)")
    print()
    
    # 大单预测分析
    if 'large_order_prediction' in analysis:
        pred = analysis['large_order_prediction']
        print("【大单预测分析】")
        prediction_map = {
            "limit_up": "📈 预测涨停",
            "limit_down": "📉 预测下跌",
            "neutral": "➡️ 中性"
        }
        prediction_str = prediction_map.get(pred.get("prediction", "neutral"), "➡️ 中性")
        print(f"  预测: {prediction_str}")
        print(f"  增长时购买金额跨度: {format_number(pred.get('up_buy_span', 0.0), 0)}")
        print(f"  下跌时出售金额跨度: {format_number(pred.get('down_sell_span', 0.0), 0)}")
        print(f"  当前趋势: {pred.get('current_trend', 'neutral')}")
        print(f"  金额持续增加: {'是' if pred.get('is_continuous_increase', False) else '否'}")
        print(f"  回调不低于前段起点: {'是' if pred.get('pullback_above_start', False) else '否'}")
        print()
    
    # 价格变化时的买卖行为
    print("【价格变化时的买卖行为】")
    print(f"  价格上涨时 - 买入: {format_number(analysis['buy_on_up_volume'])}手, "
          f"卖出: {format_number(analysis['sell_on_up_volume'])}手")
    print(f"  价格下跌时 - 买入: {format_number(analysis['buy_on_down_volume'])}手, "
          f"卖出: {format_number(analysis['sell_on_down_volume'])}手")
    print()
    
    # 时间段分析
    print("【时间段分析】")
    morning_sign = "+" if analysis['morning_net_volume'] >= 0 else ""
    print(f"  早盘(9:30-10:00) - 净流入: {morning_sign}{format_number(analysis['morning_net_volume'])}手")
    mid_morning_sign = "+" if analysis['mid_morning_net_volume'] >= 0 else ""
    print(f"  中盘(10:00-11:30) - 净流入: {mid_morning_sign}{format_number(analysis['mid_morning_net_volume'])}手")
    afternoon_sign = "+" if analysis['afternoon_net_volume'] >= 0 else ""
    print(f"  午后(13:00-14:30) - 净流入: {afternoon_sign}{format_number(analysis['afternoon_net_volume'])}手")
    late_afternoon_sign = "+" if analysis['late_afternoon_net_volume'] >= 0 else ""
    print(f"  尾盘(14:30-15:00) - 净流入: {late_afternoon_sign}{format_number(analysis['late_afternoon_net_volume'])}手")
    print()
    
    # 交易策略
    print("=" * 80)
    print("【交易策略建议】")
    print("=" * 80)
    print(f"  整体趋势: {strategy['overall_trend']}")
    print(f"  风险等级: {strategy['risk_level']}")
    print()
    
    if strategy['key_indicators']:
        print("  关键指标:")
        for indicator in strategy['key_indicators']:
            print(f"    • {indicator}")
        print()
    
    if strategy['recommendations']:
        print("  资金流分析:")
        for rec in strategy['recommendations']:
            print(f"    • {rec}")
        print()
    
    if strategy['time_period_analysis']:
        print("  时间段分析:")
        for period_analysis in strategy['time_period_analysis']:
            print(f"    • {period_analysis}")
        print()
    
    if strategy['trading_suggestions']:
        print("  交易建议:")
        for suggestion in strategy['trading_suggestions']:
            print(f"    • {suggestion}")
        print()
    
    print("=" * 80)


def _print_markdown_report(code: str, analysis: Dict[str, Any], strategy: Dict[str, Any]):
    """打印Markdown格式报告"""
    print(f"# {code} 主力资金流动分析报告\n")
    print("## 价格信息\n")
    print(f"- 前收盘价: {format_number(analysis['pre_price'], 2)}元")
    if analysis['opening_price']:
        print(f"- 开盘价: {format_number(analysis['opening_price'], 2)}元")
    if analysis['closing_price']:
        print(f"- 收盘价: {format_number(analysis['closing_price'], 2)}元")
    if analysis['price_change'] is not None:
        change_sign = "+" if analysis['price_change'] >= 0 else ""
        print(f"- 价格变化: {change_sign}{format_number(analysis['price_change'], 2)}元 "
              f"({change_sign}{format_number(analysis['price_change_pct'], 2)}%)")
    print()
    
    print("## 主力资金流向\n")
    print(f"- 买入次数: {format_number(analysis['buy_count'])}次 ({analysis['buy_count_ratio']:.1f}%)")
    print(f"- 卖出次数: {format_number(analysis['sell_count'])}次 ({analysis['sell_count_ratio']:.1f}%)")
    print(f"- 净流入量: {format_number(analysis['net_volume'])}手 ({analysis['net_volume_pct']:.2f}%)")
    print()
    
    print("## 交易策略建议\n")
    print(f"- 整体趋势: {strategy['overall_trend']}")
    print(f"- 风险等级: {strategy['risk_level']}\n")
    
    if strategy['key_indicators']:
        print("### 关键指标\n")
        for indicator in strategy['key_indicators']:
            print(f"- {indicator}")
        print()
    
    if strategy['trading_suggestions']:
        print("### 交易建议\n")
        for suggestion in strategy['trading_suggestions']:
            print(f"- {suggestion}")
        print()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='分析股票主力资金流动情况和交易策略',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python scripts/analyze_fund_flow.py 600977.log
  python scripts/analyze_fund_flow.py 600977.log --output-format json
  python scripts/analyze_fund_flow.py 600977.log --output-format markdown
        """
    )
    parser.add_argument('log_file', help='日志文件路径')
    parser.add_argument('--output-format', '-f', 
                       choices=['text', 'json', 'markdown'],
                       default='text',
                       help='输出格式（默认: text）')
    parser.add_argument('--large-order-multiplier', '-m',
                       type=float,
                       default=2.0,
                       help='大单倍数（默认: 2.0）')
    
    args = parser.parse_args()
    
    log_file = args.log_file
    
    try:
        # 解析日志文件
        if args.output_format == 'text':
            print(f"正在解析文件: {log_file}...")
        
        data = parse_log_file(log_file)
        
        code = data.get('data', {}).get('code', 'UNKNOWN')
        pre_price = data.get('data', {}).get('prePrice', 0)
        details = data.get('data', {}).get('details', [])
        trade_date = data.get('data', {}).get('date')  # 如果有日期字段
        
        if args.output_format == 'text':
            print(f"股票代码: {code}")
            print(f"交易记录数: {len(details)}")
            print()
        
        if not details:
            print("警告: 未找到交易明细数据")
            sys.exit(1)
        
        # 解析交易明细
        df = parse_trade_details(details, trade_date=trade_date)
        
        if df.empty:
            print("错误: 解析后数据为空")
            sys.exit(1)
        
        # 分析资金流动
        analysis = analyze_fund_flow(df, pre_price, large_order_multiplier=args.large_order_multiplier)
        
        # 大单预测分析（传入分析结果以使用已有的大单数据）
        large_order_prediction, _, _ = analyze_large_order_prediction(df, analysis_result=analysis)
        analysis['large_order_prediction'] = large_order_prediction
        
        # 生成策略
        strategy = generate_trading_strategy(analysis)
        
        # 打印报告
        print_analysis_report(code, analysis, strategy, output_format=args.output_format)
        
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"错误: 处理文件时发生异常: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

