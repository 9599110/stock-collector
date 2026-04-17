#!/usr/bin/env python3
"""
增强版交易员分析工具
基于 debug_monitor_exit.py 的核心逻辑，增强以下功能：
1. 资金流向深度分析（大单拆单识别、持续性分析）
2. 风险控制模块（止损/止盈建议、风险评分）
3. 技术分析基础（支撑/阻力位识别）
4. 综合决策模块（多信号融合）
"""

from __future__ import annotations

from typing import Optional, Dict, List, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
from collections import deque
import numpy as np
import pandas as pd

from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from scripts.analyze.quantitative_trend_analyzer import (
    analyze_stock,
    QuantitativeTrendAnalyzer,
    EnhancedMarketFeature
)


@dataclass
class FundFlowDepth:
    """资金流向深度分析结果"""
    split_order_detected: bool  # 是否检测到大单拆单
    split_order_confidence: float  # 拆单置信度
    flow_persistence: int  # 资金流向持续性（连续分钟数）
    flow_persistence_direction: str  # 持续性方向（in/out/neutral）
    abnormal_flow_detected: bool  # 是否检测到异常资金流向
    abnormal_flow_type: str  # 异常类型（sudden_in/sudden_out）
    flow_consistency_score: float  # 资金流向一致性评分（0-1）


@dataclass
class RiskControl:
    """风险控制分析结果"""
    stop_loss_price: float  # 止损价
    take_profit_price: float  # 止盈价
    risk_score: float  # 风险评分（0-100，越高风险越大）
    volatility_warning: bool  # 异常波动预警
    position_suggestion: str  # 仓位建议（light/moderate/heavy）
    max_position_ratio: float  # 最大仓位比例（0-1）


@dataclass
class TechnicalLevels:
    """技术分析关键价位"""
    support_levels: List[Tuple[float, float]]  # [(价格, 强度)]，按强度降序
    resistance_levels: List[Tuple[float, float]]  # [(价格, 强度)]，按强度降序
    current_support_distance: float  # 距离最近支撑位的距离（%）
    current_resistance_distance: float  # 距离最近阻力位的距离（%）


@dataclass
class ComprehensiveDecision:
    """综合决策结果"""
    signal_strength: float  # 综合信号强度（-1到+1）
    confidence: float  # 综合置信度（0-1）
    action: str  # 操作建议（buy/sell/hold）
    action_reason: str  # 操作理由
    risk_warning: str  # 风险提示
    key_factors: List[str]  # 关键因素列表


