"""Provider注册表."""

from __future__ import annotations

from typing import Dict, Type

from ..core.provider import BaseProvider

# Provider注册表
_PROVIDER_REGISTRY: Dict[str, Type[BaseProvider]] = {}


def _init_registry():
    """初始化Provider注册表."""
    if _PROVIDER_REGISTRY:
        return
    
    # 延迟导入，避免循环导入
    from .eastmoney_provider import EastMoneyProvider
    
    from .mairui_hsdata import MairuiHSDataProvider
    
    # 导入麦蕊API相关Provider
    try:
        from .mairuiapi import MairuiApiProvider
        _PROVIDER_REGISTRY["mairuiapi"] = MairuiApiProvider
    except ImportError:
        # 如果导入失败，使用兼容类
        pass
    
    try:
        from .mairuiapi.manager import MairuiApiManager
        _PROVIDER_REGISTRY["mairui_api_manager"] = MairuiApiManager
    except ImportError:
        pass
    
    _PROVIDER_REGISTRY["eastmoney"] = EastMoneyProvider
    _PROVIDER_REGISTRY["mairui_hsdata"] = MairuiHSDataProvider


def get_provider(name: str, **kwargs) -> BaseProvider:
    """
    获取Provider实例.

    Args:
        name: Provider名称
        **kwargs: Provider初始化参数

    Returns:
        Provider实例

    Raises:
        ValueError: 如果Provider不存在
    """
    _init_registry()
    
    if name not in _PROVIDER_REGISTRY:
        available = ", ".join(_PROVIDER_REGISTRY.keys())
        raise ValueError(f"Provider '{name}' 不存在。可用的Provider: {available}")
    
    provider_class = _PROVIDER_REGISTRY[name]
    return provider_class(**kwargs)


def list_providers() -> list[str]:
    """
    列出所有可用的Provider.

    Returns:
        Provider名称列表
    """
    _init_registry()
    return list(_PROVIDER_REGISTRY.keys())


def register_provider(name: str, provider_class: Type[BaseProvider]) -> None:
    """
    注册新的Provider.

    Args:
        name: Provider名称
        provider_class: Provider类
    """
    _PROVIDER_REGISTRY[name] = provider_class


# 导出常用类
_init_registry()

__all__ = [
    "BaseProvider",
    "get_provider",
    "list_providers",
    "register_provider",
]
