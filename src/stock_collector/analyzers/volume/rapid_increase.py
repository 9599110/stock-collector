"""快速拉升阶段分析器

分析秒成交数据中快速拉升大幅上涨阶段的成交量与均价
"""

from __future__ import annotations

from typing import List, Dict, Any
from stock_collector.analyzers.base import BaseAnalyzer


def parse_time(time_str: str) -> int:
    """将时间字符串转换为秒数（从00:00:00开始）
    
    Args:
        time_str: 时间字符串，格式为 "HH:MM:SS"
    
    Returns:
        从00:00:00开始的秒数
    """
    try:
        parts = time_str.split(':')
        if len(parts) == 3:
            hours = int(parts[0])
            minutes = int(parts[1])
            seconds = int(parts[2])
            return hours * 3600 + minutes * 60 + seconds
        return 0
    except (ValueError, IndexError):
        return 0


class RapidIncreaseAnalyzer(BaseAnalyzer):
    """快速拉升阶段分析器
    
    从低点追踪到最高点，识别快速拉升大幅上涨阶段
    """
    
    def __init__(
        self,
        min_price_increase_pct: float = 1.0,
        max_pullback_ratio: float = 0.3
    ):
        """初始化分析器
        
        Args:
            min_price_increase_pct: 最小价格涨幅（百分比），默认1.0%
            max_pullback_ratio: 允许的最大回调比例（相对于涨幅），默认0.3（30%）
        """
        self.min_price_increase_pct = min_price_increase_pct
        self.max_pullback_ratio = max_pullback_ratio
    
    def analyze(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """执行快速拉升阶段分析
        
        Args:
            data: 输入数据字典，必须包含 'trading_data' 字段
            
        Returns:
            分析结果字典，包含 'stages' 字段（快速拉升阶段列表）
        """
        trading_data = data.get('trading_data', [])
        if not trading_data:
            return {'stages': []}
        
        stages = self.find_rapid_increase_stages(trading_data)
        return {'stages': stages}
    
    def find_rapid_increase_stages(
        self,
        trading_data: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """识别快速拉升大幅上涨阶段
        
        新逻辑：从低点追踪到最高点，不使用固定时间窗口
        例如：002905在10:55～11:01从11.01拉到11.35这种成交特征
        
        Args:
            trading_data: 秒成交数据列表，每个元素包含 time, price, volume, trade_type
        
        Returns:
            快速拉升阶段列表
        """
        if not trading_data or len(trading_data) < 2:
            return []
        
        # 过滤有效数据（价格和成交量都大于0）
        valid_trades = [
            t for t in trading_data
            if t.get('price', 0) > 0 and t.get('volume', 0) > 0
        ]
        
        if len(valid_trades) < 2:
            return []
        
        # 按时间排序（确保顺序正确）
        valid_trades.sort(key=lambda x: parse_time(x.get('time', '00:00:00')))
        
        stages = []
        i = 0
        
        while i < len(valid_trades) - 1:
            # 从当前位置开始，寻找低点
            start_idx = i
            start_trade = valid_trades[start_idx]
            start_price = start_trade['price']
            start_time = start_trade['time']
            
            # 向前查找局部低点（如果后续价格更高，说明当前可能是低点）
            is_low_point = True
            lookback = min(3, start_idx)  # 向前看3个点
            for j in range(start_idx - lookback, start_idx):
                if j >= 0 and valid_trades[j]['price'] < start_price:
                    is_low_point = False
                    break
            
            # 如果不是明显的低点，跳过
            if not is_low_point and start_idx > 0:
                i += 1
                continue
            
            # 从低点开始追踪到最高点
            max_price = start_price
            max_price_idx = start_idx
            j = start_idx + 1
            
            # 追踪价格上涨过程，允许小幅回调
            while j < len(valid_trades):
                current_trade = valid_trades[j]
                current_price = current_trade['price']
                
                # 如果价格创新高，更新最高点
                if current_price > max_price:
                    max_price = current_price
                    max_price_idx = j
                else:
                    # 价格下跌，检查回调幅度
                    price_increase = max_price - start_price
                    current_pullback = max_price - current_price
                    
                    # 如果回调幅度超过允许范围（相对于涨幅），结束阶段
                    if price_increase > 0:
                        pullback_ratio = current_pullback / price_increase
                        if pullback_ratio > self.max_pullback_ratio:
                            # 回调过大，结束阶段
                            break
                
                j += 1
            
            # 检查是否形成有效的快速拉升阶段
            if max_price_idx > start_idx:
                # 使用最高点作为结束点
                end_trade = valid_trades[max_price_idx]
                end_price = max_price
                end_time = end_trade['time']
                
                # 计算涨幅
                price_increase_pct = (end_price - start_price) / start_price * 100
                
                # 如果涨幅超过阈值，记录为快速拉升阶段
                if price_increase_pct >= self.min_price_increase_pct:
                    # 只统计到最高点的交易（不包括回调部分）
                    stage_trades = valid_trades[start_idx:max_price_idx + 1]
                    
                    # 计算总成交量和加权平均价格
                    total_volume = sum(t['volume'] for t in stage_trades)
                    total_amount = sum(t['price'] * t['volume'] for t in stage_trades)
                    avg_price = total_amount / total_volume if total_volume > 0 else 0.0
                    
                    # 计算阶段持续时间（秒）
                    duration_seconds = parse_time(end_time) - parse_time(start_time)
                    if duration_seconds < 0:
                        duration_seconds = 0
                    
                    stages.append({
                        'start_time': start_time,
                        'end_time': end_time,
                        'duration_seconds': duration_seconds,
                        'start_price': start_price,
                        'end_price': end_price,
                        'price_increase': end_price - start_price,
                        'price_increase_pct': price_increase_pct,
                        'total_volume': total_volume,
                        'avg_price': avg_price,
                        'trade_count': len(stage_trades),
                        'trades': stage_trades
                    })
                    
                    # 移动到最高点之后，继续寻找下一个阶段
                    i = max_price_idx + 1
                else:
                    # 涨幅不够，继续下一个点
                    i += 1
            else:
                i += 1
        
        return stages

