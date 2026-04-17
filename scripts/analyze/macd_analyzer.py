#!/usr/bin/env python3
"""
MACD技术指标分析工具
计算日、周、月MACD指标并提取关键信息
"""

from __future__ import annotations

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from datetime import datetime, date, timedelta
from dataclasses import dataclass

from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from stock_collector.providers.eastmoney.collectors.history_market_trends import (
    get_history_market_trends,
    collect_history_market_trends
)
from stock_collector.core.http_client import HttpClient


@dataclass
class MACDResult:
    """MACD计算结果"""
    date: str  # 日期
    close: float  # 收盘价
    macd: float  # MACD线
    signal: float  # 信号线
    histogram: float  # MACD柱状图
    trend: str  # 趋势（up/down/sideways）
    signal_type: str  # 信号类型（golden_cross/death_cross/none）


@dataclass
class MACDAnalysis:
    """MACD分析结果"""
    period: str  # 周期（daily/weekly/monthly）
    latest_macd: MACDResult  # 最新MACD数据
    macd_trend: str  # MACD趋势（上升/下降/横盘）
    signal_strength: float  # 信号强度（0-1）
    key_signals: List[str]  # 关键信号列表


def calculate_macd(
    prices: pd.Series,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9
) -> pd.DataFrame:
    """
    计算MACD指标
    
    Args:
        prices: 价格序列（通常是收盘价）
        fast_period: 快线周期，默认12
        slow_period: 慢线周期，默认26
        signal_period: 信号线周期，默认9
    
    Returns:
        包含MACD、信号线、柱状图的DataFrame
    """
    # 计算快线EMA（12日）
    ema_fast = prices.ewm(span=fast_period, adjust=False).mean()
    
    # 计算慢线EMA（26日）
    ema_slow = prices.ewm(span=slow_period, adjust=False).mean()
    
    # MACD线 = 快线 - 慢线
    macd_line = ema_fast - ema_slow
    
    # 信号线 = MACD线的9日EMA
    signal_line = macd_line.ewm(span=signal_period, adjust=False).mean()
    
    # 柱状图 = MACD线 - 信号线
    histogram = macd_line - signal_line
    
    result = pd.DataFrame({
        'macd': macd_line,
        'signal': signal_line,
        'histogram': histogram
    })
    
    return result


def analyze_macd_signals(macd_df: pd.DataFrame) -> List[MACDResult]:
    """
    分析MACD信号
    
    Args:
        macd_df: 包含MACD数据的DataFrame（需要包含close、macd、signal、histogram列）
    
    Returns:
        MACD结果列表
    """
    results = []
    
    for i in range(len(macd_df)):
        row = macd_df.iloc[i]
        
        macd = row.get('macd', 0)
        signal = row.get('signal', 0)
        histogram = row.get('histogram', 0)
        close = row.get('close', 0)
        
        # 判断趋势
        if histogram > 0:
            trend = 'up'
        elif histogram < 0:
            trend = 'down'
        else:
            trend = 'sideways'
        
        # 判断信号类型
        signal_type = 'none'
        if i > 0:
            prev_row = macd_df.iloc[i-1]
            prev_histogram = prev_row.get('histogram', 0)
            
            # 金叉：MACD线上穿信号线
            if prev_histogram <= 0 and histogram > 0:
                signal_type = 'golden_cross'
            # 死叉：MACD线下穿信号线
            elif prev_histogram >= 0 and histogram < 0:
                signal_type = 'death_cross'
        
        result = MACDResult(
            date=str(row.get('date', '')),
            close=close,
            macd=macd,
            signal=signal,
            histogram=histogram,
            trend=trend,
            signal_type=signal_type
        )
        
        results.append(result)
    
    return results


