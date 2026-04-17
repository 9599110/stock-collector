"""自动交易系统示例.

展示如何构建一个完整的自动交易系统。
"""

from __future__ import annotations

from stock_collector.trading import (
    BrokerInterface,
    MockBroker,
    OrderSide,
    OrderType,
    RiskConfig,
    RiskManager,
)


class TradingSystem:
    """自动交易系统."""

    def __init__(
        self,
        broker: BrokerInterface,
        risk_config: RiskConfig | None = None,
    ):
        """初始化.

        Args:
            broker: 券商接口
            risk_config: 风控配置
        """
        self.broker = broker
        self.risk_manager = RiskManager(risk_config)

    def execute_strategy(self, signal: dict) -> bool:
        """执行交易策略.

        Args:
            signal: 交易信号，格式：
                {
                    "code": "600977",
                    "side": "buy" or "sell",
                    "price": 16.50,
                    "volume": 100,
                    "order_type": "limit"
                }

        Returns:
            是否成功
        """
        # 1. 获取账户和持仓信息
        account = self.broker.get_account()
        positions = self.broker.get_positions()

        # 2. 构建订单
        from stock_collector.trading.broker_interface import Order

        order = Order(
            order_id="",  # 由broker生成
            code=signal["code"],
            side=OrderSide.BUY if signal["side"] == "buy" else OrderSide.SELL,
            order_type=OrderType(signal.get("order_type", "limit")),
            price=signal["price"],
            volume=signal["volume"],
            status=None,  # 由broker设置
        )

        # 3. 风控检查
        passed, error_msg = self.risk_manager.check_order(order, account, positions)
        if not passed:
            print(f"❌ 风控检查失败: {error_msg}")
            return False

        # 4. 提交订单
        try:
            if signal["side"] == "buy":
                result = self.broker.buy(
                    code=signal["code"],
                    price=signal["price"],
                    volume=signal["volume"],
                    order_type=order.order_type,
                )
            else:
                result = self.broker.sell(
                    code=signal["code"],
                    price=signal["price"],
                    volume=signal["volume"],
                    order_type=order.order_type,
                )

            print(f"✅ 订单提交成功: {result.order_id}")
            return True

        except Exception as e:
            print(f"❌ 订单提交失败: {e}")
            return False

    def check_stop_loss_take_profit(self) -> None:
        """检查止损止盈."""
        positions = self.broker.get_positions()

        for position in positions:
            # 检查止损
            need_stop_loss, stop_price = self.risk_manager.check_stop_loss(position)
            if need_stop_loss:
                print(f"⚠️  {position.code} 触发止损，建议卖出")
                # 可以自动执行卖出
                # self.broker.sell(position.code, stop_price, position.volume)

            # 检查止盈
            need_take_profit, take_profit_price = (
                self.risk_manager.check_take_profit(position)
            )
            if need_take_profit:
                print(f"✅ {position.code} 触发止盈，建议卖出")
                # 可以自动执行卖出
                # self.broker.sell(position.code, take_profit_price, position.volume)


def example_usage():
    """使用示例."""
    # 1. 创建模拟券商（实际使用时替换为真实券商接口）
    broker = MockBroker()
    broker.login("test_account", "test_password")

    # 2. 配置风控
    risk_config = RiskConfig(
        max_order_amount=50000.0,  # 单笔最大5万
        max_single_position_ratio=0.2,  # 单只股票最大20%仓位
        stop_loss_pct=-0.05,  # 止损5%
        take_profit_pct=0.10,  # 止盈10%
    )

    # 3. 创建交易系统
    trading_system = TradingSystem(broker, risk_config)

    # 4. 执行交易信号
    signal = {
        "code": "600977",
        "side": "buy",
        "price": 16.50,
        "volume": 100,
        "order_type": "limit",
    }

    trading_system.execute_strategy(signal)

    # 5. 检查止损止盈
    trading_system.check_stop_loss_take_profit()


if __name__ == "__main__":
    example_usage()

