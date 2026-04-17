"""东方财富 - 股票概览

功能概述
---------
整合实时价格和实时资金流数据，提供「单次获取」与「持续监控」两种模式：
- 单次获取：调用 `stock_overview(code)` 返回价格与资金流数据的字典。
- 持续监控：调用 `monitor_stocks(codes)` 循环拉取多只股票，自动控制间隔、重试与错误分类。

特点
-----
- 基于项目内的 `HttpClient` 与 `Interval`，支持代理、随机间隔与递增间隔。
+- 内置错误分类（服务器拒绝/网络临时错误/其他），避免因临时网络波动导致整体退出。
+- 每只股票独立创建/关闭 `HttpClient`（除非显式传入共享 client），保证资源隔离。

快速用法
---------
单次获取（默认 1 秒请求间隔）::
    from stock_collector.providers.eastmoney.stock_overview import stock_overview, format_stock_overview_result
    result = stock_overview("600410", delay_between_requests=1.0)
    print(format_stock_overview_result(result))

持续监控（默认 5 秒循环间隔，股票间隔 1 秒）::
    from stock_collector.providers.eastmoney.stock_overview import monitor_stocks
    monitor_stocks(
        codes=["600410", "300420"],
        interval=5.0,        # 每轮循环基准间隔
        request_ratio=0.2,   # 股票间隔 = interval * request_ratio
        check_trading_time=True,
    )

命令行直接运行
---------------
    python src/stock_collector/providers/eastmoney/stock_overview.py --monitor 600410 300420
    # 或单次：
    python src/stock_collector/providers/eastmoney/stock_overview.py 600410

说明
-----
文件移植自 `/Users/cy/myProject/python/stock-spider/collect/eastmoney/stock_overview.py`，
并适配当前项目架构（HttpClient、Interval、日志体系）。
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import List, Optional

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ...config import load_config
from ...core.http_client import HttpClient
from ...utils.Logger import get_logger
from ...utils.interval import Interval, sleep_interval
from .api.real_time_prices import (
    fetch_real_time_prices,
    format_real_time_prices,
)
from .api.real_time_fund_flow import (
    fetch_real_time_fund_flow,
    format_real_time_fund_flow,
)
from .utils import is_trading_time

logger = get_logger(__name__, level=logging.INFO)

# 错误关键词常量
SERVER_REFUSE_KEYWORDS = [
    "403",  # Forbidden
    "401",  # Unauthorized
    "拒绝",  # 拒绝
    "refused",
    "forbidden",
    "unauthorized",
    "blocked",
    "banned",
]

NETWORK_ERROR_KEYWORDS = [
    "connection reset by peer",  # 连接被重置
    "remote end closed connection",  # 远端关闭连接
    "connection reset",  # 连接重置
    "eof occurred",  # EOF错误
    "timeout",  # 超时
    "timed out",  # 超时
    "connection error",  # 连接错误
    "network is unreachable",  # 网络不可达
]


class StockOverview:
    """股票概览类
    
    整合实时价格和实时资金流数据，提供统一的股票概览功能
    """
    
    def __init__(self, client: Optional[HttpClient] = None, use_proxy: Optional[bool] = None):
        """初始化股票概览
        
        Args:
            client: HttpClient实例，如果为None则内部创建
            use_proxy: 是否使用代理，如果为None则从配置读取
        """
        self.client = client
        self.use_proxy = use_proxy
        self.price_data: Optional[pd.DataFrame] = None
        self.fund_flow_data: Optional[pd.DataFrame] = None
        self._close_client = False
        
        # 如果没有提供client，创建一个
        if self.client is None:
            config = load_config()
            if self.use_proxy is None:
                self.use_proxy = config.eastmoney.use_proxy
            
            client_kwargs = {}
            if self.use_proxy:
                client_kwargs["load_proxies_from_file"] = True
            self.client = HttpClient(**client_kwargs)
            self._close_client = True
    
    def collect(self, code: str, delay_between_requests: float = 1.0) -> dict:
        """采集股票数据
        
        Args:
            code: 股票代码，例如 "600410" 或 "300420"
            delay_between_requests: 两次请求之间的延迟（秒），默认1秒
            
        Returns:
            包含 price_data 和 fund_flow_data 的字典
        """
        # 获取实时价格数据
        logger.debug(f"开始采集股票 {code} 的实时价格数据")
        self.price_data = fetch_real_time_prices(
            code=code,
            client=self.client,
            use_proxy=self.use_proxy,
        )
        
        # 延迟，避免请求过快（使用随机间隔）
        if delay_between_requests > 0:
            sleep_interval(delay_between_requests, variance=0.1)
        
        # 获取实时资金流数据
        logger.debug(f"开始采集股票 {code} 的实时资金流数据")
        self.fund_flow_data = fetch_real_time_fund_flow(
            code=code,
            client=self.client,
            use_proxy=self.use_proxy,
        )
        
        return {
            "price_data": self.price_data,
            "fund_flow_data": self.fund_flow_data,
        }
    
    def format(self) -> str:
        """格式化输出数据
        
        Returns:
            格式化后的字符串
        """
        result_lines = []
        
        # 格式化价格数据
        if self.price_data is not None and not self.price_data.empty:
            # result_lines.append("=" * 60)
            # result_lines.append("实时价格数据:")
            # result_lines.append("=" * 60)
            result_lines.append(format_real_time_prices(self.price_data))
        else:
            result_lines.append("实时价格数据: 无数据")


        # 格式化资金流数据
        if self.fund_flow_data is not None and not self.fund_flow_data.empty:
            # result_lines.append("=" * 60)
            # result_lines.append("实时资金流数据:")
            # result_lines.append("=" * 60)
            result_lines.append(format_real_time_fund_flow(self.fund_flow_data))
        else:
            result_lines.append("实时资金流数据: 无数据")
        
        return "\n".join(result_lines)
    
    def get_price_data(self) -> Optional[pd.DataFrame]:
        """获取价格数据"""
        return self.price_data
    
    def get_fund_flow_data(self) -> Optional[pd.DataFrame]:
        """获取资金流数据"""
        return self.fund_flow_data
    
    def close(self) -> None:
        """关闭HttpClient（如果是由内部创建的）"""
        if self._close_client and self.client:
            self.client.close()
            self._close_client = False


def _classify_error(error: Exception) -> str:
    """分类错误类型
    
    Args:
        error: 异常对象
        
    Returns:
        错误类型: "server_refuse" | "network_error" | "other"
    """
    err_msg = str(error).lower()
    
    if any(keyword in err_msg for keyword in SERVER_REFUSE_KEYWORDS):
        return "server_refuse"
    elif any(keyword in err_msg for keyword in NETWORK_ERROR_KEYWORDS):
        return "network_error"
    else:
        return "other"


def _handle_stock_error(code: str, error: Exception) -> bool:
    """处理股票采集错误
    
    Args:
        code: 股票代码
        error: 异常对象
        
    Returns:
        bool: True表示继续监控，False表示停止监控
    """
    error_type = _classify_error(error)
    
    if error_type == "server_refuse":
        logger.error(f"服务器拒绝请求，停止监控: {error}")
        print(f"✗ 服务器拒绝请求，停止监控: {error}\n")
        return False  # 停止监控
    elif error_type == "network_error":
        # 网络临时错误，记录日志但继续（HttpClient会自动处理代理移除和重试）
        logger.warning(f"获取股票 {code} 数据时网络错误（可恢复）: {error}")
        print(f"⚠️ 获取股票 {code} 的数据时网络错误: {error}\n")
        return True  # 继续监控
    else:
        # 其他错误，记录日志但继续
        logger.error(f"获取股票 {code} 数据失败: {error}", exc_info=True)
        print(f"✗ 获取股票 {code} 的数据失败: {error}\n")
        return True  # 继续监控


def format_stock_overview_result(result: dict) -> str:
    """格式化股票概览结果
    
    Args:
        result: stock_overview() 返回的结果字典
        
    Returns:
        格式化后的字符串
    """
    overview = StockOverview()
    overview.price_data = result["price_data"]
    overview.fund_flow_data = result["fund_flow_data"]
    formatted_output = overview.format()
    overview.close()
    return formatted_output


def stock_overview(
    code: str,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
    delay_between_requests: float = 1.0,
) -> dict:
    """获取股票概览数据（便捷函数）
    
    Args:
        code: 股票代码，例如 "600410" 或 "300420"
        client: HttpClient实例，如果为None则内部创建
        use_proxy: 是否使用代理，如果为None则从配置读取
        delay_between_requests: 两次请求之间的延迟（秒），默认1秒
        
    Returns:
        包含 price_data 和 fund_flow_data 的字典
    """
    overview = StockOverview(client=client, use_proxy=use_proxy)
    try:
        return overview.collect(code, delay_between_requests=delay_between_requests)
    finally:
        overview.close()


def monitor_stocks(
    codes: List[str],
    interval: float = 5.0,
    request_ratio: float = 0.2,
    check_trading_time: bool = True,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
):
    """监控多个股票的数据
    
    Args:
        codes: 股票代码列表
        interval: 每次循环的间隔（秒），默认5秒
                  - 循环间隔：所有股票采集完成后等待 interval 秒
                  - 股票间隔：每个股票之间等待 interval * request_ratio 秒
                  - 请求间隔：单个股票内部请求之间等待 interval * request_ratio * 0.5 秒
        request_ratio: 请求间隔相对于循环间隔的比例，默认0.2
                      例如：interval=5.0, request_ratio=0.2 时，股票间隔为1秒
        check_trading_time: 是否检查交易时间，如果为True则只在交易时间内运行
        client: HttpClient实例，如果为None则每个股票创建新的client
        use_proxy: 是否使用代理，如果为None则从配置读取
    """
    # 如果提供了client，使用共享的client；否则每个股票创建新的client
    shared_client = client
    
    # 计算 collect() 内部的请求间隔
    collect_interval = interval * request_ratio * 0.5  # collect() 内部的请求间隔
    
    # 创建统一的间隔对象（基础间隔interval秒，正负0.5倍随机变化）
    # 例如：传入5秒，每次间隔在2.5到7.5秒之间随机
    # 通过 sleep(multiplier) 方法复用：
    #   - 循环间隔：interval_handler.sleep() 或 interval_handler.sleep(1.0)
    #   - 股票间隔：interval_handler.sleep(request_ratio)
    interval_handler = Interval(
        base_interval=interval,
        incremental=False,  # 固定间隔模式
        variance=0.5
    )
    
    try:
        loop_count = 0
        while True:
            loop_count += 1
            logger.info(f"开始第 {loop_count} 轮监控循环")
            
            # 遍历所有股票代码
            for code in codes:
                
                # 每个股票使用独立的 StockOverview 实例（如果未提供共享client）
                overview = None
                try:
                    # 如果提供了共享client，使用它；否则为每个股票创建新的client
                    overview = StockOverview(client=shared_client, use_proxy=use_proxy)
                    
                    # 采集数据（使用统一的间隔参数）
                    overview.collect(code, delay_between_requests=collect_interval)
                    
                    # 格式化输出
                    formatted_output = overview.format()
                    print(formatted_output)
                    print("\n" * 2)
                except KeyboardInterrupt:
                    # 键盘中断，重新抛出以便外层处理
                    raise
                except Exception as e:
                    # 使用统一的错误处理函数
                    should_continue = _handle_stock_error(code, e)
                    if not should_continue:
                        # 服务器拒绝等严重错误，中断循环
                        raise
                    # 其他错误继续监控
                finally:
                    # 每个股票任务完成后关闭client（如果是由内部创建的）
                    if overview:
                        overview.close()
                
            # 延迟（每个股票之间）- 使用随机间隔，通过倍数复用 interval_handler
            if request_ratio > 0:
                interval_handler.sleep(request_ratio)

                # 检查交易时间
                if check_trading_time:
                    if not is_trading_time():
                        current_time = datetime.now()
                        logger.info(f"当前不在交易时间，停止监控（当前时间: {current_time.strftime('%Y-%m-%d %H:%M:%S')}）")
                        break  # 非交易时间时退出循环（合理中断）

            # 循环间隔（所有股票完成后）- 使用Interval类处理
            if interval > 0:
                min_val, max_val = interval_handler.get_current_range()
                wait_time = interval_handler.get()  # 获取等待时间用于日志显示
                logger.debug(
                    f"本轮监控完成，等待 {wait_time:.2f} 秒后进行下一轮监控... "
                    f"(范围: [{min_val:.2f}, {max_val:.2f}]秒)"
                )
                print(f"\n[等待 {wait_time:.2f} 秒后进行下一轮监控...]\n")
                interval_handler.sleep()  # 使用 Interval.sleep() 方法等待
            else:
                logger.debug("本轮监控完成，立即开始下一轮监控...")
                print(f"\n[立即开始下一轮监控...]\n")
                
    except KeyboardInterrupt:
        # 键盘中断，退出循环
        logger.info("收到中断信号，停止监控")
        raise  # 重新抛出，让外层处理


__all__ = [
    "StockOverview",
    "stock_overview",
    "monitor_stocks",
    "format_stock_overview_result",
    "SERVER_REFUSE_KEYWORDS",
    "NETWORK_ERROR_KEYWORDS",
]


# ==================== 主函数 ====================

if __name__ == "__main__":
    import sys
    
    # 解析命令行参数
    monitor_mode = False
    codes = []
    
    if len(sys.argv) > 1:
        # 检查是否有 --monitor 或 -m 参数
        if "--monitor" in sys.argv or "-m" in sys.argv:
            monitor_mode = True
            # 移除 --monitor 或 -m 参数
            codes = [arg for arg in sys.argv[1:] if arg not in ["--monitor", "-m"]]
        else:
            codes = sys.argv[1:]
    
    if not codes:
        codes = ["600410"]  # 默认测试代码
    
    print("=" * 60)
    print("股票概览 - 实时价格和资金流数据")
    print("=" * 60)
    print(f"股票代码: {', '.join(codes)}")
    if monitor_mode:
        print("模式: 持续监控（按 Ctrl+C 停止）")
    else:
        print("模式: 单次获取（使用 --monitor 或 -m 启用持续监控）")
    print()
    
    # 检查是否可以直接使用模块（避免导入错误）
    try:
        if monitor_mode:
            # 持续监控模式
            print("开始持续监控，按 Ctrl+C 停止...")
            try:
                monitor_stocks(
                    codes=codes,
                    interval=5.0,
                    request_ratio=0.2,  # 股票间隔 = 5.0 * 0.2 = 1.0秒
                    check_trading_time=True,
                )
            except KeyboardInterrupt:
                print("\n\n监控已停止（用户中断）")
            except Exception as e:
                # 捕获服务器拒绝、非交易时间等合理中断
                error_type = _classify_error(e)
                err_msg = str(e).lower()
                
                if "不在交易时间" in str(e) or "not trading time" in err_msg:
                    print(f"\n\n监控已停止: 当前不在交易时间")
                elif error_type == "server_refuse":
                    print(f"\n\n监控已停止: 服务器拒绝请求 - {e}")
                else:
                    print(f"\n\n监控已停止: {e}")
                    import traceback
                    traceback.print_exc()
        else:
            # 单次获取模式（原有行为）
            for code in codes:
                try:
                    result = stock_overview(code, delay_between_requests=1.0)
                    
                    # 使用格式化函数输出
                    formatted_output = format_stock_overview_result(result)
                    print(formatted_output)
                    
                except Exception as e:
                    print(f"✗ 获取股票 {code} 的数据失败: {e}")
                    import traceback
                    traceback.print_exc()
                
                print("\n" + "=" * 60 + "\n")
    except NameError:
        # 如果模块没有正确导入（直接运行文件时）
        print("⚠️  直接运行此文件可能遇到导入问题")
        print("\n建议使用以下方式运行:")
        print("  1. python scripts/run_stock_overview_direct.py [股票代码]  (推荐，无需安装依赖)")
        print("  2. python scripts/run_stock_overview.py [股票代码]")
        print("  3. python scripts/test_stock_overview.py [股票代码]")
        print("\n或者安装项目依赖:")
        print("  pip install -e .")
        sys.exit(1)

