#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每秒成交数据智能分段资金流向分析工具

作为收益率100倍的资深基金经理，对每秒成交数据进行深度分析：
1. 每秒数据分析：价格、成交量、资金流向
2. 智能分段：按连续流入/流出自动分段（而非固定时段）
3. 分段评估：速度、价格跨度、资金强度等指标

核心思想：
- 资金流向具有连续性特征，应该按连续流入/流出的自然段进行分析
- 通过速度和价格跨度评估资金流向的强度和质量
- 识别主力资金的操作模式和节奏

用法:
    python scripts/analyze/per_second_flow_segments.py <log_file> [--market 0|1]
    python scripts/analyze/per_second_flow_segments.py 300345.log --market 0
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Tuple, Optional
from collections import deque
from pathlib import Path

from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from stock_collector.data import (
    parse_log_file,
    split_auction_and_trading_data,
)


@dataclass
class PerSecondData:
    """每秒交易数据"""
    time: str  # 时间戳，格式: HH:MM:SS
    price: float  # 成交价格
    volume: int  # 成交量（手）
    buy_sell: int  # 买卖方向：2=买入，1=卖出
    buy_volume: int = 0  # 买入量
    sell_volume: int = 0  # 卖出量
    net_flow: int = 0  # 净流入（买入-卖出）
    
    def __post_init__(self):
        """初始化买卖量和净流入"""
        if self.buy_sell == 2:  # 买入
            self.buy_volume = self.volume
            self.net_flow = self.volume
        else:  # 卖出
            self.sell_volume = self.volume
            self.net_flow = -self.volume


@dataclass
class FlowSegment:
    """资金流向分段"""
    segment_id: int  # 分段ID
    direction: str  # 流向方向: 'inflow' (流入) 或 'outflow' (流出)
    start_time: str  # 开始时间
    end_time: str  # 结束时间
    duration_seconds: int  # 持续时间（秒）
    
    # 价格信息
    start_price: float  # 起始价格
    end_price: float  # 结束价格
    min_price: float  # 最低价格
    max_price: float  # 最高价格
    price_span: float  # 价格跨度（最高-最低）
    price_change: float  # 价格变化（结束-起始）
    price_change_pct: float  # 价格变化百分比
    
    # 成交量信息
    total_volume: int  # 总成交量
    buy_volume: int  # 买入量
    sell_volume: int  # 卖出量
    net_flow: int  # 净流入
    
    # 速度指标
    volume_speed: float  # 成交量速度（手/秒）
    flow_speed: float  # 资金流向速度（净流入/秒）
    price_speed: float  # 价格变化速度（元/秒）
    
    # 强度指标
    flow_intensity: float  # 资金流向强度（净流入/总成交量）
    price_intensity: float  # 价格强度（价格变化/成交量）
    
    # 数据点
    data_points: List[PerSecondData] = field(default_factory=list)
    
    def calculate_metrics(self):
        """计算分段指标"""
        if not self.data_points:
            return
        
        # 价格信息
        prices = [d.price for d in self.data_points]
        self.min_price = min(prices)
        self.max_price = max(prices)
        self.start_price = prices[0]
        self.end_price = prices[-1]
        self.price_span = self.max_price - self.min_price
        self.price_change = self.end_price - self.start_price
        self.price_change_pct = (self.price_change / self.start_price * 100) if self.start_price > 0 else 0
        
        # 成交量信息
        self.total_volume = sum(d.volume for d in self.data_points)
        self.buy_volume = sum(d.buy_volume for d in self.data_points)
        self.sell_volume = sum(d.sell_volume for d in self.data_points)
        self.net_flow = sum(d.net_flow for d in self.data_points)
        
        # 计算持续时间（如果还未设置）
        if self.duration_seconds == 0:
            try:
                from datetime import datetime
                start = datetime.strptime(self.start_time, "%H:%M:%S")
                end = datetime.strptime(self.end_time, "%H:%M:%S")
                if end >= start:
                    self.duration_seconds = max(int((end - start).total_seconds()) + 1, len(self.data_points))
                else:
                    self.duration_seconds = len(self.data_points)
            except Exception:
                self.duration_seconds = len(self.data_points)
        
        # 速度指标
        if self.duration_seconds > 0:
            self.volume_speed = self.total_volume / self.duration_seconds
            self.flow_speed = abs(self.net_flow) / self.duration_seconds
            self.price_speed = abs(self.price_change) / self.duration_seconds
        else:
            self.volume_speed = 0
            self.flow_speed = 0
            self.price_speed = 0
        
        # 强度指标
        if self.total_volume > 0:
            self.flow_intensity = abs(self.net_flow) / self.total_volume
            self.price_intensity = abs(self.price_change) / self.total_volume if self.total_volume > 0 else 0
        else:
            self.flow_intensity = 0
            self.price_intensity = 0