def get_macd_analysis(
    stock_code: str,
    period: str = 'daily',
    days: int = 200,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None
) -> MACDAnalysis:
    """
    获取MACD分析结果
    
    Args:
        stock_code: 股票代码
        period: 周期类型（daily/weekly/monthly）
        days: 获取多少天的数据（用于计算）
        client: HttpClient实例
        use_proxy: 是否使用代理
    
    Returns:
        MACD分析结果
    """
    # 计算日期范围
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    
    # 获取历史数据
    kline_data = get_history_market_trends(
        code=stock_code,
        start_date=start_date,
        end_date=end_date,
        period=period,
        client=client,
        use_proxy=use_proxy,
        auto_collect=True
    )
    
    if kline_data.empty:
        raise ValueError(f"无法获取股票 {stock_code} 的{period}数据")
    
    # 确保数据按日期排序
    if 'date' in kline_data.columns:
        kline_data = kline_data.sort_values('date')
    elif '日期' in kline_data.columns:
        kline_data = kline_data.sort_values('日期')
        kline_data = kline_data.rename(columns={'日期': 'date'})
    
    # 获取收盘价
    if 'close' in kline_data.columns:
        close_prices = kline_data['close']
    elif '收盘' in kline_data.columns:
        close_prices = kline_data['收盘']
        kline_data['close'] = close_prices
    else:
        raise ValueError("无法找到收盘价数据")
    
    # 计算MACD
    macd_data = calculate_macd(close_prices)
    
    # 合并数据
    macd_df = pd.concat([
        kline_data[['date', 'close']] if 'date' in kline_data.columns else kline_data[['日期', '收盘']].rename(columns={'日期': 'date', '收盘': 'close'}),
        macd_data
    ], axis=1)
    
    # 分析MACD信号
    macd_results = analyze_macd_signals(macd_df)
    
    # 获取最新数据
    latest = macd_results[-1] if macd_results else None
    if not latest:
        raise ValueError("无法计算MACD数据")
    
    # 分析趋势
    if len(macd_results) >= 5:
        recent_histograms = [r.histogram for r in macd_results[-5:]]
        if all(h > 0 for h in recent_histograms):
            macd_trend = '上升'
        elif all(h < 0 for h in recent_histograms):
            macd_trend = '下降'
        else:
            macd_trend = '横盘'
    else:
        macd_trend = '未知'
    
    # 计算信号强度
    signal_strength = abs(latest.histogram) / (abs(latest.macd) + 0.0001) if abs(latest.macd) > 0 else 0.0
    signal_strength = min(1.0, signal_strength)
    
    # 提取关键信号
    key_signals = []
    if latest.signal_type == 'golden_cross':
        key_signals.append(f"金叉信号：MACD线上穿信号线，看涨信号")
    elif latest.signal_type == 'death_cross':
        key_signals.append(f"死叉信号：MACD线下穿信号线，看跌信号")
    
    if latest.trend == 'up' and latest.histogram > 0:
        key_signals.append(f"MACD柱状图为正，上涨动能增强")
    elif latest.trend == 'down' and latest.histogram < 0:
        key_signals.append(f"MACD柱状图为负，下跌动能增强")
    
    if abs(latest.macd) > abs(latest.signal) * 1.5:
        key_signals.append(f"MACD线与信号线差距较大，趋势较强")
    
    return MACDAnalysis(
        period=period,
        latest_macd=latest,
        macd_trend=macd_trend,
        signal_strength=signal_strength,
        key_signals=key_signals
    )


def print_macd_analysis(analysis: MACDAnalysis, stock_code: str):
    """
    打印MACD分析结果
    
    Args:
        analysis: MACD分析结果
        stock_code: 股票代码
    """
    print(f"\n{'='*80}")
    print(f"股票代码: {stock_code} | 周期: {analysis.period.upper()}")
    print(f"{'='*80}")
    
    latest = analysis.latest_macd
    print(f"日期: {latest.date}")
    print(f"收盘价: {latest.close:.2f}")
    print(f"MACD线: {latest.macd:.4f}")
    print(f"信号线: {latest.signal:.4f}")
    print(f"MACD柱状图: {latest.histogram:.4f}")
    print(f"趋势: {analysis.macd_trend}")
    print(f"信号强度: {analysis.signal_strength:.2%}")
    
    if latest.signal_type != 'none':
        print(f"信号类型: {latest.signal_type}")
    
    if analysis.key_signals:
        print(f"\n关键信号:")
        for signal in analysis.key_signals:
            print(f"  • {signal}")
    
    print(f"{'='*80}\n")


def analyze_all_periods_macd(
    stock_code: str,
    days: int = 200,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None
) -> Dict[str, MACDAnalysis]:
    """
    分析所有周期的MACD
    
    Args:
        stock_code: 股票代码
        days: 获取多少天的数据
        client: HttpClient实例
        use_proxy: 是否使用代理
    
    Returns:
        包含日、周、月MACD分析结果的字典
    """
    results = {}
    
    for period in ['daily', 'weekly', 'monthly']:
        try:
            analysis = get_macd_analysis(
                stock_code=stock_code,
                period=period,
                days=days,
                client=client,
                use_proxy=use_proxy
            )
            results[period] = analysis
        except Exception as e:
            print(f"获取{period}MACD数据失败: {e}")
            continue
    
    return results


if __name__ == "__main__":
    # 测试代码
    stock_code = "688456"
    client = HttpClient(load_proxies_from_file=True)
    
    print(f"开始分析股票 {stock_code} 的MACD指标...")
    
    # 分析所有周期
    all_analysis = analyze_all_periods_macd(
        stock_code=stock_code,
        days=200,
        client=client,
        use_proxy=None
    )
    
    # 打印结果
    for period, analysis in all_analysis.items():
        print_macd_analysis(analysis, stock_code)
    
    client.close()

