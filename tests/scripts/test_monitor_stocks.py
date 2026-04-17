#!/usr/bin/env python3
"""测试 monitor_stocks 函数"""

import sys
from pathlib import Path


# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


from stock_collector.providers.eastmoney.stock_overview import monitor_stocks

if __name__ == "__main__":
    codes = sys.argv[1:] if len(sys.argv) > 1 else ["600410"]
    print(f"开始监控股票: {codes}")
    print("按 Ctrl+C 停止监控")
    
    try:
        monitor_stocks(
            codes=codes,
            interval=10.0,
            delay_between_requests=1.0,
            check_trading_time=True,  # 设置为 False 可以持续监控
        )
    except KeyboardInterrupt:
        print("\n监控已停止")

