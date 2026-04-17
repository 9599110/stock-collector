#!/usr/bin/env python3
"""
资金分类分析工具
根据资金流入数据在秒成交数据中拆解出主力、超大单、大单、中单、小单分布位置，推断其意图

分析维度：
1. 按金额分类：超大单、大单、中单、小单
2. 价格分布：不同资金类型在价格区间中的分布
3. 时间分布：不同资金类型的时间分布规律
4. 意图推断：建仓、出货、洗盘、拉升等
"""

from __future__ import annotations

from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class FundClassification:
    """资金分类统计"""
    # 超大单（> 50万）
    super_large_buy_count: int = 0
    super_large_sell_count: int = 0
    super_large_buy_amount: float = 0.0
    super_large_sell_amount: float = 0.0
    super_large_buy_volume: int = 0
    super_large_sell_volume: int = 0
    
    # 大单（20-50万）
    large_buy_count: int = 0
    large_sell_count: int = 0
    large_buy_amount: float = 0.0
    large_sell_amount: float = 0.0
    large_buy_volume: int = 0
    large_sell_volume: int = 0
    
    # 中单（5-20万）
    medium_buy_count: int = 0
    medium_sell_count: int = 0
    medium_buy_amount: float = 0.0
    medium_sell_amount: float = 0.0
    medium_buy_volume: int = 0
    medium_sell_volume: int = 0
    
    # 小单（< 5万）
    small_buy_count: int = 0
    small_sell_count: int = 0
    small_buy_amount: float = 0.0
    small_sell_amount: float = 0.0
    small_buy_volume: int = 0
    small_sell_volume: int = 0


@dataclass
class PriceDistribution:
    """价格分布统计"""
    price_range: str  # 价格区间
    fund_type: str  # 资金类型（主力/超大单/大单/中单/小单）
    buy_count: int  # 买入次数
    sell_count: int  # 卖出次数
    buy_amount: float  # 买入金额
    sell_amount: float  # 卖出金额
    net_amount: float  # 净流入金额
    avg_price: float  # 平均成交价格


@dataclass
class IntentAnalysis:
    """意图分析结果"""
    fund_type: str  # 资金类型
    intent: str  # 意图（建仓/出货/洗盘/拉升/护盘/观望）
    confidence: float  # 置信度（0-1）
    evidence: List[str]  # 证据列表
    price_range: str  # 主要操作价格区间
    time_pattern: str  # 时间模式


