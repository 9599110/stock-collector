#!/usr/bin/env python3
"""测试 stock_overview 监控模式

使用方法:
    python scripts/test_stock_overview_monitor.py [股票代码1] [股票代码2] ...

示例:
    python scripts/test_stock_overview_monitor.py 600410 300420
"""

import sys
from pathlib import Path


# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


try:
    from stock_collector.providers.eastmoney.stock_overview import monitor_stocks
    
    if __name__ == "__main__":
        codes = sys.argv[1:] if len(sys.argv) > 1 else ["600410"]
        print("=" * 60)
        print("股票概览监控模式")
        print("=" * 60)
        print(f"股票代码: {', '.join(codes)}")
        print("按 Ctrl+C 停止监控")
        print()
        
        try:
            monitor_stocks(
                codes=codes,
                interval=10.0,
                delay_between_requests=1.0,
                check_trading_time=True,
            )
        except KeyboardInterrupt:
            print("\n\n监控已停止")
except ImportError as e:
    print(f"导入失败: {e}")
    print("请确保已安装项目依赖: pip install -e .")
    sys.exit(1)

