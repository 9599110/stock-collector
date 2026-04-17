#!/usr/bin/env python3
"""
成交量预测和预警模块
根据秒成交数据预测当日总成交量，并检测突然放量上涨或下跌
"""

from __future__ import annotations

from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, time
from dataclasses import dataclass

import numpy as np


@dataclass
class VolumePrediction:
    """成交量预测结果"""
    current_volume: float  # 当前累计成交量（手）
    predicted_total_volume: float  # 预测当日总成交量（手）
    completion_percentage: float  # 当前完成百分比（%）
    elapsed_seconds: int  # 已交易秒数
    total_trading_seconds: int  # 总交易秒数（1440秒或实际交易时间）
    avg_volume_per_second: float  # 平均每秒成交量（手/秒）
    
    # 预警信息
    volume_surge_detected: bool  # 是否检测到突然放量
    price_surge_detected: bool  # 是否检测到突然上涨
    price_drop_detected: bool  # 是否检测到突然下跌
    alert_messages: List[str]  # 预警消息列表


class VolumePredictor:
    """成交量预测器"""
    
    # A股交易时间
    MORNING_START = time(9, 30)  # 上午开盘
    MORNING_END = time(11, 30)   # 上午收盘
    AFTERNOON_START = time(13, 0)  # 下午开盘
    AFTERNOON_END = time(15, 0)    # 下午收盘
    
    # 总交易时间（秒）
    # 上午：9:30-11:30 = 2小时 = 7200秒
    # 下午：13:00-15:00 = 2小时 = 7200秒
    # 总计：14400秒（排除午休时间11:30-13:00）
    TOTAL_TRADING_SECONDS = 14400  # A股实际交易时间
    
    def __init__(self, total_trading_seconds: int = 14400):
        """
        初始化预测器
        
        Args:
            total_trading_seconds: 总交易秒数，默认14400秒（A股实际交易时间）
        """
        self.total_trading_seconds = total_trading_seconds
    
    def calculate_elapsed_seconds(self, trading_data: List[Dict[str, Any]]) -> int:
        """
        计算已交易秒数（根据交易数据中的最晚时间，从开盘开始计算，排除午休时间）
        
        Args:
            trading_data: 秒成交数据列表
        
        Returns:
            已交易秒数（从9:30开盘到最晚交易时间的秒数，排除午休11:30-13:00）
        """
        if not trading_data:
            return 0
        
        # 获取所有交易时间
        times = []
        for trade in trading_data:
            time_str = trade.get('time', '')
            if time_str:
                try:
                    t = datetime.strptime(time_str, '%H:%M:%S').time()
                    times.append(t)
                except Exception:
                    continue
        
        if not times:
            return 0
        
        # 获取最晚的交易时间（从开盘到最晚交易时间的秒数）
        latest_time = max(times)
        
        # 计算从开盘（9:30）到最晚交易时间的秒数，排除午休时间
        elapsed = 0
        
        # 如果最晚交易时间在上午时段（9:30-11:30）
        if self.MORNING_START <= latest_time <= self.MORNING_END:
            # 从9:30到最晚时间的秒数
            start_dt = datetime.combine(datetime.today(), self.MORNING_START)
            end_dt = datetime.combine(datetime.today(), latest_time)
            elapsed = int((end_dt - start_dt).total_seconds())
        
        # 如果最晚交易时间在下午时段（13:00-15:00）
        elif self.AFTERNOON_START <= latest_time <= self.AFTERNOON_END:
            # 上午2小时（7200秒）+ 从13:00到最晚时间的秒数
            morning_seconds = (datetime.combine(datetime.today(), self.MORNING_END) - 
                             datetime.combine(datetime.today(), self.MORNING_START)).total_seconds()
            afternoon_start_dt = datetime.combine(datetime.today(), self.AFTERNOON_START)
            afternoon_end_dt = datetime.combine(datetime.today(), latest_time)
            afternoon_seconds = int((afternoon_end_dt - afternoon_start_dt).total_seconds())
            elapsed = int(morning_seconds + afternoon_seconds)
        
        # 如果最晚交易时间在午休时段（11:30-13:00），不应该有交易
        # 但如果有，只计算到11:30
        elif self.MORNING_END < latest_time < self.AFTERNOON_START:
            start_dt = datetime.combine(datetime.today(), self.MORNING_START)
            end_dt = datetime.combine(datetime.today(), self.MORNING_END)
            elapsed = int((end_dt - start_dt).total_seconds())
        
        # 如果最晚交易时间在收盘后（15:00之后），计算全天交易时间
        elif latest_time > self.AFTERNOON_END:
            morning_seconds = (datetime.combine(datetime.today(), self.MORNING_END) - 
                             datetime.combine(datetime.today(), self.MORNING_START)).total_seconds()
            afternoon_seconds = (datetime.combine(datetime.today(), self.AFTERNOON_END) - 
                               datetime.combine(datetime.today(), self.AFTERNOON_START)).total_seconds()
            elapsed = int(morning_seconds + afternoon_seconds)
        
        # 确保不超过总交易时间
        if elapsed > self.total_trading_seconds:
            elapsed = self.total_trading_seconds
        
        return max(1, elapsed)  # 至少返回1秒，避免除零
    
    def predict_volume_flush(
        self,
        trading_data: List[Dict[str, Any]],
        current_volume: Optional[float] = None,
        current_price: Optional[float] = None,
        pre_price: Optional[float] = None
    ) -> VolumePrediction:
        """
        专业交易员优化版成交量预测算法
        
        核心改进（资深交易员视角）：
        1. 动态时段占比：根据当前实际成交量分布动态调整，而非固定值
        2. 价格位置影响：价格在相对高位时成交量放大，低位时可能缩量
        3. 大单密度分析：大单密集时，后续成交量通常会放大
        4. 换手率水平：考虑股票的活跃度，高换手率股票和低换手率股票模式不同
        5. 分时段预测策略：早盘、盘中、尾盘使用不同策略
        6. 成交量加速度：检测成交量变化速度，预测后续趋势
        
        Args:
            trading_data: 秒成交数据列表
            current_volume: 当前累计成交量（手），如果为None则从交易数据计算
            current_price: 当前价格（用于价格位置分析）
            pre_price: 前收盘价（用于计算涨跌幅和价格位置）
        
        Returns:
            成交量预测结果
        """
        if not trading_data:
            return VolumePrediction(
                current_volume=0.0,
                predicted_total_volume=0.0,
                completion_percentage=0.0,
                elapsed_seconds=0,
                total_trading_seconds=self.total_trading_seconds,
                avg_volume_per_second=0.0,
                volume_surge_detected=False,
                price_surge_detected=False,
                price_drop_detected=False,
                alert_messages=[]
            )
        
        # 计算当前累计成交量
        if current_volume is None:
            current_volume = sum(t.get('volume', 0) for t in trading_data)
        
        # 计算已交易秒数
        elapsed_seconds = self.calculate_elapsed_seconds(trading_data)
        
        if elapsed_seconds <= 0:
            avg_volume_per_second = 0.0
            predicted_total_volume = current_volume if current_volume > 0 else 0.0
            completion_percentage = 0.0
        else:
            # 计算剩余时间
            remaining_seconds = self.total_trading_seconds - elapsed_seconds
            remaining_ratio = remaining_seconds / self.total_trading_seconds if self.total_trading_seconds > 0 else 0
            
            # 计算当前平均每秒成交量
            avg_volume_per_second = current_volume / elapsed_seconds if elapsed_seconds > 0 else 0.0
            
            # 关键修复：当剩余时间不足时（<25%），使用保守预测方法
            # 剩余时间越少，预测越保守，避免不合理的预测
            if remaining_ratio < 0.25:  # 剩余时间不足25%（约60分钟）
                # 使用保守预测：基于当前平均速度，考虑时间衰减
                # 越接近收盘，成交量速度通常会下降
                time_decay_factor = self._calculate_time_decay_factor(remaining_ratio)
                
                # 保守预测：剩余成交量 = 当前平均速度 × 剩余时间 × 时间衰减因子
                conservative_remaining_volume = avg_volume_per_second * remaining_seconds * time_decay_factor
                
                # 关键约束：剩余成交量不能超过当前成交量的合理倍数
                # 剩余时间15%时，最多再完成当前成交量的30%（因为时间衰减）
                # 剩余时间20%时，最多再完成当前成交量的50%
                max_multiplier = remaining_ratio * 2.0  # 按剩余时间比例，最多2倍
                max_reasonable_remaining = current_volume * max_multiplier
                
                # 取两者较小值：基于速度的预测 和 基于比例的约束
                conservative_remaining_volume = min(conservative_remaining_volume, max_reasonable_remaining)
                
                predicted_total_volume = current_volume + conservative_remaining_volume
                
                # 最终安全检查：预测总成交量不能超过当前成交量的2.5倍（即使剩余时间充足）
                max_total_volume = current_volume * 2.5
                predicted_total_volume = min(predicted_total_volume, max_total_volume)
                
            else:
                # 剩余时间充足时，使用完整的预测算法
                # 1. 动态计算时段占比（根据当前实际成交量分布）
                dynamic_ratio = self._calculate_dynamic_time_ratio(trading_data, elapsed_seconds)
                
                # 2. 价格位置影响因子（价格在相对高位时成交量放大）
                price_position_factor = self._calculate_price_position_factor(
                    trading_data, current_price, pre_price
                )
                
                # 3. 大单密度因子（大单密集时，后续成交量通常会放大）
                large_order_density_factor = self._calculate_large_order_density_factor(trading_data)
                
                # 4. 成交量加速度因子（检测成交量变化速度）
                volume_acceleration_factor = self._calculate_volume_acceleration_factor(trading_data)
                
                # 5. 换手率水平因子（考虑股票活跃度）
                turnover_rate_factor = self._calculate_turnover_rate_factor(
                    trading_data, current_volume, elapsed_seconds
                )
                
                # 6. VWAP调整因子（价格波动影响）
                vwap_factor = self._calculate_vwap_adjustment_factor(trading_data)
                
                # 7. 成交量趋势因子（加速/减速）
                volume_trend_factor = self._calculate_volume_trend_factor(trading_data)
                
                # 基础预测：使用动态时段占比
                base_predicted_volume = current_volume / dynamic_ratio if dynamic_ratio > 0 else current_volume
                
                # 综合调整（专业交易员权重分配）
                # 价格位置：20%，大单密度：25%，成交量加速度：20%，换手率：15%，VWAP：10%，趋势：10%
                predicted_total_volume = base_predicted_volume * (
                    price_position_factor ** 0.20 *
                    large_order_density_factor ** 0.25 *
                    volume_acceleration_factor ** 0.20 *
                    turnover_rate_factor ** 0.15 *
                    vwap_factor ** 0.10 *
                    volume_trend_factor ** 0.10
                )
                
                # 添加剩余时间约束：即使使用完整算法，也要考虑剩余时间的限制
                # 如果预测的剩余成交量不合理（超过当前成交量的3倍），进行修正
                predicted_remaining = predicted_total_volume - current_volume
                max_reasonable_remaining = current_volume * min(3.0, remaining_ratio * 8)
                if predicted_remaining > max_reasonable_remaining:
                    predicted_total_volume = current_volume + max_reasonable_remaining
        
        # 计算完成百分比
        if predicted_total_volume > 0:
            completion_percentage = (current_volume / predicted_total_volume) * 100
        else:
            completion_percentage = 0.0
        
        # 检测预警信号
        alerts = self._detect_alerts(trading_data, current_volume, avg_volume_per_second)
        
        return VolumePrediction(
            current_volume=current_volume,
            predicted_total_volume=predicted_total_volume,
            completion_percentage=completion_percentage,
            elapsed_seconds=elapsed_seconds,
            total_trading_seconds=self.total_trading_seconds,
            avg_volume_per_second=avg_volume_per_second,
            volume_surge_detected=alerts['volume_surge'],
            price_surge_detected=alerts['price_surge'],
            price_drop_detected=alerts['price_drop'],
            alert_messages=alerts['messages']
        )
    
    def _calculate_dynamic_time_ratio(
        self,
        trading_data: List[Dict[str, Any]],
        elapsed_seconds: int
    ) -> float:
        """
        动态计算时段成交量占比（专业交易员方法）
        
        根据当前实际成交量分布，动态调整时段占比，而非使用固定值
        
        Args:
            trading_data: 秒成交数据列表
            elapsed_seconds: 已交易秒数
        
        Returns:
            动态时段占比（0-1之间）
        """
        if elapsed_seconds <= 0 or not trading_data:
            return 0.1  # 默认值
        
        morning_seconds = 7200
        afternoon_start_seconds = 7200
        
        # 将已交易时间分成多个时段，计算各时段的实际成交量占比
        current_time_seconds = elapsed_seconds
        
        if current_time_seconds <= morning_seconds:
            # 上午时段
            if current_time_seconds <= 1800:
                # 开盘30分钟
                # 根据实际成交量强度动态调整
                # 如果开盘成交量很大，说明今天可能放量
                recent_volumes = [t.get('volume', 0) for t in trading_data[-min(60, len(trading_data)):]]
                if recent_volumes:
                    recent_avg = np.mean(recent_volumes)
                    all_avg = np.mean([t.get('volume', 0) for t in trading_data])
                    if all_avg > 0:
                        intensity_ratio = recent_avg / all_avg
                        # 如果开盘强度高，占比提高
                        base_ratio = 0.275
                        if intensity_ratio > 1.5:
                            dynamic_ratio = base_ratio * 1.15  # 放量开盘
                        elif intensity_ratio > 1.2:
                            dynamic_ratio = base_ratio * 1.08
                        elif intensity_ratio < 0.8:
                            dynamic_ratio = base_ratio * 0.92  # 缩量开盘
                        else:
                            dynamic_ratio = base_ratio
                    else:
                        dynamic_ratio = 0.275
                else:
                    dynamic_ratio = 0.275
                
                # 时间衰减：开盘初期占比更高
                time_ratio = current_time_seconds / 1800
                dynamic_ratio = dynamic_ratio * (1.1 - time_ratio * 0.1)  # 1.1倍 -> 1.0倍
                
            elif current_time_seconds <= 5400:
                # 早盘：根据成交量趋势调整
                # 如果成交量在加速，说明可能放量
                volume_trend = self._calculate_volume_trend_factor(trading_data)
                base_ratio = 0.175
                dynamic_ratio = base_ratio * (0.95 + (volume_trend - 1.0) * 0.5)  # 根据趋势调整
            else:
                # 午前：通常成交量较小
                dynamic_ratio = 0.075
        else:
            # 下午时段
            afternoon_seconds = current_time_seconds - afternoon_start_seconds
            if afternoon_seconds <= 1800:
                # 午后开盘：根据上午成交量情况调整
                morning_volume = sum(t.get('volume', 0) for t in trading_data 
                                   if self._is_morning_time(t.get('time', '')))
                # 计算下午开盘的成交量（从交易数据中获取）
                afternoon_current_volume = sum(t.get('volume', 0) for t in trading_data)
                if morning_volume > 0 and afternoon_current_volume > morning_volume:
                    # 如果下午开盘成交量大于上午平均，说明可能放量
                    intensity = (afternoon_current_volume - morning_volume) / morning_volume
                    base_ratio = 0.125
                    dynamic_ratio = base_ratio * (1.0 + min(0.3, intensity * 0.2))
                else:
                    dynamic_ratio = 0.125
            elif afternoon_seconds <= 5400:
                # 盘中
                dynamic_ratio = 0.175
            else:
                # 尾盘：越接近收盘，占比越高
                tail_ratio = (afternoon_seconds - 5400) / 1800
                dynamic_ratio = 0.20 + tail_ratio * 0.05
        
        return max(0.05, min(0.35, dynamic_ratio))  # 限制在合理范围
    
    def _is_morning_time(self, time_str: str) -> bool:
        """判断是否在上午时段"""
        try:
            t = datetime.strptime(time_str, '%H:%M:%S').time()
            return self.MORNING_START <= t <= self.MORNING_END
        except Exception:
            return False
    
    def _calculate_price_position_factor(
        self,
        trading_data: List[Dict[str, Any]],
        current_price: Optional[float],
        pre_price: Optional[float]
    ) -> float:
        """
        计算价格位置影响因子（专业交易员方法）
        
        价格在相对高位时，成交量通常放大（获利盘卖出、追涨盘买入）
        价格在相对低位时，成交量可能缩量（惜售、观望）
        
        Args:
            trading_data: 秒成交数据列表
            current_price: 当前价格
            pre_price: 前收盘价
        
        Returns:
            价格位置因子（>1表示高位，成交量会放大）
        """
        if not trading_data or current_price is None or pre_price is None or pre_price <= 0:
            return 1.0
        
        # 计算今日价格区间
        prices = [t.get('price', 0) for t in trading_data if t.get('price', 0) > 0]
        if len(prices) < 10:
            return 1.0
        
        min_price = min(prices)
        max_price = max(prices)
        price_range = max_price - min_price
        
        if price_range <= 0:
            return 1.0
        
        # 计算当前价格在今日价格区间的位置（0-100%）
        price_position = (current_price - min_price) / price_range * 100
        
        # 计算相对前收盘的位置
        price_change_pct = (current_price - pre_price) / pre_price
        
        # 综合判断：
        # 1. 价格在今日高位（>70%）且上涨（>1%）：成交量放大因子 1.15
        # 2. 价格在今日高位但下跌：成交量放大因子 1.08（获利盘卖出）
        # 3. 价格在今日低位（<30%）且下跌：成交量缩量因子 0.92（惜售）
        # 4. 价格在今日低位但上涨：成交量放大因子 1.05（抄底）
        # 5. 其他情况：正常因子 1.0
        
        if price_position > 70:
            if price_change_pct > 0.01:
                factor = 1.15  # 高位上涨，放量
            else:
                factor = 1.08  # 高位下跌，获利盘卖出
        elif price_position < 30:
            if price_change_pct < -0.01:
                factor = 0.92  # 低位下跌，缩量
            else:
                factor = 1.05  # 低位上涨，抄底
        else:
            # 中位
            if abs(price_change_pct) > 0.02:
                factor = 1.05  # 大幅波动，放量
            else:
                factor = 1.0
        
        return max(0.85, min(1.25, factor))
    
    def _calculate_large_order_density_factor(
        self,
        trading_data: List[Dict[str, Any]]
    ) -> float:
        """
        计算大单密度因子（专业交易员方法）
        
        大单密集时，说明主力资金活跃，后续成交量通常会放大
        
        Args:
            trading_data: 秒成交数据列表
        
        Returns:
            大单密度因子（>1表示大单密集，成交量会放大）
        """
        if len(trading_data) < 20:
            return 1.0
        
        # 计算平均成交量
        volumes = [t.get('volume', 0) for t in trading_data]
        avg_volume = np.mean(volumes) if volumes else 0
        
        if avg_volume <= 0:
            return 1.0
        
        # 大单阈值：平均成交量的3倍
        large_order_threshold = avg_volume * 3
        
        # 统计最近60笔中的大单数量
        recent_trades = trading_data[-min(60, len(trading_data)):]
        large_order_count = sum(1 for t in recent_trades 
                               if t.get('volume', 0) >= large_order_threshold)
        
        # 计算大单密度（大单数量 / 总笔数）
        total_count = len(recent_trades)
        if total_count <= 0:
            return 1.0
        
        large_order_density = large_order_count / total_count
        
        # 如果大单密度 > 10%，说明大单密集，成交量会放大
        # 密度 0-5%：因子 = 0.95（大单稀少）
        # 密度 5-10%：因子 = 1.0（正常）
        # 密度 10-20%：因子 = 1.1（大单密集）
        # 密度 > 20%：因子 = 1.2（大单非常密集）
        if large_order_density < 0.05:
            factor = 0.95
        elif large_order_density < 0.10:
            factor = 1.0
        elif large_order_density < 0.20:
            factor = 1.0 + (large_order_density - 0.10) * 1.0  # 1.0-1.1
        else:
            factor = 1.2
        
        return max(0.9, min(1.3, factor))
    
    def _calculate_volume_acceleration_factor(
        self,
        trading_data: List[Dict[str, Any]]
    ) -> float:
        """
        计算成交量加速度因子（专业交易员方法）
        
        检测成交量变化速度，如果成交量在加速增长，后续成交量会放大
        
        Args:
            trading_data: 秒成交数据列表
        
        Returns:
            加速度因子（>1表示加速，成交量会放大）
        """
        if len(trading_data) < 30:
            return 1.0
        
        # 将数据分成三段：最近、中间、最早
        n = len(trading_data)
        segment_size = max(10, n // 3)
        
        recent = trading_data[-segment_size:]
        middle = trading_data[-2*segment_size:-segment_size] if n >= 2*segment_size else []
        early = trading_data[:-2*segment_size] if n >= 2*segment_size else []
        
        recent_avg = np.mean([t.get('volume', 0) for t in recent]) if recent else 0.0
        middle_avg = np.mean([t.get('volume', 0) for t in middle]) if middle else 0.0
        early_avg = np.mean([t.get('volume', 0) for t in early]) if early else 0.0
        
        if early_avg <= 0 or middle_avg <= 0:
            return 1.0
        
        # 计算增长率
        early_to_middle_growth = (middle_avg - early_avg) / early_avg
        middle_to_recent_growth = (recent_avg - middle_avg) / middle_avg
        
        # 如果增长率在加速（middle_to_recent > early_to_middle），说明成交量在加速
        acceleration = middle_to_recent_growth - early_to_middle_growth
        
        # 加速度 > 0.1：因子 = 1.15（明显加速）
        # 加速度 0.05-0.1：因子 = 1.08（加速）
        # 加速度 -0.05-0.05：因子 = 1.0（平稳）
        # 加速度 < -0.1：因子 = 0.92（减速）
        if acceleration > 0.1:
            factor = 1.15
        elif acceleration > 0.05:
            factor = 1.08
        elif acceleration < -0.1:
            factor = 0.92
        elif acceleration < -0.05:
            factor = 0.96
        else:
            factor = 1.0
        
        return max(0.85, min(1.2, factor))
    
    def _calculate_turnover_rate_factor(
        self,
        trading_data: List[Dict[str, Any]],
        current_volume: float,
        elapsed_seconds: int
    ) -> float:
        """
        计算换手率水平因子（专业交易员方法）
        
        高换手率股票和低换手率股票的成交量模式不同
        高换手率股票：成交量波动大，容易放量
        低换手率股票：成交量相对稳定
        
        Args:
            trading_data: 秒成交数据列表
            current_volume: 当前累计成交量
            elapsed_seconds: 已交易秒数
        
        Returns:
            换手率因子（>1表示高换手率，成交量波动大）
        """
        if elapsed_seconds <= 0 or not trading_data:
            return 1.0
        
        # 计算成交量波动率（标准差 / 平均值）
        volumes = [t.get('volume', 0) for t in trading_data]
        if len(volumes) < 10:
            return 1.0
        
        volume_mean = np.mean(volumes)
        volume_std = np.std(volumes)
        
        if volume_mean <= 0:
            return 1.0
        
        # 成交量波动率
        volume_volatility = volume_std / volume_mean
        
        # 波动率 > 1.5：高波动，因子 = 1.1（容易放量）
        # 波动率 1.0-1.5：中等波动，因子 = 1.05
        # 波动率 0.5-1.0：正常波动，因子 = 1.0
        # 波动率 < 0.5：低波动，因子 = 0.95（相对稳定）
        if volume_volatility > 1.5:
            factor = 1.1
        elif volume_volatility > 1.0:
            factor = 1.05
        elif volume_volatility < 0.5:
            factor = 0.95
        else:
            factor = 1.0
        
        return max(0.9, min(1.15, factor))
    
    def _calculate_time_decay_factor(self, remaining_ratio: float) -> float:
        """
        计算时间衰减因子（专业交易员方法）
        
        越接近收盘，成交量速度通常会下降
        剩余时间越少，预测越保守
        
        核心逻辑：
        - 剩余时间<15%时，成交量速度大幅下降（尾盘通常缩量）
        - 剩余时间15-25%时，成交量速度下降（接近收盘）
        - 剩余时间>25%时，成交量速度正常
        
        Args:
            remaining_ratio: 剩余时间占比（0-1之间）
        
        Returns:
            时间衰减因子（<1表示衰减，成交量速度下降）
        """
        if remaining_ratio <= 0:
            return 0.2  # 接近收盘，成交量大幅衰减
        elif remaining_ratio < 0.10:  # 剩余<10%（约24分钟）
            return 0.3  # 成交量速度大幅下降
        elif remaining_ratio < 0.15:  # 剩余<15%（约36分钟）
            return 0.5  # 成交量速度明显下降
        elif remaining_ratio < 0.20:  # 剩余<20%（约48分钟）
            return 0.65  # 成交量速度下降
        elif remaining_ratio < 0.25:  # 剩余<25%（约60分钟）
            return 0.8  # 成交量速度略降
        else:
            return 1.0  # 剩余时间充足，不衰减
    
    def _calculate_vwap_adjustment_factor(
        self,
        trading_data: List[Dict[str, Any]]
    ) -> float:
        """
        基于VWAP（成交量加权平均价格）概念计算调整因子
        
        VWAP = Σ(价格 × 成交量) / Σ(成交量)
        
        如果当前价格与VWAP偏离较大，说明市场活跃，成交量可能会放大
        
        Args:
            trading_data: 秒成交数据列表
        
        Returns:
            VWAP调整因子（>1表示活跃，成交量会放大）
        """
        if len(trading_data) < 10:
            return 1.0
        
        # 计算VWAP
        total_amount = 0.0
        total_volume = 0.0
        prices = []
        
        for trade in trading_data:
            price = trade.get('price', 0)
            volume = trade.get('volume', 0)
            if price > 0 and volume > 0:
                total_amount += price * volume
                total_volume += volume
                prices.append(price)
        
        if total_volume <= 0 or len(prices) < 10:
            return 1.0
        
        vwap = total_amount / total_volume
        
        # 计算当前价格（最近10笔的平均价格）
        recent_prices = prices[-10:] if len(prices) >= 10 else prices
        current_price = np.mean(recent_prices)
        
        if vwap <= 0:
            return 1.0
        
        # 计算价格偏离度
        price_deviation = abs(current_price - vwap) / vwap
        
        # 如果价格偏离VWAP较大（>1%），说明市场活跃，成交量可能会放大
        # 偏离度 0-0.5%：因子 = 0.98（略减）
        # 偏离度 0.5%-1%：因子 = 1.0（正常）
        # 偏离度 1%-2%：因子 = 1.05（略增）
        # 偏离度 > 2%：因子 = 1.1（明显放大）
        if price_deviation < 0.005:
            factor = 0.98
        elif price_deviation < 0.01:
            factor = 1.0
        elif price_deviation < 0.02:
            factor = 1.0 + (price_deviation - 0.01) * 0.5  # 1.0-1.05
        else:
            factor = 1.1
        
        return max(0.95, min(1.15, factor))
    
    def predict_volume(
        self,
        trading_data: List[Dict[str, Any]],
        current_volume: Optional[float] = None,
        use_flush_style: bool = False,
        current_price: Optional[float] = None,
        pre_price: Optional[float] = None
    ) -> VolumePrediction:
        """
        预测当日总成交量
        
        支持两种预测模式：
        1. 同花顺风格（use_flush_style=True）：基于时段成交量占比分布
        2. 优化版（use_flush_style=False）：基于加权平均和趋势分析
        
        Args:
            trading_data: 秒成交数据列表
            current_volume: 当前累计成交量（手），如果为None则从交易数据计算
            use_flush_style: 是否使用同花顺风格的预测算法，默认False
        
        Returns:
            成交量预测结果
        """
        # 如果使用同花顺风格，调用专门的预测方法
        if use_flush_style:
            return self.predict_volume_flush(trading_data, current_volume, current_price, pre_price)
        
        # 否则使用优化版预测算法
        """
        优化策略：
        1. 时间分段预测：考虑开盘、盘中、收盘不同时段的成交量模式
        2. 加权平均：给最近的数据更高权重，反映最新趋势
        3. 成交量趋势：检测成交量加速/减速，调整预测
        4. 价格波动影响：价格大幅波动时成交量通常会放大
        5. 时段调整因子：根据当前时段和历史模式调整预测
        """
        if not trading_data:
            return VolumePrediction(
                current_volume=0.0,
                predicted_total_volume=0.0,
                completion_percentage=0.0,
                elapsed_seconds=0,
                total_trading_seconds=self.total_trading_seconds,
                avg_volume_per_second=0.0,
                volume_surge_detected=False,
                price_surge_detected=False,
                price_drop_detected=False,
                alert_messages=[]
            )
        
        # 计算当前累计成交量
        if current_volume is None:
            current_volume = sum(t.get('volume', 0) for t in trading_data)
        
        # 计算已交易秒数
        elapsed_seconds = self.calculate_elapsed_seconds(trading_data)
        
        if elapsed_seconds <= 0:
            avg_volume_per_second = 0.0
            predicted_total_volume = current_volume if current_volume > 0 else 0.0
            completion_percentage = 0.0
        else:
            # 1. 计算加权平均每秒成交量（给最近的数据更高权重）
            weighted_avg = self._calculate_weighted_avg_volume(trading_data, elapsed_seconds)
            
            # 2. 检测成交量趋势（加速/减速）
            volume_trend_factor = self._calculate_volume_trend_factor(trading_data)
            
            # 3. 计算价格波动对成交量的影响
            price_volatility_factor = self._calculate_price_volatility_factor(trading_data)
            
            # 4. 计算时段调整因子（开盘、盘中、收盘的成交量模式不同）
            time_segment_factor = self._calculate_time_segment_factor(elapsed_seconds)
            
            # 5. 综合预测：基础预测 * 趋势因子 * 波动因子 * 时段因子
            base_avg_volume_per_second = weighted_avg
            adjusted_avg_volume_per_second = (
                base_avg_volume_per_second 
                * volume_trend_factor 
                * price_volatility_factor 
                * time_segment_factor
            )
            
            # 6. 计算剩余时间的预测成交量
            remaining_seconds = self.total_trading_seconds - elapsed_seconds
            if remaining_seconds > 0:
                predicted_remaining_volume = adjusted_avg_volume_per_second * remaining_seconds
                predicted_total_volume = current_volume + predicted_remaining_volume
            else:
                # 已经收盘或接近收盘，使用当前成交量
                predicted_total_volume = current_volume
            
            avg_volume_per_second = adjusted_avg_volume_per_second
        
        # 计算完成百分比
        if predicted_total_volume > 0:
            completion_percentage = (current_volume / predicted_total_volume) * 100
        else:
            completion_percentage = 0.0
        
        # 检测预警信号
        alerts = self._detect_alerts(trading_data, current_volume, avg_volume_per_second)
        
        return VolumePrediction(
            current_volume=current_volume,
            predicted_total_volume=predicted_total_volume,
            completion_percentage=completion_percentage,
            elapsed_seconds=elapsed_seconds,
            total_trading_seconds=self.total_trading_seconds,
            avg_volume_per_second=avg_volume_per_second,
            volume_surge_detected=alerts['volume_surge'],
            price_surge_detected=alerts['price_surge'],
            price_drop_detected=alerts['price_drop'],
            alert_messages=alerts['messages']
        )
    
    def _calculate_weighted_avg_volume(
        self,
        trading_data: List[Dict[str, Any]],
        elapsed_seconds: int
    ) -> float:
        """
        计算加权平均每秒成交量（给最近的数据更高权重）
        
        Args:
            trading_data: 秒成交数据列表
            elapsed_seconds: 已交易秒数
        
        Returns:
            加权平均每秒成交量
        """
        if not trading_data or elapsed_seconds <= 0:
            return 0.0
        
        # 将数据分成多个时间段，给最近的时间段更高权重
        # 最近30%的数据权重为0.5，中间40%权重为0.3，最早30%权重为0.2
        n = len(trading_data)
        if n < 10:
            # 数据太少，直接计算平均
            total_volume = sum(t.get('volume', 0) for t in trading_data)
            return total_volume / elapsed_seconds if elapsed_seconds > 0 else 0.0
        
        # 分段计算
        recent_end = n
        recent_start = max(0, int(n * 0.7))  # 最近30%
        middle_end = recent_start
        middle_start = max(0, int(n * 0.3))  # 中间40%
        early_end = middle_start
        early_start = 0  # 最早30%
        
        # 计算各段的平均成交量
        recent_volumes = [t.get('volume', 0) for t in trading_data[recent_start:recent_end]]
        middle_volumes = [t.get('volume', 0) for t in trading_data[middle_start:middle_end]] if middle_end > middle_start else []
        early_volumes = [t.get('volume', 0) for t in trading_data[early_start:early_end]] if early_end > early_start else []
        
        recent_avg = np.mean(recent_volumes) if recent_volumes else 0.0
        middle_avg = np.mean(middle_volumes) if middle_volumes else 0.0
        early_avg = np.mean(early_volumes) if early_volumes else 0.0
        
        # 加权平均
        if recent_avg > 0 or middle_avg > 0 or early_avg > 0:
            weighted_avg = recent_avg * 0.5 + middle_avg * 0.3 + early_avg * 0.2
        else:
            # 如果所有段都是0，使用整体平均
            total_volume = sum(t.get('volume', 0) for t in trading_data)
            weighted_avg = total_volume / n if n > 0 else 0.0
        
        return weighted_avg
    
    def _calculate_volume_trend_factor(
        self,
        trading_data: List[Dict[str, Any]]
    ) -> float:
        """
        计算成交量趋势因子（检测成交量加速/减速）
        
        Args:
            trading_data: 秒成交数据列表
        
        Returns:
            趋势因子（>1表示加速，<1表示减速，1表示平稳）
        """
        if len(trading_data) < 20:
            return 1.0  # 数据不足，不调整
        
        # 将数据分成三段：最近、中间、最早
        n = len(trading_data)
        recent = trading_data[-min(20, n//3):]
        middle = trading_data[-min(40, 2*n//3):-min(20, n//3)] if n >= 40 else []
        early = trading_data[:-min(40, 2*n//3)] if n >= 40 else []
        
        recent_avg = np.mean([t.get('volume', 0) for t in recent]) if recent else 0.0
        middle_avg = np.mean([t.get('volume', 0) for t in middle]) if middle else 0.0
        early_avg = np.mean([t.get('volume', 0) for t in early]) if early else 0.0
        
        # 计算趋势：如果最近 > 中间 > 最早，表示加速；反之表示减速
        if early_avg > 0 and middle_avg > 0:
            # 计算增长率
            early_to_middle = (middle_avg - early_avg) / early_avg if early_avg > 0 else 0.0
            middle_to_recent = (recent_avg - middle_avg) / middle_avg if middle_avg > 0 else 0.0
            
            # 如果增长率在增加，表示加速；在减少，表示减速
            if middle_to_recent > early_to_middle + 0.1:  # 加速
                factor = 1.0 + min(0.3, (middle_to_recent - early_to_middle) * 0.5)
            elif middle_to_recent < early_to_middle - 0.1:  # 减速
                factor = 1.0 - min(0.2, (early_to_middle - middle_to_recent) * 0.3)
            else:
                factor = 1.0  # 平稳
        elif recent_avg > 0 and middle_avg > 0:
            # 只有两段数据
            ratio = recent_avg / middle_avg if middle_avg > 0 else 1.0
            if ratio > 1.2:
                factor = 1.1  # 加速
            elif ratio < 0.8:
                factor = 0.9  # 减速
            else:
                factor = 1.0
        else:
            factor = 1.0
        
        # 限制因子范围在0.7-1.5之间，避免过度调整
        return max(0.7, min(1.5, factor))
    
    def _calculate_price_volatility_factor(
        self,
        trading_data: List[Dict[str, Any]]
    ) -> float:
        """
        计算价格波动对成交量的影响因子
        
        价格大幅波动时，成交量通常会放大
        
        Args:
            trading_data: 秒成交数据列表
        
        Returns:
            波动因子（>1表示波动大，成交量会放大）
        """
        if len(trading_data) < 10:
            return 1.0
        
        # 提取价格数据
        prices = [t.get('price', 0) for t in trading_data if t.get('price', 0) > 0]
        if len(prices) < 10:
            return 1.0
        
        # 计算价格波动率（标准差 / 平均值）
        price_mean = np.mean(prices)
        if price_mean <= 0:
            return 1.0
        
        price_std = np.std(prices)
        volatility = price_std / price_mean
        
        # 计算价格变化幅度（最高价 - 最低价）/ 平均价
        price_range = (max(prices) - min(prices)) / price_mean if price_mean > 0 else 0.0
        
        # 综合波动指标
        combined_volatility = (volatility * 0.6 + price_range * 0.4)
        
        # 根据波动程度调整因子
        # 波动率 < 0.5%：因子 = 0.95（波动小，成交量可能略减）
        # 波动率 0.5%-1%：因子 = 1.0（正常）
        # 波动率 1%-2%：因子 = 1.1（波动较大，成交量会放大）
        # 波动率 > 2%：因子 = 1.2（波动很大，成交量会明显放大）
        if combined_volatility < 0.005:
            factor = 0.95
        elif combined_volatility < 0.01:
            factor = 1.0
        elif combined_volatility < 0.02:
            factor = 1.0 + (combined_volatility - 0.01) * 10  # 1.0-1.1
        else:
            factor = 1.2
        
        # 限制因子范围
        return max(0.9, min(1.3, factor))
    
    def _calculate_time_segment_factor(
        self,
        elapsed_seconds: int
    ) -> float:
        """
        计算时段调整因子
        
        A股交易中，不同时段的成交量模式不同：
        - 开盘（9:30-10:00）：成交量通常较大，因子 > 1
        - 早盘（10:00-11:00）：成交量中等，因子 ≈ 1
        - 午前（11:00-11:30）：成交量较小，因子 < 1
        - 午后开盘（13:00-13:30）：成交量较大，因子 > 1
        - 盘中（13:30-14:30）：成交量中等，因子 ≈ 1
        - 尾盘（14:30-15:00）：成交量较大，因子 > 1
        
        Args:
            elapsed_seconds: 已交易秒数
        
        Returns:
            时段调整因子
        """
        # 计算当前处于哪个时段
        morning_seconds = 7200  # 上午2小时
        afternoon_start_seconds = 7200  # 下午从7200秒开始
        
        if elapsed_seconds <= 0:
            return 1.0
        
        # 计算当前时间（从9:30开始）
        current_time_seconds = elapsed_seconds
        
        # 上午时段（0-7200秒）
        if current_time_seconds <= morning_seconds:
            # 开盘30分钟（0-1800秒）：成交量较大
            if current_time_seconds <= 1800:
                # 开盘初期成交量最大，逐渐减小
                factor = 1.15 - (current_time_seconds / 1800) * 0.1  # 1.15 -> 1.05
            # 早盘（1800-5400秒）：成交量中等
            elif current_time_seconds <= 5400:
                factor = 1.0
            # 午前（5400-7200秒）：成交量较小
            else:
                factor = 0.9
        # 下午时段（7200-14400秒）
        else:
            afternoon_seconds = current_time_seconds - afternoon_start_seconds
            # 午后开盘30分钟（0-1800秒）：成交量较大
            if afternoon_seconds <= 1800:
                factor = 1.1 - (afternoon_seconds / 1800) * 0.05  # 1.1 -> 1.05
            # 盘中（1800-5400秒）：成交量中等
            elif afternoon_seconds <= 5400:
                factor = 1.0
            # 尾盘（5400-7200秒）：成交量较大
            else:
                # 越接近收盘，成交量越大
                tail_ratio = (afternoon_seconds - 5400) / 1800  # 0-1
                factor = 1.0 + tail_ratio * 0.15  # 1.0 -> 1.15
        
        return max(0.85, min(1.2, factor))
    
    def _detect_alerts(
        self,
        trading_data: List[Dict[str, Any]],
        current_volume: float,
        avg_volume_per_second: float
    ) -> Dict[str, Any]:
        """
        检测预警信号
        
        Args:
            trading_data: 秒成交数据列表
            current_volume: 当前累计成交量
            avg_volume_per_second: 平均每秒成交量
        
        Returns:
            预警信息字典
        """
        alerts = {
            'volume_surge': False,
            'price_surge': False,
            'price_drop': False,
            'messages': []
        }
        
        if len(trading_data) < 10:
            return alerts
        
        # 1. 检测突然放量（带方向标记）
        # 计算最近30秒的平均成交量
        recent_trades = trading_data[-30:] if len(trading_data) >= 30 else trading_data
        earlier_trades = trading_data[-60:-30] if len(trading_data) >= 60 else trading_data[:len(trading_data)//2]
        
        if recent_trades and earlier_trades:
            recent_avg_volume = np.mean([t.get('volume', 0) for t in recent_trades])
            earlier_avg_volume = np.mean([t.get('volume', 0) for t in earlier_trades])
            
            if earlier_avg_volume > 0:
                volume_ratio = recent_avg_volume / earlier_avg_volume
                # 如果最近30秒的成交量是之前的2倍以上，认为突然放量
                if volume_ratio >= 2.0:
                    alerts['volume_surge'] = True
                    
                    # 分析放量方向：通过大单的买卖方向判断
                    # 计算平均成交量，用于识别大单
                    avg_volume = np.mean([t.get('volume', 0) for t in recent_trades])
                    large_order_threshold = avg_volume * 2  # 大单阈值：平均成交量的2倍
                    
                    # 统计大单的买卖方向
                    large_buy_volume = 0
                    large_sell_volume = 0
                    for trade in recent_trades:
                        volume = trade.get('volume', 0)
                        trade_type = trade.get('trade_type', 0)
                        if volume >= large_order_threshold:
                            if trade_type == 2:  # 买入（外盘）
                                large_buy_volume += volume
                            elif trade_type == 1:  # 卖出（内盘）
                                large_sell_volume += volume
                    
                    # 判断放量方向
                    total_large_volume = large_buy_volume + large_sell_volume
                    if total_large_volume > 0:
                        buy_ratio = large_buy_volume / total_large_volume
                        if buy_ratio > 0.6:  # 买入占比>60%，向上放量
                            direction = "向上"
                            direction_icon = "📈"
                        elif buy_ratio < 0.4:  # 买入占比<40%，向下放量
                            direction = "向下"
                            direction_icon = "📉"
                        else:  # 买卖平衡
                            direction = "平衡"
                            direction_icon = "⚠️"
                    else:
                        # 没有大单数据，根据价格变化判断方向
                        if len(recent_trades) >= 5:
                            recent_prices = [t.get('price', 0) for t in recent_trades[-5:] if t.get('price', 0) > 0]
                            earlier_prices = [t.get('price', 0) for t in earlier_trades[-5:] if t.get('price', 0) > 0]
                            if recent_prices and earlier_prices:
                                recent_avg_price = np.mean(recent_prices)
                                earlier_avg_price = np.mean(earlier_prices)
                                if earlier_avg_price > 0:
                                    price_change_pct = ((recent_avg_price - earlier_avg_price) / earlier_avg_price) * 100
                                    if price_change_pct > 0.5:  # 价格上涨>0.5%
                                        direction = "向上"
                                        direction_icon = "📈"
                                    elif price_change_pct < -0.5:  # 价格下跌>0.5%
                                        direction = "向下"
                                        direction_icon = "📉"
                                    else:
                                        direction = "平衡"
                                        direction_icon = "⚠️"
                                else:
                                    direction = ""
                                    direction_icon = "⚠️"
                            else:
                                direction = ""
                                direction_icon = "⚠️"
                        else:
                            direction = ""
                            direction_icon = "⚠️"
                    
                    # 生成消息
                    if direction:
                        alerts['messages'].append(f"{direction_icon} 突然放量({direction})：最近30秒成交量是之前的{volume_ratio:.1f}倍")
                    else:
                        alerts['messages'].append(f"⚠️ 突然放量：最近30秒成交量是之前的{volume_ratio:.1f}倍")
        
        # 2. 检测突然上涨或下跌
        if len(trading_data) >= 20:
            # 计算最近10秒和之前10秒的平均价格
            recent_prices = [t.get('price', 0) for t in trading_data[-10:] if t.get('price', 0) > 0]
            earlier_prices = [t.get('price', 0) for t in trading_data[-20:-10] if t.get('price', 0) > 0]
            
            if recent_prices and earlier_prices:
                recent_avg_price = np.mean(recent_prices)
                earlier_avg_price = np.mean(earlier_prices)
                
                if earlier_avg_price > 0:
                    price_change_pct = ((recent_avg_price - earlier_avg_price) / earlier_avg_price) * 100
                    
                    # 如果价格上涨超过2%，认为突然上涨
                    if price_change_pct >= 2.0:
                        alerts['price_surge'] = True
                        alerts['messages'].append(f"📈 突然上涨：最近10秒价格上涨{price_change_pct:.2f}%")
                    
                    # 如果价格下跌超过2%，认为突然下跌
                    elif price_change_pct <= -2.0:
                        alerts['price_drop'] = True
                        alerts['messages'].append(f"📉 突然下跌：最近10秒价格下跌{abs(price_change_pct):.2f}%")
        
        # 3. 检测放量上涨或放量下跌
        if alerts['volume_surge']:
            if alerts['price_surge']:
                alerts['messages'].append("🔥 放量上涨：成交量放大且价格上涨，可能突破")
            elif alerts['price_drop']:
                alerts['messages'].append("💥 放量下跌：成交量放大但价格下跌，可能破位")
        
        return alerts


def predict_daily_volume(
    trading_data: List[Dict[str, Any]],
    current_volume: Optional[float] = None,
    total_trading_seconds: int = 1440,
    use_flush_style: bool = False,
    current_price: Optional[float] = None,
    pre_price: Optional[float] = None
) -> VolumePrediction:
    """
    预测当日总成交量
    
    Args:
        trading_data: 秒成交数据列表
        current_volume: 当前累计成交量（手），如果为None则从交易数据计算
        total_trading_seconds: 总交易秒数，默认1440秒
        use_flush_style: 是否使用同花顺风格的预测算法，默认False
        current_price: 当前价格（用于价格位置分析）
        pre_price: 前收盘价（用于计算涨跌幅和价格位置）
    
    Returns:
        成交量预测结果
    """
    predictor = VolumePredictor(total_trading_seconds=total_trading_seconds)
    return predictor.predict_volume(
        trading_data, 
        current_volume, 
        use_flush_style=use_flush_style,
        current_price=current_price,
        pre_price=pre_price
    )

