"""服务层模块

提供业务逻辑服务，连接脚本层和领域层
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from stock_collector.services.analysis_service import AnalysisService
    from stock_collector.services.collection_service import CollectionService

__all__ = [
    "AnalysisService",
    "CollectionService",
]


def __getattr__(name: str) -> Any:
    # Lazy imports to avoid pulling heavy dependencies (e.g. pandas) at package import time.
    if name == "AnalysisService":
        from stock_collector.services.analysis_service import AnalysisService as _AnalysisService

        return _AnalysisService
    if name == "CollectionService":
        from stock_collector.services.collection_service import (
            CollectionService as _CollectionService,
        )

        return _CollectionService
    raise AttributeError(name)

