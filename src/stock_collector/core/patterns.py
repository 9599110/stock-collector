"""设计模式实现.

提供策略模式、工厂模式等常用设计模式的实现。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Type, TypeVar, Generic, Optional

T = TypeVar("T")


class Strategy(ABC):
    """策略模式基类."""
    
    @abstractmethod
    def execute(self, *args, **kwargs) -> Any:
        """执行策略."""
        pass


class StrategyRegistry:
    """策略注册表."""
    
    def __init__(self):
        self._strategies: Dict[str, Type[Strategy]] = {}
    
    def register(self, name: str, strategy_class: Type[Strategy]):
        """
        注册策略.
        
        Args:
            name: 策略名称
            strategy_class: 策略类
        """
        self._strategies[name] = strategy_class
    
    def get(self, name: str) -> Optional[Type[Strategy]]:
        """
        获取策略类.
        
        Args:
            name: 策略名称
            
        Returns:
            策略类，如果不存在则返回None
        """
        return self._strategies.get(name)
    
    def list(self) -> list[str]:
        """
        列出所有已注册的策略名称.
        
        Returns:
            策略名称列表
        """
        return list(self._strategies.keys())


class Factory(ABC, Generic[T]):
    """工厂模式基类."""
    
    @abstractmethod
    def create(self, *args, **kwargs) -> T:
        """创建对象."""
        pass


class Singleton:
    """单例模式."""
    
    _instances: Dict[Type, Any] = {}
    
    def __new__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__new__(cls)
        return cls._instances[cls]


class Observer(ABC):
    """观察者模式 - 观察者接口."""
    
    @abstractmethod
    def update(self, subject: "Subject", *args, **kwargs):
        """接收通知."""
        pass


class Subject:
    """观察者模式 - 主题类."""
    
    def __init__(self):
        self._observers: list[Observer] = []
    
    def attach(self, observer: Observer):
        """添加观察者."""
        if observer not in self._observers:
            self._observers.append(observer)
    
    def detach(self, observer: Observer):
        """移除观察者."""
        if observer in self._observers:
            self._observers.remove(observer)
    
    def notify(self, *args, **kwargs):
        """通知所有观察者."""
        for observer in self._observers:
            observer.update(self, *args, **kwargs)


__all__ = [
    "Strategy",
    "StrategyRegistry",
    "Factory",
    "Singleton",
    "Observer",
    "Subject",
]

