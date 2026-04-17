#!/usr/bin/env python3
"""
秒成交数据规律分析工具
分析秒成交数据中的隐含规律和信息

分析维度：
1. 交易频率和节奏分析
2. 价格波动模式识别
3. 成交量分布规律
4. 买卖单交替模式
5. 大单出现规律
6. 价格跳跃分析
7. 交易时间分布
8. 异常交易检测
"""

from __future__ import annotations

from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from collections import Counter, defaultdict
from dataclasses import dataclass
import math

import numpy as np


@dataclass
class TradingPattern:
    """交易模式分析结果"""
    # 交易频率
    avg_interval_seconds: float  # 平均交易间隔（秒）
    trading_rhythm: str  # 交易节奏（密集/正常/稀疏）
    
    # 价格波动
    price_volatility: float  # 价格波动率
    price_jump_count: int  # 价格跳跃次数
    price_jump_ratio: float  # 价格跳跃比例
    
    # 成交量分布
    volume_distribution: str  # 成交量分布类型（均匀/集中/分散）
    volume_concentration: float  # 成交量集中度（0-1）
    
    # 买卖单模式
    buy_sell_pattern: str  # 买卖单模式（买入主导/卖出主导/交替/混合）
    consecutive_buy_count: int  # 连续买入次数
    consecutive_sell_count: int  # 连续卖出次数
    
    # 大单规律
    large_order_frequency: float  # 大单出现频率（次/分钟）
    large_order_timing_pattern: str  # 大单时间模式（集中/分散/随机）
    
    # 异常检测
    abnormal_trades_detected: bool  # 是否检测到异常交易
    abnormal_types: List[str]  # 异常类型列表
    
    # 隐含信息
    implied_info: List[str]  # 隐含信息列表
    confidence: float  # 分析置信度（0-1）