class PerSecondFlowAnalyzer:
    """每秒资金流向分析器"""
    
    def __init__(self, min_segment_seconds: int = 3, direction_threshold: float = 0.1):
        """
        初始化分析器
        
        Args:
            min_segment_seconds: 最小分段时长（秒），少于此时长不单独分段
            direction_threshold: 方向判断阈值，净流入占比超过此值才判断为流入/流出
        """
        self.min_segment_seconds = min_segment_seconds
        self.direction_threshold = direction_threshold
    
    def parse_per_second_data(self, trading_data: List[Dict]) -> List[PerSecondData]:
        """
        解析每秒交易数据
        
        Args:
            trading_data: 交易数据列表（字典格式），包含 time, price, volume, trade_type
        
        Returns:
            每秒数据列表
        """
        per_second_data = []
        
        for item in trading_data:
            time_str = item.get('time', '')
            price = item.get('price', 0.0)
            volume = item.get('volume', 0)
            trade_type = item.get('trade_type', 0)
            
            # trade_type: 2=买入, 1=卖出
            data = PerSecondData(
                time=time_str,
                price=price,
                volume=volume,
                buy_sell=trade_type
            )
            per_second_data.append(data)
        
        return per_second_data
    
    def segment_by_continuous_flow(
        self, 
        per_second_data: List[PerSecondData],
        window_size: int = 5
    ) -> List[FlowSegment]:
        """
        按连续流入/流出智能分段
        
        算法思路：
        1. 使用滑动窗口判断当前资金流向方向
        2. 当方向改变时，开始新的分段
        3. 过滤掉过短的分段
        
        Args:
            per_second_data: 每秒数据列表
            window_size: 滑动窗口大小（秒），用于判断流向方向
        
        Returns:
            分段列表
        """
        if not per_second_data:
            return []
        
        segments = []
        current_segment = None
        segment_id = 1
        
        # 使用滑动窗口计算当前方向
        window = deque(maxlen=window_size)
        
        for i, data in enumerate(per_second_data):
            window.append(data)
            
            if len(window) < window_size and i < len(per_second_data) - 1:
                # 窗口未填满，继续收集数据
                if current_segment is None:
                    # 开始新分段
                    current_segment = FlowSegment(
                        segment_id=segment_id,
                        direction='unknown',
                        start_time=data.time,
                        end_time=data.time,
                        duration_seconds=0,
                        start_price=0,
                        end_price=0,
                        min_price=0,
                        max_price=0,
                        price_span=0,
                        price_change=0,
                        price_change_pct=0,
                        total_volume=0,
                        buy_volume=0,
                        sell_volume=0,
                        net_flow=0,
                        volume_speed=0,
                        flow_speed=0,
                        price_speed=0,
                        flow_intensity=0,
                        price_intensity=0,
                        data_points=[]
                    )
                current_segment.data_points.append(data)
                current_segment.end_time = data.time
                continue
            
            # 计算窗口内的净流入占比
            window_buy = sum(d.buy_volume for d in window)
            window_sell = sum(d.sell_volume for d in window)
            window_total = window_buy + window_sell
            
            if window_total == 0:
                direction = 'unknown'
            else:
                net_flow_ratio = (window_buy - window_sell) / window_total
                if net_flow_ratio >= self.direction_threshold:
                    direction = 'inflow'
                elif net_flow_ratio <= -self.direction_threshold:
                    direction = 'outflow'
                else:
                    direction = 'neutral'
            
            # 判断是否需要开始新分段
            if current_segment is None:
                # 开始新分段
                current_segment = FlowSegment(
                    segment_id=segment_id,
                    direction=direction,
                    start_time=data.time,
                    end_time=data.time,
                    duration_seconds=0,
                    start_price=0,
                    end_price=0,
                    min_price=0,
                    max_price=0,
                    price_span=0,
                    price_change=0,
                    price_change_pct=0,
                    total_volume=0,
                    buy_volume=0,
                    sell_volume=0,
                    net_flow=0,
                    volume_speed=0,
                    flow_speed=0,
                    price_speed=0,
                    flow_intensity=0,
                    price_intensity=0,
                    data_points=[]
                )
            elif current_segment.direction != direction and direction != 'neutral':
                # 方向改变，结束当前分段
                current_segment.calculate_metrics()
                current_segment.duration_seconds = self._calculate_duration(
                    current_segment.start_time,
                    current_segment.end_time,
                    current_segment.data_points
                )
                
                # 只保存满足最小时长的分段
                if current_segment.duration_seconds >= self.min_segment_seconds:
                    segments.append(current_segment)
                
                # 开始新分段
                segment_id += 1
                current_segment = FlowSegment(
                    segment_id=segment_id,
                    direction=direction,
                    start_time=data.time,
                    end_time=data.time,
                    duration_seconds=0,
                    start_price=0,
                    end_price=0,
                    min_price=0,
                    max_price=0,
                    price_span=0,
                    price_change=0,
                    price_change_pct=0,
                    total_volume=0,
                    buy_volume=0,
                    sell_volume=0,
                    net_flow=0,
                    volume_speed=0,
                    flow_speed=0,
                    price_speed=0,
                    flow_intensity=0,
                    price_intensity=0,
                    data_points=[]
                )
            
            # 添加数据到当前分段
            if current_segment:
                current_segment.data_points.append(data)
                current_segment.end_time = data.time
        
        # 处理最后一个分段
        if current_segment:
            current_segment.calculate_metrics()
            current_segment.duration_seconds = self._calculate_duration(
                current_segment.start_time,
                current_segment.end_time,
                current_segment.data_points
            )
            if current_segment.duration_seconds >= self.min_segment_seconds:
                segments.append(current_segment)
        
        return segments
    
    def _calculate_duration(self, start_time: str, end_time: str, data_points: List[PerSecondData]) -> int:
        """计算两个时间之间的秒数（基于数据点数量）"""
        try:
            # 使用数据点数量作为更准确的持续时间
            # 因为数据是按实际成交记录的，不是严格的每秒
            if len(data_points) <= 1:
                return 1
            
            # 计算时间跨度
            start = datetime.strptime(start_time, "%H:%M:%S")
            end = datetime.strptime(end_time, "%H:%M:%S")
            
            # 如果是跨日，需要考虑，这里简化处理
            if end < start:
                # 假设是同一天，可能是数据问题
                return len(data_points)
            
            seconds = int((end - start).total_seconds())
            # 如果计算出的秒数过小，使用数据点数量
            return max(seconds, len(data_points))
        except Exception:
            # 如果时间解析失败，使用数据点数量
            return max(len(data_points), 1)
    
    def evaluate_segment_quality(self, segment: FlowSegment) -> Dict[str, any]:
        """
        评估分段质量
        
        根据速度、价格跨度等指标评估资金流向的质量
        
        Returns:
            质量评估字典
        """
        quality = {
            'score': 0.0,  # 综合评分 0-100
            'speed_level': 'low',  # 速度等级: low, medium, high
            'span_level': 'low',  # 价格跨度等级: low, medium, high
            'intensity_level': 'low',  # 强度等级: low, medium, high
            'recommendation': '',  # 建议
        }
        
        # 速度评估（手/秒）
        if segment.flow_speed >= 500:
            quality['speed_level'] = 'high'
            quality['score'] += 30
        elif segment.flow_speed >= 200:
            quality['speed_level'] = 'medium'
            quality['score'] += 20
        else:
            quality['speed_level'] = 'low'
            quality['score'] += 10
        
        # 价格跨度评估
        if segment.price_span >= 0.10:  # 跨度超过1毛
            quality['span_level'] = 'high'
            quality['score'] += 30
        elif segment.price_span >= 0.05:
            quality['span_level'] = 'medium'
            quality['score'] += 20
        else:
            quality['span_level'] = 'low'
            quality['score'] += 10
        
        # 强度评估
        if segment.flow_intensity >= 0.3:  # 净流入占比超过30%
            quality['intensity_level'] = 'high'
            quality['score'] += 25
        elif segment.flow_intensity >= 0.15:
            quality['intensity_level'] = 'medium'
            quality['score'] += 15
        else:
            quality['intensity_level'] = 'low'
            quality['score'] += 5
        
        # 价格变化评估
        if segment.direction == 'inflow':
            if segment.price_change_pct > 2.0:
                quality['score'] += 15
                quality['recommendation'] = '强势拉升，关注持续性'
            elif segment.price_change_pct > 0:
                quality['score'] += 10
                quality['recommendation'] = '温和上涨，价量配合'
            else:
                quality['score'] += 5
                quality['recommendation'] = '流入但价格下跌，可能建仓'
        else:  # outflow
            if segment.price_change_pct < -2.0:
                quality['score'] += 15
                quality['recommendation'] = '快速下跌，警惕出货'
            elif segment.price_change_pct < 0:
                quality['score'] += 10
                quality['recommendation'] = '温和下跌，正常回调'
            else:
                quality['score'] += 5
                quality['recommendation'] = '流出但价格上涨，可能洗盘'
        
        return quality
    
    def identify_trading_pattern(self, segment: FlowSegment) -> str:
        """
        识别主力操作模式
        
        Args:
            segment: 资金流向分段
        
        Returns:
            操作模式: 'accumulation'(建仓), 'wash_trading'(洗盘), 'lifting'(拉升), 
                     'distribution'(出货), 'consolidation'(整理), 'unknown'(未知)
        """
        # 流入 + 价格下跌 = 建仓
        if segment.direction == 'inflow' and segment.price_change_pct < -0.3:
            return 'accumulation'
        
        # 流出 + 价格上涨 = 洗盘
        if segment.direction == 'outflow' and segment.price_change_pct > 0.3:
            return 'wash_trading'
        
        # 流入 + 价格上涨 + 价格涨幅>2% = 拉升
        if segment.direction == 'inflow' and segment.price_change_pct > 2.0:
            return 'lifting'
        
        # 流出 + 价格下跌 + 价格跌幅<-2% = 出货
        if segment.direction == 'outflow' and segment.price_change_pct < -2.0:
            return 'distribution'
        
        # 流入 + 价格上涨 + 价格涨幅>0 = 温和拉升/整理
        if segment.direction == 'inflow' and segment.price_change_pct > 0:
            return 'consolidation'
        
        # 流出 + 价格下跌 + 价格跌幅<0 = 回调/整理
        if segment.direction == 'outflow' and segment.price_change_pct < 0:
            return 'consolidation'
        
        # 价格基本不变的情况
        if abs(segment.price_change_pct) < 0.3:
            if segment.direction == 'inflow':
                return 'consolidation'
            else:
                return 'consolidation'
        
        return 'consolidation'  # 默认归为整理
    
    def macro_analysis(
        self,
        segments: List[FlowSegment],
        evaluated_segments: List[Dict],
        pre_price: float,
        per_second_data: List[PerSecondData]
    ) -> Dict[str, any]:
        """
        宏观分析
        
        作为100倍收益基金经理的专业分析：
        1. 整体资金流向趋势
        2. 主力操作模式识别
        3. 价格与资金流向背离分析
        4. 关键时间节点识别
        5. 综合投资建议
        
        Args:
            segments: 分段列表
            evaluated_segments: 评估后的分段列表
            pre_price: 前收盘价
            per_second_data: 每秒数据列表
        
        Returns:
            宏观分析结果字典
        """
        if not segments or not per_second_data:
            return {}
        
        # 1. 整体资金流向统计
        total_net_flow = sum(s.net_flow for s in segments)
        total_volume = sum(s.total_volume for s in segments)
        overall_net_flow_ratio = (total_net_flow / total_volume * 100) if total_volume > 0 else 0
        
        # 2. 价格走势
        prices = [d.price for d in per_second_data]
        current_price = prices[-1] if prices else pre_price
        price_change_pct = ((current_price - pre_price) / pre_price * 100) if pre_price > 0 else 0
        max_price = max(prices)
        min_price = min(prices)
        price_amplitude = ((max_price - min_price) / pre_price * 100) if pre_price > 0 else 0
        
        # 3. 主力操作模式统计
        pattern_counts = {
            'accumulation': 0,  # 建仓
            'wash_trading': 0,  # 洗盘
            'lifting': 0,  # 拉升
            'distribution': 0,  # 出货
            'consolidation': 0,  # 整理
            'unknown': 0,
        }
        
        pattern_segments = []
        for segment in segments:
            pattern = self.identify_trading_pattern(segment)
            pattern_counts[pattern] += 1
            pattern_segments.append({
                'segment_id': segment.segment_id,
                'pattern': pattern,
                'time_range': f"{segment.start_time} ~ {segment.end_time}",
                'net_flow': segment.net_flow,
                'price_change_pct': segment.price_change_pct,
            })
        
        # 4. 价格与资金流向背离分析
        divergence_segments = []
        for segment in segments:
            # 流入但价格下跌（背离）
            if segment.direction == 'inflow' and segment.price_change_pct < -0.3:
                divergence_segments.append({
                    'segment_id': segment.segment_id,
                    'type': 'inflow_price_down',
                    'description': f"资金流入{segment.net_flow:,}手，但价格下跌{segment.price_change_pct:.2f}%",
                    'time_range': f"{segment.start_time} ~ {segment.end_time}",
                    'pattern': 'accumulation',
                })
            # 流出但价格上涨（背离）
            elif segment.direction == 'outflow' and segment.price_change_pct > 0.3:
                divergence_segments.append({
                    'segment_id': segment.segment_id,
                    'type': 'outflow_price_up',
                    'description': f"资金流出{abs(segment.net_flow):,}手，但价格上涨{segment.price_change_pct:.2f}%",
                    'time_range': f"{segment.start_time} ~ {segment.end_time}",
                    'pattern': 'wash_trading',
                })
        
        # 5. 关键时间节点识别（高分分段、大额净流入/流出）
        key_segments = []
        for item in evaluated_segments:
            segment = item['segment']
            quality = item['quality']
            
            # 评分>=70的分段
            if quality['score'] >= 70:
                key_segments.append({
                    'segment_id': segment.segment_id,
                    'type': 'high_score',
                    'score': quality['score'],
                    'time_range': f"{segment.start_time} ~ {segment.end_time}",
                    'description': f"评分{quality['score']:.1f}/100 - {quality['recommendation']}",
                })
            
            # 大额净流入（>=5000手）
            if segment.net_flow >= 5000:
                key_segments.append({
                    'segment_id': segment.segment_id,
                    'type': 'large_inflow',
                    'net_flow': segment.net_flow,
                    'time_range': f"{segment.start_time} ~ {segment.end_time}",
                    'description': f"大额净流入{segment.net_flow:,}手",
                })
            
            # 大额净流出（<=-5000手）
            if segment.net_flow <= -5000:
                key_segments.append({
                    'segment_id': segment.segment_id,
                    'type': 'large_outflow',
                    'net_flow': segment.net_flow,
                    'time_range': f"{segment.start_time} ~ {segment.end_time}",
                    'description': f"大额净流出{abs(segment.net_flow):,}手",
                })
        
        # 6. 综合投资建议
        investment_advice = self.generate_investment_advice(
            pattern_counts,
            overall_net_flow_ratio,
            price_change_pct,
            divergence_segments,
            key_segments
        )
        
        return {
            'overall_statistics': {
                'total_net_flow': total_net_flow,
                'total_volume': total_volume,
                'overall_net_flow_ratio': overall_net_flow_ratio,
                'price_change_pct': price_change_pct,
                'price_amplitude': price_amplitude,
                'current_price': current_price,
                'max_price': max_price,
                'min_price': min_price,
            },
            'pattern_statistics': pattern_counts,
            'pattern_segments': pattern_segments[:20],  # 前20个分段
            'divergence_analysis': {
                'total_divergences': len(divergence_segments),
                'segments': divergence_segments[:10],  # 前10个背离段
            },
            'key_segments': key_segments[:15],  # 前15个关键分段
            'investment_advice': investment_advice,
        }
    
    def generate_investment_advice(
        self,
        pattern_counts: Dict[str, int],
        overall_net_flow_ratio: float,
        price_change_pct: float,
        divergence_segments: List[Dict],
        key_segments: List[Dict]
    ) -> Dict[str, any]:
        """
        生成投资建议
        
        Args:
            pattern_counts: 操作模式统计
            overall_net_flow_ratio: 整体净流入比例
            price_change_pct: 价格变化百分比
            divergence_segments: 背离分段列表
            key_segments: 关键分段列表
        
        Returns:
            投资建议字典
        """
        advice = {
            'overall_rating': 'neutral',  # buy, hold, sell, neutral
            'rating_score': 50.0,  # 0-100
            'key_points': [],
            'risk_level': 'medium',  # low, medium, high
            'action_recommendation': '',
            'entry_point': '',
            'stop_loss': '',
            'target_price': '',
        }
        
        score = 50.0  # 基础分
        
        # 1. 资金流向评估
        if overall_net_flow_ratio > 5:
            score += 15
            advice['key_points'].append(f"整体资金大幅流入{overall_net_flow_ratio:.2f}%，资金面积极")
        elif overall_net_flow_ratio > 2:
            score += 10
            advice['key_points'].append(f"整体资金小幅流入{overall_net_flow_ratio:.2f}%，资金面偏积极")
        elif overall_net_flow_ratio < -5:
            score -= 15
            advice['key_points'].append(f"整体资金大幅流出{abs(overall_net_flow_ratio):.2f}%，资金面偏消极")
            advice['risk_level'] = 'high'
        elif overall_net_flow_ratio < -2:
            score -= 10
            advice['key_points'].append(f"整体资金小幅流出{abs(overall_net_flow_ratio):.2f}%，资金面偏谨慎")
        
        # 2. 价格走势评估
        if price_change_pct > 3:
            score += 15
            advice['key_points'].append(f"价格上涨{price_change_pct:.2f}%，走势强劲")
        elif price_change_pct > 1:
            score += 10
            advice['key_points'].append(f"价格上涨{price_change_pct:.2f}%，走势良好")
        elif price_change_pct < -3:
            score -= 15
            advice['key_points'].append(f"价格下跌{abs(price_change_pct):.2f}%，走势疲弱")
            advice['risk_level'] = 'high'
        elif price_change_pct < -1:
            score -= 10
            advice['key_points'].append(f"价格下跌{abs(price_change_pct):.2f}%，走势偏弱")
        
        # 3. 操作模式评估
        lifting_count = pattern_counts.get('lifting', 0)
        accumulation_count = pattern_counts.get('accumulation', 0)
        distribution_count = pattern_counts.get('distribution', 0)
        wash_trading_count = pattern_counts.get('wash_trading', 0)
        
        if lifting_count > 2:
            score += 12
            advice['key_points'].append(f"识别到{lifting_count}个拉升段，主力积极做多")
        elif lifting_count > 0:
            score += 8
            advice['key_points'].append(f"识别到{lifting_count}个拉升段，有做多迹象")
        
        if accumulation_count > 3:
            score += 10
            advice['key_points'].append(f"识别到{accumulation_count}个建仓段，主力可能在建仓，关注后续表现")
        elif accumulation_count > 0:
            score += 5
        
        if wash_trading_count > 2:
            score += 5
            advice['key_points'].append(f"识别到{wash_trading_count}个洗盘段，可能是主力在洗盘")
        
        if distribution_count > 2:
            score -= 20
            advice['key_points'].append(f"识别到{distribution_count}个出货段，⚠️ 警惕主力出货")
            advice['risk_level'] = 'high'
        elif distribution_count > 0:
            score -= 12
            advice['key_points'].append(f"识别到{distribution_count}个出货段，注意风险")
        
        # 4. 背离分析
        if len(divergence_segments) > 5:
            # 大量背离，可能是主力操作
            accumulation_divergences = sum(1 for d in divergence_segments if d['pattern'] == 'accumulation')
            if accumulation_divergences > 3:
                score += 8
                advice['key_points'].append(f"识别到{accumulation_divergences}个流入价格下跌背离，可能在建仓")
        
        # 5. 综合评级
        if score >= 75:
            advice['overall_rating'] = 'buy'
            advice['action_recommendation'] = '建议买入，资金面积极，价格走势良好，可考虑适量建仓'
        elif score >= 65:
            advice['overall_rating'] = 'hold'
            advice['action_recommendation'] = '可持有，资金面和价格走势基本平衡，保持观察'
        elif score >= 50:
            advice['overall_rating'] = 'neutral'
            advice['action_recommendation'] = '观望，等待更明确的信号，谨慎操作'
        elif score >= 35:
            advice['overall_rating'] = 'neutral'
            advice['action_recommendation'] = '建议减仓或观望，资金面偏消极'
        else:
            advice['overall_rating'] = 'sell'
            advice['action_recommendation'] = '建议卖出或减仓，资金面偏消极，风险较高'
            advice['risk_level'] = 'high'
        
        advice['rating_score'] = max(0, min(100, score))
        
        return advice
    
    def analyze(self, log_file: str) -> Dict[str, any]:
        """
        执行完整分析
        
        Args:
            log_file: 日志文件路径
        
        Returns:
            分析结果字典
        """
        # 解析日志文件
        data = parse_log_file(log_file)
        code = data.get('data', {}).get('code', '')
        pre_price = data.get('data', {}).get('prePrice', 0)
        details = data.get('data', {}).get('details', [])
        
        # 拆分集合竞价和交易数据
        auction_data, trading_data_raw = split_auction_and_trading_data(details)
        
        # 解析每秒数据
        per_second_data = self.parse_per_second_data(trading_data_raw)
        
        # 智能分段
        segments = self.segment_by_continuous_flow(per_second_data)
        
        # 评估每个分段
        evaluated_segments = []
        for segment in segments:
            quality = self.evaluate_segment_quality(segment)
            evaluated_segments.append({
                'segment': segment,
                'quality': quality
            })
        
        # 宏观分析
        macro_analysis = self.macro_analysis(
            segments, 
            evaluated_segments, 
            pre_price,
            per_second_data
        )
        
        return {
            'code': code,
            'pre_price': pre_price,
            'total_seconds': len(per_second_data),
            'total_segments': len(segments),
            'inflow_segments': len([s for s in segments if s.direction == 'inflow']),
            'outflow_segments': len([s for s in segments if s.direction == 'outflow']),
            'segments': evaluated_segments,
            'macro_analysis': macro_analysis,
        }

    def analyze_from_data(
        self, 
        code: str,
        pre_price: float,
        trading_data: List[Dict],
        auction_data: Optional[List[Dict]] = None
    ) -> Dict[str, any]:
        """
        从已解析的数据进行分析
        
        Args:
            code: 股票代码
            pre_price: 前收盘价
            trading_data: 连续交易数据列表
            auction_data: 集合竞价数据列表（可选）
        
        Returns:
            分析结果字典
        """
        # 解析每秒数据
        per_second_data = self.parse_per_second_data(trading_data)
        
        # 智能分段
        segments = self.segment_by_continuous_flow(per_second_data)
        
        # 评估每个分段
        evaluated_segments = []
        for segment in segments:
            quality = self.evaluate_segment_quality(segment)
            evaluated_segments.append({
                'segment': segment,
                'quality': quality
            })
        
        # 宏观分析
        macro_analysis = self.macro_analysis(
            segments, 
            evaluated_segments, 
            pre_price,
            per_second_data
        )
        
        return {
            'code': code,
            'pre_price': pre_price,
            'total_seconds': len(per_second_data),
            'total_segments': len(segments),
            'inflow_segments': len([s for s in segments if s.direction == 'inflow']),
            'outflow_segments': len([s for s in segments if s.direction == 'outflow']),
            'segments': evaluated_segments,
            'macro_analysis': macro_analysis,
        }


