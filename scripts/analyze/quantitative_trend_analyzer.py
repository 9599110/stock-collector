#!/usr/bin/env python3
"""
量化趋势分析模块 - 通用分析引擎
提供股票量化趋势分析的核心功能，支持并发调用

作为资深股票交易经理，基于以下核心理论：
1. 五档盘口反映即时买卖压力
2. 资金流向是价格走势的先行指标
3. 秒成交数据揭示微观交易行为
4. 多维度数据融合提高预测准确性
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from dataclasses import dataclass, field
from collections import deque

import pandas as pd
import numpy as np

from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from scripts.predict.stock_trend_predictor import StockTrendPredictor, MarketFeature, PredictionResult


@dataclass
class PredictionRecord:
    """预测记录"""
    timestamp: datetime
    stock_code: str
    current_price: float
    predicted_price_1min: float
    predicted_price_3min: float
    predicted_price_5min: float
    actual_price_1min: Optional[float] = None
    actual_price_3min: Optional[float] = None
    actual_price_5min: Optional[float] = None
    error_1min: Optional[float] = None
    error_3min: Optional[float] = None
    error_5min: Optional[float] = None
    error_pct_1min: Optional[float] = None
    error_pct_3min: Optional[float] = None
    error_pct_5min: Optional[float] = None


@dataclass
class PredictionCorrection:
    """预测校正参数"""
    correction_factor_1min: float = 1.0
    correction_factor_3min: float = 1.0
    correction_factor_5min: float = 1.0
    avg_error_1min: float = 0.0
    avg_error_3min: float = 0.0
    avg_error_5min: float = 0.0
    recent_errors_1min: deque = field(default_factory=lambda: deque(maxlen=10))
    recent_errors_3min: deque = field(default_factory=lambda: deque(maxlen=10))
    recent_errors_5min: deque = field(default_factory=lambda: deque(maxlen=10))
    correction_confidence: float = 0.5


@dataclass
class PeriodFeature:
    """周期特征（1分钟、5分钟、10分钟）"""
    price_change_pct: float
    volume: int
    net_flow: int
    net_flow_ratio: float
    price_volatility: float
    trend_direction: str


@dataclass
class QuantitativeTrace:
    """量化进出痕迹"""
    large_order_count: int
    large_order_volume: int
    large_order_ratio: float
    consecutive_large_orders: int
    abnormal_volume_count: int
    regular_pattern_score: float
    price_impact_score: float
    operation_zone: str
    zone_confidence: float
    price_range: tuple
    volume_concentration: float
    next_action: str
    next_action_confidence: float
    expected_price_range: tuple


@dataclass
class EnhancedMarketFeature:
    """增强的市场特征向量 - 整合五档、资金流、秒成交数据"""
    base_feature: MarketFeature
    period_1min: PeriodFeature
    period_5min: PeriodFeature
    period_10min: PeriodFeature
    bid_pressure: float
    ask_pressure: float
    bid_ask_ratio: float
    bid_ask_spread: float
    bid_ask_spread_pct: float
    order_imbalance: float
    depth_imbalance: float
    main_force_net_ratio: float
    super_large_net_ratio: float
    large_net_ratio: float
    medium_net_ratio: float
    small_net_ratio: float
    main_force_strength: float
    market_sentiment: float
    pressure_score: float
    liquidity_score: float
    momentum_score: float
    quantitative_trace: Optional[QuantitativeTrace] = None


class PredictionHistoryManager:
    """预测历史管理器 - 用于自适应校正"""

    def __init__(self, max_records: int = 100):
        self.max_records = max_records
        self.history: Dict[str, deque] = {}
        self.corrections: Dict[str, PredictionCorrection] = {}

    def save_prediction(
            self,
            stock_code: str,
            current_price: float,
            predicted_price_1min: float,
            predicted_price_3min: float,
            predicted_price_5min: float
    ) -> PredictionRecord:
        """保存预测记录"""
        if stock_code not in self.history:
            self.history[stock_code] = deque(maxlen=self.max_records)
            self.corrections[stock_code] = PredictionCorrection()

        record = PredictionRecord(
            timestamp=datetime.now(),
            stock_code=stock_code,
            current_price=current_price,
            predicted_price_1min=predicted_price_1min,
            predicted_price_3min=predicted_price_3min,
            predicted_price_5min=predicted_price_5min
        )

        self.history[stock_code].append(record)
        return record

    def update_actual_price(
            self,
            stock_code: str,
            minutes: int,
            actual_price: float
    ):
        """更新实际价格并计算误差"""
        if stock_code not in self.history:
            return

        now = datetime.now()
        target_time = now - timedelta(minutes=minutes)

        best_record = None
        min_time_diff = float('inf')

        for record in self.history[stock_code]:
            time_diff = abs((record.timestamp - target_time).total_seconds())
            if time_diff < min_time_diff and time_diff < minutes * 60 + 30:
                min_time_diff = time_diff
                best_record = record

        if not best_record:
            return

        if minutes == 1:
            if best_record.actual_price_1min is None:
                best_record.actual_price_1min = actual_price
                best_record.error_1min = actual_price - best_record.predicted_price_1min
                best_record.error_pct_1min = best_record.error_1min / best_record.predicted_price_1min if best_record.predicted_price_1min > 0 else 0.0
                self._update_correction(stock_code, 1, best_record.error_pct_1min)
        elif minutes == 3:
            if best_record.actual_price_3min is None:
                best_record.actual_price_3min = actual_price
                best_record.error_3min = actual_price - best_record.predicted_price_3min
                best_record.error_pct_3min = best_record.error_3min / best_record.predicted_price_3min if best_record.predicted_price_3min > 0 else 0.0
                self._update_correction(stock_code, 3, best_record.error_pct_3min)
        elif minutes == 5:
            if best_record.actual_price_5min is None:
                best_record.actual_price_5min = actual_price
                best_record.error_5min = actual_price - best_record.predicted_price_5min
                best_record.error_pct_5min = best_record.error_5min / best_record.predicted_price_5min if best_record.predicted_price_5min > 0 else 0.0
                self._update_correction(stock_code, 5, best_record.error_pct_5min)

    def _update_correction(self, stock_code: str, minutes: int, error_pct: float):
        """更新校正参数"""
        if stock_code not in self.corrections:
            self.corrections[stock_code] = PredictionCorrection()

        correction = self.corrections[stock_code]

        if minutes == 1:
            correction.recent_errors_1min.append(error_pct)
            if correction.recent_errors_1min:
                correction.avg_error_1min = np.mean(correction.recent_errors_1min)
                correction.correction_factor_1min = 1.0 + correction.avg_error_1min * 0.5
        elif minutes == 3:
            correction.recent_errors_3min.append(error_pct)
            if correction.recent_errors_3min:
                correction.avg_error_3min = np.mean(correction.recent_errors_3min)
                correction.correction_factor_3min = 1.0 + correction.avg_error_3min * 0.5
        elif minutes == 5:
            correction.recent_errors_5min.append(error_pct)
            if correction.recent_errors_5min:
                correction.avg_error_5min = np.mean(correction.recent_errors_5min)
                correction.correction_factor_5min = 1.0 + correction.avg_error_5min * 0.5

        total_samples = (
                len(correction.recent_errors_1min) +
                len(correction.recent_errors_3min) +
                len(correction.recent_errors_5min)
        )
        correction.correction_confidence = min(0.95, 0.3 + total_samples * 0.05)

    def get_correction(self, stock_code: str) -> PredictionCorrection:
        """获取校正参数"""
        if stock_code not in self.corrections:
            return PredictionCorrection()
        return self.corrections[stock_code]

    def apply_correction(
            self,
            stock_code: str,
            predicted_price_1min: float,
            predicted_price_3min: float,
            predicted_price_5min: float
    ) -> tuple[float, float, float]:
        """应用校正到预测价格"""
        correction = self.get_correction(stock_code)
        confidence = correction.correction_confidence

        corrected_1min = predicted_price_1min * (
                1.0 + (correction.correction_factor_1min - 1.0) * confidence
        )
        corrected_3min = predicted_price_3min * (
                1.0 + (correction.correction_factor_3min - 1.0) * confidence
        )
        corrected_5min = predicted_price_5min * (
                1.0 + (correction.correction_factor_5min - 1.0) * confidence
        )

        return corrected_1min, corrected_3min, corrected_5min


# 由于文件太大，我将继续在下一个工具调用中完成 QuantitativeTrendAnalyzer 类的创建
# 这里先创建文件框架



class QuantitativeTrendAnalyzer:
    """量化趋势分析器 - 整合多维度数据
    
    作为天才操盘手的核心预测引擎，通过多维度数据融合和量化痕迹识别，
    实现高准确率的短期价格预测。
    """
    
    # ========== 配置常量（可调优参数）==========
    # 预测调整权重配置
    SENTIMENT_ADJUSTMENT_FACTOR = 0.025  # 市场情绪调整因子（±2.5%）
    PRESSURE_ADJUSTMENT_FACTOR = 0.012  # 盘口压力调整因子（±1.2%）
    MOMENTUM_ADJUSTMENT_FACTOR = 0.018  # 动量调整因子（±1.8%）
    
    # 多周期权重配置（更长时间周期权重更高，减少短期噪音）
    PERIOD_WEIGHT_1MIN = 0.20  # 1分钟权重
    PERIOD_WEIGHT_5MIN = 0.35  # 5分钟权重
    PERIOD_WEIGHT_10MIN = 0.45  # 10分钟权重（最高）
    
    # 量化痕迹权重配置（量化单是最可靠的信号）
    QUANTITATIVE_TRACE_MIN_CONFIDENCE = 0.25  # 最小置信度阈值（降低以提高灵敏度）
    QUANTITATIVE_TRACE_WEIGHT = 0.70  # 量化痕迹在预测中的权重（进一步提高）
    BASE_FEATURE_WEIGHT = 0.30  # 基础特征权重
    
    # 预测调整权重配置（动态调整）
    SHORT_TERM_PRESSURE_WEIGHT = 0.55  # 短期（1分钟）压力权重
    SHORT_TERM_MOMENTUM_WEIGHT = 0.45  # 短期（1分钟）动量权重
    MID_TERM_SENTIMENT_WEIGHT = 1.6  # 中期（3分钟）情绪权重
    LONG_TERM_SENTIMENT_WEIGHT = 2.2  # 长期（5分钟）情绪权重
    
    # 数据质量优化配置
    OUTLIER_THRESHOLD = 3.0  # 异常值阈值（标准差倍数）
    SMOOTHING_WINDOW = 5  # 数据平滑窗口（秒）
    
    # 信号验证配置
    MIN_SIGNAL_COUNT = 3  # 确定趋势方向所需的最少信号数
    SIGNAL_CONSISTENCY_THRESHOLD = 0.7  # 信号一致性阈值
    
    # 操作区间趋势系数（基于实战经验优化）
    ZONE_COEFFICIENT_ACCUMULATION = 1.006  # 建仓：+0.6%（小幅上涨）
    ZONE_COEFFICIENT_LIFTING = 1.018  # 拉升：+1.8%（明显上涨）
    ZONE_COEFFICIENT_DISTRIBUTION = 0.982  # 出货：-1.8%（明显下跌）
    ZONE_COEFFICIENT_WASH_TRADING = 1.003  # 洗盘：+0.3%（小幅波动）
    ZONE_COEFFICIENT_CONSOLIDATION = 1.0  # 整理：0%（横盘）
    
    # 下一步动作趋势系数
    ACTION_COEFFICIENT_LIFTING = 1.012  # 拉升动作：+1.2%
    ACTION_COEFFICIENT_ACCUMULATION = 1.006  # 建仓动作：+0.6%
    ACTION_COEFFICIENT_DISTRIBUTION = 0.988  # 出货动作：-1.2%
    
    # 量化单识别阈值
    LARGE_ORDER_THRESHOLD = 100  # 大单阈值（手）
    SIMILAR_ORDER_TOLERANCE_PCT = 0.05  # 相近单容差百分比
    SIMILAR_ORDER_TOLERANCE_ABS = 2.0  # 相近单容差绝对值（手）

    def __init__(self, lookback_seconds: int = 300, history_manager: Optional[PredictionHistoryManager] = None):
        """
        初始化分析器
        
        Args:
            lookback_seconds: 回看时间窗口（秒）
            history_manager: 预测历史管理器（用于自适应校正）
        """
        self.lookback_seconds = lookback_seconds
        self.base_predictor = StockTrendPredictor(lookback_seconds=lookback_seconds)
        self.history_manager = history_manager

    def extract_five_level_features(self, price_df: pd.DataFrame) -> Dict[str, float]:
        """从五档价格数据中提取特征"""
        if price_df.empty:
            return {
                'bid_pressure': 0.0,
                'ask_pressure': 0.0,
                'bid_ask_ratio': 1.0,
                'bid_ask_spread': 0.0,
                'bid_ask_spread_pct': 0.0,
                'order_imbalance': 0.0,
                'depth_imbalance': 0.0,
            }

        row = price_df.iloc[0]

        def safe_get(key: str, default: float = 0.0) -> float:
            val = row.get(key, default)
            if pd.isna(val):
                return default
            return float(val)

        # 获取五档数据
        bid1_price = safe_get('买一价')
        bid1_volume = safe_get('买一量')
        bid2_price = safe_get('买二价')
        bid2_volume = safe_get('买二量')
        bid3_price = safe_get('买三价')
        bid3_volume = safe_get('买三量')
        bid4_price = safe_get('买四价')
        bid4_volume = safe_get('买四量')
        bid5_price = safe_get('买五价')
        bid5_volume = safe_get('买五量')

        ask1_price = safe_get('卖一价')
        ask1_volume = safe_get('卖一量')
        ask2_price = safe_get('卖二价')
        ask2_volume = safe_get('卖二量')
        ask3_price = safe_get('卖三价')
        ask3_volume = safe_get('卖三量')
        ask4_price = safe_get('卖四价')
        ask4_volume = safe_get('卖四量')
        ask5_price = safe_get('卖五价')
        ask5_volume = safe_get('卖五量')

        current_price = safe_get('最新价', bid1_price if bid1_price > 0 else ask1_price)

        # 计算买盘总量和卖盘总量
        total_bid_volume = bid1_volume + bid2_volume + bid3_volume + bid4_volume + bid5_volume
        total_ask_volume = ask1_volume + ask2_volume + ask3_volume + ask4_volume + ask5_volume

        # 计算前3档总量（更关注即时压力）
        top3_bid_volume = bid1_volume + bid2_volume + bid3_volume
        top3_ask_volume = ask1_volume + ask2_volume + ask3_volume

        # 买盘压力（买盘总量/卖盘总量）
        bid_pressure = total_bid_volume / total_ask_volume if total_ask_volume > 0 else 1.0

        # 卖盘压力（卖盘总量/买盘总量）
        ask_pressure = total_ask_volume / total_bid_volume if total_bid_volume > 0 else 1.0

        # 买卖盘比例
        bid_ask_ratio = total_bid_volume / total_ask_volume if total_ask_volume > 0 else 1.0

        # 买卖价差
        if ask1_price > 0 and bid1_price > 0:
            bid_ask_spread = ask1_price - bid1_price
            bid_ask_spread_pct = bid_ask_spread / current_price if current_price > 0 else 0.0
        else:
            bid_ask_spread = 0.0
            bid_ask_spread_pct = 0.0

        # 订单不平衡度
        total_volume = total_bid_volume + total_ask_volume
        order_imbalance = (total_bid_volume - total_ask_volume) / total_volume if total_volume > 0 else 0.0

        # 深度不平衡度（前3档）
        top3_total = top3_bid_volume + top3_ask_volume
        depth_imbalance = (top3_bid_volume - top3_ask_volume) / top3_total if top3_total > 0 else 0.0

        return {
            'bid_pressure': bid_pressure,
            'ask_pressure': ask_pressure,
            'bid_ask_ratio': bid_ask_ratio,
            'bid_ask_spread': bid_ask_spread,
            'bid_ask_spread_pct': bid_ask_spread_pct,
            'order_imbalance': order_imbalance,
            'depth_imbalance': depth_imbalance,
        }

    def extract_fund_flow_features(self, fund_flow_df: pd.DataFrame) -> Dict[str, float]:
        """从资金流数据中提取特征"""
        if fund_flow_df.empty:
            return {
                'main_force_net_ratio': 0.0,
                'super_large_net_ratio': 0.0,
                'large_net_ratio': 0.0,
                'medium_net_ratio': 0.0,
                'small_net_ratio': 0.0,
                'main_force_strength': 0.0,
            }

        row = fund_flow_df.iloc[0]

        def safe_get(key: str, default: float = 0.0) -> float:
            val = row.get(key, default)
            if pd.isna(val):
                return default
            return float(val)

        total_trade = safe_get('总成交', 1.0)

        # 主力净流入比例
        main_force_net = safe_get('主力净比', 0.0) / 100.0  # 转换为小数

        # 超大单净流入比例
        super_large_net = safe_get('超大单净比', 0.0) / 100.0

        # 大单净流入比例
        large_net = safe_get('大单净比', 0.0) / 100.0

        # 中单净流入比例
        medium_net = safe_get('中单净比', 0.0) / 100.0

        # 小单净流入比例
        small_net = safe_get('小单净比', 0.0) / 100.0

        # 主力强度（主力净流入/总成交）
        main_force_inflow = safe_get('主力流入', 0.0)
        main_force_strength = main_force_inflow / total_trade if total_trade > 0 else 0.0

        return {
            'main_force_net_ratio': main_force_net,
            'super_large_net_ratio': super_large_net,
            'large_net_ratio': large_net,
            'medium_net_ratio': medium_net,
            'small_net_ratio': small_net,
            'main_force_strength': main_force_strength,
        }

    def aggregate_period_data(self, trading_data: List[Dict], minutes: int) -> PeriodFeature:
        """聚合指定分钟数的交易数据
        
        Args:
            trading_data: 秒成交数据列表
            minutes: 聚合的分钟数（1、5、10）
        
        Returns:
            周期特征
        """
        if not trading_data:
            return PeriodFeature(
                price_change_pct=0.0,
                volume=0,
                net_flow=0,
                net_flow_ratio=0.0,
                price_volatility=0.0,
                trend_direction='sideways'
            )

        # 获取最近N分钟的数据
        seconds = minutes * 60
        current_time_str = trading_data[-1]['time']

        # 解析当前时间
        try:
            current_time = datetime.strptime(current_time_str, '%H:%M:%S')
            current_seconds = current_time.hour * 3600 + current_time.minute * 60 + current_time.second

            period_data = []
            for item in trading_data:
                try:
                    item_time = datetime.strptime(item['time'], '%H:%M:%S')
                    item_seconds = item_time.hour * 3600 + item_time.minute * 60 + item_time.second
                    # 处理跨天情况
                    time_diff = current_seconds - item_seconds
                    if time_diff < 0:
                        time_diff += 24 * 3600  # 跨天情况
                    if time_diff <= seconds:
                        period_data.append(item)
                except Exception:
                    continue
        except Exception:
            # 如果时间解析失败，使用最后N条数据（假设每秒一条）
            period_data = trading_data[-seconds:] if len(trading_data) >= seconds else trading_data

        if not period_data:
            return PeriodFeature(
                price_change_pct=0.0,
                volume=0,
                net_flow=0,
                net_flow_ratio=0.0,
                price_volatility=0.0,
                trend_direction='sideways'
            )

        # 计算周期特征
        prices = [d['price'] for d in period_data]
        volumes = [d['volume'] for d in period_data]
        buy_volumes = [d['volume'] for d in period_data if d.get('trade_type') == 2]
        sell_volumes = [d['volume'] for d in period_data if d.get('trade_type') == 1]

        start_price = prices[0] if prices else 0
        end_price = prices[-1] if prices else 0
        price_change_pct = (end_price - start_price) / start_price if start_price > 0 else 0.0

        total_volume = sum(volumes)
        total_buy = sum(buy_volumes)
        total_sell = sum(sell_volumes)
        net_flow = total_buy - total_sell
        net_flow_ratio = net_flow / total_volume if total_volume > 0 else 0.0

        price_volatility = np.std(prices) / np.mean(prices) if len(prices) > 1 and np.mean(prices) > 0 else 0.0

        # 判断趋势方向
        if price_change_pct > 0.002:  # 上涨超过0.2%
            trend_direction = 'up'
        elif price_change_pct < -0.002:  # 下跌超过0.2%
            trend_direction = 'down'
        else:
            trend_direction = 'sideways'

        return PeriodFeature(
            price_change_pct=price_change_pct,
            volume=total_volume,
            net_flow=net_flow,
            net_flow_ratio=net_flow_ratio,
            price_volatility=price_volatility,
            trend_direction=trend_direction
        )

    def extract_enhanced_features(
            self,
            trading_data: List[Dict],
            price_df: pd.DataFrame,
            fund_flow_df: pd.DataFrame,
            pre_price: float,
            current_time: Optional[str] = None
    ) -> EnhancedMarketFeature:
        """提取增强的市场特征"""
        # 1. 提取基础特征（来自秒成交数据）
        base_feature = self.base_predictor.extract_features(trading_data, pre_price, current_time)

        # 2. 聚合多周期数据（新增）
        period_1min = self.aggregate_period_data(trading_data, minutes=1)
        period_5min = self.aggregate_period_data(trading_data, minutes=5)
        period_10min = self.aggregate_period_data(trading_data, minutes=10)

        # 3. 提取五档盘口特征
        five_level_features = self.extract_five_level_features(price_df)

        # 4. 提取资金流特征
        fund_flow_features = self.extract_fund_flow_features(fund_flow_df)

        # 5. 分析量化进出痕迹（新增）
        quantitative_trace = self.analyze_quantitative_trace(
            trading_data, pre_price, period_1min, period_5min, period_10min
        )

        # 6. 计算综合特征（使用多周期数据）
        # 市场情绪（综合评分）
        market_sentiment = self._calculate_market_sentiment(
            base_feature, five_level_features, fund_flow_features,
            period_1min, period_5min, period_10min
        )

        # 压力评分
        pressure_score = self._calculate_pressure_score(five_level_features)

        # 流动性评分
        liquidity_score = self._calculate_liquidity_score(five_level_features, base_feature)

        # 动量评分（使用多周期数据）
        momentum_score = self._calculate_momentum_score(
            base_feature, five_level_features, fund_flow_features,
            period_1min, period_5min, period_10min
        )

        return EnhancedMarketFeature(
            base_feature=base_feature,
            period_1min=period_1min,
            period_5min=period_5min,
            period_10min=period_10min,
            bid_pressure=five_level_features['bid_pressure'],
            ask_pressure=five_level_features['ask_pressure'],
            bid_ask_ratio=five_level_features['bid_ask_ratio'],
            bid_ask_spread=five_level_features['bid_ask_spread'],
            bid_ask_spread_pct=five_level_features['bid_ask_spread_pct'],
            order_imbalance=five_level_features['order_imbalance'],
            depth_imbalance=five_level_features['depth_imbalance'],
            main_force_net_ratio=fund_flow_features['main_force_net_ratio'],
            super_large_net_ratio=fund_flow_features['super_large_net_ratio'],
            large_net_ratio=fund_flow_features['large_net_ratio'],
            medium_net_ratio=fund_flow_features['medium_net_ratio'],
            small_net_ratio=fund_flow_features['small_net_ratio'],
            main_force_strength=fund_flow_features['main_force_strength'],
            quantitative_trace=quantitative_trace,
            market_sentiment=market_sentiment,
            pressure_score=pressure_score,
            liquidity_score=liquidity_score,
            momentum_score=momentum_score,
        )

    def _calculate_market_sentiment(
            self,
            base_feature: MarketFeature,
            five_level_features: Dict[str, float],
            fund_flow_features: Dict[str, float],
            period_1min: PeriodFeature,
            period_5min: PeriodFeature,
            period_10min: PeriodFeature
    ) -> float:
        """计算市场情绪（0-1，越高越乐观）- 多周期综合版"""
        score = 0.5  # 基础分

        # 多周期资金流向（权重40%，更长时间周期权重更高）
        # 使用配置常量，10分钟权重最高，减少短期噪音影响
        multi_period_flow = (
                period_10min.net_flow_ratio * self.PERIOD_WEIGHT_10MIN +
                period_5min.net_flow_ratio * self.PERIOD_WEIGHT_5MIN +
                period_1min.net_flow_ratio * self.PERIOD_WEIGHT_1MIN
        )
        score += multi_period_flow * 0.40

        # 主力资金权重 30%（超大单和大单加权）
        main_force = fund_flow_features['main_force_net_ratio']
        super_large = fund_flow_features['super_large_net_ratio']
        large = fund_flow_features['large_net_ratio']
        # 超大单权重更高
        weighted_main_force = main_force * 0.5 + super_large * 0.3 + large * 0.2
        score += weighted_main_force * 0.30

        # 盘口压力权重 20%（深度不平衡更重要）
        order_imbalance = five_level_features['order_imbalance']
        depth_imbalance = five_level_features['depth_imbalance']
        # 深度不平衡权重更高（前3档更能反映真实意图）
        weighted_pressure = order_imbalance * 0.4 + depth_imbalance * 0.6
        score += weighted_pressure * 0.20

        # 多周期价格趋势（权重10%，更长时间周期权重更高）
        # 使用配置常量，10分钟权重最高，减少短期波动影响
        multi_period_trend = (
                period_10min.price_change_pct * self.PERIOD_WEIGHT_10MIN +
                period_5min.price_change_pct * self.PERIOD_WEIGHT_5MIN +
                period_1min.price_change_pct * self.PERIOD_WEIGHT_1MIN
        ) * 10  # 放大到合理范围
        score += np.clip(multi_period_trend, -0.10, 0.10)

        return np.clip(score, 0.0, 1.0)

    def _calculate_pressure_score(self, five_level_features: Dict[str, float]) -> float:
        """计算压力评分（-1到1，正数表示买盘压力大）- 优化版"""
        order_imbalance = five_level_features['order_imbalance']
        depth_imbalance = five_level_features['depth_imbalance']
        bid_ask_ratio = five_level_features['bid_ask_ratio']

        # 优化：深度不平衡权重更高（前3档更能反映真实意图）
        # 同时考虑买卖盘比例（非线性）
        depth_weight = 0.5
        order_weight = 0.3
        ratio_weight = 0.2

        # 买卖盘比例转换为不平衡度（log变换，更敏感）
        if bid_ask_ratio > 1:
            ratio_imbalance = min(1.0, (bid_ask_ratio - 1) * 2)  # 买盘多
        else:
            ratio_imbalance = max(-1.0, -(1 / bid_ask_ratio - 1) * 2)  # 卖盘多

        score = (
                depth_imbalance * depth_weight +
                order_imbalance * order_weight +
                ratio_imbalance * ratio_weight
        )
        return np.clip(score, -1.0, 1.0)

    def _calculate_liquidity_score(
            self,
            five_level_features: Dict[str, float],
            base_feature: MarketFeature
    ) -> float:
        """计算流动性评分（0-1，越高流动性越好）"""
        # 基于买卖价差和成交量
        spread_pct = abs(five_level_features['bid_ask_spread_pct'])
        volume_ratio = base_feature.volume_ratio

        # 价差越小，流动性越好
        spread_score = max(0, 1.0 - spread_pct * 100)  # 价差0.1%以内得高分

        # 成交量越大，流动性越好
        volume_score = min(1.0, volume_ratio / 2.0)  # 成交量2倍以上得高分

        return (spread_score * 0.6 + volume_score * 0.4)

    def _calculate_momentum_score(
            self,
            base_feature: MarketFeature,
            five_level_features: Dict[str, float],
            fund_flow_features: Dict[str, float],
            period_1min: PeriodFeature,
            period_5min: PeriodFeature,
            period_10min: PeriodFeature
    ) -> float:
        """计算动量评分（-1到1，正数表示上涨动量）- 多周期综合版"""
        # 多周期价格动量（权重40%，更长时间周期权重更高）
        # 使用配置常量，10分钟权重最高，减少短期噪音
        multi_period_price_momentum = (
                period_10min.price_change_pct * self.PERIOD_WEIGHT_10MIN +
                period_5min.price_change_pct * self.PERIOD_WEIGHT_5MIN +
                period_1min.price_change_pct * self.PERIOD_WEIGHT_1MIN
        ) * 20  # 放大到合理范围

        # 考虑波动率调整（使用10分钟波动率，更稳定）
        # 高波动率时降低动量权重，避免误判
        volatility_adjust = 1.0 / (1.0 + period_10min.price_volatility * 2)
        multi_period_price_momentum *= volatility_adjust

        # 多周期资金流动量（权重30%，更长时间周期权重更高）
        # 使用配置常量，确保权重一致性
        multi_period_flow_momentum = (
                period_10min.net_flow_ratio * self.PERIOD_WEIGHT_10MIN +
                period_5min.net_flow_ratio * self.PERIOD_WEIGHT_5MIN +
                period_1min.net_flow_ratio * self.PERIOD_WEIGHT_1MIN
        ) * 10

        # 结合资金流向一致性，一致性越高，动量越强
        flow_consistency = base_feature.flow_consistency
        multi_period_flow_momentum *= (0.7 + flow_consistency * 0.3)

        # 盘口动量权重 20%（深度不平衡更重要）
        order_momentum = five_level_features['depth_imbalance']  # 使用深度不平衡

        # 主力资金动量权重 10%（超大单权重更高）
        main_force = fund_flow_features['main_force_net_ratio']
        super_large = fund_flow_features['super_large_net_ratio']
        # 超大单权重更高
        weighted_main = main_force * 0.6 + super_large * 0.4

        score = (
                multi_period_price_momentum * 0.40 +
                multi_period_flow_momentum * 0.30 +
                order_momentum * 0.20 +
                weighted_main * 0.10
        )

        return np.clip(score, -1.0, 1.0)

    def analyze_quantitative_trace(
            self,
            trading_data: List[Dict],
            pre_price: float,
            period_1min: PeriodFeature,
            period_5min: PeriodFeature,
            period_10min: PeriodFeature
    ) -> QuantitativeTrace:
        """分析量化进出痕迹
        
        识别大单、异常交易、规律性交易等量化特征，
        分析操作区间，预测下一步动作
        """
        if not trading_data:
            return QuantitativeTrace(
                large_order_count=0,
                large_order_volume=0,
                large_order_ratio=0.0,
                consecutive_large_orders=0,
                abnormal_volume_count=0,
                regular_pattern_score=0.0,
                price_impact_score=0.0,
                operation_zone='consolidation',
                zone_confidence=0.0,
                price_range=(0.0, 0.0),
                volume_concentration=0.0,
                next_action='consolidate',
                next_action_confidence=0.0,
                expected_price_range=(0.0, 0.0)
            )

        # 1. 识别量化痕迹：大单、相近挂单、相同挂单
        volumes = [d.get('volume', 0) for d in trading_data]
        
        # 1.1 识别大单（使用配置常量）
        large_orders = [d for d in trading_data if d.get('volume', 0) >= self.LARGE_ORDER_THRESHOLD]
        large_order_count = len(large_orders)
        large_order_volume = sum(d.get('volume', 0) for d in large_orders)
        total_volume = sum(volumes) if volumes else 1
        large_order_ratio = large_order_volume / total_volume if total_volume > 0 else 0.0

        # 1.2 识别相近挂单（允许±5%或±2手的误差）
        similar_order_groups = {}  # {base_volume: [indices]}
        similar_order_count = 0
        similar_order_volume = 0
        
        for i, d in enumerate(trading_data):
            vol = d.get('volume', 0)
            if vol == 0:
                continue
            
            # 查找是否与已有组相近（使用配置常量）
            matched = False
            for base_vol in similar_order_groups.keys():
                # 允许±5%或±2手的误差（使用配置常量）
                tolerance = max(base_vol * self.SIMILAR_ORDER_TOLERANCE_PCT, self.SIMILAR_ORDER_TOLERANCE_ABS)
                if abs(vol - base_vol) <= tolerance:
                    similar_order_groups[base_vol].append(i)
                    matched = True
                    break
            
            # 如果没有匹配，创建新组（但只记录有意义的组，至少2笔相近单）
            if not matched:
                # 检查是否有其他单与这个单相近
                for j, d2 in enumerate(trading_data):
                    if i == j:
                        continue
                    vol2 = d2.get('volume', 0)
                    if vol2 == 0:
                        continue
                    tolerance = max(vol * self.SIMILAR_ORDER_TOLERANCE_PCT, self.SIMILAR_ORDER_TOLERANCE_ABS)
                    if abs(vol2 - vol) <= tolerance:
                        # 找到相近的单，创建组
                        base_vol = min(vol, vol2)  # 使用较小的作为基准
                        if base_vol not in similar_order_groups:
                            similar_order_groups[base_vol] = []
                        if i not in similar_order_groups[base_vol]:
                            similar_order_groups[base_vol].append(i)
                        if j not in similar_order_groups[base_vol]:
                            similar_order_groups[base_vol].append(j)
                        matched = True
                        break
        
        # 统计相近挂单（至少2笔才算量化痕迹）
        for base_vol, indices in similar_order_groups.items():
            if len(indices) >= 2:  # 至少2笔相近单才算量化痕迹
                similar_order_count += len(indices)
                similar_order_volume += sum(trading_data[i].get('volume', 0) for i in indices)
        
        # 1.3 识别相同挂单
        volume_count_map = {}  # {volume: count}
        for vol in volumes:
            if vol > 0:
                volume_count_map[vol] = volume_count_map.get(vol, 0) + 1
        
        # 统计相同挂单（至少2笔相同才算量化痕迹）
        identical_order_count = 0
        identical_order_volume = 0
        for vol, count in volume_count_map.items():
            if count >= 2:  # 至少2笔相同单才算量化痕迹
                identical_order_count += count
                identical_order_volume += vol * count
        
        # 1.4 合并量化痕迹（大单、相近单、相同单）
        quantitative_order_count = large_order_count + similar_order_count + identical_order_count
        quantitative_order_volume = large_order_volume + similar_order_volume + identical_order_volume
        quantitative_order_ratio = quantitative_order_volume / total_volume if total_volume > 0 else 0.0

        # 2. 识别连续量化痕迹（大单、相近单、相同单都算）
        consecutive_quantitative_orders = 0
        max_consecutive = 0
        current_consecutive = 0
        for i, d in enumerate(trading_data):
            vol = d.get('volume', 0)
            is_quantitative = False
            
            # 检查是否是大单（使用配置常量）
            if vol >= self.LARGE_ORDER_THRESHOLD:
                is_quantitative = True
            # 检查是否是相近单
            elif any(i in indices for indices in similar_order_groups.values() if len(indices) >= 2):
                is_quantitative = True
            # 检查是否是相同单（至少2笔相同）
            elif volume_count_map.get(vol, 0) >= 2:
                is_quantitative = True
            
            if is_quantitative:
                current_consecutive += 1
                max_consecutive = max(max_consecutive, current_consecutive)
            else:
                current_consecutive = 0
        consecutive_quantitative_orders = max_consecutive

        # 3. 识别异常成交量（超过平均3倍）
        avg_volume = np.mean(volumes) if volumes else 1
        abnormal_threshold = avg_volume * 3
        abnormal_volume_count = sum(1 for v in volumes if v >= abnormal_threshold)

        # 4. 计算规律性交易得分（基于成交量分布的规律性）
        # 考虑大单、相近单、相同单的规律性
        if len(volumes) > 1 and avg_volume > 0:
            std_volume = np.std(volumes)
            cv = std_volume / avg_volume
            # CV越小，规律性越高
            base_regular_score = max(0.0, 1.0 - cv * 2)  # 归一化到0-1
            
            # 量化痕迹增强规律性得分
            quantitative_pattern_bonus = 0.0
            if quantitative_order_ratio > 0.3:  # 量化痕迹占比高
                quantitative_pattern_bonus = 0.2
            elif quantitative_order_ratio > 0.15:  # 中等占比
                quantitative_pattern_bonus = 0.1
            
            # 相近单和相同单的规律性更强
            if similar_order_count > 0 or identical_order_count > 0:
                quantitative_pattern_bonus += 0.15
            
            regular_pattern_score = min(1.0, base_regular_score + quantitative_pattern_bonus)
        else:
            regular_pattern_score = 0.0

        # 5. 计算价格冲击得分（量化痕迹对价格的影响）
        quantitative_orders = [d for i, d in enumerate(trading_data) 
                              if (d.get('volume', 0) >= self.LARGE_ORDER_THRESHOLD) or
                                 (any(i in indices for indices in similar_order_groups.values() if len(indices) >= 2)) or
                                 (volume_count_map.get(d.get('volume', 0), 0) >= 2)]
        
        if quantitative_orders:
            # 计算量化单对价格的影响（前后半段价格对比）
            prices_before = [d['price'] for d in trading_data[:len(trading_data) // 2]]
            prices_after = [d['price'] for d in trading_data[len(trading_data) // 2:]]
            if prices_before and prices_after:
                price_change = abs(np.mean(prices_after) - np.mean(prices_before))
                price_impact_score = min(1.0, price_change / pre_price * 10)  # 归一化
            else:
                price_impact_score = 0.0
        else:
            price_impact_score = 0.0

        # 6. 基于量化单分析操作区间（主要分析方法：分析买入卖出点差值）
        quantitative_result = self._analyze_quantitative_operation_zone(
            trading_data, quantitative_orders, period_1min, period_5min, period_10min
        )
        
        if isinstance(quantitative_result, tuple) and len(quantitative_result) == 3:
            # 新方法返回 (operation_zone, zone_confidence, predicted_sell_price)
            quantitative_operation_zone, quantitative_zone_confidence, predicted_sell_price = quantitative_result
        else:
            # 兼容旧方法返回 (operation_zone, zone_confidence)
            quantitative_operation_zone, quantitative_zone_confidence = quantitative_result
            predicted_sell_price = None
        
        # 7. 分析操作区间（使用量化痕迹占比，作为辅助）
        operation_zone, zone_confidence = self._identify_operation_zone(
            period_1min, period_5min, period_10min, quantitative_order_ratio
        )
        
        # 优先使用量化单分析的操作区间（如果置信度足够）
        if quantitative_zone_confidence > 0.5:
            operation_zone = quantitative_operation_zone
            zone_confidence = max(zone_confidence, quantitative_zone_confidence)

        # 8. 计算价格区间和成交量集中度
        prices = [d.get('price', 0) for d in trading_data]
        if prices:
            price_range = (min(prices), max(prices))
            # 成交量集中度：前20%的价格区间占多少成交量
            price_volume_map = {}
            for d in trading_data:
                price = d.get('price', 0)
                volume = d.get('volume', 0)
                price_volume_map[price] = price_volume_map.get(price, 0) + volume

            sorted_prices = sorted(price_volume_map.items(), key=lambda x: x[1], reverse=True)
            top_20_percent_volume = sum(v for _, v in sorted_prices[:max(1, len(sorted_prices) // 5)])
            total_vol = sum(v for _, v in price_volume_map.items())
            volume_concentration = top_20_percent_volume / total_vol if total_vol > 0 else 0.0
        else:
            price_range = (0.0, 0.0)
            volume_concentration = 0.0

        # 9. 预测下一步动作（使用量化痕迹占比和连续量化痕迹）
        # 如果计算出预测卖出点，优先使用
        if predicted_sell_price and predicted_sell_price > 0:
            # 基于预测卖出点计算预期价格区间
            current_price = trading_data[-1].get('price', 0) if trading_data else 0
            if current_price > 0:
                # 预期价格区间：当前价格到预测卖出点
                expected_min = min(current_price, predicted_sell_price * 0.995)  # 允许0.5%误差
                expected_max = max(current_price, predicted_sell_price * 1.005)  # 允许0.5%误差
                expected_price_range = (expected_min, expected_max)
                
                # 基于预测卖出点判断下一步动作
                distance_to_sell = (predicted_sell_price - current_price) / current_price if current_price > 0 else 0
                
                if distance_to_sell > 0.02:  # 距离卖出点还有2%以上
                    if operation_zone == 'accumulation':
                        next_action = 'prepare_lifting'
                    elif operation_zone == 'lifting':
                        next_action = 'continue_lifting'
                    else:
                        next_action = 'prepare_lifting'
                    next_action_confidence = min(0.9, zone_confidence + 0.2)
                elif distance_to_sell > 0.005:  # 距离卖出点0.5%-2%
                    next_action = 'prepare_distribution'
                    next_action_confidence = min(0.85, zone_confidence + 0.15)
                else:  # 接近或到达卖出点
                    next_action = 'prepare_distribution'
                    next_action_confidence = min(0.9, zone_confidence + 0.25)
            else:
                # 回退到原方法
                next_action, next_action_confidence, expected_price_range = self._predict_next_action(
                    operation_zone, zone_confidence, period_1min, period_5min, period_10min,
                    price_range, quantitative_order_ratio, consecutive_quantitative_orders
                )
        else:
            # 使用原方法
            next_action, next_action_confidence, expected_price_range = self._predict_next_action(
                operation_zone, zone_confidence, period_1min, period_5min, period_10min,
                price_range, quantitative_order_ratio, consecutive_quantitative_orders
            )

        return QuantitativeTrace(
            large_order_count=quantitative_order_count,  # 使用量化痕迹总数
            large_order_volume=quantitative_order_volume,  # 使用量化痕迹总成交量
            large_order_ratio=quantitative_order_ratio,  # 使用量化痕迹占比
            consecutive_large_orders=consecutive_quantitative_orders,  # 使用连续量化痕迹
            abnormal_volume_count=abnormal_volume_count,
            regular_pattern_score=regular_pattern_score,
            price_impact_score=price_impact_score,
            operation_zone=operation_zone,
            zone_confidence=zone_confidence,
            price_range=price_range,
            volume_concentration=volume_concentration,
            next_action=next_action,
            next_action_confidence=next_action_confidence,
            expected_price_range=expected_price_range
        )

    def _identify_operation_zone(
            self,
            period_1min: PeriodFeature,
            period_5min: PeriodFeature,
            period_10min: PeriodFeature,
            large_order_ratio: float
    ) -> tuple[str, float]:
        """识别操作区间"""
        # 使用多周期数据综合判断，更长时间周期权重更高
        net_flow_10min = period_10min.net_flow_ratio
        net_flow_5min = period_5min.net_flow_ratio
        net_flow_1min = period_1min.net_flow_ratio

        price_change_10min = period_10min.price_change_pct
        price_change_5min = period_5min.price_change_pct
        price_change_1min = period_1min.price_change_pct

        # 加权平均
        weighted_net_flow = net_flow_10min * 0.5 + net_flow_5min * 0.3 + net_flow_1min * 0.2
        weighted_price_change = price_change_10min * 0.5 + price_change_5min * 0.3 + price_change_1min * 0.2

        # 判断操作区间
        confidence = 0.5

        # 建仓：资金流入但价格下跌
        if weighted_net_flow > 0.05 and weighted_price_change < -0.002:
            confidence = min(0.9, 0.5 + abs(weighted_net_flow) * 2 + abs(weighted_price_change) * 50)
            return 'accumulation', confidence

        # 洗盘：资金流出但价格上涨
        if weighted_net_flow < -0.05 and weighted_price_change > 0.002:
            confidence = min(0.9, 0.5 + abs(weighted_net_flow) * 2 + abs(weighted_price_change) * 50)
            return 'wash_trading', confidence

        # 拉升：资金流入且价格上涨
        if weighted_net_flow > 0.05 and weighted_price_change > 0.005:
            confidence = min(0.9, 0.5 + abs(weighted_net_flow) * 2 + abs(weighted_price_change) * 30)
            return 'lifting', confidence

        # 出货：资金流出且价格下跌
        if weighted_net_flow < -0.05 and weighted_price_change < -0.005:
            confidence = min(0.9, 0.5 + abs(weighted_net_flow) * 2 + abs(weighted_price_change) * 30)
            return 'distribution', confidence

        # 整理：其他情况
        return 'consolidation', 0.5

    def _predict_next_action(
            self,
            operation_zone: str,
            zone_confidence: float,
            period_1min: PeriodFeature,
            period_5min: PeriodFeature,
            period_10min: PeriodFeature,
            price_range: tuple,
            large_order_ratio: float,
            consecutive_large_orders: int
    ) -> tuple[str, float, tuple]:
        """预测下一步动作"""
        current_price = price_range[1] if price_range[1] > 0 else price_range[0]
        price_span = price_range[1] - price_range[0] if price_range[1] > price_range[0] else 0.01

        # 基于操作区间和趋势预测下一步动作
        if operation_zone == 'accumulation':
            # 建仓阶段：判断是否继续建仓或准备拉升
            if period_10min.net_flow_ratio > 0.1 and period_10min.price_change_pct > -0.001:
                # 资金持续流入，价格企稳，可能准备拉升
                next_action = 'prepare_lifting'
                confidence = min(0.9, zone_confidence + 0.2)
                expected_min = current_price * 0.98
                expected_max = current_price * 1.05
            else:
                # 继续建仓
                next_action = 'continue_accumulation'
                confidence = zone_confidence
                expected_min = current_price * 0.97
                expected_max = current_price * 1.02

        elif operation_zone == 'lifting':
            # 拉升阶段：判断是否继续拉升或准备出货
            if period_10min.net_flow_ratio < 0.05 and period_10min.price_change_pct < 0.002:
                # 资金流入减少，涨幅放缓，可能准备出货
                next_action = 'prepare_distribution'
                confidence = min(0.9, zone_confidence + 0.15)
                expected_min = current_price * 0.98
                expected_max = current_price * 1.03
            else:
                # 继续拉升
                next_action = 'continue_lifting'
                confidence = zone_confidence
                expected_min = current_price * 1.00
                expected_max = current_price * 1.08

        elif operation_zone == 'distribution':
            # 出货阶段：判断是否继续出货或整理
            if period_10min.net_flow_ratio > -0.05:
                # 资金流出减少，可能整理
                next_action = 'consolidate'
                confidence = min(0.9, zone_confidence + 0.1)
                expected_min = current_price * 0.95
                expected_max = current_price * 1.00
            else:
                # 继续出货
                next_action = 'continue_distribution'
                confidence = zone_confidence
                expected_min = current_price * 0.92
                expected_max = current_price * 0.98

        elif operation_zone == 'wash_trading':
            # 洗盘阶段：判断是否继续洗盘或准备拉升
            if period_10min.net_flow_ratio > 0.05:
                # 资金开始流入，可能准备拉升
                next_action = 'prepare_lifting'
                confidence = min(0.9, zone_confidence + 0.15)
                expected_min = current_price * 0.99
                expected_max = current_price * 1.05
            else:
                # 继续洗盘
                next_action = 'consolidate'
                confidence = zone_confidence
                expected_min = current_price * 0.97
                expected_max = current_price * 1.01

        else:  # consolidation
            # 整理阶段：判断下一步方向
            if period_10min.net_flow_ratio > 0.05:
                # 资金流入，可能准备拉升
                next_action = 'prepare_lifting'
                confidence = 0.6
                expected_min = current_price * 0.98
                expected_max = current_price * 1.04
            elif period_10min.net_flow_ratio < -0.05:
                # 资金流出，可能继续下跌
                next_action = 'continue_distribution'
                confidence = 0.6
                expected_min = current_price * 0.96
                expected_max = current_price * 1.00
            else:
                # 继续整理
                next_action = 'consolidate'
                confidence = 0.5
                expected_min = current_price * 0.98
                expected_max = current_price * 1.02

        # 大单和连续大单影响置信度
        if large_order_ratio > 0.3:
            confidence = min(0.95, confidence + 0.1)
        if consecutive_large_orders >= 3:
            confidence = min(0.95, confidence + 0.1)

        return next_action, confidence, (expected_min, expected_max)

    def _analyze_quantitative_operation_zone(
            self,
            trading_data: List[Dict],
            quantitative_orders: List[Dict],
            period_1min: PeriodFeature,
            period_5min: PeriodFeature,
            period_10min: PeriodFeature
    ) -> tuple[str, float]:
        """基于量化单分析操作区间（核心方法：分析买入卖出点差值）
        
        核心逻辑：
        1. 识别量化买入点和卖出点
        2. 计算买入点和卖出点之间的价格差值
        3. 找到最小差值（主力操作的利润空间）
        4. 基于最近一次买入点+最小差值预测卖出点
        
        例如：横盘时连续买入带动跟风后的某个点逐步挂单或主动小单卖出
        """
        if not quantitative_orders or len(quantitative_orders) < 3:
            return 'consolidation', 0.3, None  # 返回None作为预测卖出点
        
        # 1. 识别量化买入点和卖出点
        quant_buy_points = []  # [(price, volume, index)]
        quant_sell_points = []  # [(price, volume, index)]
        
        for i, d in enumerate(quantitative_orders):
            price = d.get('price', 0)
            volume = d.get('volume', 0)
            trade_type = d.get('trade_type', 0)
            
            if price <= 0 or volume <= 0:
                continue
            
            if trade_type == 2:  # 买入
                quant_buy_points.append((price, volume, i))
            elif trade_type == 1:  # 卖出
                quant_sell_points.append((price, volume, i))
        
        # 如果没有足够的买入或卖出点，使用传统方法
        if len(quant_buy_points) < 2 and len(quant_sell_points) < 2:
            zone, conf = self._analyze_operation_zone_fallback(
                quantitative_orders, period_1min, period_5min, period_10min
            )
            # 返回None作为预测卖出点（表示无法计算）
            return zone, conf, None
        
        # 2. 计算买入点和卖出点之间的价格差值
        price_differences = []
        
        # 对于每个买入点，找到后续最近的卖出点，计算差值
        for buy_price, buy_vol, buy_idx in quant_buy_points:
            # 找到这个买入点之后的所有卖出点
            subsequent_sells = [
                (sell_price, sell_vol, sell_idx) 
                for sell_price, sell_vol, sell_idx in quant_sell_points 
                if sell_idx > buy_idx
            ]
            
            if subsequent_sells:
                # 计算与最近卖出点的差值
                for sell_price, sell_vol, sell_idx in subsequent_sells:
                    price_diff = sell_price - buy_price
                    price_diff_pct = price_diff / buy_price if buy_price > 0 else 0
                    price_differences.append({
                        'buy_price': buy_price,
                        'sell_price': sell_price,
                        'price_diff': price_diff,
                        'price_diff_pct': price_diff_pct,
                        'buy_idx': buy_idx,
                        'sell_idx': sell_idx,
                        'buy_vol': buy_vol,
                        'sell_vol': sell_vol
                    })
                    break  # 只取最近的卖出点
        
        if not price_differences:
            # 如果没有找到买入-卖出配对，使用传统方法
            zone, conf = self._analyze_operation_zone_fallback(
                quantitative_orders, period_1min, period_5min, period_10min
            )
            return zone, conf, None  # 返回None作为预测卖出点
        
        # 3. 找到最小差值（主力操作的利润空间）
        # 最小差值通常表示主力最常用的操作模式
        min_diff_info = min(price_differences, key=lambda x: abs(x['price_diff_pct']))
        min_price_diff_pct = min_diff_info['price_diff_pct']
        
        # 计算平均差值（排除异常值）
        valid_diffs = [d['price_diff_pct'] for d in price_differences if abs(d['price_diff_pct']) < 0.1]  # 排除超过10%的异常值
        if valid_diffs:
            avg_price_diff_pct = np.mean(valid_diffs)
        else:
            avg_price_diff_pct = min_price_diff_pct
        
        # 使用最小差值和平均差值的加权平均（最小差值权重更高）
        target_diff_pct = min_price_diff_pct * 0.6 + avg_price_diff_pct * 0.4
        
        # 4. 找到最近一次量化买入点
        if quant_buy_points:
            latest_buy = max(quant_buy_points, key=lambda x: x[2])  # 按索引找最新的
            latest_buy_price = latest_buy[0]
            
            # 预测卖出点 = 最近买入点 + 最小差值
            predicted_sell_price = latest_buy_price * (1 + target_diff_pct)
        else:
            # 如果没有买入点，使用当前价格
            current_price = quantitative_orders[-1].get('price', 0) if quantitative_orders else 0
            latest_buy_price = current_price
            predicted_sell_price = current_price * (1 + target_diff_pct)
        
        # 5. 判断操作区间（基于买入卖出点的分布和差值）
        buy_count = len(quant_buy_points)
        sell_count = len(quant_sell_points)
        total_quant_count = len(quantitative_orders)
        buy_ratio = buy_count / total_quant_count if total_quant_count > 0 else 0.5
        
        # 结合多周期数据
        net_flow_10min = period_10min.net_flow_ratio
        price_change_10min = period_10min.price_change_pct
        net_flow_5min = period_5min.net_flow_ratio
        price_change_5min = period_5min.price_change_pct
        
        weighted_net_flow = net_flow_10min * 0.6 + net_flow_5min * 0.4
        weighted_price_change = price_change_10min * 0.6 + price_change_5min * 0.4
        
        # 当前价格
        current_price = quantitative_orders[-1].get('price', 0) if quantitative_orders else 0
        if current_price == 0:
            current_price = latest_buy_price
        
        # 判断距离预测卖出点的距离
        distance_to_sell = (predicted_sell_price - current_price) / current_price if current_price > 0 else 0
        
        # 6. 判断操作区间（基于买入卖出点差值和当前状态）
        confidence = 0.5
        
        # 建仓：买入点为主，价格差值较小，当前价格接近买入点
        if buy_ratio > 0.65 and abs(target_diff_pct) < 0.02 and distance_to_sell > 0.01:
            confidence = min(0.9, 0.5 + buy_ratio * 0.3 + abs(weighted_net_flow) * 2)
            return 'accumulation', confidence, predicted_sell_price
        
        # 拉升：买入点为主，价格差值较大，当前价格在买入点和卖出点之间
        elif buy_ratio > 0.6 and target_diff_pct > 0.005 and 0.001 < distance_to_sell < 0.05:
            confidence = min(0.9, 0.5 + buy_ratio * 0.3 + target_diff_pct * 100)
            return 'lifting', confidence, predicted_sell_price
        
        # 出货：卖出点为主，当前价格接近预测卖出点
        elif sell_count > buy_count and abs(distance_to_sell) < 0.01:
            confidence = min(0.9, 0.5 + (sell_count / total_quant_count) * 0.3 + abs(weighted_price_change) * 50)
            return 'distribution', confidence, predicted_sell_price
        
        # 洗盘：卖出点为主但价格上涨，价格差值较小
        elif buy_ratio < 0.4 and weighted_net_flow < -0.05 and weighted_price_change > 0.005 and abs(target_diff_pct) < 0.015:
            confidence = min(0.85, 0.4 + (1 - buy_ratio) * 0.3 + weighted_price_change * 30)
            return 'wash_trading', confidence, predicted_sell_price
        
        # 整理：买卖平衡，价格差值很小，横盘状态
        else:
            confidence = 0.4 + min(0.2, abs(target_diff_pct) * 10)
            return 'consolidation', confidence, predicted_sell_price
    
    def _analyze_operation_zone_fallback(
            self,
            quantitative_orders: List[Dict],
            period_1min: PeriodFeature,
            period_5min: PeriodFeature,
            period_10min: PeriodFeature
    ) -> tuple[str, float]:
        """操作区间分析的备用方法（当无法识别买入卖出点时使用）"""
        # 分析量化单的买卖方向
        buy_count = sum(1 for d in quantitative_orders if d.get('trade_type', 0) == 2)
        sell_count = sum(1 for d in quantitative_orders if d.get('trade_type', 0) == 1)
        total_quant_count = len(quantitative_orders)
        buy_ratio = buy_count / total_quant_count if total_quant_count > 0 else 0.5
        
        # 结合多周期资金流向和价格变化
        net_flow_10min = period_10min.net_flow_ratio
        price_change_10min = period_10min.price_change_pct
        net_flow_5min = period_5min.net_flow_ratio
        price_change_5min = period_5min.price_change_pct
        
        weighted_net_flow = net_flow_10min * 0.6 + net_flow_5min * 0.4
        weighted_price_change = price_change_10min * 0.6 + price_change_5min * 0.4
        
        confidence = 0.5
        
        if buy_ratio > 0.6 and weighted_net_flow > 0.05 and weighted_price_change < 0.01:
            confidence = min(0.9, 0.5 + buy_ratio * 0.3 + abs(weighted_net_flow) * 2)
            return 'accumulation', confidence
        elif buy_ratio > 0.6 and weighted_net_flow > 0.05 and weighted_price_change > 0.005:
            confidence = min(0.9, 0.5 + buy_ratio * 0.3 + weighted_price_change * 50)
            return 'lifting', confidence
        elif buy_ratio < 0.4 and weighted_net_flow < -0.05 and weighted_price_change < -0.005:
            confidence = min(0.9, 0.5 + (1 - buy_ratio) * 0.3 + abs(weighted_price_change) * 50)
            return 'distribution', confidence
        elif buy_ratio < 0.4 and weighted_net_flow < -0.05 and weighted_price_change > 0.005:
            confidence = min(0.85, 0.4 + (1 - buy_ratio) * 0.3 + weighted_price_change * 30)
            return 'wash_trading', confidence
        else:
            confidence = 0.4
            return 'consolidation', confidence

    def _calculate_quantitative_trend_coefficient(
            self,
            trace: QuantitativeTrace,
            current_price: float
    ) -> Dict[str, float]:
        """计算量化趋势系数，用于校准预测
        
        基于量化单的操作区间、下一步动作、预期价格区间等生成趋势系数
        """
        # 基础系数（无调整）
        base_coefficient = 1.0
        
        # 1. 基于操作区间的趋势系数（使用配置常量，基于实战经验优化）
        zone_coefficient = 1.0
        if trace.operation_zone == 'accumulation':
            # 建仓阶段：价格可能小幅上涨或横盘
            zone_coefficient = self.ZONE_COEFFICIENT_ACCUMULATION
        elif trace.operation_zone == 'lifting':
            # 拉升阶段：价格明显上涨（提高系数，更符合实际）
            zone_coefficient = self.ZONE_COEFFICIENT_LIFTING
        elif trace.operation_zone == 'distribution':
            # 出货阶段：价格下跌（提高下跌幅度）
            zone_coefficient = self.ZONE_COEFFICIENT_DISTRIBUTION
        elif trace.operation_zone == 'wash_trading':
            # 洗盘阶段：价格可能小幅波动
            zone_coefficient = self.ZONE_COEFFICIENT_WASH_TRADING
        else:  # consolidation
            # 整理阶段：价格横盘
            zone_coefficient = self.ZONE_COEFFICIENT_CONSOLIDATION
        
        # 2. 基于下一步动作的趋势系数（使用配置常量）
        action_coefficient = 1.0
        if trace.next_action == 'prepare_lifting' or trace.next_action == 'continue_lifting':
            # 准备拉升或继续拉升：价格上涨（提高系数）
            action_coefficient = self.ACTION_COEFFICIENT_LIFTING
        elif trace.next_action == 'continue_accumulation':
            # 继续建仓：价格小幅上涨
            action_coefficient = self.ACTION_COEFFICIENT_ACCUMULATION
        elif trace.next_action == 'prepare_distribution' or trace.next_action == 'continue_distribution':
            # 准备出货或继续出货：价格下跌（提高下跌幅度）
            action_coefficient = self.ACTION_COEFFICIENT_DISTRIBUTION
        elif trace.next_action == 'continue_wash_trading':
            # 继续洗盘：价格波动
            action_coefficient = 1.0
        else:  # consolidate
            # 整理：价格横盘
            action_coefficient = 1.0
        
        # 3. 基于预期价格区间的趋势系数
        expected_min, expected_max = trace.expected_price_range
        if expected_max > 0 and expected_min > 0:
            expected_center = (expected_min + expected_max) / 2
            expected_coefficient = expected_center / current_price if current_price > 0 else 1.0
            # 限制在合理范围内
            expected_coefficient = max(0.95, min(1.05, expected_coefficient))
        else:
            expected_coefficient = 1.0
        
        # 4. 基于量化单占比和规律性的权重（优化：考虑更多因素）
        quantitative_weight = min(1.0, trace.large_order_ratio * 2)  # 量化单占比越高，权重越大
        pattern_weight = trace.regular_pattern_score  # 规律性越高，权重越大
        price_impact_weight = trace.price_impact_score  # 价格冲击越大，权重越大
        
        # 综合权重（优化：加入价格冲击权重）
        # 量化单占比40% + 规律性30% + 价格冲击30%
        total_weight = (
            quantitative_weight * 0.40 + 
            pattern_weight * 0.30 + 
            price_impact_weight * 0.30
        ) * trace.zone_confidence
        
        # 5. 综合计算趋势系数（不同时间周期使用不同权重策略）
        # 1分钟：主要受操作区间和下一步动作影响（短期信号更重要）
        # 操作区间40% + 下一步动作45% + 预期价格15%（动作更关键）
        coefficient_1min = base_coefficient * (
            zone_coefficient * 0.40 + action_coefficient * 0.45 + expected_coefficient * 0.15
        )
        
        # 3分钟：操作区间权重更高（中期趋势）
        # 操作区间50% + 下一步动作30% + 预期价格20%
        coefficient_3min = base_coefficient * (
            zone_coefficient * 0.50 + action_coefficient * 0.30 + expected_coefficient * 0.20
        )
        
        # 5分钟：预期价格区间权重更高（长期趋势）
        # 操作区间25% + 下一步动作15% + 预期价格60%（预期价格最关键）
        coefficient_5min = base_coefficient * (
            zone_coefficient * 0.25 + action_coefficient * 0.15 + expected_coefficient * 0.60
        )
        
        # 6. 应用权重（量化单占比和规律性越高，系数影响越大）
        final_coefficient_1min = 1.0 + (coefficient_1min - 1.0) * total_weight
        final_coefficient_3min = 1.0 + (coefficient_3min - 1.0) * total_weight
        final_coefficient_5min = 1.0 + (coefficient_5min - 1.0) * total_weight
        
        return {
            '1min': final_coefficient_1min,
            '3min': final_coefficient_3min,
            '5min': final_coefficient_5min
        }

    def predict(self, enhanced_feature: EnhancedMarketFeature, stock_code: Optional[str] = None) -> Dict[str, Any]:
        """基于增强特征进行预测（包含自适应校正）"""
        # 使用基础预测模型
        base_prediction = self.base_predictor.predict(enhanced_feature.base_feature)

        # 基于增强特征调整预测（包含自适应校正）
        adjusted_prediction = self._adjust_prediction(base_prediction, enhanced_feature, stock_code)

        # 保存预测记录（如果历史管理器可用）
        if self.history_manager and stock_code:
            self.history_manager.save_prediction(
                stock_code=stock_code,
                current_price=enhanced_feature.base_feature.current_price,
                predicted_price_1min=adjusted_prediction['predicted_price_1min'],
                predicted_price_3min=adjusted_prediction['predicted_price_3min'],
                predicted_price_5min=adjusted_prediction['predicted_price_5min']
            )

        return adjusted_prediction

    def _adjust_prediction(
            self,
            base_prediction: PredictionResult,
            enhanced_feature: EnhancedMarketFeature,
            stock_code: Optional[str] = None
    ) -> Dict[str, Any]:
        """基于增强特征调整预测结果（包含自适应校正）"""
        # 获取基础预测
        base_price_1min = base_prediction.predicted_price_1min
        base_price_3min = base_prediction.predicted_price_3min
        base_price_5min = base_prediction.predicted_price_5min
        current_price = enhanced_feature.base_feature.current_price

        # 基于市场情绪和压力评分调整价格预测（使用配置常量）
        # 情绪调整：中性为0.5，偏离越大调整越大
        sentiment_adjustment = (enhanced_feature.market_sentiment - 0.5) * self.SENTIMENT_ADJUSTMENT_FACTOR
        # 压力调整：正数表示买盘压力，负数表示卖盘压力
        pressure_adjustment = enhanced_feature.pressure_score * self.PRESSURE_ADJUSTMENT_FACTOR
        # 动量调整：正数表示上涨动量，负数表示下跌动量
        momentum_adjustment = enhanced_feature.momentum_score * self.MOMENTUM_ADJUSTMENT_FACTOR

        # 不同时间周期的调整权重（使用配置常量，动态优化）
        # 1分钟：压力和动量权重更高（短期波动，使用配置常量）
        total_adjustment_1min = (
            sentiment_adjustment * (1.0 - self.SHORT_TERM_PRESSURE_WEIGHT - self.SHORT_TERM_MOMENTUM_WEIGHT) +
            pressure_adjustment * self.SHORT_TERM_PRESSURE_WEIGHT +
            momentum_adjustment * self.SHORT_TERM_MOMENTUM_WEIGHT
        )
        # 3分钟：情绪权重提高（中期趋势，使用配置常量）
        total_adjustment_3min = (
            sentiment_adjustment * self.MID_TERM_SENTIMENT_WEIGHT +
            pressure_adjustment * 0.8 +
            momentum_adjustment * 0.5
        )
        # 5分钟：情绪权重最高（长期趋势，使用配置常量）
        total_adjustment_5min = (
            sentiment_adjustment * self.LONG_TERM_SENTIMENT_WEIGHT +
            pressure_adjustment * 1.0 +
            momentum_adjustment * 0.8
        )
        
        # 数据质量优化：异常值检测和处理
        # 如果调整幅度过大，可能是异常值，进行平滑处理
        max_adjustment = 0.05  # 最大调整幅度5%
        total_adjustment_1min = np.clip(total_adjustment_1min, -max_adjustment, max_adjustment)
        total_adjustment_3min = np.clip(total_adjustment_3min, -max_adjustment, max_adjustment)
        total_adjustment_5min = np.clip(total_adjustment_5min, -max_adjustment, max_adjustment)

        # 调整预测价格
        adjusted_price_1min = base_price_1min * (1 + total_adjustment_1min)
        adjusted_price_3min = base_price_3min * (1 + total_adjustment_3min)
        adjusted_price_5min = base_price_5min * (1 + total_adjustment_5min)

        # 应用量化趋势系数校准预测（量化单是最可靠的信号）
        trace = enhanced_feature.quantitative_trace
        if trace and trace.zone_confidence >= self.QUANTITATIVE_TRACE_MIN_CONFIDENCE:
            # 计算量化趋势系数（基于量化单操作区间和下一步动作）
            trend_coefficient = self._calculate_quantitative_trend_coefficient(trace, current_price)
            
            # 应用量化趋势系数校准预测价格（量化痕迹权重更高，动态调整）
            # 根据量化痕迹置信度和规律性动态调整权重
            quant_weight = self.QUANTITATIVE_TRACE_WEIGHT
            base_weight = self.BASE_FEATURE_WEIGHT
            
            # 动态权重调整：量化痕迹置信度和规律性越高，权重越大
            dynamic_quant_weight = quant_weight * (0.7 + trace.zone_confidence * 0.3)
            dynamic_base_weight = 1.0 - dynamic_quant_weight
            
            # 使用加权平均融合预测（量化痕迹权重动态调整）
            adjusted_price_1min = (
                adjusted_price_1min * dynamic_base_weight + 
                adjusted_price_1min * trend_coefficient['1min'] * dynamic_quant_weight
            )
            adjusted_price_3min = (
                adjusted_price_3min * dynamic_base_weight + 
                adjusted_price_3min * trend_coefficient['3min'] * dynamic_quant_weight
            )
            adjusted_price_5min = (
                adjusted_price_5min * dynamic_base_weight + 
                adjusted_price_5min * trend_coefficient['5min'] * dynamic_quant_weight
            )

        # 应用自适应校正（如果历史管理器可用）
        if self.history_manager and stock_code:
            corrected_1min, corrected_3min, corrected_5min = self.history_manager.apply_correction(
                stock_code, adjusted_price_1min, adjusted_price_3min, adjusted_price_5min
            )
            adjusted_price_1min = corrected_1min
            adjusted_price_3min = corrected_3min
            adjusted_price_5min = corrected_5min

        # 考虑涨跌停限制
        pre_price = enhanced_feature.base_feature.current_price / (1 + enhanced_feature.base_feature.price_change_pct)
        limit_up = pre_price * 1.1
        limit_down = pre_price * 0.9

        adjusted_price_1min = max(limit_down, min(limit_up, adjusted_price_1min))
        adjusted_price_3min = max(limit_down, min(limit_up, adjusted_price_3min))
        adjusted_price_5min = max(limit_down, min(limit_up, adjusted_price_5min))

        # 调整置信度（基于多维度数据融合）
        base_confidence = base_prediction.trend_confidence
        enhanced_confidence = self._calculate_enhanced_confidence(enhanced_feature, base_confidence)

        # 调整趋势方向
        trend_direction = self._determine_trend_direction(enhanced_feature, base_prediction.trend_direction)

        # 调整操作建议
        action, action_confidence = self._determine_action(enhanced_feature, base_prediction)

        return {
            'predicted_price_1min': adjusted_price_1min,
            'predicted_price_3min': adjusted_price_3min,
            'predicted_price_5min': adjusted_price_5min,
            'trend_direction': trend_direction,
            'trend_strength': abs(enhanced_feature.momentum_score),
            'trend_confidence': enhanced_confidence,
            'action': action,
            'action_confidence': action_confidence,
            'risk_level': base_prediction.risk_level,
            'risk_score': base_prediction.risk_score,
            'market_sentiment': enhanced_feature.market_sentiment,
            'pressure_score': enhanced_feature.pressure_score,
            'liquidity_score': enhanced_feature.liquidity_score,
            'momentum_score': enhanced_feature.momentum_score,
            'base_prediction': base_prediction,
        }

    def _calculate_enhanced_confidence(
            self,
            enhanced_feature: EnhancedMarketFeature,
            base_confidence: float
    ) -> float:
        """计算增强后的置信度 - 优化版（更细致的多维度一致性检查）"""
        # 多维度数据一致性越高，置信度越高
        consistency_score = 0.0

        # 1. 检查资金流向和盘口压力的一致性（权重30%）
        net_flow = enhanced_feature.base_feature.net_flow_ratio
        pressure = enhanced_feature.pressure_score
        if (net_flow > 0.05 and pressure > 0.2) or (net_flow < -0.05 and pressure < -0.2):
            consistency_score += 0.25  # 强一致
        elif (net_flow > 0 and pressure > 0) or (net_flow < 0 and pressure < 0):
            consistency_score += 0.15  # 弱一致

        # 2. 检查主力资金和资金流向的一致性（权重30%）
        main_force = enhanced_feature.main_force_net_ratio
        if (main_force > 0.05 and net_flow > 0.05) or (main_force < -0.05 and net_flow < -0.05):
            consistency_score += 0.25  # 强一致
        elif (main_force > 0 and net_flow > 0) or (main_force < 0 and net_flow < 0):
            consistency_score += 0.15  # 弱一致

        # 3. 检查流动性和成交量的关系（权重20%）
        if enhanced_feature.liquidity_score > 0.7 and enhanced_feature.base_feature.volume_ratio > 1.5:
            consistency_score += 0.20  # 高流动性+高成交量
        elif enhanced_feature.liquidity_score > 0.5 and enhanced_feature.base_feature.volume_ratio > 1.2:
            consistency_score += 0.10

        # 4. 检查价格动量和资金流向的一致性（权重20%）
        price_momentum = enhanced_feature.base_feature.price_momentum
        if (price_momentum > 0.01 and net_flow > 0.05) or (price_momentum < -0.01 and net_flow < -0.05):
            consistency_score += 0.20  # 价格和资金同向
        elif (price_momentum > 0 and net_flow > 0) or (price_momentum < 0 and net_flow < 0):
            consistency_score += 0.10

        # 5. 检查资金流向一致性（内部一致性）
        flow_consistency = enhanced_feature.base_feature.flow_consistency
        if flow_consistency > 0.7:
            consistency_score += 0.10  # 资金流向高度一致
        
        # 6. 检查量化痕迹一致性（新增，权重10%）
        trace = enhanced_feature.quantitative_trace
        if trace and trace.zone_confidence > 0.5:
            # 量化痕迹与资金流向的一致性
            if (trace.operation_zone in ['accumulation', 'lifting'] and net_flow > 0.05) or \
               (trace.operation_zone in ['distribution', 'wash_trading'] and net_flow < -0.05):
                consistency_score += 0.10  # 量化痕迹与资金流向一致

        enhanced_confidence = min(1.0, base_confidence + consistency_score)
        # 确保置信度不会过低（至少0.3）
        enhanced_confidence = max(0.3, enhanced_confidence)
        return enhanced_confidence

    def _determine_trend_direction(
            self,
            enhanced_feature: EnhancedMarketFeature,
            base_direction: str
    ) -> str:
        """确定趋势方向 - 优化版（多信号验证和一致性检查）
        
        使用多信号验证机制，减少误判，提高准确性
        """
        # 至少需要配置的最少信号数支持才确定方向
        signals_up = 0
        signals_down = 0
        signals_sideways = 0
        signal_strength = []  # 记录信号强度，用于一致性检查

        # 1. 市场情绪信号（权重30%）
        sentiment = enhanced_feature.market_sentiment
        if sentiment > 0.65:  # 强乐观
            signals_up += 1
            signal_strength.append(('sentiment', 'up', sentiment - 0.5))
        elif sentiment > 0.55:  # 温和乐观
            signals_up += 0.5
            signal_strength.append(('sentiment', 'up', (sentiment - 0.5) * 0.5))
        elif sentiment < 0.35:  # 强悲观
            signals_down += 1
            signal_strength.append(('sentiment', 'down', 0.5 - sentiment))
        elif sentiment < 0.45:  # 温和悲观
            signals_down += 0.5
            signal_strength.append(('sentiment', 'down', (0.5 - sentiment) * 0.5))
        else:
            signals_sideways += 0.5
            signal_strength.append(('sentiment', 'sideways', 0.1))

        # 2. 盘口压力信号（权重30%，更敏感）
        pressure = enhanced_feature.pressure_score
        if pressure > 0.4:  # 强买盘压力
            signals_up += 1
            signal_strength.append(('pressure', 'up', pressure))
        elif pressure > 0.2:  # 中等买盘压力
            signals_up += 0.5
            signal_strength.append(('pressure', 'up', pressure * 0.5))
        elif pressure < -0.4:  # 强卖盘压力
            signals_down += 1
            signal_strength.append(('pressure', 'down', abs(pressure)))
        elif pressure < -0.2:  # 中等卖盘压力
            signals_down += 0.5
            signal_strength.append(('pressure', 'down', abs(pressure) * 0.5))
        else:
            signals_sideways += 0.5
            signal_strength.append(('pressure', 'sideways', 0.1))

        # 3. 动量信号（权重25%，考虑多周期）
        momentum = enhanced_feature.momentum_score
        if momentum > 0.3:  # 强上涨动量
            signals_up += 1
            signal_strength.append(('momentum', 'up', momentum))
        elif momentum > 0.1:  # 中等上涨动量
            signals_up += 0.5
            signal_strength.append(('momentum', 'up', momentum * 0.5))
        elif momentum < -0.3:  # 强下跌动量
            signals_down += 1
            signal_strength.append(('momentum', 'down', abs(momentum)))
        elif momentum < -0.1:  # 中等下跌动量
            signals_down += 0.5
            signal_strength.append(('momentum', 'down', abs(momentum) * 0.5))
        else:
            signals_sideways += 0.5
            signal_strength.append(('momentum', 'sideways', 0.1))

        # 4. 主力资金信号（权重15%）
        main_force = enhanced_feature.main_force_net_ratio
        if main_force > 0.08:
            signals_up += 0.5
            signal_strength.append(('main_force', 'up', main_force))
        elif main_force < -0.08:
            signals_down += 0.5
            signal_strength.append(('main_force', 'down', abs(main_force)))
        else:
            signals_sideways += 0.3

        # 5. 量化痕迹信号（新增，权重20%，最可靠）
        trace = enhanced_feature.quantitative_trace
        if trace and trace.zone_confidence > 0.5:
            if trace.operation_zone == 'lifting':
                signals_up += 1
                signal_strength.append(('quantitative', 'up', trace.zone_confidence))
            elif trace.operation_zone == 'accumulation':
                signals_up += 0.5
                signal_strength.append(('quantitative', 'up', trace.zone_confidence * 0.5))
            elif trace.operation_zone == 'distribution':
                signals_down += 1
                signal_strength.append(('quantitative', 'down', trace.zone_confidence))
            elif trace.operation_zone == 'wash_trading':
                signals_down += 0.5
                signal_strength.append(('quantitative', 'down', trace.zone_confidence * 0.5))
            else:
                signals_sideways += 0.5

        # 6. 信号一致性检查（新增）
        # 计算信号一致性：相同方向的信号强度总和
        up_strength = sum(s[2] for s in signal_strength if s[1] == 'up')
        down_strength = sum(s[2] for s in signal_strength if s[1] == 'down')
        total_strength = up_strength + down_strength + sum(s[2] for s in signal_strength if s[1] == 'sideways')
        
        consistency = max(up_strength, down_strength) / total_strength if total_strength > 0 else 0.5

        # 判断趋势方向（至少需要配置的最少信号数，且信号一致性足够高）
        min_signals = self.MIN_SIGNAL_COUNT
        if signals_up >= min_signals and consistency >= self.SIGNAL_CONSISTENCY_THRESHOLD:
            return 'up'
        elif signals_down >= min_signals and consistency >= self.SIGNAL_CONSISTENCY_THRESHOLD:
            return 'down'
        else:
            # 如果信号不够强或一致性不够，使用基础预测方向
            return base_direction

    def _determine_action(
            self,
            enhanced_feature: EnhancedMarketFeature,
            base_prediction: PredictionResult
    ) -> tuple[str, float]:
        """确定操作建议 - 优化版（加入风险控制和信号强度）"""
        # 综合多个因素
        buy_score = 0.0
        sell_score = 0.0

        # 市场情绪（权重30%，非线性）
        sentiment = enhanced_feature.market_sentiment
        if sentiment > 0.65:  # 强乐观
            buy_score += 0.35
        elif sentiment > 0.55:  # 温和乐观
            buy_score += 0.20
        elif sentiment < 0.35:  # 强悲观
            sell_score += 0.35
        elif sentiment < 0.45:  # 温和悲观
            sell_score += 0.20

        # 压力评分（权重25%，考虑强度）
        pressure = enhanced_feature.pressure_score
        if pressure > 0.4:  # 强买盘压力
            buy_score += 0.25
        elif pressure > 0.2:  # 中等买盘压力
            buy_score += 0.15
        elif pressure < -0.4:  # 强卖盘压力
            sell_score += 0.25
        elif pressure < -0.2:  # 中等卖盘压力
            sell_score += 0.15

        # 动量评分（权重25%，考虑一致性）
        momentum = enhanced_feature.momentum_score
        flow_consistency = enhanced_feature.base_feature.flow_consistency
        if momentum > 0.4 and flow_consistency > 0.6:  # 强上涨动量且一致
            buy_score += 0.30
        elif momentum > 0.3:  # 中等上涨动量
            buy_score += 0.20
        elif momentum < -0.4 and flow_consistency > 0.6:  # 强下跌动量且一致
            sell_score += 0.30
        elif momentum < -0.3:  # 中等下跌动量
            sell_score += 0.20

        # 主力资金（权重20%，超大单权重更高）
        main_force = enhanced_feature.main_force_net_ratio
        super_large = enhanced_feature.super_large_net_ratio
        if main_force > 0.08 or super_large > 0.05:  # 强主力流入
            buy_score += 0.25
        elif main_force > 0.05:  # 中等主力流入
            buy_score += 0.15
        elif main_force < -0.08 or super_large < -0.05:  # 强主力流出
            sell_score += 0.25
        elif main_force < -0.05:  # 中等主力流出
            sell_score += 0.15

        # 风险控制：高波动率时降低操作强度
        volatility = enhanced_feature.base_feature.price_volatility
        if volatility > 0.05:  # 高波动率
            buy_score *= 0.7
            sell_score *= 0.7

        # 量化痕迹信号（新增，权重15%，最可靠）
        trace = enhanced_feature.quantitative_trace
        if trace and trace.zone_confidence > 0.5:
            if trace.operation_zone == 'lifting' or trace.next_action in ['prepare_lifting', 'continue_lifting']:
                buy_score += 0.20  # 量化痕迹显示拉升，买入信号强
            elif trace.operation_zone == 'accumulation' or trace.next_action == 'continue_accumulation':
                buy_score += 0.12  # 量化痕迹显示建仓，买入信号中等
            elif trace.operation_zone == 'distribution' or trace.next_action in ['prepare_distribution', 'continue_distribution']:
                sell_score += 0.20  # 量化痕迹显示出货，卖出信号强
            elif trace.operation_zone == 'wash_trading':
                sell_score += 0.12  # 量化痕迹显示洗盘，卖出信号中等

        # 基础预测（权重10%）
        if base_prediction.action == 'buy':
            buy_score += 0.10
        elif base_prediction.action == 'sell':
            sell_score += 0.10

        # 确定操作（提高阈值，减少误操作，考虑量化痕迹）
        # 如果量化痕迹置信度高，可以适当降低阈值
        threshold = 0.55
        if trace and trace.zone_confidence > 0.7:
            threshold = 0.50  # 量化痕迹置信度高时，降低阈值
        
        if buy_score > threshold and buy_score > sell_score * 1.2:  # 买入需要更强信号
            confidence = min(1.0, buy_score)
            return 'buy', confidence
        elif sell_score > threshold and sell_score > buy_score * 1.2:  # 卖出需要更强信号
            confidence = min(1.0, sell_score)
            return 'sell', confidence
        else:
            # 持有时，根据信号强度调整置信度
            hold_confidence = 0.5 + abs(buy_score - sell_score) * 0.5
            return 'hold', min(0.9, hold_confidence)


# ========== 分析服务函数 ==========

def analyze_stock(
        trading_data: List[Dict],
        price_df: pd.DataFrame,
        fund_flow_df: pd.DataFrame,
        pre_price: float,
        stock_code: Optional[str] = None,
        history_manager: Optional[PredictionHistoryManager] = None,
        lookback_seconds: int = 300
) -> Dict[str, Any]:
    """执行完整的量化趋势分析（通用分析函数，支持并发调用）
    
    Args:
        trading_data: 秒成交数据列表
        price_df: 五档价格数据DataFrame
        fund_flow_df: 资金流数据DataFrame
        pre_price: 前收盘价
        stock_code: 股票代码（可选，用于历史管理）
        history_manager: 预测历史管理器（可选，用于自适应校正）
        lookback_seconds: 回看时间窗口（秒）
    
    Returns:
        包含分析结果的字典：
        {
            'code': 股票代码,
            'pre_price': 前收盘价,
            'current_price': 当前价格,
            'price_change_pct': 价格变化百分比,
            'enhanced_feature': EnhancedMarketFeature,
            'prediction': 预测结果字典,
            'timing': 耗时信息
        }
    """
    import time
    
    total_start_time = time.time()
    timing_info = {}
    
    try:
        # 1. 初始化分析器
        analysis_start_time = time.time()
        analyzer = QuantitativeTrendAnalyzer(
            lookback_seconds=lookback_seconds,
            history_manager=history_manager
        )
        
        # 2. 提取增强特征
        feature_start_time = time.time()
        enhanced_feature = analyzer.extract_enhanced_features(
            trading_data=trading_data,
            price_df=price_df,
            fund_flow_df=fund_flow_df,
            pre_price=pre_price,
        )
        timing_info['feature_extraction'] = time.time() - feature_start_time
        
        # 3. 进行预测
        prediction_start_time = time.time()
        prediction = analyzer.predict(enhanced_feature, stock_code=stock_code)
        timing_info['prediction'] = time.time() - prediction_start_time
        
        timing_info['analysis'] = time.time() - analysis_start_time
        timing_info['total'] = time.time() - total_start_time
        
        return {
            'code': stock_code or 'UNKNOWN',
            'pre_price': pre_price,
            'current_price': enhanced_feature.base_feature.current_price,
            'price_change_pct': enhanced_feature.base_feature.price_change_pct,
            'enhanced_feature': enhanced_feature,
            'prediction': prediction,
            'timing': timing_info,
        }
        
    except Exception as e:
        import traceback
        return {
            'code': stock_code or 'UNKNOWN',
            'error': str(e),
            'traceback': traceback.format_exc(),
            'timing': {'total': time.time() - total_start_time}
        }

