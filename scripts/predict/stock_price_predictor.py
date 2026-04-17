#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票走势预测模型 - 基于实际交易数据

作为资深股票交易员，基于每秒交易数据构建多维度预测模型：
1. 技术指标分析：MA、MACD、RSI、布林带等
2. 资金流向预测：基于资金流入/流出模式
3. 价格动量预测：基于价格变化速度和加速度
4. 成交量模式识别：识别放量/缩量模式
5. 时间序列预测：基于历史价格序列

核心思想：
- 结合技术分析和资金流向分析
- 识别主力资金操作模式
- 预测短期价格走势（未来1-5分钟）
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import numpy as np
from collections import deque

from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from stock_collector.data import parse_log_file, split_auction_and_trading_data


@dataclass
class TechnicalIndicators:
    """技术指标"""
    # 移动平均线
    ma5: float = 0.0
    ma10: float = 0.0
    ma20: float = 0.0
    
    # MACD
    macd: float = 0.0
    signal: float = 0.0
    histogram: float = 0.0
    
    # RSI
    rsi: float = 50.0
    
    # 布林带
    bb_upper: float = 0.0
    bb_middle: float = 0.0
    bb_lower: float = 0.0
    bb_width: float = 0.0
    
    # 成交量指标
    volume_ma5: float = 0.0
    volume_ratio: float = 1.0  # 当前成交量/5日均量
    
    # 资金流向指标
    net_flow_ma5: float = 0.0
    flow_intensity: float = 0.0  # 净流入/总成交量
    
    # 价格动量
    momentum: float = 0.0  # 价格变化率
    acceleration: float = 0.0  # 价格变化加速度


@dataclass
class PriceData:
    """价格数据点"""
    time: str
    price: float
    volume: int
    buy_volume: int
    sell_volume: int
    net_flow: int
    indicators: TechnicalIndicators = field(default_factory=TechnicalIndicators)


@dataclass
class PredictionResult:
    """预测结果"""
    current_price: float
    predicted_price_1min: float  # 1分钟后预测价格
    predicted_price_3min: float  # 3分钟后预测价格
    predicted_price_5min: float  # 5分钟后预测价格
    
    price_change_1min: float  # 1分钟价格变化
    price_change_3min: float
    price_change_5min: float
    
    price_change_pct_1min: float  # 1分钟价格变化百分比
    price_change_pct_3min: float
    price_change_pct_5min: float
    
    confidence: float  # 预测置信度 (0-1)
    direction: str  # 预测方向: 'up', 'down', 'neutral'
    
    # 关键指标
    trend_strength: float  # 趋势强度 (0-1)
    volume_support: float  # 成交量支持度 (0-1)
    flow_support: float  # 资金流向支持度 (0-1)
    
    # 风险提示
    risk_level: str  # 'low', 'medium', 'high'
    risk_factors: List[str] = field(default_factory=list)


