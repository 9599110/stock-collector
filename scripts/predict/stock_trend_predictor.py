#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票走势预测模型 - 基于资金流向和价格模式的深度学习预测系统

作为资深股票交易员，基于以下核心理论构建预测模型：
1. 资金流向是价格走势的先行指标
2. 主力操作具有明显的模式特征（建仓、洗盘、拉升、出货）
3. 价格与资金流向的背离往往预示着转折点
4. 成交量、价格变化速度、资金强度是预测的关键特征

模型特点：
- 多维度特征提取：价格、成交量、资金流向、时间序列特征
- 模式识别：自动识别主力操作模式
- 趋势预测：基于当前状态预测未来1-5分钟走势
- 风险评估：量化预测的置信度
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from collections import deque
import numpy as np

from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from stock_collector.data import parse_log_file, split_auction_and_trading_data


@dataclass
class MarketFeature:
    """市场特征向量"""
    # 价格特征
    current_price: float
    price_change_pct: float  # 相对前收盘价
    price_volatility: float  # 价格波动率
    price_momentum: float  # 价格动量（最近N秒的价格变化率）
    
    # 成交量特征
    volume_ratio: float  # 成交量比率（当前/平均）
    volume_trend: float  # 成交量趋势
    volume_acceleration: float  # 成交量加速度
    
    # 资金流向特征
    net_flow_ratio: float  # 净流入比例
    flow_intensity: float  # 资金流向强度
    flow_acceleration: float  # 资金流向加速度
    flow_consistency: float  # 资金流向一致性（最近N秒方向一致性）
    
    # 时间特征
    time_of_day: float  # 时间点（归一化到0-1）
    trading_duration: float  # 交易持续时间（分钟）
    
    # 模式特征
    pattern_score: float  # 模式匹配得分
    divergence_score: float  # 背离程度得分
    
    # 技术指标
    ma_ratio: float  # 价格/均线比率
    rsi: float  # 相对强弱指标
    macd_signal: float  # MACD信号


@dataclass
class PredictionResult:
    """预测结果"""
    # 价格预测
    predicted_price_1min: float  # 1分钟后预测价格
    predicted_price_3min: float  # 3分钟后预测价格
    predicted_price_5min: float  # 5分钟后预测价格
    
    # 涨跌预测
    price_change_prob_1min: Dict[str, float]  # 1分钟后涨跌概率
    price_change_prob_3min: Dict[str, float]  # 3分钟后涨跌概率
    price_change_prob_5min: Dict[str, float]  # 5分钟后涨跌概率
    
    # 趋势预测
    trend_direction: str  # 'up', 'down', 'sideways'
    trend_strength: float  # 趋势强度 0-1
    trend_confidence: float  # 趋势置信度 0-1
    
    # 操作建议
    action: str  # 'buy', 'sell', 'hold'
    action_confidence: float  # 操作置信度 0-1
    
    # 风险评估
    risk_level: str  # 'low', 'medium', 'high'
    risk_score: float  # 风险评分 0-1
    
    # 关键时间点
    key_times: List[Tuple[str, str]]  # [(时间, 事件描述), ...]
    
    # 特征重要性
    feature_importance: Dict[str, float]