def format_number(num: float, decimals: int = 2) -> str:
    """格式化数字"""
    if abs(num) >= 10000:
        return f"{num/10000:.2f}万"
    return f"{num:.{decimals}f}"


def print_analysis_report(result: Dict[str, any], detailed: bool = False):
    """
    打印分析报告
    
    Args:
        result: 分析结果字典
        detailed: 是否显示详细分段信息（默认False，只显示关键信息）
    """
    print("=" * 100)
    print(f"每秒成交数据智能分段资金流向分析 - {result['code']}")
    print("=" * 100)
    print()
    
    print("【整体统计】")
    print(f"  总交易秒数: {result['total_seconds']}秒")
    print(f"  识别分段数: {result['total_segments']}个")
    print(f"  流入分段: {result['inflow_segments']}个")
    print(f"  流出分段: {result['outflow_segments']}个")
    print()
    
    # 宏观分析（高确定性）
    if 'macro_analysis' in result and result['macro_analysis']:
        print_macro_analysis(result['macro_analysis'], result['pre_price'])
        print()
    
    # 只显示关键分段（评分>=70或大额净流入/流出>=5000手）
    if detailed:
        print("=" * 100)
        print("【分段详细分析】")
        print("=" * 100)
        print()

        for item in result['segments']:
            segment = item['segment']
            quality = item['quality']

            direction_name = "📈 流入段" if segment.direction == 'inflow' else "📉 流出段"

            print(f"【分段 #{segment.segment_id}】{direction_name}")
            print(f"  时间范围: {segment.start_time} ~ {segment.end_time} ({segment.duration_seconds}秒)")
            print()

            print(f"  价格信息:")
            print(f"    起始价格: {segment.start_price:.2f}元")
            print(f"    结束价格: {segment.end_price:.2f}元")
            print(f"    最低价格: {segment.min_price:.2f}元")
            print(f"    最高价格: {segment.max_price:.2f}元")
            print(f"    价格跨度: {segment.price_span:.3f}元 ({segment.max_price - segment.min_price:.3f})")
            print(f"    价格变化: {segment.price_change:+.3f}元 ({segment.price_change_pct:+.2f}%)")
            print()

            print(f"  成交量信息:")
            print(f"    总成交量: {format_number(segment.total_volume, 0)}手")
            print(f"    买入量: {format_number(segment.buy_volume, 0)}手")
            print(f"    卖出量: {format_number(segment.sell_volume, 0)}手")
            print(f"    净流入: {format_number(segment.net_flow, 0)}手")
            print()

            print(f"  速度指标:")
            print(f"    成交量速度: {format_number(segment.volume_speed, 1)}手/秒")
            print(f"    资金流向速度: {format_number(segment.flow_speed, 1)}手/秒")
            print(f"    价格变化速度: {format_number(segment.price_speed, 4)}元/秒")
            print()

            print(f"  强度指标:")
            print(f"    资金流向强度: {segment.flow_intensity:.2%} (净流入/总成交量)")
            print(f"    价格强度: {segment.price_intensity:.6f} (价格变化/成交量)")
            print()

            print(f"  质量评估:")
            print(f"    综合评分: {quality['score']:.1f}/100")
            print(f"    速度等级: {quality['speed_level']} ({quality['speed_level']})")
            print(f"    价格跨度等级: {quality['span_level']}")
            print(f"    强度等级: {quality['intensity_level']}")
            print(f"    建议: {quality['recommendation']}")
            print()
            print("-" * 100)
            print()
    else:
        # 只显示关键分段
        key_segments = []
        for item in result['segments']:
            segment = item['segment']
            quality = item['quality']
            
            # 关键分段：评分>=70 或 大额净流入/流出>=5000手
            if quality['score'] >= 70 or abs(segment.net_flow) >= 5000:
                key_segments.append((segment, quality))
        
        if key_segments:
            print("=" * 100)
            print("【关键分段分析】（评分>=70或大额净流入/流出>=5000手）")
            print("=" * 100)
            print()
            
            for segment, quality in key_segments[:10]:  # 最多显示10个关键分段
                direction_name = "📈 流入段" if segment.direction == 'inflow' else "📉 流出段"
                print(f"【分段 #{segment.segment_id}】{direction_name}")
                print(f"  时间: {segment.start_time} ~ {segment.end_time} ({segment.duration_seconds}秒)")
                print(f"  价格: {segment.start_price:.2f}元 → {segment.end_price:.2f}元 ({segment.price_change_pct:+.2f}%)")
                print(f"  净流入: {format_number(segment.net_flow, 0)}手")
                print(f"  评分: {quality['score']:.1f}/100 - {quality['recommendation']}")
                print()