class StockPricePredictor:
    """股票价格预测器"""
    
    def __init__(self, window_size: int = 20):
        """
        Args:
            window_size: 技术指标计算窗口大小
        """
        self.window_size = window_size
        self.price_history: deque = deque(maxlen=1000)
        self.volume_history: deque = deque(maxlen=1000)
        self.flow_history: deque = deque(maxlen=1000)
        
    def calculate_ma(self, prices: List[float], period: int) -> float:
        """计算移动平均线"""
        if len(prices) < period:
            return prices[-1] if prices else 0.0
        return sum(prices[-period:]) / period
    
    def calculate_ema(self, prices: List[float], period: int) -> float:
        """计算指数移动平均线"""
        if len(prices) < period:
            return prices[-1] if prices else 0.0
        
        multiplier = 2.0 / (period + 1)
        ema = sum(prices[:period]) / period
        
        for price in prices[period:]:
            ema = (price - ema) * multiplier + ema
        
        return ema
    
    def calculate_macd(self, prices: List[float]) -> Tuple[float, float, float]:
        """计算MACD指标"""
        if len(prices) < 26:
            return 0.0, 0.0, 0.0
        
        ema12 = self.calculate_ema(prices, 12)
        ema26 = self.calculate_ema(prices, 26)
        macd = ema12 - ema26
        
        # 计算信号线（MACD的9日EMA）
        macd_values = []
        for i in range(26, len(prices)):
            ema12_i = self.calculate_ema(prices[:i+1], 12)
            ema26_i = self.calculate_ema(prices[:i+1], 26)
            macd_values.append(ema12_i - ema26_i)
        
        signal = self.calculate_ema(macd_values, 9) if len(macd_values) >= 9 else macd
        histogram = macd - signal
        
        return macd, signal, histogram
    
    def calculate_rsi(self, prices: List[float], period: int = 14) -> float:
        """计算RSI指标"""
        if len(prices) < period + 1:
            return 50.0
        
        gains = []
        losses = []
        
        for i in range(len(prices) - period, len(prices)):
            if i == 0:
                continue
            change = prices[i] - prices[i-1]
            if change > 0:
                gains.append(change)
                losses.append(0)
            else:
                gains.append(0)
                losses.append(abs(change))
        
        avg_gain = sum(gains) / period if len(gains) > 0 else 0
        avg_loss = sum(losses) / period if len(losses) > 0 else 0.0001
        
        if avg_loss == 0:
            return 100.0 if avg_gain > 0 else 50.0
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        return rsi
    
    def calculate_bollinger_bands(self, prices: List[float], period: int = 20, std_dev: float = 2.0) -> Tuple[float, float, float]:
        """计算布林带"""
        if len(prices) < period:
            ma = prices[-1] if prices else 0.0
            return ma, ma, ma
        
        ma = sum(prices[-period:]) / period
        variance = sum((p - ma) ** 2 for p in prices[-period:]) / period
        std = np.sqrt(variance)
        
        upper = ma + std_dev * std
        lower = ma - std_dev * std
        
        return upper, ma, lower
    
    def calculate_indicators(self, price_data: List[PriceData]) -> List[PriceData]:
        """计算技术指标"""
        if len(price_data) < 2:
            return price_data
        
        prices = [d.price for d in price_data]
        volumes = [d.volume for d in price_data]
        net_flows = [d.net_flow for d in price_data]
        
        for i in range(len(price_data)):
            data = price_data[i]
            indicators = TechnicalIndicators()
            
            # 移动平均线
            if i >= 4:
                indicators.ma5 = self.calculate_ma(prices[:i+1], 5)
            if i >= 9:
                indicators.ma10 = self.calculate_ma(prices[:i+1], 10)
            if i >= 19:
                indicators.ma20 = self.calculate_ma(prices[:i+1], 20)
            
            # MACD
            if i >= 25:
                macd, signal, histogram = self.calculate_macd(prices[:i+1])
                indicators.macd = macd
                indicators.signal = signal
                indicators.histogram = histogram
            
            # RSI
            if i >= 14:
                indicators.rsi = self.calculate_rsi(prices[:i+1])
            
            # 布林带
            if i >= 19:
                upper, middle, lower = self.calculate_bollinger_bands(prices[:i+1])
                indicators.bb_upper = upper
                indicators.bb_middle = middle
                indicators.bb_lower = lower
                indicators.bb_width = upper - lower
            
            # 成交量指标
            if i >= 4:
                indicators.volume_ma5 = self.calculate_ma(volumes[:i+1], 5)
                indicators.volume_ratio = volumes[i] / indicators.volume_ma5 if indicators.volume_ma5 > 0 else 1.0
            
            # 资金流向指标
            if i >= 4:
                indicators.net_flow_ma5 = self.calculate_ma(net_flows[:i+1], 5)
                total_vol = volumes[i]
                indicators.flow_intensity = net_flows[i] / total_vol if total_vol > 0 else 0.0
            
            # 价格动量
            if i >= 1:
                momentum = (prices[i] - prices[i-1]) / prices[i-1] if prices[i-1] > 0 else 0.0
                indicators.momentum = momentum
                
                if i >= 2:
                    prev_momentum = (prices[i-1] - prices[i-2]) / prices[i-2] if prices[i-2] > 0 else 0.0
                    indicators.acceleration = momentum - prev_momentum
            
            data.indicators = indicators
        
        return price_data
    
    def predict_price_momentum(self, price_data: List[PriceData], minutes: int = 1) -> float:
        """基于价格动量预测未来价格"""
        if len(price_data) < 2:
            return price_data[-1].price if price_data else 0.0
        
        current = price_data[-1]
        recent = price_data[-min(10, len(price_data)):]
        
        # 计算平均价格变化速度
        price_changes = []
        for i in range(1, len(recent)):
            change = (recent[i].price - recent[i-1].price) / recent[i-1].price
            price_changes.append(change)
        
        if not price_changes:
            return current.price
        
        avg_momentum = sum(price_changes) / len(price_changes)
        
        # 预测未来价格（假设保持当前动量）
        predicted_price = current.price * (1 + avg_momentum * minutes)
        
        return predicted_price
    
    def predict_price_flow(self, price_data: List[PriceData], minutes: int = 1) -> float:
        """基于资金流向预测未来价格"""
        if len(price_data) < 5:
            return price_data[-1].price if price_data else 0.0
        
        current = price_data[-1]
        recent = price_data[-min(20, len(price_data)):]
        
        # 计算资金流向对价格的影响
        total_net_flow = sum(d.net_flow for d in recent)
        total_volume = sum(d.volume for d in recent)
        
        if total_volume == 0:
            return current.price
        
        flow_ratio = total_net_flow / total_volume
        
        # 估算资金流向对价格的影响系数（经验值）
        # 净流入比例每增加1%，价格可能上涨0.1-0.3%
        price_impact = flow_ratio * 0.2  # 可调整系数
        
        predicted_price = current.price * (1 + price_impact * minutes)
        
        return predicted_price
    
    def predict_price_technical(self, price_data: List[PriceData], minutes: int = 1) -> float:
        """基于技术指标预测未来价格"""
        if len(price_data) < 20:
            return price_data[-1].price if price_data else 0.0
        
        current = price_data[-1]
        indicators = current.indicators
        
        # 基于多个技术指标综合判断
        price_change = 0.0
        
        # MA趋势
        if indicators.ma5 > indicators.ma10 > indicators.ma20:
            price_change += 0.002  # 上升趋势
        elif indicators.ma5 < indicators.ma10 < indicators.ma20:
            price_change -= 0.002  # 下降趋势
        
        # MACD信号
        if indicators.macd > indicators.signal and indicators.histogram > 0:
            price_change += 0.001
        elif indicators.macd < indicators.signal and indicators.histogram < 0:
            price_change -= 0.001
        
        # RSI信号
        if indicators.rsi < 30:
            price_change += 0.001  # 超卖，可能反弹
        elif indicators.rsi > 70:
            price_change -= 0.001  # 超买，可能回调
        
        # 布林带位置
        if current.price < indicators.bb_lower:
            price_change += 0.001  # 接近下轨，可能反弹
        elif current.price > indicators.bb_upper:
            price_change -= 0.001  # 接近上轨，可能回调
        
        # 成交量支持
        if indicators.volume_ratio > 1.5:
            price_change *= 1.2  # 放量，趋势更可靠
        
        predicted_price = current.price * (1 + price_change * minutes)
        
        return predicted_price
    
    def detect_limit_status(self, price_data: List[PriceData], pre_price: float) -> Tuple[bool, bool, float, float]:
        """检测涨停/跌停状态
        
        Returns:
            (is_limit_up, is_limit_down, limit_up_price, limit_down_price)
        """
        limit_up = pre_price * 1.1
        limit_down = pre_price * 0.9
        
        # 检查最近的价格是否接近涨停/跌停价
        if len(price_data) < 10:
            return False, False, limit_up, limit_down
        
        recent_prices = [d.price for d in price_data[-10:]]
        avg_recent_price = sum(recent_prices) / len(recent_prices)
        
        # 允许0.01元的误差
        is_limit_up = abs(avg_recent_price - limit_up) < 0.01
        is_limit_down = abs(avg_recent_price - limit_down) < 0.01
        
        return is_limit_up, is_limit_down, limit_up, limit_down
    
    def predict(self, price_data: List[PriceData], pre_price: Optional[float] = None) -> PredictionResult:
        """综合预测"""
        if not price_data:
            raise ValueError("价格数据为空")
        
        # 计算技术指标
        price_data = self.calculate_indicators(price_data)
        
        current = price_data[-1]
        current_price = current.price
        
        # 检测涨停/跌停状态
        if pre_price:
            is_limit_up, is_limit_down, limit_up, limit_down = self.detect_limit_status(price_data, pre_price)
        else:
            is_limit_up, is_limit_down, limit_up, limit_down = False, False, current_price * 1.1, current_price * 0.9
        
        # 先计算所有预测方法的结果（用于置信度计算）
        pred_1min_momentum = self.predict_price_momentum(price_data, 1)
        pred_1min_flow = self.predict_price_flow(price_data, 1)
        pred_1min_technical = self.predict_price_technical(price_data, 1)
        
        pred_3min_momentum = self.predict_price_momentum(price_data, 3)
        pred_3min_flow = self.predict_price_flow(price_data, 3)
        pred_3min_technical = self.predict_price_technical(price_data, 3)
        
        pred_5min_momentum = self.predict_price_momentum(price_data, 5)
        pred_5min_flow = self.predict_price_flow(price_data, 5)
        pred_5min_technical = self.predict_price_technical(price_data, 5)
        
        # 加权平均（可根据历史表现调整权重）
        weight_momentum = 0.3
        weight_flow = 0.4
        weight_technical = 0.3
        
        pred_1min_base = (pred_1min_momentum * weight_momentum + 
                          pred_1min_flow * weight_flow + 
                          pred_1min_technical * weight_technical)
        
        pred_3min_base = (pred_3min_momentum * weight_momentum + 
                          pred_3min_flow * weight_flow + 
                          pred_3min_technical * weight_technical)
        
        pred_5min_base = (pred_5min_momentum * weight_momentum + 
                          pred_5min_flow * weight_flow + 
                          pred_5min_technical * weight_technical)
        
        # 处理涨停/跌停情况
        if is_limit_up:
            # 涨停状态：价格可能保持在涨停价或略低于涨停价
            # 如果资金持续流出，可能开板
            recent_flow = sum(d.net_flow for d in price_data[-30:])
            if recent_flow < -1000:  # 大量资金流出，可能开板
                pred_1min = limit_up * 0.995  # 略低于涨停价
                pred_3min = limit_up * 0.99
                pred_5min = limit_up * 0.985
            else:
                pred_1min = limit_up
                pred_3min = limit_up
                pred_5min = limit_up
        elif is_limit_down:
            # 跌停状态：价格可能保持在跌停价或略高于跌停价
            recent_flow = sum(d.net_flow for d in price_data[-30:])
            if recent_flow > 1000:  # 大量资金流入，可能开板
                pred_1min = limit_down * 1.005  # 略高于跌停价
                pred_3min = limit_down * 1.01
                pred_5min = limit_down * 1.015
            else:
                pred_1min = limit_down
                pred_3min = limit_down
                pred_5min = limit_down
        else:
            # 正常交易状态：使用加权平均结果
            pred_1min = pred_1min_base
            pred_3min = pred_3min_base
            pred_5min = pred_5min_base
            
            # 应用涨跌幅限制
            if pre_price:
                max_price = pre_price * 1.1
                min_price = pre_price * 0.9
                pred_1min = max(min_price, min(pred_1min, max_price))
                pred_3min = max(min_price, min(pred_3min, max_price))
                pred_5min = max(min_price, min(pred_5min, max_price))
        
        # 计算价格变化
        change_1min = pred_1min - current_price
        change_3min = pred_3min - current_price
        change_5min = pred_5min - current_price
        
        change_pct_1min = (change_1min / current_price) * 100 if current_price > 0 else 0
        change_pct_3min = (change_3min / current_price) * 100 if current_price > 0 else 0
        change_pct_5min = (change_5min / current_price) * 100 if current_price > 0 else 0
        
        # 判断方向
        avg_change = (change_pct_1min + change_pct_3min + change_pct_5min) / 3
        if avg_change > 0.1:
            direction = 'up'
        elif avg_change < -0.1:
            direction = 'down'
        else:
            direction = 'neutral'
        
        # 计算置信度
        # 基于预测一致性、技术指标强度、成交量支持等
        momentum_consistency = 1.0 - abs(pred_1min_momentum - pred_1min_flow) / current_price if current_price > 0 else 0.5
        flow_strength = abs(current.indicators.flow_intensity)
        volume_support = min(current.indicators.volume_ratio / 2.0, 1.0)
        
        confidence = (momentum_consistency * 0.4 + flow_strength * 0.3 + volume_support * 0.3)
        confidence = min(max(confidence, 0.0), 1.0)
        
        # 趋势强度
        trend_strength = abs(avg_change) / 5.0  # 归一化
        trend_strength = min(trend_strength, 1.0)
        
        # 风险评估
        risk_factors = []
        risk_score = 0
        
        if is_limit_up:
            risk_factors.append("当前处于涨停状态")
            risk_score += 0.5
        if is_limit_down:
            risk_factors.append("当前处于跌停状态")
            risk_score += 2
        
        if current.indicators.rsi > 80:
            risk_factors.append("RSI超买")
            risk_score += 1
        if current.indicators.rsi < 20:
            risk_factors.append("RSI超卖")
            risk_score += 1
        if current.price > current.indicators.bb_upper and current.indicators.bb_upper > 0:
            risk_factors.append("价格突破布林带上轨")
            risk_score += 1
        if current.indicators.volume_ratio < 0.5:
            risk_factors.append("成交量萎缩")
            risk_score += 1
        if abs(current.indicators.flow_intensity) < 0.1:
            risk_factors.append("资金流向不明确")
            risk_score += 0.5
        
        if risk_score >= 3:
            risk_level = 'high'
        elif risk_score >= 1.5:
            risk_level = 'medium'
        else:
            risk_level = 'low'
        
        return PredictionResult(
            current_price=current_price,
            predicted_price_1min=pred_1min,
            predicted_price_3min=pred_3min,
            predicted_price_5min=pred_5min,
            price_change_1min=change_1min,
            price_change_3min=change_3min,
            price_change_5min=change_5min,
            price_change_pct_1min=change_pct_1min,
            price_change_pct_3min=change_pct_3min,
            price_change_pct_5min=change_pct_5min,
            confidence=confidence,
            direction=direction,
            trend_strength=trend_strength,
            volume_support=volume_support,
            flow_support=flow_strength,
            risk_level=risk_level,
            risk_factors=risk_factors
        )