class FundClassificationAnalyzer:
    """资金分类分析器"""
    
    def __init__(self):
        """初始化分析器"""
        # 动态阈值（根据数据计算）
        self.super_large_threshold = 0.0  # 超大单阈值
        self.large_threshold = 0.0  # 大单阈值
        self.medium_threshold = 0.0  # 中单阈值
    
    def calculate_dynamic_thresholds(
        self,
        trading_data: List[Dict[str, Any]]
    ) -> Dict[str, float]:
        """
        根据秒成交数据动态计算资金分类阈值
        
        使用分位数方法：
        - 超大单：金额 > 90分位数
        - 大单：金额在70-90分位数之间
        - 中单：金额在30-70分位数之间
        - 小单：金额 < 30分位数
        
        Args:
            trading_data: 秒成交数据列表
        
        Returns:
            包含阈值的字典
        """
        # 计算所有交易的成交金额
        amounts = []
        for trade in trading_data:
            price = trade.get('price', 0)
            volume = trade.get('volume', 0)
            
            if price > 0 and volume > 0:
                amount = price * volume * 100  # 价格 * 手数 * 100（1手=100股）
                amounts.append(amount)
        
        if not amounts:
            # 如果没有数据，使用默认阈值
            return {
                'super_large': 500000,
                'large': 200000,
                'medium': 50000
            }
        
        # 计算分位数
        amounts_array = np.array(amounts)
        
        # 使用分位数划分
        # 超大单：> 90分位数
        # 大单：70-90分位数
        # 中单：30-70分位数
        # 小单：< 30分位数
        super_large_threshold = float(np.percentile(amounts_array, 90))
        large_threshold = float(np.percentile(amounts_array, 70))
        medium_threshold = float(np.percentile(amounts_array, 30))
        
        # 确保阈值递增（super_large > large > medium）
        # 如果分位数计算导致阈值不递增，进行调整
        if super_large_threshold <= large_threshold:
            # 如果超大单阈值 <= 大单阈值，将超大单阈值设为大单阈值的1.2倍
            super_large_threshold = large_threshold * 1.2
        if large_threshold <= medium_threshold:
            # 如果大单阈值 <= 中单阈值，将大单阈值设为中单阈值的1.2倍
            large_threshold = medium_threshold * 1.2
            # 同时调整超大单阈值
            if super_large_threshold <= large_threshold:
                super_large_threshold = large_threshold * 1.2
        
        self.super_large_threshold = float(super_large_threshold)
        self.large_threshold = float(large_threshold)
        self.medium_threshold = float(medium_threshold)
        
        return {
            'super_large': self.super_large_threshold,
            'large': self.large_threshold,
            'medium': self.medium_threshold
        }
    
    def classify_trades(
        self,
        trading_data: List[Dict[str, Any]]
    ) -> Tuple[FundClassification, List[Dict[str, Any]], Dict[str, float]]:
        """
        对秒成交数据进行资金分类
        
        Args:
            trading_data: 秒成交数据列表
        
        Returns:
            (资金分类统计, 带分类标签的交易数据, 动态阈值字典)
        """
        # 首先计算动态阈值
        thresholds = self.calculate_dynamic_thresholds(trading_data)
        
        classification = FundClassification()
        classified_trades = []
        
        for trade in trading_data:
            price = trade.get('price', 0)
            volume = trade.get('volume', 0)
            trade_type = trade.get('trade_type', 0)  # 1=卖出, 2=买入
            
            if price <= 0 or volume <= 0:
                continue
            
            # 计算成交金额（元）
            amount = price * volume * 100  # 价格 * 手数 * 100（1手=100股）
            
            # 判断资金类型（使用动态阈值）
            # 注意：阈值应该是 super_large > large > medium
            if amount >= thresholds['super_large']:
                fund_type = 'super_large'
            elif amount >= thresholds['large']:
                fund_type = 'large'
            elif amount >= thresholds['medium']:
                fund_type = 'medium'
            else:
                fund_type = 'small'
            
            # 添加分类标签
            trade_with_class = trade.copy()
            trade_with_class['fund_type'] = fund_type
            trade_with_class['amount'] = amount
            classified_trades.append(trade_with_class)
            
            # 统计分类
            if trade_type == 2:  # 买入
                if fund_type == 'super_large':
                    classification.super_large_buy_count += 1
                    classification.super_large_buy_amount += amount
                    classification.super_large_buy_volume += volume
                elif fund_type == 'large':
                    classification.large_buy_count += 1
                    classification.large_buy_amount += amount
                    classification.large_buy_volume += volume
                elif fund_type == 'medium':
                    classification.medium_buy_count += 1
                    classification.medium_buy_amount += amount
                    classification.medium_buy_volume += volume
                else:  # small
                    classification.small_buy_count += 1
                    classification.small_buy_amount += amount
                    classification.small_buy_volume += volume
            elif trade_type == 1:  # 卖出
                if fund_type == 'super_large':
                    classification.super_large_sell_count += 1
                    classification.super_large_sell_amount += amount
                    classification.super_large_sell_volume += volume
                elif fund_type == 'large':
                    classification.large_sell_count += 1
                    classification.large_sell_amount += amount
                    classification.large_sell_volume += volume
                elif fund_type == 'medium':
                    classification.medium_sell_count += 1
                    classification.medium_sell_amount += amount
                    classification.medium_sell_volume += volume
                else:  # small
                    classification.small_sell_count += 1
                    classification.small_sell_amount += amount
                    classification.small_sell_volume += volume
        
        return classification, classified_trades, thresholds
    
    def analyze_price_distribution(
        self,
        classified_trades: List[Dict[str, Any]],
        num_segments: int = 10
    ) -> List[PriceDistribution]:
        """
        分析不同资金类型在价格区间中的分布
        
        Args:
            classified_trades: 带分类标签的交易数据
            num_segments: 价格分段数量
        
        Returns:
            价格分布统计列表
        """
        if not classified_trades:
            return []
        
        # 提取价格范围
        prices = [t['price'] for t in classified_trades if t.get('price', 0) > 0]
        if not prices:
            return []
        
        min_price = min(prices)
        max_price = max(prices)
        price_range_size = (max_price - min_price) / num_segments if max_price > min_price else 0
        
        # 按资金类型和价格区间统计
        distribution_map = defaultdict(lambda: {
            'buy_count': 0,
            'sell_count': 0,
            'buy_amount': 0.0,
            'sell_amount': 0.0,
            'buy_prices': [],
            'sell_prices': []
        })
        
        for trade in classified_trades:
            price = trade.get('price', 0)
            amount = trade.get('amount', 0)
            trade_type = trade.get('trade_type', 0)
            fund_type = trade.get('fund_type', '')
            
            if price <= 0 or not fund_type:
                continue
            
            # 确定价格区间
            if price_range_size > 0:
                segment_idx = int((price - min_price) / price_range_size)
                segment_idx = min(segment_idx, num_segments - 1)
                price_start = min_price + segment_idx * price_range_size
                price_end = min_price + (segment_idx + 1) * price_range_size
            else:
                price_start = min_price
                price_end = max_price
            
            price_range_str = f"{price_start:.2f}-{price_end:.2f}"
            key = f"{fund_type}_{price_range_str}"
            
            if trade_type == 2:  # 买入
                distribution_map[key]['buy_count'] += 1
                distribution_map[key]['buy_amount'] += amount
                distribution_map[key]['buy_prices'].append(price)
            elif trade_type == 1:  # 卖出
                distribution_map[key]['sell_count'] += 1
                distribution_map[key]['sell_amount'] += amount
                distribution_map[key]['sell_prices'].append(price)
        
        # 构建结果
        distributions = []
        for key, stats in distribution_map.items():
            fund_type, price_range = key.split('_', 1)
            
            # 计算平均价格
            all_prices = stats['buy_prices'] + stats['sell_prices']
            avg_price = np.mean(all_prices) if all_prices else 0.0
            
            distributions.append(PriceDistribution(
                price_range=price_range,
                fund_type=fund_type,
                buy_count=stats['buy_count'],
                sell_count=stats['sell_count'],
                buy_amount=stats['buy_amount'],
                sell_amount=stats['sell_amount'],
                net_amount=stats['buy_amount'] - stats['sell_amount'],
                avg_price=avg_price
            ))
        
        return sorted(distributions, key=lambda x: (x.fund_type, x.price_range))
    
    def analyze_time_distribution(
        self,
        classified_trades: List[Dict[str, Any]]
    ) -> Dict[str, Dict[str, Any]]:
        """
        分析不同资金类型的时间分布
        
        Args:
            classified_trades: 带分类标签的交易数据
        
        Returns:
            时间分布统计字典
        """
        time_stats = defaultdict(lambda: {
            'buy_count': 0,
            'sell_count': 0,
            'buy_amount': 0.0,
            'sell_amount': 0.0,
            'times': []
        })
        
        for trade in classified_trades:
            time_str = trade.get('time', '')
            amount = trade.get('amount', 0)
            trade_type = trade.get('trade_type', 0)
            fund_type = trade.get('fund_type', '')
            
            if not time_str or not fund_type:
                continue
            
            key = fund_type
            
            if trade_type == 2:  # 买入
                time_stats[key]['buy_count'] += 1
                time_stats[key]['buy_amount'] += amount
                time_stats[key]['times'].append(time_str)
            elif trade_type == 1:  # 卖出
                time_stats[key]['sell_count'] += 1
                time_stats[key]['sell_amount'] += amount
                time_stats[key]['times'].append(time_str)
        
        # 计算时间集中度
        result = {}
        for fund_type, stats in time_stats.items():
            times = stats['times']
            if times:
                # 简单的时间集中度：计算时间间隔的方差
                try:
                    time_objs = [datetime.strptime(t, '%H:%M:%S') for t in times]
                    intervals = []
                    for i in range(1, len(time_objs)):
                        interval = (time_objs[i] - time_objs[i-1]).total_seconds()
                        if 0 <= interval < 60:  # 过滤异常间隔
                            intervals.append(interval)
                    
                    if intervals:
                        interval_std = np.std(intervals) if len(intervals) > 1 else 0
                        interval_mean = np.mean(intervals) if intervals else 0
                        concentration = 1 - (interval_std / interval_mean) if interval_mean > 0 else 0
                    else:
                        concentration = 0.0
                except Exception:
                    concentration = 0.0
            else:
                concentration = 0.0
            
            result[fund_type] = {
                'buy_count': stats['buy_count'],
                'sell_count': stats['sell_count'],
                'buy_amount': stats['buy_amount'],
                'sell_amount': stats['sell_amount'],
                'net_amount': stats['buy_amount'] - stats['sell_amount'],
                'time_concentration': max(0.0, min(1.0, concentration))
            }
        
        return result
    
    def infer_intent(
        self,
        classification: FundClassification,
        price_distributions: List[PriceDistribution],
        time_distributions: Dict[str, Dict[str, Any]],
        current_price: float
    ) -> List[IntentAnalysis]:
        """
        推断不同资金类型的意图
        
        Args:
            classification: 资金分类统计
            price_distributions: 价格分布统计
            time_distributions: 时间分布统计
            current_price: 当前价格
        
        Returns:
            意图分析结果列表
        """
        intents = []
        
        # 分析各类资金
        fund_types = [
            ('super_large', '超大单'),
            ('large', '大单'),
            ('medium', '中单'),
            ('small', '小单')
        ]
        
        for fund_type_key, fund_type_name in fund_types:
            # 获取统计数据
            if fund_type_key == 'super_large':
                buy_amount = classification.super_large_buy_amount
                sell_amount = classification.super_large_sell_amount
                buy_count = classification.super_large_buy_count
                sell_count = classification.super_large_sell_count
            elif fund_type_key == 'large':
                buy_amount = classification.large_buy_amount
                sell_amount = classification.large_sell_amount
                buy_count = classification.large_buy_count
                sell_count = classification.large_sell_count
            elif fund_type_key == 'medium':
                buy_amount = classification.medium_buy_amount
                sell_amount = classification.medium_sell_amount
                buy_count = classification.medium_buy_count
                sell_count = classification.medium_sell_count
            else:  # small
                buy_amount = classification.small_buy_amount
                sell_amount = classification.small_sell_amount
                buy_count = classification.small_buy_count
                sell_count = classification.small_sell_count
            
            net_amount = buy_amount - sell_amount
            total_amount = buy_amount + sell_amount
            
            if total_amount == 0:
                continue
            
            # 计算净流入比例
            net_ratio = (net_amount / total_amount * 100) if total_amount > 0 else 0
            
            # 获取价格分布
            fund_price_dists = [d for d in price_distributions if d.fund_type == fund_type_key]
            
            # 获取主要操作价格区间
            if fund_price_dists:
                # 找出净流入最大的价格区间
                main_dist = max(fund_price_dists, key=lambda x: abs(x.net_amount))
                price_range = main_dist.price_range
                avg_price = main_dist.avg_price
            else:
                price_range = "未知"
                avg_price = current_price
            
            # 获取时间分布
            time_stats = time_distributions.get(fund_type_key, {})
            time_concentration = time_stats.get('time_concentration', 0.0)
            time_pattern = "规律" if time_concentration > 0.7 else "分散" if time_concentration > 0.3 else "随机"
            
            # 推断意图
            intent, confidence, evidence = self._infer_single_intent(
                fund_type_key=fund_type_key,
                net_ratio=net_ratio,
                buy_amount=buy_amount,
                sell_amount=sell_amount,
                buy_count=buy_count,
                sell_count=sell_count,
                avg_price=avg_price,
                current_price=current_price,
                time_concentration=time_concentration
            )
            
            intents.append(IntentAnalysis(
                fund_type=fund_type_name,
                intent=intent,
                confidence=confidence,
                evidence=evidence,
                price_range=price_range,
                time_pattern=time_pattern
            ))
        
        return intents
    
    def _infer_single_intent(
        self,
        fund_type_key: str,
        net_ratio: float,
        buy_amount: float,
        sell_amount: float,
        buy_count: int,
        sell_count: int,
        avg_price: float,
        current_price: float,
        time_concentration: float
    ) -> Tuple[str, float, List[str]]:
        """
        推断单个资金类型的意图
        
        Returns:
            (意图, 置信度, 证据列表)
        """
        evidence = []
        confidence = 0.5
        
        # 判断资金流向
        if net_ratio > 30:
            # 大幅净流入
            if fund_type_key in ['super_large', 'large']:
                # 主力大幅流入
                if avg_price < current_price * 0.98:
                    intent = "建仓"
                    confidence = 0.8
                    evidence.append(f"主力净流入{net_ratio:.1f}%，在低位{avg_price:.2f}元大量买入")
                elif avg_price > current_price * 1.02:
                    intent = "拉升"
                    confidence = 0.85
                    evidence.append(f"主力净流入{net_ratio:.1f}%，在高位{avg_price:.2f}元主动买入")
                else:
                    intent = "建仓"
                    confidence = 0.75
                    evidence.append(f"主力净流入{net_ratio:.1f}%，在当前价位附近买入")
            else:
                intent = "跟风买入"
                confidence = 0.6
                evidence.append(f"净流入{net_ratio:.1f}%，散户跟风买入")
        elif net_ratio > 10:
            # 小幅净流入
            if fund_type_key in ['super_large', 'large']:
                intent = "护盘"
                confidence = 0.7
                evidence.append(f"主力小幅净流入{net_ratio:.1f}%，可能护盘")
            else:
                intent = "观望"
                confidence = 0.5
                evidence.append(f"小幅净流入{net_ratio:.1f}%")
        elif net_ratio < -30:
            # 大幅净流出
            if fund_type_key in ['super_large', 'large']:
                intent = "出货"
                confidence = 0.85
                evidence.append(f"主力净流出{abs(net_ratio):.1f}%，大量卖出")
            else:
                intent = "恐慌卖出"
                confidence = 0.6
                evidence.append(f"净流出{abs(net_ratio):.1f}%，散户恐慌卖出")
        elif net_ratio < -10:
            # 小幅净流出
            if fund_type_key in ['super_large', 'large']:
                intent = "减仓"
                confidence = 0.7
                evidence.append(f"主力小幅净流出{abs(net_ratio):.1f}%，可能减仓")
            else:
                intent = "观望"
                confidence = 0.5
                evidence.append(f"小幅净流出{abs(net_ratio):.1f}%")
        else:
            # 平衡
            if buy_count > 0 and sell_count > 0 and abs(buy_count - sell_count) < max(buy_count, sell_count) * 0.3:
                intent = "洗盘"
                confidence = 0.75
                evidence.append(f"买卖平衡，可能洗盘")
            else:
                intent = "观望"
                confidence = 0.5
                evidence.append(f"资金流向平衡")
        
        # 时间集中度影响
        if time_concentration > 0.7:
            evidence.append("交易时间集中，可能是有计划的操作")
            confidence += 0.1
        elif time_concentration < 0.3:
            evidence.append("交易时间分散，可能是随机交易")
            confidence -= 0.1
        
        confidence = max(0.3, min(0.95, confidence))
        
        return intent, confidence, evidence


