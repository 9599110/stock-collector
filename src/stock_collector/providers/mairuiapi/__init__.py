"""麦蕊API采集模块."""

from __future__ import annotations

# 导入旧的MairuiApiProvider（向后兼容）
try:
    from ..mairuiapi_legacy import MairuiApiProvider
except ImportError:
    # 如果旧文件不存在，创建一个兼容类
    from ...core.provider import BaseProvider
    from typing import Any, Dict, List
    
    class MairuiApiProvider(BaseProvider):
        """向后兼容的MairuiApiProvider."""
        def __init__(self, *args, **kwargs):
            super().__init__(name="mairuiapi", base_url="https://www.mairuiapi.com", *args, **kwargs)
        
        def get_tasks(self) -> List[Dict[str, Any]]:
            return []
        
        def build_request(self, task: Dict[str, Any]) -> Dict[str, Any]:
            return {}
        
        def parse_response(self, response: Any, task: Dict[str, Any]) -> Dict[str, Any]:
            return {}

from .base import MairuiBaseProvider
from .instrument import InstrumentProvider
from .stock_list import StockListProvider
from .trading_calendar import TradingCalendarProvider
from .industry import IndustryProvider
from .concept import ConceptProvider
from .manager import MairuiApiManager

__all__ = [
    "MairuiApiProvider",  # 向后兼容
    "MairuiBaseProvider",
    "InstrumentProvider",
    "StockListProvider",
    "TradingCalendarProvider",
    "IndustryProvider",
    "ConceptProvider",
    "MairuiApiManager",
]