def print_macro_analysis(macro: Dict[str, any], pre_price: float):
    """打印宏观分析"""
    print("=" * 100)
    print("【宏观分析 - 100倍收益基金经理专业视角】")
    print("=" * 100)
    print()
    
    # 整体统计
    overall = macro.get('overall_statistics', {})
    print("【整体资金流向】")
    print(f"  整体净流入: {format_number(overall.get('total_net_flow', 0), 0)}手")
    print(f"  整体净流入比例: {overall.get('overall_net_flow_ratio', 0):+.2f}%")
    print(f"  总成交量: {format_number(overall.get('total_volume', 0), 0)}手")
    print()
    
    print("【价格走势】")
    print(f"  前收盘价: {pre_price:.2f}元")
    print(f"  当前价格: {overall.get('current_price', 0):.2f}元")
    print(f"  最高价: {overall.get('max_price', 0):.2f}元")
    print(f"  最低价: {overall.get('min_price', 0):.2f}元")
    print(f"  涨跌幅: {overall.get('price_change_pct', 0):+.2f}%")
    print(f"  振幅: {overall.get('price_amplitude', 0):.2f}%")
    print()
    
    # 主力操作模式统计
    patterns = macro.get('pattern_statistics', {})
    pattern_names = {
        'accumulation': '建仓',
        'wash_trading': '洗盘',
        'lifting': '拉升',
        'distribution': '出货',
        'consolidation': '整理',
        'unknown': '未知',
    }
    
    print("【主力操作模式识别】")
    for pattern, count in patterns.items():
        if count > 0:
            print(f"  {pattern_names.get(pattern, pattern)}: {count}个分段")
    print()
    
    # 价格与资金流向背离分析
    divergence = macro.get('divergence_analysis', {})
    if divergence.get('total_divergences', 0) > 0:
        print("【价格与资金流向背离分析】")
        print(f"  识别到{divergence['total_divergences']}个背离分段:")
        for seg in divergence.get('segments', [])[:5]:
            pattern_name = '建仓' if seg['pattern'] == 'accumulation' else '洗盘'
            print(f"    分段#{seg['segment_id']} ({seg['time_range']}): {seg['description']} - 可能是{pattern_name}")
        print()
    
    # 关键时间节点
    key_segments = macro.get('key_segments', [])
    if key_segments:
        print("【关键时间节点】")
        for seg in key_segments[:8]:
            print(f"  {seg['time_range']}: {seg['description']}")
        print()
    
    # 投资建议
    advice = macro.get('investment_advice', {})
    print("【综合投资建议】")
    rating_names = {
        'buy': '买入',
        'hold': '持有',
        'sell': '卖出',
        'neutral': '观望',
    }
    risk_names = {
        'low': '低',
        'medium': '中',
        'high': '高',
    }
    
    print(f"  综合评级: {rating_names.get(advice.get('overall_rating', 'neutral'), '未知')} (评分: {advice.get('rating_score', 50):.1f}/100)")
    print(f"  风险等级: {risk_names.get(advice.get('risk_level', 'medium'), '中')}")
    print(f"  操作建议: {advice.get('action_recommendation', '')}")
    print()
    
    if advice.get('key_points'):
        print("  关键要点:")
        for point in advice['key_points']:
            print(f"    • {point}")
        print()
    print("=" * 100)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='每秒成交数据智能分段资金流向分析')
    parser.add_argument('log_file', help='日志文件路径')
    parser.add_argument('--market', type=int, default=0, 
                       help='市场代码（0=创业板/科创板，1=主板），默认0')
    parser.add_argument('--min-segment-seconds', type=int, default=3,
                       help='最小分段时长（秒），默认3秒')
    parser.add_argument('--direction-threshold', type=float, default=0.1,
                       help='方向判断阈值，默认0.1（10%%）')
    parser.add_argument('--window-size', type=int, default=5,
                       help='滑动窗口大小（秒），默认5秒')
    parser.add_argument('--detailed', action='store_true',
                       help='显示所有分段的详细信息（默认只显示关键分段）')
    
    args = parser.parse_args()
    
    if not Path(args.log_file).exists():
        print(f"错误: 文件 {args.log_file} 不存在")
        return 1
    
    try:
        analyzer = PerSecondFlowAnalyzer(
            min_segment_seconds=args.min_segment_seconds,
            direction_threshold=args.direction_threshold
        )
        
        result = analyzer.analyze(args.log_file)
        print_analysis_report(result, detailed=args.detailed)
        
        return 0
    except Exception as e:
        print(f"分析失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    exit(main())