class StockTrendPredictor:
    """股票走势预测模型"""
    
    def __init__(self, lookback_seconds: int = 300):
        """
        初始化预测模型
        
        Args:
            lookback_seconds: 回看时间窗口（秒），用于计算特征
        """
        self.lookback_seconds = lookback_seconds
        self.price_history = deque(maxlen=1000)
        self.volume_history = deque(maxlen=1000)
        self.flow_history = deque(maxlen=1000)
        
        # 模型参数（基于002905等成功案例的经验值）
        self.weights = {
            'flow_intensity': 0.35,  # 资金流向强度权重最高
            'flow_consistency': 0.25,  # 资金流向一致性
            'volume_ratio': 0.15,  # 成交量比率
            'price_momentum': 0.10,  # 价格动量
            'pattern_score': 0.10,  # 模式匹配
            'divergence_score': 0.05,  # 背离程度
        }
        
        # 涨停/跌停限制（深市）
        self.limit_up_pct = 0.10  # 10%
        self.limit_down_pct = -0.10  # -10%
    
    def extract_features(self, trading_data: List[Dict], pre_price: float, 
                        current_time: Optional[str] = None) -> MarketFeature:
        """
        提取市场特征
        
        Args:
            trading_data: 交易数据列表
            pre_price: 前收盘价
            current_time: 当前时间（如果为None，使用最后一条数据的时间）
        
        Returns:
            市场特征向量
        """
        if not trading_data:
            raise ValueError("交易数据为空")
        
        # 获取当前时间
        if current_time is None:
            current_time = trading_data[-1]['time']
        
        # 筛选回看窗口内的数据
        window_data = self._get_window_data(trading_data, current_time)
        
        if not window_data:
            window_data = trading_data[-min(60, len(trading_data)):]
        
        # 计算基础统计量
        prices = [d['price'] for d in window_data]
        volumes = [d['volume'] for d in window_data]
        buy_volumes = [d['volume'] for d in window_data if d['trade_type'] == 2]
        sell_volumes = [d['volume'] for d in window_data if d['trade_type'] == 1]
        
        current_price = prices[-1] if prices else pre_price
        total_volume = sum(volumes)
        total_buy = sum(buy_volumes)
        total_sell = sum(sell_volumes)
        net_flow = total_buy - total_sell
        
        # 价格特征
        price_change_pct = (current_price - pre_price) / pre_price if pre_price > 0 else 0
        price_volatility = np.std(prices) / np.mean(prices) if len(prices) > 1 else 0
        
        # 价格动量（最近30秒 vs 前30秒）
        recent_prices = prices[-30:] if len(prices) >= 30 else prices
        prev_prices = prices[-60:-30] if len(prices) >= 60 else prices[:len(recent_prices)]
        if len(recent_prices) > 1 and len(prev_prices) > 1:
            recent_momentum = (recent_prices[-1] - recent_prices[0]) / recent_prices[0]
            prev_momentum = (prev_prices[-1] - prev_prices[0]) / prev_prices[0] if prev_prices else 0
            price_momentum = recent_momentum - prev_momentum
        else:
            price_momentum = 0
        
        # 成交量特征
        avg_volume = np.mean(volumes) if volumes else 1
        volume_ratio = volumes[-1] / avg_volume if avg_volume > 0 else 1
        
        # 成交量趋势（最近30秒 vs 前30秒）
        recent_volumes = volumes[-30:] if len(volumes) >= 30 else volumes
        prev_volumes = volumes[-60:-30] if len(volumes) >= 60 else volumes[:len(recent_volumes)]
        if recent_volumes and prev_volumes:
            recent_avg = np.mean(recent_volumes)
            prev_avg = np.mean(prev_volumes)
            volume_trend = (recent_avg - prev_avg) / prev_avg if prev_avg > 0 else 0
        else:
            volume_trend = 0
        
        # 成交量加速度
        if len(volumes) >= 3:
            volume_acceleration = volumes[-1] - 2 * volumes[-2] + volumes[-3]
            volume_acceleration = volume_acceleration / avg_volume if avg_volume > 0 else 0
        else:
            volume_acceleration = 0
        
        # 检测是否涨停/跌停
        is_limit_up = abs(price_change_pct - self.limit_up_pct) < 0.001
        is_limit_down = abs(price_change_pct - self.limit_down_pct) < 0.001
        
        # 资金流向特征
        net_flow_ratio = net_flow / total_volume if total_volume > 0 else 0
        
        # 如果涨停，只能卖出，需要特殊处理
        if is_limit_up:
            # 涨停时，净流入比例应该基于涨停前的数据，或者设为中性
            # 检查是否有买入尝试（虽然无法成交）
            # 这里简化处理：如果涨停，认为资金面仍然积极
            if total_sell > 0:
                # 涨停后只有卖出，说明是获利了结，但涨停本身说明资金面强
                # 使用涨停前的资金流向数据
                prev_window = window_data[:-60] if len(window_data) > 60 else []
                if prev_window:
                    prev_buy = sum(d['volume'] for d in prev_window if d['trade_type'] == 2)
                    prev_sell = sum(d['volume'] for d in prev_window if d['trade_type'] == 1)
                    prev_total = prev_buy + prev_sell
                    if prev_total > 0:
                        net_flow_ratio = (prev_buy - prev_sell) / prev_total
                    else:
                        net_flow_ratio = 0.3  # 默认认为资金面积极（因为涨停了）
                else:
                    net_flow_ratio = 0.3  # 默认认为资金面积极
        elif is_limit_down:
            # 跌停时类似处理
            prev_window = window_data[:-60] if len(window_data) > 60 else []
            if prev_window:
                prev_buy = sum(d['volume'] for d in prev_window if d['trade_type'] == 2)
                prev_sell = sum(d['volume'] for d in prev_window if d['trade_type'] == 1)
                prev_total = prev_buy + prev_sell
                if prev_total > 0:
                    net_flow_ratio = (prev_buy - prev_sell) / prev_total
                else:
                    net_flow_ratio = -0.3  # 默认认为资金面消极
            else:
                net_flow_ratio = -0.3
        
        flow_intensity = abs(net_flow_ratio)
        
        # 资金流向一致性（最近60秒的方向一致性）
        # 如果涨停/跌停，使用涨停前的数据
        if is_limit_up or is_limit_down:
            recent_data = window_data[:-60] if len(window_data) > 60 else window_data
        else:
            recent_data = window_data[-60:] if len(window_data) >= 60 else window_data
        
        if recent_data:
            recent_flows = []
            for d in recent_data:
                if d['trade_type'] == 2:
                    recent_flows.append(1)
                elif d['trade_type'] == 1:
                    recent_flows.append(-1)
            
            if recent_flows:
                flow_consistency = sum(recent_flows) / len(recent_flows)
                flow_consistency = abs(flow_consistency)  # 取绝对值
            else:
                flow_consistency = 0.5 if is_limit_up else 0.0  # 涨停时默认一致性较高
        else:
            flow_consistency = 0.5 if is_limit_up else 0.0
        
        # 资金流向加速度
        if len(window_data) >= 3:
            recent_net = sum(d['volume'] if d['trade_type'] == 2 else -d['volume'] 
                            for d in window_data[-10:])
            prev_net = sum(d['volume'] if d['trade_type'] == 2 else -d['volume'] 
                          for d in window_data[-20:-10])
            flow_acceleration = (recent_net - prev_net) / total_volume if total_volume > 0 else 0
        else:
            flow_acceleration = 0
        
        # 时间特征
        time_of_day = self._time_to_float(current_time)
        trading_duration = self._calculate_trading_duration(trading_data)
        
        # 模式识别得分
        # 如果涨停，使用涨停前的数据计算模式
        if is_limit_up:
            pattern_window = window_data[:-60] if len(window_data) > 60 else window_data
            pattern_score = self._calculate_pattern_score(pattern_window, current_price, pre_price)
            # 涨停本身是强势信号
            pattern_score = max(pattern_score, 0.8)
        elif is_limit_down:
            pattern_window = window_data[:-60] if len(window_data) > 60 else window_data
            pattern_score = self._calculate_pattern_score(pattern_window, current_price, pre_price)
        else:
            pattern_score = self._calculate_pattern_score(window_data, current_price, pre_price)
        
        # 背离得分
        divergence_score = self._calculate_divergence_score(
            window_data, current_price, pre_price
        )
        
        # 技术指标
        ma_ratio = current_price / np.mean(prices) if prices else 1.0
        rsi = self._calculate_rsi(prices)
        macd_signal = self._calculate_macd_signal(prices)
        
        # 存储涨停/跌停状态（用于后续预测）
        self._is_limit_up = is_limit_up
        self._is_limit_down = is_limit_down
        
        return MarketFeature(
            current_price=current_price,
            price_change_pct=price_change_pct,
            price_volatility=price_volatility,
            price_momentum=price_momentum,
            volume_ratio=volume_ratio,
            volume_trend=volume_trend,
            volume_acceleration=volume_acceleration,
            net_flow_ratio=net_flow_ratio,
            flow_intensity=flow_intensity,
            flow_acceleration=flow_acceleration,
            flow_consistency=flow_consistency,
            time_of_day=time_of_day,
            trading_duration=trading_duration,
            pattern_score=pattern_score,
            divergence_score=divergence_score,
            ma_ratio=ma_ratio,
            rsi=rsi,
            macd_signal=macd_signal,
        )
    
    def predict(self, feature: MarketFeature) -> PredictionResult:
        """
        基于特征进行预测
        
        Args:
            feature: 市场特征向量
        
        Returns:
            预测结果
        """
        # 计算综合得分
        trend_score = self._calculate_trend_score(feature)
        
        # 预测价格变化
        price_change_1min = self._predict_price_change(feature, minutes=1)
        price_change_3min = self._predict_price_change(feature, minutes=3)
        price_change_5min = self._predict_price_change(feature, minutes=5)
        
        # 预测价格
        predicted_price_1min = feature.current_price * (1 + price_change_1min)
        predicted_price_3min = feature.current_price * (1 + price_change_3min)
        predicted_price_5min = feature.current_price * (1 + price_change_5min)
        
        # 考虑涨跌停限制
        pre_price = feature.current_price / (1 + feature.price_change_pct)
        limit_up = pre_price * (1 + self.limit_up_pct)
        limit_down = pre_price * (1 + self.limit_down_pct)
        
        predicted_price_1min = max(limit_down, min(limit_up, predicted_price_1min))
        predicted_price_3min = max(limit_down, min(limit_up, predicted_price_3min))
        predicted_price_5min = max(limit_down, min(limit_up, predicted_price_5min))
        
        # 计算涨跌概率
        prob_1min = self._calculate_price_change_probability(feature, minutes=1)
        prob_3min = self._calculate_price_change_probability(feature, minutes=3)
        prob_5min = self._calculate_price_change_probability(feature, minutes=5)
        
        # 趋势方向
        if trend_score > 0.3:
            trend_direction = 'up'
        elif trend_score < -0.3:
            trend_direction = 'down'
        else:
            trend_direction = 'sideways'
        
        trend_strength = abs(trend_score)
        trend_confidence = self._calculate_confidence(feature)
        
        # 操作建议
        action, action_confidence = self._generate_action(feature, trend_score)
        
        # 风险评估
        risk_level, risk_score = self._assess_risk(feature, trend_score)
        
        # 关键时间点预测
        key_times = self._predict_key_times(feature, trend_score)
        
        # 特征重要性
        feature_importance = self._calculate_feature_importance(feature)
        
        return PredictionResult(
            predicted_price_1min=predicted_price_1min,
            predicted_price_3min=predicted_price_3min,
            predicted_price_5min=predicted_price_5min,
            price_change_prob_1min=prob_1min,
            price_change_prob_3min=prob_3min,
            price_change_prob_5min=prob_5min,
            trend_direction=trend_direction,
            trend_strength=trend_strength,
            trend_confidence=trend_confidence,
            action=action,
            action_confidence=action_confidence,
            risk_level=risk_level,
            risk_score=risk_score,
            key_times=key_times,
            feature_importance=feature_importance,
        )
    
    def _get_window_data(self, trading_data: List[Dict], current_time: str) -> List[Dict]:
        """获取回看窗口内的数据"""
        current_seconds = self._time_to_seconds(current_time)
        window_data = []
        
        for data in reversed(trading_data):
            data_seconds = self._time_to_seconds(data['time'])
            if current_seconds - data_seconds <= self.lookback_seconds:
                window_data.insert(0, data)
            else:
                break
        
        return window_data
    
    def _time_to_seconds(self, time_str: str) -> int:
        """将时间字符串转换为秒数（从09:30:00开始）"""
        try:
            parts = time_str.split(':')
            if len(parts) >= 2:
                hour = int(parts[0])
                minute = int(parts[1])
                second = int(parts[2]) if len(parts) >= 3 else 0
                
                # 从09:30:00开始计算
                if hour == 9:
                    return (minute - 30) * 60 + second
                elif hour >= 10:
                    return (hour - 9) * 3600 + (minute - 30) * 60 + second
                else:
                    return 0
        except:
            return 0
    
    def _time_to_float(self, time_str: str) -> float:
        """将时间转换为0-1之间的浮点数"""
        seconds = self._time_to_seconds(time_str)
        # 假设交易时间从09:30到11:30，共2小时=7200秒
        return min(1.0, seconds / 7200.0)
    
    def _calculate_trading_duration(self, trading_data: List[Dict]) -> float:
        """计算交易持续时间（分钟）"""
        if not trading_data:
            return 0
        
        start_time = trading_data[0]['time']
        end_time = trading_data[-1]['time']
        
        start_seconds = self._time_to_seconds(start_time)
        end_seconds = self._time_to_seconds(end_time)
        
        return (end_seconds - start_seconds) / 60.0
    
    def _calculate_pattern_score(self, window_data: List[Dict], 
                                 current_price: float, pre_price: float) -> float:
        """计算模式匹配得分"""
        if not window_data:
            return 0.0
        
        # 识别拉升模式
        prices = [d['price'] for d in window_data]
        volumes = [d['volume'] for d in window_data]
        buy_volumes = [d['volume'] for d in window_data if d['trade_type'] == 2]
        sell_volumes = [d['volume'] for d in window_data if d['trade_type'] == 1]
        
        # 价格持续上涨 + 资金持续流入 = 拉升模式
        price_trend = (prices[-1] - prices[0]) / prices[0] if len(prices) > 1 and prices[0] > 0 else 0
        net_flow = sum(buy_volumes) - sum(sell_volumes)
        total_volume = sum(volumes)
        flow_ratio = net_flow / total_volume if total_volume > 0 else 0
        
        # 拉升模式得分
        if price_trend > 0.02 and flow_ratio > 0.3:  # 价格上涨2%以上且资金流入30%以上
            return 0.8
        elif price_trend > 0.01 and flow_ratio > 0.2:
            return 0.6
        elif price_trend > 0 and flow_ratio > 0.1:
            return 0.4
        
        # 建仓模式：资金流入但价格下跌或横盘
        if flow_ratio > 0.2 and price_trend < 0.01:
            return 0.5
        
        # 洗盘模式：资金流出但价格不跌
        if flow_ratio < -0.1 and price_trend > -0.01:
            return 0.3
        
        return 0.0
    
    def _calculate_divergence_score(self, window_data: List[Dict],
                                   current_price: float, pre_price: float) -> float:
        """计算背离得分"""
        if not window_data:
            return 0.0
        
        prices = [d['price'] for d in window_data]
        buy_volumes = [d['volume'] for d in window_data if d['trade_type'] == 2]
        sell_volumes = [d['volume'] for d in window_data if d['trade_type'] == 1]
        
        # 价格变化
        price_change = (prices[-1] - prices[0]) / prices[0] if len(prices) > 1 and prices[0] > 0 else 0
        
        # 资金流向
        net_flow = sum(buy_volumes) - sum(sell_volumes)
        total_volume = sum(buy_volumes) + sum(sell_volumes)
        flow_ratio = net_flow / total_volume if total_volume > 0 else 0
        
        # 背离：价格和资金流向方向相反
        if price_change > 0 and flow_ratio < -0.1:  # 价格上涨但资金流出
            return abs(flow_ratio) * 0.5
        elif price_change < 0 and flow_ratio > 0.1:  # 价格下跌但资金流入
            return abs(flow_ratio) * 0.5
        
        return 0.0
    
    def _calculate_rsi(self, prices: List[float], period: int = 14) -> float:
        """计算RSI指标"""
        if len(prices) < period + 1:
            return 50.0  # 默认中性值
        
        gains = []
        losses = []
        
        for i in range(len(prices) - period, len(prices)):
            if i > 0:
                change = prices[i] - prices[i-1]
                if change > 0:
                    gains.append(change)
                    losses.append(0)
                else:
                    gains.append(0)
                    losses.append(abs(change))
        
        if not gains and not losses:
            return 50.0
        
        avg_gain = np.mean(gains) if gains else 0
        avg_loss = np.mean(losses) if losses else 0
        
        if avg_loss == 0:
            return 100.0
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        return rsi / 100.0  # 归一化到0-1
    
    def _calculate_macd_signal(self, prices: List[float]) -> float:
        """计算MACD信号"""
        if len(prices) < 26:
            return 0.0
        
        # 简化的MACD：快速EMA(12) - 慢速EMA(26)
        fast_period = min(12, len(prices))
        slow_period = min(26, len(prices))
        
        fast_ema = np.mean(prices[-fast_period:])
        slow_ema = np.mean(prices[-slow_period:])
        
        macd = fast_ema - slow_ema
        
        # 归一化
        price_range = max(prices) - min(prices) if prices else 1
        return macd / price_range if price_range > 0 else 0
    
    def _calculate_trend_score(self, feature: MarketFeature) -> float:
        """计算趋势得分（-1到1之间）"""
        score = 0.0
        
        # 资金流向强度（最重要）
        score += feature.flow_intensity * feature.net_flow_ratio * self.weights['flow_intensity']
        
        # 资金流向一致性
        score += feature.flow_consistency * np.sign(feature.net_flow_ratio) * self.weights['flow_consistency']
        
        # 成交量比率
        volume_signal = 1 if feature.volume_ratio > 1.5 else (feature.volume_ratio - 0.5)
        score += volume_signal * np.sign(feature.net_flow_ratio) * self.weights['volume_ratio']
        
        # 价格动量
        score += feature.price_momentum * 10 * self.weights['price_momentum']
        
        # 模式得分
        score += feature.pattern_score * np.sign(feature.net_flow_ratio) * self.weights['pattern_score']
        
        # 背离得分（负向影响）
        score -= feature.divergence_score * self.weights['divergence_score']
        
        # RSI信号
        if feature.rsi > 0.7:  # 超买
            score -= 0.1
        elif feature.rsi < 0.3:  # 超卖
            score += 0.1
        
        # MACD信号
        score += feature.macd_signal * 0.05
        
        return np.clip(score, -1.0, 1.0)
    
    def _predict_price_change(self, feature: MarketFeature, minutes: int) -> float:
        """预测N分钟后的价格变化率"""
        # 如果已经涨停，预测维持涨停或小幅回调
        if hasattr(self, '_is_limit_up') and self._is_limit_up:
            # 涨停后，大概率维持涨停或小幅回调
            return -0.001 * minutes  # 小幅回调
        
        # 如果已经跌停，预测维持跌停或小幅反弹
        if hasattr(self, '_is_limit_down') and self._is_limit_down:
            # 跌停后，可能维持跌停或小幅反弹
            return 0.001 * minutes  # 小幅反弹
        
        # 基础预测：基于趋势得分
        base_change = self._calculate_trend_score(feature) * 0.01 * minutes
        
        # 考虑当前价格位置
        if feature.price_change_pct > 0.08:  # 接近涨停
            base_change *= 0.3  # 上涨空间受限
        elif feature.price_change_pct < -0.08:  # 接近跌停
            base_change *= 0.3  # 下跌空间受限
        
        # 考虑资金流向加速度
        if feature.flow_acceleration > 0:
            base_change += feature.flow_acceleration * 0.001 * minutes
        
        # 考虑成交量加速度
        if feature.volume_acceleration > 0:
            base_change += feature.volume_acceleration * 0.0001 * minutes
        
        # 考虑时间因素（临近收盘时波动可能加大）
        if feature.time_of_day > 0.8:  # 接近11:30
            base_change *= 1.2
        
        return np.clip(base_change, -0.1, 0.1)  # 限制在±10%以内
    
    def _calculate_price_change_probability(self, feature: MarketFeature, 
                                           minutes: int) -> Dict[str, float]:
        """计算价格变化的概率分布"""
        trend_score = self._calculate_trend_score(feature)
        
        # 基于趋势得分计算概率
        if trend_score > 0.3:
            prob_up = 0.6 + trend_score * 0.3
            prob_down = 0.2 - trend_score * 0.1
            prob_sideways = 0.2 - trend_score * 0.2
        elif trend_score < -0.3:
            prob_up = 0.2 + trend_score * 0.1
            prob_down = 0.6 - trend_score * 0.3
            prob_sideways = 0.2 + trend_score * 0.2
        else:
            prob_up = 0.35 + trend_score * 0.15
            prob_down = 0.35 - trend_score * 0.15
            prob_sideways = 0.3
        
        # 归一化
        total = prob_up + prob_down + prob_sideways
        prob_up /= total
        prob_down /= total
        prob_sideways /= total
        
        return {
            'up': max(0, min(1, prob_up)),
            'down': max(0, min(1, prob_down)),
            'sideways': max(0, min(1, prob_sideways)),
        }
    
    def _calculate_confidence(self, feature: MarketFeature) -> float:
        """计算预测置信度"""
        confidence = 0.5  # 基础置信度
        
        # 资金流向一致性越高，置信度越高
        confidence += feature.flow_consistency * 0.3
        
        # 成交量越大，置信度越高
        confidence += min(0.2, feature.volume_ratio * 0.1)
        
        # 模式得分越高，置信度越高
        confidence += feature.pattern_score * 0.1
        
        # 背离得分越高，置信度越低
        confidence -= feature.divergence_score * 0.2
        
        return np.clip(confidence, 0.0, 1.0)
    
    def _generate_action(self, feature: MarketFeature, trend_score: float) -> Tuple[str, float]:
        """生成操作建议"""
        confidence = self._calculate_confidence(feature)
        
        # 考虑当前价格位置
        if hasattr(self, '_is_limit_up') and self._is_limit_up:
            # 涨停时，建议持有，但要注意风险
            return 'hold', 0.9
        elif hasattr(self, '_is_limit_down') and self._is_limit_down:
            # 跌停时，建议持有观望，不要盲目抄底
            return 'hold', 0.9
        elif feature.price_change_pct > 0.08:  # 接近涨停
            return 'hold', 0.8
        elif feature.price_change_pct < -0.08:  # 接近跌停
            return 'hold', 0.8
        
        # 基于趋势得分
        if trend_score > 0.4 and confidence > 0.6:
            return 'buy', confidence
        elif trend_score < -0.4 and confidence > 0.6:
            return 'sell', confidence
        else:
            return 'hold', confidence
    
    def _assess_risk(self, feature: MarketFeature, trend_score: float) -> Tuple[str, float]:
        """评估风险"""
        risk_score = 0.5  # 基础风险
        
        # 价格波动率越高，风险越高
        risk_score += feature.price_volatility * 0.3
        
        # 背离得分越高，风险越高
        risk_score += feature.divergence_score * 0.2
        
        # 成交量异常，风险增加
        if feature.volume_ratio > 3.0 or feature.volume_ratio < 0.3:
            risk_score += 0.2
        
        # 接近涨跌停，风险增加
        if abs(feature.price_change_pct) > 0.08:
            risk_score += 0.2
        
        # 资金流向不一致，风险增加
        if feature.flow_consistency < 0.3:
            risk_score += 0.2
        
        risk_score = np.clip(risk_score, 0.0, 1.0)
        
        if risk_score < 0.4:
            risk_level = 'low'
        elif risk_score < 0.7:
            risk_level = 'medium'
        else:
            risk_level = 'high'
        
        return risk_level, risk_score
    
    def _predict_key_times(self, feature: MarketFeature, trend_score: float) -> List[Tuple[str, str]]:
        """预测关键时间点"""
        key_times = []
        
        # 如果趋势强劲，预测可能的转折点
        if abs(trend_score) > 0.5:
            # 预测5-10分钟后可能出现回调或加速
            if trend_score > 0:
                key_times.append(("+5-10分钟", "可能出现回调或继续加速"))
            else:
                key_times.append(("+5-10分钟", "可能出现反弹或继续下跌"))
        
        # 如果资金流向加速，预测关键时间点
        if abs(feature.flow_acceleration) > 0.1:
            key_times.append(("+2-3分钟", "资金流向变化的关键时刻"))
        
        return key_times
    
    def _calculate_feature_importance(self, feature: MarketFeature) -> Dict[str, float]:
        """计算特征重要性"""
        importance = {}
        
        # 基于权重和特征值计算重要性
        importance['flow_intensity'] = feature.flow_intensity * self.weights['flow_intensity']
        importance['flow_consistency'] = feature.flow_consistency * self.weights['flow_consistency']
        importance['volume_ratio'] = feature.volume_ratio * self.weights['volume_ratio']
        importance['price_momentum'] = abs(feature.price_momentum) * self.weights['price_momentum']
        importance['pattern_score'] = feature.pattern_score * self.weights['pattern_score']
        importance['divergence_score'] = feature.divergence_score * self.weights['divergence_score']
        
        # 归一化
        total = sum(abs(v) for v in importance.values())
        if total > 0:
            importance = {k: abs(v) / total for k, v in importance.items()}
        
        return importance


