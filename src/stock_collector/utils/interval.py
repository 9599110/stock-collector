"""时间间隔工具类

提供随机时间间隔生成功能，支持固定间隔和递增间隔两种模式。
"""

from __future__ import annotations

import logging
import random
import time
from typing import Optional

# 使用相对导入（包内模块标准做法）
from .Logger import get_logger

logger = get_logger(__name__, level=logging.INFO)


class Interval:
    """时间间隔类
    
    根据传入的基础间隔时间，生成随机的时间间隔。
    支持固定间隔模式和递增间隔模式。
    
    示例:
        >>> # 固定间隔模式（默认）
        >>> interval = Interval(5.0)
        >>> sleep_time = interval.get()  # 返回 2.5 到 7.5 之间的随机数
        >>> sleep_time = interval.get()  # 每次都在 2.5 到 7.5 之间随机
        
        >>> # 递增间隔模式
        >>> interval = Interval(5.0, incremental=True)
        >>> sleep_time = interval.get()  # 第1次：2.5 到 7.5 之间随机
        >>> sleep_time = interval.get()  # 第2次：5.0 到 15.0 之间随机
        >>> sleep_time = interval.get()  # 第3次：12.5 到 37.5 之间随机
    """
    
    def __init__(
        self,
        base_interval: float,
        incremental: bool = False,
        variance: float = 0.5,
    ):
        """初始化时间间隔类
        
        Args:
            base_interval: 基础间隔时间（秒）
            incremental: 是否使用递增间隔模式，默认为 False（固定间隔模式）
            variance: 随机变化范围，默认为 0.5（即正负0.5倍）
                     例如 variance=0.5 表示在 base * 0.5 到 base * 1.5 之间随机
        """
        if base_interval <= 0:
            raise ValueError("基础间隔时间必须大于0")
        if variance < 0 or variance >= 1.0:
            raise ValueError("随机变化范围必须在 [0, 1) 之间")
        
        self.base_interval = base_interval
        self.incremental = incremental
        self.variance = variance
        self._call_count = 0  # 调用次数计数器（用于递增模式）
        
        # 固定模式下预先计算并缓存范围值，避免重复计算
        if not incremental:
            self._cached_min = base_interval * (1 - variance)
            self._cached_max = base_interval * (1 + variance)
        else:
            self._cached_min = None
            self._cached_max = None
    
    def _calculate_range(self, multiplier: float) -> tuple[float, float]:
        """计算指定倍数下的时间间隔范围（私有方法）
        
        Args:
            multiplier: 倍数
            
        Returns:
            (最小间隔, 最大间隔) 的元组
        """
        current_base = self.base_interval * multiplier
        min_interval = current_base * (1 - self.variance)
        max_interval = current_base * (1 + self.variance)
        return (min_interval, max_interval)
    
    def get(self) -> float:
        """获取当前的时间间隔
        
        固定间隔模式：
            - 每次都在 base * (1 - variance) 到 base * (1 + variance) 之间随机
        
        递增间隔模式：
            - 第1次：base * (1 - variance) 到 base * (1 + variance) 之间随机
            - 第2次：base * 2 * (1 - variance) 到 base * 2 * (1 + variance) 之间随机
            - 第3次：base * 4 * (1 - variance) 到 base * 4 * (1 + variance) 之间随机
            - 第n次：base * (2^(n-1)) * (1 - variance) 到 base * (2^(n-1)) * (1 + variance) 之间随机
        
        Returns:
            随机的时间间隔（秒）
        """
        if self.incremental:
            # 递增模式：倍数 = 2^(调用次数)
            # 第1次调用时 _call_count=0，倍数为 2^0=1
            # 第2次调用时 _call_count=1，倍数为 2^1=2
            # 第3次调用时 _call_count=2，倍数为 2^2=4
            multiplier = 2 ** self._call_count
            min_interval, max_interval = self._calculate_range(multiplier)
            # 递增模式时，增加调用次数（在返回前增加，以便下次调用时使用新的倍数）
            self._call_count += 1
        else:
            # 固定模式：使用缓存的范围值，避免重复计算
            min_interval = self._cached_min
            max_interval = self._cached_max
        
        # 生成随机间隔
        return random.uniform(min_interval, max_interval)
    
    def sleep(self, multiplier: float = 1.0) -> None:
        """等待一个随机的时间间隔（便捷方法）
        
        等同于调用 time.sleep(self.get() * multiplier)，但更简洁。
        
        Args:
            multiplier: 间隔倍数，默认为1.0
                       例如：multiplier=2.0 时，等待时间会乘以2倍
        
        示例:
            >>> interval = Interval(5.0, variance=0.5)
            >>> interval.sleep()  # 等待 2.5 到 7.5 秒之间的随机时间
            >>> interval.sleep(2.0)  # 等待 5.0 到 15.0 秒之间的随机时间（乘以2倍）
        """
        sleep_time = self.get() * multiplier
        
        # 如果间隔 <= 0，直接返回，不进行 sleep
        if sleep_time <= 0:
            logger.debug(
                "Interval.sleep | 间隔 <= 0 (%.2f)，跳过 sleep",
                sleep_time,
            )
            return
        
        logger.debug(
            "Interval.sleep | base=%.2f, incremental=%s, variance=%.2f, "
            "multiplier=%.2f, sleep=%.2f",
            self.base_interval,
            self.incremental,
            self.variance,
            multiplier,
            sleep_time,
        )
        time.sleep(sleep_time)
    
    def reset(self) -> None:
        """重置调用计数器（仅对递增模式有效）"""
        self._call_count = 0
    
    def get_current_multiplier(self) -> float:
        """获取当前的倍数（仅对递增模式有效）
        
        注意：返回的是下次调用 get() 时将使用的倍数
        
        Returns:
            当前的倍数，固定模式返回 1.0
        """
        if self.incremental:
            # 返回下次调用时将使用的倍数
            return 2 ** self._call_count
        return 1.0
    
    def get_current_range(self) -> tuple[float, float]:
        """获取当前的时间间隔范围
        
        注意：返回的是下次调用 get() 时将使用的范围
        
        Returns:
            (最小间隔, 最大间隔) 的元组
        """
        if self.incremental:
            # 递增模式：使用下次调用时将使用的倍数
            multiplier = 2 ** self._call_count
            return self._calculate_range(multiplier)
        else:
            # 固定模式：直接返回缓存的范围值
            return (self._cached_min, self._cached_max)
    
    def __repr__(self) -> str:
        """返回对象的字符串表示"""
        mode = "递增" if self.incremental else "固定"
        multiplier = self.get_current_multiplier()
        min_val, max_val = self.get_current_range()
        return (
            f"Interval(base={self.base_interval}, mode={mode}, "
            f"multiplier={multiplier}, range=[{min_val:.2f}, {max_val:.2f}])"
        )