class TradingPatternAnalyzer:
    """交易模式分析器"""
    
    def __init__(self, large_order_threshold: int = 100):
        """
        初始化分析器
        
        Args:
            large_order_threshold: 大单阈值（手）
        """
        self.large_order_threshold = large_order_threshold
    
    def analyze(self, trading_data: List[Dict[str, Any]]) -> TradingPattern:
        """
        分析秒成交数据的规律
        
        Args:
            trading_data: 秒成交数据列表
        
        Returns:
            交易模式分析结果
        """
        if not trading_data or len(trading_data) < 3:
            return self._empty_pattern()
        
        # 1. 交易频率分析
        frequency_analysis = self._analyze_trading_frequency(trading_data)
        
        # 2. 价格波动分析
        price_analysis = self._analyze_price_patterns(trading_data)
        
        # 3. 成交量分布分析
        volume_analysis = self._analyze_volume_distribution(trading_data)
        
        # 4. 买卖单模式分析
        buy_sell_analysis = self._analyze_buy_sell_pattern(trading_data)
        
        # 5. 大单规律分析
        large_order_analysis = self._analyze_large_order_pattern(trading_data)
        
        # 6. 异常交易检测
        anomaly_analysis = self._detect_anomalies(trading_data)
        
        # 7. 综合分析和隐含信息提取
        implied_info = self._extract_implied_info(
            frequency_analysis,
            price_analysis,
            volume_analysis,
            buy_sell_analysis,
            large_order_analysis,
            anomaly_analysis
        )
        
        # 计算置信度
        confidence = self._calculate_confidence(trading_data)
        
        return TradingPattern(
            avg_interval_seconds=frequency_analysis['avg_interval'],
            trading_rhythm=frequency_analysis['rhythm'],
            price_volatility=price_analysis['volatility'],
            price_jump_count=price_analysis['jump_count'],
            price_jump_ratio=price_analysis['jump_ratio'],
            volume_distribution=volume_analysis['distribution'],
            volume_concentration=volume_analysis['concentration'],
            buy_sell_pattern=buy_sell_analysis['pattern'],
            consecutive_buy_count=buy_sell_analysis['consecutive_buy'],
            consecutive_sell_count=buy_sell_analysis['consecutive_sell'],
            large_order_frequency=large_order_analysis['frequency'],
            large_order_timing_pattern=large_order_analysis['timing_pattern'],
            abnormal_trades_detected=anomaly_analysis['detected'],
            abnormal_types=anomaly_analysis['types'],
            implied_info=implied_info,
            confidence=confidence
        )
    
    def _analyze_trading_frequency(self, trading_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析交易频率和节奏"""
        if len(trading_data) < 2:
            return {'avg_interval': 0.0, 'rhythm': '未知'}
        
        # 计算交易时间间隔
        intervals = []
        for i in range(1, len(trading_data)):
            try:
                time1_str = trading_data[i-1].get('time', '')
                time2_str = trading_data[i].get('time', '')
                
                if time1_str and time2_str:
                    time1 = datetime.strptime(time1_str, '%H:%M:%S')
                    time2 = datetime.strptime(time2_str, '%H:%M:%S')
                    interval = (time2 - time1).total_seconds()
                    if interval >= 0 and interval < 60:  # 过滤异常间隔
                        intervals.append(interval)
            except Exception:
                continue
        
        if not intervals:
            return {'avg_interval': 0.0, 'rhythm': '未知'}
        
        avg_interval = np.mean(intervals)
        
        # 判断交易节奏
        if avg_interval < 1.0:
            rhythm = '密集'
        elif avg_interval < 3.0:
            rhythm = '正常'
        elif avg_interval < 10.0:
            rhythm = '稀疏'
        else:
            rhythm = '极稀疏'
        
        return {
            'avg_interval': avg_interval,
            'rhythm': rhythm
        }
    
    def _analyze_price_patterns(self, trading_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析价格波动模式"""
        prices = [t.get('price', 0) for t in trading_data if t.get('price', 0) > 0]
        
        if len(prices) < 2:
            return {
                'volatility': 0.0,
                'jump_count': 0,
                'jump_ratio': 0.0
            }
        
        # 计算价格波动率
        price_changes = [abs(prices[i] - prices[i-1]) / prices[i-1] 
                        for i in range(1, len(prices)) if prices[i-1] > 0]
        volatility = np.std(price_changes) if price_changes else 0.0
        
        # 检测价格跳跃（价格变化超过2%）
        jump_threshold = 0.02
        jumps = [1 for change in price_changes if change > jump_threshold]
        jump_count = len(jumps)
        jump_ratio = jump_count / len(price_changes) if price_changes else 0.0
        
        return {
            'volatility': volatility,
            'jump_count': jump_count,
            'jump_ratio': jump_ratio
        }
    
    def _analyze_volume_distribution(self, trading_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析成交量分布规律"""
        volumes = [t.get('volume', 0) for t in trading_data if t.get('volume', 0) > 0]
        
        if not volumes:
            return {
                'distribution': '未知',
                'concentration': 0.0
            }
        
        # 计算成交量集中度（前20%的交易占多少成交量）
        sorted_volumes = sorted(volumes, reverse=True)
        top_20_percent_count = max(1, int(len(sorted_volumes) * 0.2))
        top_20_percent_volume = sum(sorted_volumes[:top_20_percent_count])
        total_volume = sum(volumes)
        concentration = top_20_percent_volume / total_volume if total_volume > 0 else 0.0
        
        # 判断分布类型
        if concentration > 0.6:
            distribution = '集中'
        elif concentration > 0.4:
            distribution = '中等集中'
        elif concentration > 0.2:
            distribution = '分散'
        else:
            distribution = '均匀'
        
        return {
            'distribution': distribution,
            'concentration': concentration
        }
    
    def _analyze_buy_sell_pattern(self, trading_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析买卖单交替模式"""
        trade_types = [t.get('trade_type', 0) for t in trading_data]
        
        if not trade_types:
            return {
                'pattern': '未知',
                'consecutive_buy': 0,
                'consecutive_sell': 0
            }
        
        # 统计买卖单数量
        buy_count = sum(1 for t in trade_types if t == 2)
        sell_count = sum(1 for t in trade_types if t == 1)
        total_count = len(trade_types)
        
        buy_ratio = buy_count / total_count if total_count > 0 else 0.5
        
        # 判断买卖单模式
        if buy_ratio > 0.7:
            pattern = '买入主导'
        elif buy_ratio > 0.6:
            pattern = '买入偏多'
        elif buy_ratio < 0.3:
            pattern = '卖出主导'
        elif buy_ratio < 0.4:
            pattern = '卖出偏多'
        else:
            # 检查是否交替
            is_alternating = self._check_alternating_pattern(trade_types)
            if is_alternating:
                pattern = '交替'
            else:
                pattern = '混合'
        
        # 计算连续买入/卖出次数
        consecutive_buy = self._count_consecutive(trade_types, 2)
        consecutive_sell = self._count_consecutive(trade_types, 1)
        
        return {
            'pattern': pattern,
            'consecutive_buy': consecutive_buy,
            'consecutive_sell': consecutive_sell
        }
    
    def _check_alternating_pattern(self, trade_types: List[int]) -> bool:
        """检查是否为交替模式"""
        if len(trade_types) < 3:
            return False
        
        # 检查是否大部分都是交替的
        alternating_count = 0
        for i in range(1, len(trade_types)):
            if trade_types[i] != trade_types[i-1]:
                alternating_count += 1
        
        alternating_ratio = alternating_count / (len(trade_types) - 1) if len(trade_types) > 1 else 0
        return alternating_ratio > 0.7
    
    def _count_consecutive(self, trade_types: List[int], target_type: int) -> int:
        """计算连续出现目标类型的最大次数"""
        max_consecutive = 0
        current_consecutive = 0
        
        for t in trade_types:
            if t == target_type:
                current_consecutive += 1
                max_consecutive = max(max_consecutive, current_consecutive)
            else:
                current_consecutive = 0
        
        return max_consecutive
    
    def _analyze_large_order_pattern(self, trading_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析大单出现规律"""
        # 识别大单
        large_orders = [
            (i, t) for i, t in enumerate(trading_data)
            if t.get('volume', 0) >= self.large_order_threshold
        ]
        
        if not large_orders:
            return {
                'frequency': 0.0,
                'timing_pattern': '无大单'
            }
        
        # 计算大单出现频率（次/分钟）
        total_minutes = len(trading_data) / 60.0 if len(trading_data) > 0 else 1.0
        frequency = len(large_orders) / total_minutes if total_minutes > 0 else 0.0
        
        # 分析大单时间分布
        if len(large_orders) >= 3:
            # 计算大单之间的时间间隔
            intervals = []
            for i in range(1, len(large_orders)):
                idx1 = large_orders[i-1][0]
                idx2 = large_orders[i][0]
                intervals.append(idx2 - idx1)
            
            if intervals:
                interval_std = np.std(intervals) if len(intervals) > 1 else 0
                interval_mean = np.mean(intervals) if intervals else 0
                
                # 判断时间模式
                if interval_std < interval_mean * 0.3:
                    timing_pattern = '规律'
                elif interval_std < interval_mean * 0.6:
                    timing_pattern = '相对集中'
                else:
                    timing_pattern = '随机'
            else:
                timing_pattern = '未知'
        else:
            timing_pattern = '样本不足'
        
        return {
            'frequency': frequency,
            'timing_pattern': timing_pattern
        }
    
    def _detect_anomalies(self, trading_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """检测异常交易"""
        anomalies = []
        
        if len(trading_data) < 3:
            return {
                'detected': False,
                'types': []
            }
        
        prices = [t.get('price', 0) for t in trading_data if t.get('price', 0) > 0]
        volumes = [t.get('volume', 0) for t in trading_data if t.get('volume', 0) > 0]
        
        if not prices or not volumes:
            return {
                'detected': False,
                'types': []
            }
        
        # 1. 检测异常价格跳跃
        price_changes = [abs(prices[i] - prices[i-1]) / prices[i-1] 
                        for i in range(1, len(prices)) if prices[i-1] > 0]
        if price_changes:
            avg_change = np.mean(price_changes)
            std_change = np.std(price_changes)
            for i, change in enumerate(price_changes):
                if change > avg_change + 3 * std_change:  # 超过3倍标准差
                    anomalies.append('异常价格跳跃')
                    break
        
        # 2. 检测异常成交量
        if volumes:
            avg_volume = np.mean(volumes)
            std_volume = np.std(volumes)
            for vol in volumes:
                if vol > avg_volume + 5 * std_volume:  # 超过5倍标准差
                    anomalies.append('异常成交量')
                    break
        
        # 3. 检测异常交易频率
        intervals = []
        for i in range(1, len(trading_data)):
            try:
                time1_str = trading_data[i-1].get('time', '')
                time2_str = trading_data[i].get('time', '')
                if time1_str and time2_str:
                    time1 = datetime.strptime(time1_str, '%H:%M:%S')
                    time2 = datetime.strptime(time2_str, '%H:%M:%S')
                    interval = (time2 - time1).total_seconds()
                    if 0 <= interval < 60:
                        intervals.append(interval)
            except Exception:
                continue
        
        if intervals:
            avg_interval = np.mean(intervals)
            for interval in intervals:
                if interval < avg_interval * 0.1:  # 异常快速交易
                    anomalies.append('异常交易频率')
                    break
        
        # 4. 检测价格异常（价格不在合理范围内）
        if prices:
            price_min = min(prices)
            price_max = max(prices)
            price_range = price_max - price_min
            if price_range > 0:
                for price in prices:
                    # 如果价格偏离均值超过20%，可能是异常
                    price_mean = np.mean(prices)
                    if abs(price - price_mean) / price_mean > 0.2:
                        anomalies.append('异常价格')
                        break
        
        return {
            'detected': len(anomalies) > 0,
            'types': list(set(anomalies))  # 去重
        }
    
    def _extract_implied_info(
        self,
        frequency: Dict[str, Any],
        price: Dict[str, Any],
        volume: Dict[str, Any],
        buy_sell: Dict[str, Any],
        large_order: Dict[str, Any],
        anomaly: Dict[str, Any]
    ) -> List[str]:
        """提取隐含信息"""
        info = []
        
        # 1. 交易节奏信息
        if frequency['rhythm'] == '密集':
            info.append("交易活跃，市场关注度高")
        elif frequency['rhythm'] == '稀疏':
            info.append("交易清淡，可能横盘或观望")
        
        # 2. 价格波动信息
        if price['jump_ratio'] > 0.1:
            info.append(f"价格波动较大，跳跃比例{price['jump_ratio']*100:.1f}%")
        if price['volatility'] > 0.01:
            info.append("价格波动率高，注意风险")
        
        # 3. 成交量分布信息
        if volume['concentration'] > 0.6:
            info.append("成交量高度集中，可能存在主力操作")
        elif volume['concentration'] < 0.2:
            info.append("成交量分布均匀，散户参与度高")
        
        # 4. 买卖单模式信息
        if buy_sell['pattern'] == '买入主导':
            info.append("买入力量占主导，看涨信号")
        elif buy_sell['pattern'] == '卖出主导':
            info.append("卖出力量占主导，看跌信号")
        elif buy_sell['pattern'] == '交替':
            info.append("买卖单交替，多空博弈激烈")
        
        if buy_sell['consecutive_buy'] >= 5:
            info.append(f"连续{buy_sell['consecutive_buy']}笔买入，买入意愿强烈")
        if buy_sell['consecutive_sell'] >= 5:
            info.append(f"连续{buy_sell['consecutive_sell']}笔卖出，卖出压力大")
        
        # 5. 大单规律信息
        if large_order['frequency'] > 2:
            info.append(f"大单频繁出现（{large_order['frequency']:.1f}次/分钟），主力活跃")
        if large_order['timing_pattern'] == '规律':
            info.append("大单出现有规律，可能是程序化交易或主力操作")
        
        # 6. 异常信息
        if anomaly['detected']:
            info.append(f"检测到异常交易：{', '.join(anomaly['types'])}")
        
        return info
    
    def _calculate_confidence(self, trading_data: List[Dict[str, Any]]) -> float:
        """计算分析置信度"""
        if not trading_data or len(trading_data) < 10:
            return 0.3
        
        # 数据量越大，置信度越高
        data_quality = min(1.0, len(trading_data) / 100.0)
        
        # 数据完整性
        valid_count = sum(1 for t in trading_data 
                         if t.get('price', 0) > 0 and t.get('volume', 0) > 0)
        completeness = valid_count / len(trading_data) if trading_data else 0
        
        # 综合置信度
        confidence = (data_quality * 0.5 + completeness * 0.5)
        return min(1.0, max(0.0, confidence))
    
    def _empty_pattern(self) -> TradingPattern:
        """返回空的分析结果"""
        return TradingPattern(
            avg_interval_seconds=0.0,
            trading_rhythm='未知',
            price_volatility=0.0,
            price_jump_count=0,
            price_jump_ratio=0.0,
            volume_distribution='未知',
            volume_concentration=0.0,
            buy_sell_pattern='未知',
            consecutive_buy_count=0,
            consecutive_sell_count=0,
            large_order_frequency=0.0,
            large_order_timing_pattern='未知',
            abnormal_trades_detected=False,
            abnormal_types=[],
            implied_info=[],
            confidence=0.0
        )


def analyze_trading_patterns(
    trading_data: List[Dict[str, Any]],
    large_order_threshold: int = 100
) -> TradingPattern:
    """
    分析秒成交数据的规律
    
    Args:
        trading_data: 秒成交数据列表
        large_order_threshold: 大单阈值（手）
    
    Returns:
        交易模式分析结果
    """
    analyzer = TradingPatternAnalyzer(large_order_threshold=large_order_threshold)
    return analyzer.analyze(trading_data)