def parse_trading_data_to_price_data(log_file: Path, market: int = 0) -> List[PriceData]:
    """解析日志文件为价格数据列表"""
    data = parse_log_file(log_file)
    data_section = data.get('data', {})
    details = data_section.get('details', [])
    
    _, trading_data = split_auction_and_trading_data(details)
    
    # 按秒聚合数据
    second_data: Dict[str, Dict] = {}
    
    for record in trading_data:
        time_str = record['time']
        price = record['price']
        volume = record['volume']
        trade_type = record['trade_type']
        
        if time_str not in second_data:
            second_data[time_str] = {
                'time': time_str,
                'price': price,  # 使用最后价格
                'volume': 0,
                'buy_volume': 0,
                'sell_volume': 0,
                'net_flow': 0,
            }
        
        second_data[time_str]['volume'] += volume
        if trade_type == 2:  # 买入
            second_data[time_str]['buy_volume'] += volume
            second_data[time_str]['net_flow'] += volume
        elif trade_type == 1:  # 卖出
            second_data[time_str]['sell_volume'] += volume
            second_data[time_str]['net_flow'] -= volume
        
        # 更新价格（使用最新价格）
        second_data[time_str]['price'] = price
    
    # 转换为PriceData列表
    price_data_list = []
    for time_str in sorted(second_data.keys()):
        data = second_data[time_str]
        price_data = PriceData(
            time=data['time'],
            price=data['price'],
            volume=data['volume'],
            buy_volume=data['buy_volume'],
            sell_volume=data['sell_volume'],
            net_flow=data['net_flow']
        )
        price_data_list.append(price_data)
    
    return price_data_list


