#!/usr/bin/env python3
"""测试 monitor_stocks 退出原因"""

import sys
from pathlib import Path


# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


from stock_collector.providers.eastmoney.stock_overview import monitor_stocks
from stock_collector.providers.eastmoney.utils import is_trading_time
from datetime import datetime

if __name__ == "__main__":
    print("=" * 60)
    print("测试 monitor_stocks 退出原因")
    print("=" * 60)
    print(f"当前时间: {datetime.now()}")
    print(f"是否在交易时间: {is_trading_time()}")
    print()
    
    codes = ["600410"]
    
    print("开始监控...")
    try:
        monitor_stocks(
            codes=codes,
            interval=5.0,
            delay_between_requests=1.0,
            check_trading_time=True,
        )
        print("\n监控正常结束（退出代码0）")
    except KeyboardInterrupt:
        print("\n监控被用户中断")
    except Exception as e:
        print(f"\n监控异常退出: {e}")
        import traceback
        traceback.print_exc()