class EnhancedTraderAnalyzer:
    """增强版交易员分析器"""
    
    def __init__(self, lookback_seconds: int = 300):
        """
        初始化分析器
        
        Args:
            lookback_seconds: 回看时间窗口（秒）
        """
        self.lookback_seconds = lookback_seconds
        self.base_analyzer = QuantitativeTrendAnalyzer(lookback_seconds=lookback_seconds)
    
    def analyze_fund_flow_depth(
        self,
        trading_data: List[Dict[str, Any]],
        fund_flow_df: pd.DataFrame,
        lookback_minutes: int = 10
    ) -> FundFlowDepth:
        """
        资金流向深度分析
        
        Args:
            trading_data: 秒成交数据列表
            fund_flow_df: 资金流数据DataFrame
            lookback_minutes: 回看分钟数
        
        Returns:
            资金流向深度分析结果
        """
        if not trading_data:
            return FundFlowDepth(
                split_order_detected=False,
                split_order_confidence=0.0,
                flow_persistence=0,
                flow_persistence_direction='neutral',
                abnormal_flow_detected=False,
                abnormal_flow_type='',
                flow_consistency_score=0.5
            )
        
        # 1. 大单拆单识别
        split_order_detected, split_confidence = self._detect_split_orders(trading_data)
        
        # 2. 资金流向持续性分析
        persistence, persistence_dir = self._analyze_flow_persistence(
            trading_data, lookback_minutes
        )
        
        # 3. 异常资金流向检测
        abnormal_detected, abnormal_type = self._detect_abnormal_flow(
            trading_data, fund_flow_df
        )
        
        # 4. 资金流向一致性评分
        consistency_score = self._calculate_flow_consistency(trading_data)
        
        return FundFlowDepth(
            split_order_detected=split_order_detected,
            split_order_confidence=split_confidence,
            flow_persistence=persistence,
            flow_persistence_direction=persistence_dir,
            abnormal_flow_detected=abnormal_detected,
            abnormal_flow_type=abnormal_type,
            flow_consistency_score=consistency_score
        )
    
    def _detect_split_orders(
        self,
        trading_data: List[Dict[str, Any]],
        time_window_seconds: int = 30,
        volume_tolerance: float = 0.1
    ) -> Tuple[bool, float]:
        """
        检测大单拆单行为
        
        识别逻辑：
        1. 在短时间内（如30秒）出现多笔相近成交量的大单
        2. 这些大单的成交量之和接近某个整数倍
        3. 价格相近
        
        Returns:
            (是否检测到拆单, 置信度)
        """
        if len(trading_data) < 5:
            return False, 0.0
        
        # 计算平均成交量，确定大单阈值
        volumes = [t.get('volume', 0) for t in trading_data if t.get('volume', 0) > 0]
        if not volumes:
            return False, 0.0
        
        avg_volume = np.mean(volumes)
        large_order_threshold = max(50, int(avg_volume * 3))
        
        # 按时间窗口分组，检测拆单模式
        time_groups = {}  # {时间窗口: [交易]}
        for trade in trading_data:
            time_str = trade.get('time', '')
            if not time_str:
                continue
            
            try:
                trade_time = datetime.strptime(time_str, '%H:%M:%S')
                # 将时间转换为秒，然后分组到30秒窗口
                total_seconds = trade_time.hour * 3600 + trade_time.minute * 60 + trade_time.second
                window_key = total_seconds // time_window_seconds
                
                if window_key not in time_groups:
                    time_groups[window_key] = []
                time_groups[window_key].append(trade)
            except Exception:
                continue
        
        # 检测每个时间窗口内的拆单模式
        split_patterns = []
        for window_key, trades in time_groups.items():
            if len(trades) < 3:  # 至少3笔交易才可能拆单
                continue
            
            # 筛选大单
            large_orders = [
                t for t in trades
                if t.get('volume', 0) >= large_order_threshold
            ]
            
            if len(large_orders) < 2:  # 至少2笔大单
                continue
            
            # 检查是否出现相近成交量的大单（可能是拆单）
            volumes = [t.get('volume', 0) for t in large_orders]
            prices = [t.get('price', 0) for t in large_orders]
            
            # 检查成交量是否相近（容差10%）
            similar_groups = []
            for i, vol1 in enumerate(volumes):
                for j, vol2 in enumerate(volumes[i+1:], start=i+1):
                    if abs(vol1 - vol2) / max(vol1, vol2) <= volume_tolerance:
                        # 检查价格是否相近（容差0.5%）
                        if abs(prices[i] - prices[j]) / max(prices[i], prices[j]) <= 0.005:
                            similar_groups.append((i, j))
            
            if len(similar_groups) >= 2:  # 至少2组相似大单
                # 计算置信度
                total_volume = sum(volumes)
                avg_vol = np.mean(volumes)
                std_vol = np.std(volumes)
                # 成交量越接近，置信度越高
                cv = std_vol / avg_vol if avg_vol > 0 else 1.0
                confidence = max(0.0, min(1.0, 1.0 - cv * 2))
                split_patterns.append(confidence)
        
        if split_patterns:
            max_confidence = max(split_patterns)
            return True, max_confidence
        
        return False, 0.0
    
    def _analyze_flow_persistence(
        self,
        trading_data: List[Dict[str, Any]],
        lookback_minutes: int
    ) -> Tuple[int, str]:
        """
        分析资金流向持续性
        
        Returns:
            (持续分钟数, 方向)
        """
        if not trading_data:
            return 0, 'neutral'
        
        # 按分钟分组
        minute_groups = {}  # {分钟: [交易]}
        for trade in trading_data:
            time_str = trade.get('time', '')
            if not time_str:
                continue
            
            try:
                trade_time = datetime.strptime(time_str, '%H:%M:%S')
                minute_key = f"{trade_time.hour:02d}:{trade_time.minute:02d}"
                
                if minute_key not in minute_groups:
                    minute_groups[minute_key] = []
                minute_groups[minute_key].append(trade)
            except Exception:
                continue
        
        # 按时间排序
        sorted_minutes = sorted(minute_groups.keys())[-lookback_minutes:]
        
        # 计算每分钟的净流入
        minute_flows = []
        for minute_key in sorted_minutes:
            trades = minute_groups[minute_key]
            buy_volume = sum(
                t.get('volume', 0) for t in trades
                if t.get('trade_type', 0) == 2
            )
            sell_volume = sum(
                t.get('volume', 0) for t in trades
                if t.get('trade_type', 0) == 1
            )
            net_flow = buy_volume - sell_volume
            total_volume = buy_volume + sell_volume
            net_flow_ratio = net_flow / total_volume if total_volume > 0 else 0.0
            minute_flows.append(net_flow_ratio)
        
        if not minute_flows:
            return 0, 'neutral'
        
        # 计算持续性（连续同向的分钟数）
        persistence = 1
        direction = 'neutral'
        
        # 从最新开始往前查找
        latest_flow = minute_flows[-1]
        if latest_flow > 0.05:  # 流入
            direction = 'in'
            for i in range(len(minute_flows) - 2, -1, -1):
                if minute_flows[i] > 0.05:
                    persistence += 1
                else:
                    break
        elif latest_flow < -0.05:  # 流出
            direction = 'out'
            for i in range(len(minute_flows) - 2, -1, -1):
                if minute_flows[i] < -0.05:
                    persistence += 1
                else:
                    break
        
        return persistence, direction
    
    def _detect_abnormal_flow(
        self,
        trading_data: List[Dict[str, Any]],
        fund_flow_df: pd.DataFrame
    ) -> Tuple[bool, str]:
        """
        检测异常资金流向
        
        Returns:
            (是否异常, 异常类型)
        """
        if not trading_data or len(trading_data) < 10:
            return False, ''
        
        # 计算最近1分钟和之前5分钟的平均资金流向
        recent_trades = trading_data[-60:] if len(trading_data) >= 60 else trading_data[-10:]
        earlier_trades = trading_data[-300:-60] if len(trading_data) >= 300 else trading_data[:-10]
        
        def calc_net_flow_ratio(trades):
            buy_vol = sum(t.get('volume', 0) for t in trades if t.get('trade_type', 0) == 2)
            sell_vol = sum(t.get('volume', 0) for t in trades if t.get('trade_type', 0) == 1)
            total_vol = buy_vol + sell_vol
            return (buy_vol - sell_vol) / total_vol if total_vol > 0 else 0.0
        
        recent_flow = calc_net_flow_ratio(recent_trades)
        earlier_flow = calc_net_flow_ratio(earlier_trades)
        
        # 检测突然大幅流入/流出
        flow_change = recent_flow - earlier_flow
        
        if flow_change > 0.3:  # 突然大幅流入
            return True, 'sudden_in'
        elif flow_change < -0.3:  # 突然大幅流出
            return True, 'sudden_out'
        
        return False, ''
    
    def _calculate_flow_consistency(
        self,
        trading_data: List[Dict[str, Any]],
        window_size: int = 60
    ) -> float:
        """
        计算资金流向一致性评分
        
        Returns:
            一致性评分（0-1），越高越一致
        """
        if not trading_data or len(trading_data) < window_size:
            return 0.5
        
        # 计算滑动窗口的资金流向
        flows = []
        for i in range(len(trading_data) - window_size + 1):
            window_trades = trading_data[i:i+window_size]
            buy_vol = sum(t.get('volume', 0) for t in window_trades if t.get('trade_type', 0) == 2)
            sell_vol = sum(t.get('volume', 0) for t in window_trades if t.get('trade_type', 0) == 1)
            total_vol = buy_vol + sell_vol
            net_flow_ratio = (buy_vol - sell_vol) / total_vol if total_vol > 0 else 0.0
            flows.append(net_flow_ratio)
        
        if not flows:
            return 0.5
        
        # 计算一致性（标准差越小，一致性越高）
        std_flow = np.std(flows)
        # 归一化到0-1
        consistency = max(0.0, min(1.0, 1.0 - std_flow * 2))
        
        return consistency
    
    def analyze_risk_control(
        self,
        current_price: float,
        price_data: List[float],
        volatility: float,
        entry_price: Optional[float] = None,
        position_type: str = 'long'  # long/short
    ) -> RiskControl:
        """
        风险控制分析
        
        Args:
            current_price: 当前价格
            price_data: 价格数据列表
            volatility: 波动率
            entry_price: 入场价格（如果有持仓）
            position_type: 持仓类型（long/short）
        
        Returns:
            风险控制分析结果
        """
        if not price_data:
            price_data = [current_price]
        
        # 1. 计算止损/止盈位
        stop_loss, take_profit = self._calculate_stop_loss_take_profit(
            current_price, price_data, volatility, entry_price, position_type
        )
        
        # 2. 计算风险评分
        risk_score = self._calculate_risk_score(volatility, price_data, current_price)
        
        # 3. 异常波动预警
        volatility_warning = volatility > 0.05  # 波动率超过5%预警
        
        # 4. 仓位建议
        position_suggestion, max_position = self._suggest_position(
            risk_score, volatility, current_price, price_data
        )
        
        return RiskControl(
            stop_loss_price=stop_loss,
            take_profit_price=take_profit,
            risk_score=risk_score,
            volatility_warning=volatility_warning,
            position_suggestion=position_suggestion,
            max_position_ratio=max_position
        )
    
    def _calculate_stop_loss_take_profit(
        self,
        current_price: float,
        price_data: List[float],
        volatility: float,
        entry_price: Optional[float],
        position_type: str
    ) -> Tuple[float, float]:
        """
        计算止损/止盈位
        """
        # 基于波动率计算止损/止盈位
        # 止损：当前价格 ± (波动率 * 2)
        # 止盈：当前价格 ± (波动率 * 3)
        
        if position_type == 'long':
            # 做多：止损在下方，止盈在上方
            stop_loss = current_price * (1 - volatility * 2)
            take_profit = current_price * (1 + volatility * 3)
        else:
            # 做空：止损在上方，止盈在下方
            stop_loss = current_price * (1 + volatility * 2)
            take_profit = current_price * (1 - volatility * 3)
        
        # 如果有入场价，基于入场价调整
        if entry_price:
            if position_type == 'long':
                # 做多：止损不低于入场价的-5%
                min_stop_loss = entry_price * 0.95
                stop_loss = max(stop_loss, min_stop_loss)
                # 止盈：至少是入场价的+10%
                min_take_profit = entry_price * 1.10
                take_profit = max(take_profit, min_take_profit)
            else:
                # 做空：止损不高于入场价的+5%
                max_stop_loss = entry_price * 1.05
                stop_loss = min(stop_loss, max_stop_loss)
                # 止盈：至少是入场价的-10%
                max_take_profit = entry_price * 0.90
                take_profit = min(take_profit, max_take_profit)
        
        return stop_loss, take_profit
    
    def _calculate_risk_score(
        self,
        volatility: float,
        price_data: List[float],
        current_price: float
    ) -> float:
        """
        计算风险评分（0-100，越高风险越大）
        """
        # 基于波动率（权重50%）
        volatility_score = min(100, volatility * 1000)  # 波动率5% = 50分
        
        # 基于价格变化幅度（权重30%）
        if len(price_data) > 1:
            price_change = abs(current_price - price_data[0]) / price_data[0]
            change_score = min(100, price_change * 1000)
        else:
            change_score = 0
        
        # 基于价格波动范围（权重20%）
        if len(price_data) > 1:
            price_range = (max(price_data) - min(price_data)) / current_price
            range_score = min(100, price_range * 500)
        else:
            range_score = 0
        
        risk_score = (
            volatility_score * 0.5 +
            change_score * 0.3 +
            range_score * 0.2
        )
        
        return min(100, max(0, risk_score))
    
    def _suggest_position(
        self,
        risk_score: float,
        volatility: float,
        current_price: float,
        price_data: List[float]
    ) -> Tuple[str, float]:
        """
        建议仓位
        
        Returns:
            (仓位建议, 最大仓位比例)
        """
        # 风险评分越高，仓位越小
        if risk_score > 70:
            return 'light', 0.1  # 轻仓，最多10%
        elif risk_score > 50:
            return 'moderate', 0.3  # 中等仓位，最多30%
        else:
            return 'heavy', 0.5  # 重仓，最多50%
    
    def analyze_technical_levels(
        self,
        price_data: List[float],
        volume_data: List[int],
        current_price: float,
        lookback_periods: int = 20
    ) -> TechnicalLevels:
        """
        技术分析关键价位
        
        Args:
            price_data: 价格数据列表
            volume_data: 成交量数据列表
            current_price: 当前价格
            lookback_periods: 回看周期数
        
        Returns:
            技术分析关键价位
        """
        if not price_data or len(price_data) < 5:
            return TechnicalLevels(
                support_levels=[],
                resistance_levels=[],
                current_support_distance=0.0,
                current_resistance_distance=0.0
            )
        
        # 使用最近的数据
        recent_prices = price_data[-lookback_periods:] if len(price_data) >= lookback_periods else price_data
        recent_volumes = volume_data[-lookback_periods:] if len(volume_data) >= lookback_periods else volume_data
        
        # 1. 识别支撑位（价格低点，成交量较大）
        support_levels = self._identify_support_levels(recent_prices, recent_volumes)
        
        # 2. 识别阻力位（价格高点，成交量较大）
        resistance_levels = self._identify_resistance_levels(recent_prices, recent_volumes)
        
        # 3. 计算距离
        support_distance = 0.0
        resistance_distance = 0.0
        
        if support_levels:
            nearest_support = support_levels[0][0]  # 最近的支撑位
            support_distance = (current_price - nearest_support) / current_price * 100
        
        if resistance_levels:
            nearest_resistance = resistance_levels[0][0]  # 最近的阻力位
            resistance_distance = (nearest_resistance - current_price) / current_price * 100
        
        return TechnicalLevels(
            support_levels=support_levels,
            resistance_levels=resistance_levels,
            current_support_distance=support_distance,
            current_resistance_distance=resistance_distance
        )
    
    def _identify_support_levels(
        self,
        prices: List[float],
        volumes: List[int]
    ) -> List[Tuple[float, float]]:
        """
        识别支撑位
        
        Returns:
            [(价格, 强度)]，按强度降序
        """
        if len(prices) < 3:
            return []
        
        # 找出局部低点
        local_lows = []
        for i in range(1, len(prices) - 1):
            if prices[i] < prices[i-1] and prices[i] < prices[i+1]:
                # 是局部低点，计算强度（基于成交量和价格稳定性）
                volume = volumes[i] if i < len(volumes) else 0
                # 强度 = 成交量权重 + 价格稳定性权重
                strength = volume / max(volumes) if volumes else 0.5
                local_lows.append((prices[i], strength))
        
        # 按强度排序
        local_lows.sort(key=lambda x: x[1], reverse=True)
        
        # 合并相近的支撑位
        merged = []
        for price, strength in local_lows:
            if not merged:
                merged.append((price, strength))
            else:
                # 检查是否与已有支撑位相近（容差2%）
                is_close = False
                for existing_price, existing_strength in merged:
                    if abs(price - existing_price) / existing_price <= 0.02:
                        is_close = True
                        # 合并：取价格较低者，强度取较大者
                        if price < existing_price:
                            merged.remove((existing_price, existing_strength))
                            merged.append((price, max(strength, existing_strength)))
                        break
                
                if not is_close:
                    merged.append((price, strength))
        
        return merged[:5]  # 返回前5个最强的支撑位
    
    def _identify_resistance_levels(
        self,
        prices: List[float],
        volumes: List[int]
    ) -> List[Tuple[float, float]]:
        """
        识别阻力位
        
        Returns:
            [(价格, 强度)]，按强度降序
        """
        if len(prices) < 3:
            return []
        
        # 找出局部高点
        local_highs = []
        for i in range(1, len(prices) - 1):
            if prices[i] > prices[i-1] and prices[i] > prices[i+1]:
                # 是局部高点，计算强度
                volume = volumes[i] if i < len(volumes) else 0
                strength = volume / max(volumes) if volumes else 0.5
                local_highs.append((prices[i], strength))
        
        # 按强度排序
        local_highs.sort(key=lambda x: x[1], reverse=True)
        
        # 合并相近的阻力位
        merged = []
        for price, strength in local_highs:
            if not merged:
                merged.append((price, strength))
            else:
                is_close = False
                for existing_price, existing_strength in merged:
                    if abs(price - existing_price) / existing_price <= 0.02:
                        is_close = True
                        if price > existing_price:
                            merged.remove((existing_price, existing_strength))
                            merged.append((price, max(strength, existing_strength)))
                        break
                
                if not is_close:
                    merged.append((price, strength))
        
        return merged[:5]  # 返回前5个最强的阻力位
    
    def comprehensive_decision(
        self,
        base_analysis: Dict[str, Any],
        fund_flow_depth: FundFlowDepth,
        risk_control: RiskControl,
        technical_levels: TechnicalLevels,
        enhanced_metrics: Dict[str, Any]
    ) -> ComprehensiveDecision:
        """
        综合决策
        
        Args:
            base_analysis: 基础分析结果（来自 analyze_stock）
            fund_flow_depth: 资金流向深度分析
            risk_control: 风险控制分析
            technical_levels: 技术分析关键价位
            enhanced_metrics: 增强交易指标
        
        Returns:
            综合决策结果
        """
        # 1. 收集多维度信号
        signals = []
        signal_weights = []
        
        # 大单流向信号（权重30%）
        large_flow = enhanced_metrics.get('large_flow', '平衡')
        if large_flow == '大入':
            signals.append(1.0)
            signal_weights.append(0.30)
        elif large_flow == '偏入':
            signals.append(0.5)
            signal_weights.append(0.30)
        elif large_flow == '大出':
            signals.append(-1.0)
            signal_weights.append(0.30)
        elif large_flow == '偏出':
            signals.append(-0.5)
            signal_weights.append(0.30)
        else:
            signals.append(0.0)
            signal_weights.append(0.30)
        
        # 盘口压力信号（权重25%）
        enhanced_feature = base_analysis.get('enhanced_feature')
        if enhanced_feature:
            pressure_score = enhanced_feature.pressure_score
            signals.append(pressure_score)
            signal_weights.append(0.25)
        else:
            signals.append(0.0)
            signal_weights.append(0.25)
        
        # 价格位置信号（权重15%）
        position_level = enhanced_metrics.get('position_level', '中')
        if position_level == '低':
            signals.append(0.5)  # 低位，买入机会
            signal_weights.append(0.15)
        elif position_level == '高':
            signals.append(-0.5)  # 高位，谨慎
            signal_weights.append(0.15)
        else:
            signals.append(0.0)
            signal_weights.append(0.15)
        
        # 资金流向持续性信号（权重15%）
        if fund_flow_depth.flow_persistence >= 3:
            if fund_flow_depth.flow_persistence_direction == 'in':
                signals.append(0.5)
            elif fund_flow_depth.flow_persistence_direction == 'out':
                signals.append(-0.5)
            else:
                signals.append(0.0)
        else:
            signals.append(0.0)
        signal_weights.append(0.15)
        
        # 技术分析信号（权重15%）
        if technical_levels.current_support_distance < 2.0:  # 接近支撑位
            signals.append(0.3)  # 买入信号
        elif technical_levels.current_resistance_distance < 2.0:  # 接近阻力位
            signals.append(-0.3)  # 卖出信号
        else:
            signals.append(0.0)
        signal_weights.append(0.15)
        
        # 2. 计算综合信号强度
        total_weight = sum(signal_weights)
        if total_weight > 0:
            signal_strength = sum(s * w for s, w in zip(signals, signal_weights)) / total_weight
        else:
            signal_strength = 0.0
        
        # 3. 计算综合置信度
        confidence_factors = []
        
        # 资金流向一致性
        confidence_factors.append(fund_flow_depth.flow_consistency_score * 0.3)
        
        # 大单拆单检测（如果检测到，置信度降低）
        if fund_flow_depth.split_order_detected:
            confidence_factors.append(0.3 * (1 - fund_flow_depth.split_order_confidence))
        else:
            confidence_factors.append(0.3)
        
        # 风险评分（风险越高，置信度越低）
        risk_factor = 1.0 - (risk_control.risk_score / 100) * 0.2
        confidence_factors.append(risk_factor * 0.2)
        
        # 信号一致性（信号越一致，置信度越高）
        signal_consistency = 1.0 - np.std(signals) if len(signals) > 1 else 0.5
        confidence_factors.append(signal_consistency * 0.2)
        
        confidence = sum(confidence_factors)
        confidence = max(0.0, min(1.0, confidence))
        
        # 4. 生成操作建议
        if signal_strength > 0.3 and confidence > 0.6:
            action = 'buy'
            action_reason = "综合信号显示买入机会，多个指标支持上涨"
        elif signal_strength < -0.3 and confidence > 0.6:
            action = 'sell'
            action_reason = "综合信号显示卖出信号，多个指标支持下跌"
        else:
            action = 'hold'
            action_reason = "信号不够明确，建议观望"
        
        # 5. 风险提示
        risk_warnings = []
        if risk_control.risk_score > 70:
            risk_warnings.append(f"风险评分较高({risk_control.risk_score:.1f})，建议轻仓操作")
        if risk_control.volatility_warning:
            risk_warnings.append("检测到异常波动，请注意风险")
        if fund_flow_depth.abnormal_flow_detected:
            risk_warnings.append(f"检测到异常资金流向({fund_flow_depth.abnormal_flow_type})")
        
        risk_warning = "; ".join(risk_warnings) if risk_warnings else "风险可控"
        
        # 6. 关键因素
        key_factors = []
        if large_flow in ['大入', '偏入']:
            key_factors.append(f"大单流向：{large_flow}")
        if enhanced_feature and abs(enhanced_feature.pressure_score) > 0.3:
            key_factors.append(f"盘口压力：{'买盘压力大' if enhanced_feature.pressure_score > 0 else '卖盘压力大'}")
        if position_level == '低':
            key_factors.append("价格位置：低位，买入机会")
        if fund_flow_depth.flow_persistence >= 3:
            key_factors.append(f"资金流向持续性：{fund_flow_depth.flow_persistence}分钟{fund_flow_depth.flow_persistence_direction}")
        
        return ComprehensiveDecision(
            signal_strength=signal_strength,
            confidence=confidence,
            action=action,
            action_reason=action_reason,
            risk_warning=risk_warning,
            key_factors=key_factors
        )


