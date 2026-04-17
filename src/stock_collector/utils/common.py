"""通用工具函数模块.

用于放置项目中可复用的通用函数，例如:
- A股交易时间检查
- 对象是否为空判断
- 以及将来新增的其它工具函数
"""

from __future__ import annotations

from datetime import datetime, time as dt_time
from typing import Any, Iterable, Mapping, Optional

from ..utils.Logger import get_logger

logger = get_logger(__name__)


def is_a_share_trading_time(
    dt: Optional[datetime] = None,
    *,
    check_weekday: bool = True,
) -> bool:
    """判断是否为 A 股正常交易时间（不含节假日、临时停牌等特殊情况）.

    规则说明（上交所/深交所常规交易时段）:
    - 交易日: 周一 ~ 周五
    - 交易时间:
      - 09:30 ~ 11:30
      - 13:00 ~ 15:00

    注意: 本函数不考虑节假日、特殊停牌等，只做“工作日 + 时间段”的快速判断。

    Args:
        dt: 要检查的时间，不传则使用当前本地时间
        check_weekday: 是否检查星期几（默认 True，过滤周末）

    Returns:
        bool: True 表示在交易时间段内，False 表示不在
    """
    dt = dt or datetime.now()

    if check_weekday:
        # Monday is 0 and Sunday is 6
        if dt.weekday() >= 5:
            return False

    current_time = dt.time()

    morning_start = dt_time(9, 30)
    morning_end = dt_time(11, 30)
    afternoon_start = dt_time(13, 0)
    afternoon_end = dt_time(15, 0)

    in_morning = morning_start <= current_time <= morning_end
    in_afternoon = afternoon_start <= current_time <= afternoon_end

    return in_morning or in_afternoon


def is_empty(obj: Any) -> bool:
    """通用“空对象”判断函数.

    判定规则:
    - None → 认为是空
    - 字符串: 去除首尾空白后长度为 0 → 空
    - 容器类型 (list/tuple/set/dict 等): len(obj) == 0 → 空
    - 其它类型: 不做强制判断，返回 False（即认为不为空）

    Args:
        obj: 任意对象

    Returns:
        bool: True 表示“空”，False 表示“非空”
    """
    if obj is None:
        return True

    # 字符串特殊处理
    if isinstance(obj, str):
        return len(obj.strip()) == 0

    # 容器类型: list/tuple/set/dict 以及实现了 __len__ 的自定义类型
    if isinstance(obj, (Iterable, Mapping)) and not isinstance(obj, (str, bytes)):
        try:
            return len(obj) == 0  # type: ignore[arg-type]
        except TypeError:
            # 某些可迭代对象可能不支持 len()
            return False

    return False


__all__ = [
    "is_a_share_trading_time",
    "is_empty",
]