def create_interval(
    base_interval: float,
    incremental: bool = False,
    variance: float = 0.5,
) -> Interval:
    """创建时间间隔对象的便捷函数
    
    Args:
        base_interval: 基础间隔时间（秒）
        incremental: 是否使用递增间隔模式
        variance: 随机变化范围，默认为 0.5
    
    Returns:
        Interval 对象
    
    示例:
        >>> interval = create_interval(5.0, incremental=True)
        >>> sleep_time = interval.get()
    """
    return Interval(base_interval, incremental=incremental, variance=variance)


def sleep_interval(
    base_interval: float,
    incremental: bool = False,
    variance: float = 0.5,
    multiplier: float = 1.0,
) -> None:
    """等待一个随机的时间间隔（便捷函数）
    
    创建一个 Interval 对象并立即等待一个随机的时间间隔。
    适用于简单的单次等待场景。
    
    Args:
        base_interval: 基础间隔时间（秒）
        incremental: 是否使用递增间隔模式，默认为 False
        variance: 随机变化范围，默认为 0.5
        multiplier: 间隔倍数，默认为1.0
    
    示例:
        >>> # 固定间隔模式：等待 2.5 到 7.5 秒之间的随机时间
        >>> sleep_interval(5.0, variance=0.5)
        
        >>> # 使用倍数：等待 5.0 到 15.0 秒之间的随机时间（乘以2倍）
        >>> sleep_interval(5.0, variance=0.5, multiplier=2.0)
        
        >>> # 替代原来的写法
        >>> # 原来: time.sleep(1.0)
        >>> # 现在: sleep_interval(1.0, variance=0.1)  # 等待 0.9 到 1.1 秒
    """
    interval = Interval(base_interval, incremental=incremental, variance=variance)
    interval.sleep(multiplier)