def analyze_stock_enhanced(
    trading_data: List[Dict],
    price_df: pd.DataFrame,
    fund_flow_df: pd.DataFrame,
    pre_price: float,
    stock_code: Optional[str] = None,
    history_manager: Optional[Any] = None,
    lookback_seconds: int = 300
) -> Dict[str, Any]:
    """
    增强版股票分析（整合所有分析模块）
    
    Returns:
        包含所有分析结果的字典
    """
    analyzer = EnhancedTraderAnalyzer(lookback_seconds=lookback_seconds)
    
    # 1. 基础分析
    base_analysis = analyze_stock(
        trading_data=trading_data,
        price_df=price_df,
        fund_flow_df=fund_flow_df,
        pre_price=pre_price,
        stock_code=stock_code,
        history_manager=history_manager,
        lookback_seconds=lookback_seconds
    )
    
    if 'error' in base_analysis:
        return base_analysis
    
    # 2. 资金流向深度分析
    fund_flow_depth = analyzer.analyze_fund_flow_depth(
        trading_data=trading_data,
        fund_flow_df=fund_flow_df
    )
    
    # 3. 风险控制分析
    current_price = base_analysis['current_price']
    prices = [t.get('price', 0) for t in trading_data if t.get('price', 0) > 0]
    volumes = [t.get('volume', 0) for t in trading_data if t.get('volume', 0) > 0]
    
    # 计算波动率
    if len(prices) > 1:
        returns = np.diff(prices) / prices[:-1]
        volatility = np.std(returns) if len(returns) > 0 else 0.0
    else:
        volatility = 0.0
    
    risk_control = analyzer.analyze_risk_control(
        current_price=current_price,
        price_data=prices,
        volatility=volatility
    )
    
    # 4. 技术分析关键价位
    technical_levels = analyzer.analyze_technical_levels(
        price_data=prices,
        volume_data=volumes,
        current_price=current_price
    )
    
    # 5. 增强交易指标（从基础分析中提取）
    enhanced_metrics = base_analysis.get('enhanced_metrics', {})
    
    # 6. 综合决策
    comprehensive_decision = analyzer.comprehensive_decision(
        base_analysis=base_analysis,
        fund_flow_depth=fund_flow_depth,
        risk_control=risk_control,
        technical_levels=technical_levels,
        enhanced_metrics=enhanced_metrics
    )
    
    # 7. 整合结果
    return {
        **base_analysis,
        'fund_flow_depth': fund_flow_depth,
        'risk_control': risk_control,
        'technical_levels': technical_levels,
        'comprehensive_decision': comprehensive_decision
    }

