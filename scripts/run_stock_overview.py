#!/usr/bin/env python3
"""运行股票概览模块

使用方法:
    python scripts/run_stock_overview.py [股票代码1] [股票代码2] ...
    
示例:
    python scripts/run_stock_overview.py 600410 300420
"""

import sys
from pathlib import Path

# 添加项目路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


try:
    from stock_collector.providers.eastmoney.stock_overview import (
        StockOverview,
        stock_overview,
    )
    
    # 如果没有提供股票代码，使用默认值
    if len(sys.argv) > 1:
        codes = sys.argv[1:]
    else:
        codes = ["600410"]  # 默认测试代码
    
    print("=" * 60)
    print("股票概览 - 实时价格和资金流数据")
    print("=" * 60)
    print(f"股票代码: {', '.join(codes)}")
    print()
    
    # 使用便捷函数获取数据
    for code in codes:
        print(f"\n正在获取股票 {code} 的数据...")
        try:
            result = stock_overview(code, delay_between_requests=1.0)
            
            # 使用类来格式化输出
            overview = StockOverview()
            overview.price_data = result["price_data"]
            overview.fund_flow_data = result["fund_flow_data"]
            
            formatted_output = overview.format()
            print(formatted_output)
            
            overview.close()
            
        except Exception as e:
            print(f"✗ 获取股票 {code} 的数据失败: {e}")
            import traceback
            traceback.print_exc()
        
        print("\n" + "=" * 60 + "\n")
    
except ImportError as e:
    print(f"✗ 导入失败: {e}")
    print("请确保已安装项目依赖: pip install -e .")
    sys.exit(1)

