"""分析服务

统一的分析接口，整合所有分析功能
"""

from __future__ import annotations

from typing import Dict, List, Any, Optional
import pandas as pd

from stock_collector.analyzers.base import BaseAnalyzer
from stock_collector.analyzers.volume.rapid_increase import RapidIncreaseAnalyzer


class AnalysisService:
    """分析服务 - 统一的分析接口
    
    整合所有分析功能，提供统一的分析接口
    """
    
    def __init__(self):
        """初始化分析服务"""
        self.rapid_increase_analyzer = RapidIncreaseAnalyzer()
        # 其他分析器将在后续迁移中逐步添加
        self._analyzers: Dict[str, BaseAnalyzer] = {
            'rapid_increase': self.rapid_increase_analyzer,
        }
    
    def register_analyzer(self, name: str, analyzer: BaseAnalyzer):
        """注册分析器
        
        Args:
            name: 分析器名称
            analyzer: 分析器实例
        """
        self._analyzers[name] = analyzer
    
    def analyze_rapid_increase(
        self,
        trading_data: List[Dict[str, Any]],
        min_price_increase_pct: float = 1.0,
        max_pullback_ratio: float = 0.3
    ) -> List[Dict[str, Any]]:
        """分析快速拉升阶段
        
        Args:
            trading_data: 秒成交数据列表
            min_price_increase_pct: 最小价格涨幅（百分比）
            max_pullback_ratio: 允许的最大回调比例
            
        Returns:
            快速拉升阶段列表
        """
        analyzer = RapidIncreaseAnalyzer(
            min_price_increase_pct=min_price_increase_pct,
            max_pullback_ratio=max_pullback_ratio
        )
        result = analyzer.analyze({'trading_data': trading_data})
        return result.get('stages', [])
    
    def analyze_stock_comprehensive(
        self,
        trading_data: List[Dict[str, Any]],
        price_df: Optional[pd.DataFrame] = None,
        fund_flow_df: Optional[pd.DataFrame] = None,
        pre_price: float = 0.0,
        current_price: Optional[float] = None,
        include_rapid_increase: bool = True
    ) -> Dict[str, Any]:
        """综合分析单只股票
        
        整合所有分析功能，提供综合分析结果
        
        Args:
            trading_data: 秒成交数据列表
            price_df: 五档价格数据（可选）
            fund_flow_df: 资金流数据（可选）
            pre_price: 前收盘价
            current_price: 当前价格（可选，如果为None则从trading_data计算）
            include_rapid_increase: 是否包含快速拉升分析
            
        Returns:
            综合分析结果字典
        """
        result = {
            'success': True,
            'analyses': {},
        }
        
        # 计算当前价格（如果未提供）
        if current_price is None and trading_data:
            prices = [t.get('price', 0) for t in trading_data if t.get('price', 0) > 0]
            if prices:
                current_price = prices[-1]
        
        # 快速拉升分析
        if include_rapid_increase:
            rapid_increase_stages = self.analyze_rapid_increase(trading_data)
            result['analyses']['rapid_increase'] = {
                'stages': rapid_increase_stages,
                'stage_count': len(rapid_increase_stages),
            }
            
            # 计算当日总成交量
            daily_total_volume = sum(t.get('volume', 0) for t in trading_data)
            result['analyses']['rapid_increase']['daily_total_volume'] = daily_total_volume
        
        # 其他分析将在后续迁移中逐步添加
        # - 趋势分析
        # - 模式分析
        # - 资金分类分析
        # - 成交量预测
        
        return result
    
    def get_analyzer(self, name: str) -> Optional[BaseAnalyzer]:
        """获取指定的分析器
        
        Args:
            name: 分析器名称
            
        Returns:
            分析器实例，如果不存在则返回None
        """
        return self._analyzers.get(name)