def analyze_fund_classification(
    trading_data: List[Dict[str, Any]],
    current_price: float,
    num_price_segments: int = 10
) -> Dict[str, Any]:
    """
    分析资金分类和意图
    
    Args:
        trading_data: 秒成交数据列表
        current_price: 当前价格
        num_price_segments: 价格分段数量
    
    Returns:
        分析结果字典，包含：
        - classification: 资金分类统计
        - classified_trades: 带分类标签的交易数据
        - price_distributions: 价格分布统计
        - time_distributions: 时间分布统计
        - intents: 意图分析结果
        - thresholds: 动态计算的阈值
    """
    analyzer = FundClassificationAnalyzer()
    
    # 1. 资金分类（返回分类结果、带标签的交易数据和动态阈值）
    classification, classified_trades, thresholds = analyzer.classify_trades(trading_data)
    
    # 2. 价格分布分析
    price_distributions = analyzer.analyze_price_distribution(
        classified_trades,
        num_segments=num_price_segments
    )
    
    # 3. 时间分布分析
    time_distributions = analyzer.analyze_time_distribution(classified_trades)
    
    # 4. 意图推断
    intents = analyzer.infer_intent(
        classification,
        price_distributions,
        time_distributions,
        current_price
    )
    
    return {
        'classification': classification,
        'classified_trades': classified_trades,
        'price_distributions': price_distributions,
        'time_distributions': time_distributions,
        'intents': intents,
        'thresholds': thresholds  # 添加动态阈值
    }

