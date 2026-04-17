"""项目自定义异常类.

提供统一的异常层次结构，便于错误处理和日志记录。
"""

from __future__ import annotations


class StockCollectorException(Exception):
    """项目基础异常类."""
    
    def __init__(self, message: str, details: dict | None = None):
        """
        初始化异常.
        
        Args:
            message: 错误消息
            details: 详细信息字典
        """
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ProviderError(StockCollectorException):
    """Provider相关错误."""
    pass


class StorageError(StockCollectorException):
    """存储相关错误."""
    pass


class NetworkError(StockCollectorException):
    """网络相关错误."""
    pass


class ConfigError(StockCollectorException):
    """配置相关错误."""
    pass


class DataError(StockCollectorException):
    """数据相关错误."""
    pass


class ValidationError(StockCollectorException):
    """数据验证错误."""
    pass


__all__ = [
    "StockCollectorException",
    "ProviderError",
    "StorageError",
    "NetworkError",
    "ConfigError",
    "DataError",
    "ValidationError",
]

