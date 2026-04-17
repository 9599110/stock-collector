"""券商接口抽象基类.

定义统一的券商接口规范，便于对接不同券商的API。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class OrderType(str, Enum):
    """订单类型."""

    MARKET = "market"  # 市价单
    LIMIT = "limit"  # 限价单
    STOP = "stop"  # 止损单


class OrderSide(str, Enum):
    """订单方向."""

    BUY = "buy"  # 买入
    SELL = "sell"  # 卖出


class OrderStatus(str, Enum):
    """订单状态."""

    PENDING = "pending"  # 待提交
    SUBMITTED = "submitted"  # 已提交
    FILLED = "filled"  # 已成交
    PARTIAL = "partial"  # 部分成交
    CANCELLED = "cancelled"  # 已撤销
    REJECTED = "rejected"  # 已拒绝


@dataclass
class Order:
    """订单信息."""

    order_id: str
    code: str  # 股票代码
    side: OrderSide  # 买入/卖出
    order_type: OrderType  # 订单类型
    price: float  # 价格
    volume: int  # 数量（手）
    status: OrderStatus  # 状态
    filled_volume: int = 0  # 已成交数量
    filled_amount: float = 0.0  # 已成交金额
    create_time: Optional[datetime] = None
    update_time: Optional[datetime] = None


@dataclass
class Position:
    """持仓信息."""

    code: str  # 股票代码
    name: str  # 股票名称
    volume: int  # 持仓数量（手）
    available_volume: int  # 可用数量（手）
    cost_price: float  # 成本价
    current_price: float  # 当前价
    market_value: float  # 市值
    profit: float  # 盈亏
    profit_pct: float  # 盈亏比例


@dataclass
class Account:
    """账户信息."""

    total_asset: float  # 总资产
    available_cash: float  # 可用资金
    market_value: float  # 市值
    profit: float  # 总盈亏
    profit_pct: float  # 总盈亏比例


class BrokerInterface(ABC):
    """券商接口抽象基类."""

    @abstractmethod
    def login(self, account: str, password: str) -> bool:
        """登录.

        Args:
            account: 账户
            password: 密码

        Returns:
            是否登录成功
        """
        pass

    @abstractmethod
    def logout(self) -> bool:
        """登出.

        Returns:
            是否成功
        """
        pass

    @abstractmethod
    def get_account(self) -> Account:
        """获取账户信息.

        Returns:
            账户信息
        """
        pass

    @abstractmethod
    def get_positions(self) -> list[Position]:
        """获取持仓列表.

        Returns:
            持仓列表
        """
        pass

    @abstractmethod
    def buy(
        self,
        code: str,
        price: float,
        volume: int,
        order_type: OrderType = OrderType.LIMIT,
    ) -> Order:
        """买入.

        Args:
            code: 股票代码
            price: 价格
            volume: 数量（手）
            order_type: 订单类型

        Returns:
            订单信息
        """
        pass

    @abstractmethod
    def sell(
        self,
        code: str,
        price: float,
        volume: int,
        order_type: OrderType = OrderType.LIMIT,
    ) -> Order:
        """卖出.

        Args:
            code: 股票代码
            price: 价格
            volume: 数量（手）
            order_type: 订单类型

        Returns:
            订单信息
        """
        pass

    @abstractmethod
    def cancel_order(self, order_id: str) -> bool:
        """撤销订单.

        Args:
            order_id: 订单ID

        Returns:
            是否成功
        """
        pass

    @abstractmethod
    def get_order_status(self, order_id: str) -> Order:
        """查询订单状态.

        Args:
            order_id: 订单ID

        Returns:
            订单信息
        """
        pass

    @abstractmethod
    def get_orders(self, status: Optional[OrderStatus] = None) -> list[Order]:
        """获取订单列表.

        Args:
            status: 订单状态过滤

        Returns:
            订单列表
        """
        pass


class MockBroker(BrokerInterface):
    """模拟券商接口（用于测试）."""

    def __init__(self):
        self._logged_in = False
        self._account = Account(
            total_asset=100000.0,
            available_cash=100000.0,
            market_value=0.0,
            profit=0.0,
            profit_pct=0.0,
        )
        self._positions: list[Position] = []
        self._orders: dict[str, Order] = {}

    def login(self, account: str, password: str) -> bool:
        """模拟登录."""
        self._logged_in = True
        return True

    def logout(self) -> bool:
        """模拟登出."""
        self._logged_in = False
        return True

    def get_account(self) -> Account:
        """获取账户信息."""
        return self._account

    def get_positions(self) -> list[Position]:
        """获取持仓列表."""
        return self._positions

    def buy(
        self,
        code: str,
        price: float,
        volume: int,
        order_type: OrderType = OrderType.LIMIT,
    ) -> Order:
        """模拟买入."""
        order_id = f"ORDER_{len(self._orders) + 1}"
        order = Order(
            order_id=order_id,
            code=code,
            side=OrderSide.BUY,
            order_type=order_type,
            price=price,
            volume=volume,
            status=OrderStatus.SUBMITTED,
            create_time=datetime.now(),
        )
        self._orders[order_id] = order
        return order

    def sell(
        self,
        code: str,
        price: float,
        volume: int,
        order_type: OrderType = OrderType.LIMIT,
    ) -> Order:
        """模拟卖出."""
        order_id = f"ORDER_{len(self._orders) + 1}"
        order = Order(
            order_id=order_id,
            code=code,
            side=OrderSide.SELL,
            order_type=order_type,
            price=price,
            volume=volume,
            status=OrderStatus.SUBMITTED,
            create_time=datetime.now(),
        )
        self._orders[order_id] = order
        return order

    def cancel_order(self, order_id: str) -> bool:
        """模拟撤销订单."""
        if order_id in self._orders:
            self._orders[order_id].status = OrderStatus.CANCELLED
            return True
        return False

    def get_order_status(self, order_id: str) -> Order:
        """查询订单状态."""
        return self._orders.get(order_id)

    def get_orders(self, status: Optional[OrderStatus] = None) -> list[Order]:
        """获取订单列表."""
        orders = list(self._orders.values())
        if status:
            orders = [o for o in orders if o.status == status]
        return orders

