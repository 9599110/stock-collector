"""分析器基类

定义分析器的统一接口
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional


class BaseAnalyzer(ABC):
    """分析器基类
    
    所有分析器都应该继承此类，实现统一的接口
    """
    
    @abstractmethod
    def analyze(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """执行分析
        
        Args:
            data: 输入数据字典，包含分析所需的数据
            
        Returns:
            分析结果字典
        """
        pass
    
    def validate_data(self, data: Dict[str, Any]) -> bool:
        """验证输入数据是否有效
        
        Args:
            data: 输入数据字典
            
        Returns:
            True 如果数据有效，否则 False
        """
        return True
    
    def get_required_fields(self) -> List[str]:
        """获取分析所需的字段列表
        
        Returns:
            必需字段列表
        """
        return []

