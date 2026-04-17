"""风险控制模块.

提供订单风控检查、仓位管理等功能。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .broker_interface import Account, Order, OrderSide, Position


@dataclass
class RiskConfig:
    """风控配置."""

    # 单笔订单限制
    max_order_amount: float = 100000.0  # 单笔最大金额
    max_order_volume: int = 10000  # 单笔最大数量（手）

    # 持仓限制
    max_position_count: int = 20  # 最大持仓数量
    max_single_position_ratio: float = 0.3  # 单只股票最大仓位比例

    # 账户限制
    max_total_position_ratio: float = 0.9  # 最大总仓位比例
    min_available_cash_ratio: float = 0.1  # 最小可用资金比例

    # 止损止盈
    stop_loss_pct: float = -0.05  # 止损比例（-5%）
    take_profit_pct: float = 0.10  # 止盈比例（10%）

    # 交易时间限制
    allow_trading: bool = True  # 是否允许交易


class RiskManager:
    """风险管理器."""

    def __init__(self, config: Optional[RiskConfig] = None):
        """初始化.

        Args:
            config: 风控配置，如果为None则使用默认配置
        """
        self.config = config or RiskConfig()

    def check_order(
        self, order: Order, account: Account, positions: list[Position]
    ) -> tuple[bool, str]:
        """检查订单是否符合风控规则.

        Args:
            order: 订单
            account: 账户信息
            positions: 持仓列表

        Returns:
            (是否通过, 错误信息)
        """
        # 1. 检查是否允许交易
        if not self.config.allow_trading:
            return False, "当前不允许交易"

        # 2. 检查单笔订单金额
        order_amount = order.price * order.volume * 100  # 转换为元
        if order_amount > self.config.max_order_amount:
            return (
                False,
                f"单笔订单金额 {order_amount:.2f} 超过限制 {self.config.max_order_amount:.2f}",
            )

        # 3. 检查单笔订单数量
        if order.volume > self.config.max_order_volume:
            return (
                False,
                f"单笔订单数量 {order.volume} 超过限制 {self.config.max_order_volume}",
            )

        # 4. 买入订单检查
        if order.side == OrderSide.BUY:
            # 检查可用资金
            if order_amount > account.available_cash:
                return False, "可用资金不足"

            # 检查可用资金比例
            cash_ratio = (account.available_cash - order_amount) / account.total_asset
            if cash_ratio < self.config.min_available_cash_ratio:
                return (
                    False,
                    f"交易后可用资金比例 {cash_ratio:.2%} 低于限制 {self.config.min_available_cash_ratio:.2%}",
                )

            # 检查单只股票仓位
            current_position = self._get_position(order.code, positions)
            if current_position:
                new_position_value = (
                    current_position.market_value + order_amount
                ) / account.total_asset
            else:
                new_position_value = order_amount / account.total_asset

            if new_position_value > self.config.max_single_position_ratio:
                return (
                    False,
                    f"单只股票仓位比例 {new_position_value:.2%} 超过限制 {self.config.max_single_position_ratio:.2%}",
                )

        # 5. 卖出订单检查
        elif order.side == OrderSide.SELL:
            # 检查持仓
            current_position = self._get_position(order.code, positions)
            if not current_position:
                return False, "没有持仓"

            # 检查可卖数量
            if order.volume > current_position.available_volume:
                return False, "可卖数量不足"

        # 6. 检查总仓位
        total_position_ratio = account.market_value / account.total_asset
        if total_position_ratio > self.config.max_total_position_ratio:
            return (
                False,
                f"总仓位比例 {total_position_ratio:.2%} 超过限制 {self.config.max_total_position_ratio:.2%}",
            )

        return True, "通过"

    def check_stop_loss(
        self, position: Position
    ) -> tuple[bool, Optional[float]]:
        """检查是否需要止损.

        Args:
            position: 持仓信息

        Returns:
            (是否需要止损, 止损价格)
        """
        if position.profit_pct <= self.config.stop_loss_pct:
            stop_price = position.cost_price * (1 + self.config.stop_loss_pct)
            return True, stop_price
        return False, None

    def check_take_profit(
        self, position: Position
    ) -> tuple[bool, Optional[float]]:
        """检查是否需要止盈.

        Args:
            position: 持仓信息

        Returns:
            (是否需要止盈, 止盈价格)
        """
        if position.profit_pct >= self.config.take_profit_pct:
            take_profit_price = position.cost_price * (
                1 + self.config.take_profit_pct
            )
            return True, take_profit_price
        return False, None

    def _get_position(
        self, code: str, positions: list[Position]
    ) -> Optional[Position]:
        """获取指定股票的持仓.

        Args:
            code: 股票代码
            positions: 持仓列表

        Returns:
            持仓信息，如果不存在则返回None
        """
        for pos in positions:
            if pos.code == code:
                return pos
        return None