def print_prediction_report(prediction: PredictionResult, stock_code: str):
    """打印预测报告"""
    print("=" * 80)
    print(f"股票走势预测报告 - {stock_code}")
    print("=" * 80)
    
    print(f"\n【当前状态】")
    print(f"当前价格: {prediction.current_price:.2f}元")
    print(f"预测方向: {prediction.direction.upper()}")
    print(f"预测置信度: {prediction.confidence*100:.1f}%")
    
    print(f"\n【价格预测】")
    print(f"1分钟后预测价格: {prediction.predicted_price_1min:.2f}元 "
          f"({prediction.price_change_pct_1min:+.2f}%)")
    print(f"3分钟后预测价格: {prediction.predicted_price_3min:.2f}元 "
          f"({prediction.price_change_pct_3min:+.2f}%)")
    print(f"5分钟后预测价格: {prediction.predicted_price_5min:.2f}元 "
          f"({prediction.price_change_pct_5min:+.2f}%)")
    
    print(f"\n【支撑指标】")
    print(f"趋势强度: {prediction.trend_strength*100:.1f}%")
    print(f"成交量支持: {prediction.volume_support*100:.1f}%")
    print(f"资金流向支持: {prediction.flow_support*100:.1f}%")
    
    print(f"\n【风险评估】")
    print(f"风险等级: {prediction.risk_level.upper()}")
    if prediction.risk_factors:
        print(f"风险因素:")
        for factor in prediction.risk_factors:
            print(f"  - {factor}")
    else:
        print("  无明显风险因素")
    
    print("\n" + "=" * 80)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="股票走势预测模型")
    parser.add_argument("log_file", type=str, help="日志文件路径")
    parser.add_argument("--market", type=int, default=0, help="市场代码: 0=深市, 1=沪市")
    
    args = parser.parse_args()
    
    log_file = Path(args.log_file)
    if not log_file.exists():
        print(f"错误: 文件不存在: {log_file}")
        sys.exit(1)
    
    # 解析数据
    print("正在解析交易数据...")
    price_data = parse_trading_data_to_price_data(log_file, args.market)
    
    if len(price_data) < 20:
        print(f"错误: 数据点不足（需要至少20个数据点，当前{len(price_data)}个）")
        sys.exit(1)
    
    # 获取股票代码
    data = parse_log_file(log_file)
    stock_code = data.get('data', {}).get('code', 'UNKNOWN')
    
    # 获取前收盘价
    pre_price = data.get('data', {}).get('prePrice', None)
    
    # 预测
    print("正在计算技术指标和预测...")
    predictor = StockPricePredictor()
    prediction = predictor.predict(price_data, pre_price)
    
    # 打印报告
    print_prediction_report(prediction, stock_code)