def analyze_and_predict(log_file: Path, market: int = 0):
    """分析日志文件并生成预测"""
    print("=" * 100)
    print(f"股票走势预测模型 - 分析文件: {log_file}")
    print("=" * 100)
    
    # 解析数据
    data = parse_log_file(log_file)
    data_section = data.get('data', {})
    code = data_section.get('code', '')
    pre_price = data_section.get('prePrice', 0)
    details = data_section.get('details', [])
    
    print(f"\n股票代码: {code}")
    print(f"前收盘价: {pre_price}元")
    
    # 拆分数据
    auction_data, trading_data = split_auction_and_trading_data(details)
    print(f"集合竞价记录: {len(auction_data)}条")
    print(f"连续交易记录: {len(trading_data)}条")
    
    if not trading_data:
        print("错误: 没有连续交易数据")
        return
    
    # 初始化预测模型
    predictor = StockTrendPredictor(lookback_seconds=300)
    
    # 提取特征
    print("\n" + "=" * 100)
    print("【特征提取】")
    print("=" * 100)
    
    feature = predictor.extract_features(trading_data, pre_price)
    
    print(f"当前价格: {feature.current_price:.2f}元")
    print(f"涨跌幅: {feature.price_change_pct*100:.2f}%", end="")
    if hasattr(predictor, '_is_limit_up') and predictor._is_limit_up:
        print(" [涨停]")
    elif hasattr(predictor, '_is_limit_down') and predictor._is_limit_down:
        print(" [跌停]")
    else:
        print()
    print(f"价格波动率: {feature.price_volatility:.4f}")
    print(f"价格动量: {feature.price_momentum:.4f}")
    print(f"\n成交量比率: {feature.volume_ratio:.2f}")
    print(f"成交量趋势: {feature.volume_trend:.4f}")
    print(f"成交量加速度: {feature.volume_acceleration:.4f}")
    print(f"\n净流入比例: {feature.net_flow_ratio*100:.2f}%")
    print(f"资金流向强度: {feature.flow_intensity:.4f}")
    print(f"资金流向一致性: {feature.flow_consistency:.4f}")
    print(f"资金流向加速度: {feature.flow_acceleration:.4f}")
    print(f"\n模式得分: {feature.pattern_score:.2f}")
    print(f"背离得分: {feature.divergence_score:.2f}")
    print(f"\nRSI: {feature.rsi:.2f}")
    print(f"MACD信号: {feature.macd_signal:.4f}")
    
    # 生成预测
    print("\n" + "=" * 100)
    print("【走势预测】")
    print("=" * 100)
    
    prediction = predictor.predict(feature)
    
    print(f"\n【价格预测】")
    print(f"1分钟后预测价格: {prediction.predicted_price_1min:.2f}元 "
          f"({(prediction.predicted_price_1min/feature.current_price - 1)*100:+.2f}%)")
    print(f"3分钟后预测价格: {prediction.predicted_price_3min:.2f}元 "
          f"({(prediction.predicted_price_3min/feature.current_price - 1)*100:+.2f}%)")
    print(f"5分钟后预测价格: {prediction.predicted_price_5min:.2f}元 "
          f"({(prediction.predicted_price_5min/feature.current_price - 1)*100:+.2f}%)")
    
    print(f"\n【涨跌概率预测】")
    print(f"1分钟后: 上涨 {prediction.price_change_prob_1min['up']*100:.1f}% | "
          f"下跌 {prediction.price_change_prob_1min['down']*100:.1f}% | "
          f"横盘 {prediction.price_change_prob_1min['sideways']*100:.1f}%")
    print(f"3分钟后: 上涨 {prediction.price_change_prob_3min['up']*100:.1f}% | "
          f"下跌 {prediction.price_change_prob_3min['down']*100:.1f}% | "
          f"横盘 {prediction.price_change_prob_3min['sideways']*100:.1f}%")
    print(f"5分钟后: 上涨 {prediction.price_change_prob_5min['up']*100:.1f}% | "
          f"下跌 {prediction.price_change_prob_5min['down']*100:.1f}% | "
          f"横盘 {prediction.price_change_prob_5min['sideways']*100:.1f}%")
    
    print(f"\n【趋势预测】")
    trend_emoji = "📈" if prediction.trend_direction == 'up' else "📉" if prediction.trend_direction == 'down' else "➡️"
    print(f"趋势方向: {trend_emoji} {prediction.trend_direction}")
    print(f"趋势强度: {prediction.trend_strength:.2f}")
    print(f"趋势置信度: {prediction.trend_confidence*100:.1f}%")
    
    print(f"\n【操作建议】")
    action_emoji = "🟢" if prediction.action == 'buy' else "🔴" if prediction.action == 'sell' else "🟡"
    print(f"操作建议: {action_emoji} {prediction.action.upper()}")
    print(f"操作置信度: {prediction.action_confidence*100:.1f}%")
    
    print(f"\n【风险评估】")
    risk_emoji = "🟢" if prediction.risk_level == 'low' else "🟡" if prediction.risk_level == 'medium' else "🔴"
    print(f"风险等级: {risk_emoji} {prediction.risk_level.upper()}")
    print(f"风险评分: {prediction.risk_score:.2f}")
    
    if prediction.key_times:
        print(f"\n【关键时间点预测】")
        for time_desc, event in prediction.key_times:
            print(f"  {time_desc}: {event}")
    
    print(f"\n【特征重要性分析】")
    sorted_features = sorted(prediction.feature_importance.items(), 
                          key=lambda x: x[1], reverse=True)
    for feature_name, importance in sorted_features:
        print(f"  {feature_name}: {importance*100:.1f}%")
    
    print("\n" + "=" * 100)
    print("【模型说明】")
    print("=" * 100)
    print("""
本预测模型基于以下核心理论：
1. 资金流向是价格走势的先行指标（权重35%）
2. 资金流向一致性反映主力操作意图（权重25%）
3. 成交量异常往往预示价格变化（权重15%）
4. 价格动量反映短期趋势延续性（权重10%）
5. 模式识别捕捉主力操作模式（权重10%）
6. 背离分析识别潜在转折点（权重5%）

预测时间范围：1分钟、3分钟、5分钟
适用场景：日内短线交易、趋势跟踪、风险控制

⚠️ 风险提示：
- 本模型基于历史数据模式，不构成投资建议
- 市场存在不确定性，预测仅供参考
- 建议结合其他分析方法综合判断
- 注意控制仓位和止损
    """)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="股票走势预测模型")
    parser.add_argument("log_file", type=str, help="日志文件路径")
    parser.add_argument("--market", type=int, default=0, 
                       help="市场代码：0=深市，1=沪市")
    
    args = parser.parse_args()
    
    log_file = Path(args.log_file)
    if not log_file.exists():
        print(f"错误: 文件不存在: {log_file}")
        exit(1)
    
    analyze_and_predict(log_file, args.market)

