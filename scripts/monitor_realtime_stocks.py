#!/usr/bin/env python3
"""实时监控东方财富股票列表变化示例脚本."""

import sys
import signal
from pathlib import Path

# 添加项目路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
project_root = setup_project_path()

from stock_collector.providers.eastmoney.collectors.realtime_stock_monitor import (
    RealtimeStockMonitor,
)
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)

# 全局监控器实例，用于信号处理
monitor = None


def signal_handler(sig, frame):
    """处理 Ctrl+C 信号."""
    global monitor
    if monitor:
        logger.info("收到停止信号，正在停止监控...")
        monitor.stop_monitoring()
        monitor.close()
    sys.exit(0)


def main():
    """主函数."""
    global monitor

    # 注册信号处理器
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    url = "https://quote.eastmoney.com/center/gridlist.html#hs_a_board"
    api_path = "/api/qt/clist/get"
    
    # 输出文件路径（可选，如果不指定则使用临时文件）
    output_file = project_root / "logs" / "realtime_stocks.json"

    logger.info("=" * 80)
    logger.info("东方财富实时股票列表监控器")
    logger.info("=" * 80)
    logger.info(f"目标页面: {url}")
    logger.info(f"API 路径: {api_path}")
    logger.info(f"排序方式: 涨速")
    logger.info("按 Ctrl+C 停止监控")
    logger.info("=" * 80)

    # 使用上下文管理器确保资源正确释放
    with RealtimeStockMonitor(
        headless=False,  # 显示浏览器窗口，方便观察
        timeout=60000,
        output_file=str(output_file),
        sort_by_speed=True,
    ) as monitor_instance:
        monitor = monitor_instance
        try:
            # 开始监控（持续监控直到手动停止）
            monitor.start_monitoring(
                url=url,
                api_path=api_path,
                duration=None,  # None 表示持续监控
            )
        except KeyboardInterrupt:
            logger.info("监控已停止")
        except Exception as e:
            logger.error(f"监控过程中出错: {e}")
            raise


if __name__ == "__main__":
    main()








