#!/usr/bin/env python3
"""测试股票概览模块

使用方法:
    python scripts/test_stock_overview.py [股票代码1] [股票代码2] ...
    
示例:
    python scripts/test_stock_overview.py 600410 300420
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
        monitor_stocks,
    )
    from stock_collector.providers.eastmoney.real_time_prices import (
        fetch_real_time_prices,
        format_real_time_prices,
    )
    from stock_collector.providers.eastmoney.real_time_fund_flow import (
        fetch_real_time_fund_flow,
        format_real_time_fund_flow,
    )
    from stock_collector.providers.eastmoney.utils import (
        is_trading_time,
        convert_stock_code_to_market_code,
    )
    
    print("=" * 60)
    print("测试股票概览模块")
    print("=" * 60)
    
    # 获取股票代码（从命令行参数或使用默认值）
    if len(sys.argv) > 1:
        codes = sys.argv[1:]
    else:
        codes = ["600410", "300420"]  # 默认测试代码
    
    print(f"\n测试股票代码: {', '.join(codes)}")
    print(f"当前是否交易时间: {is_trading_time()}")
    print()
    
    # 测试1: 使用便捷函数
    print("=" * 60)
    print("测试1: 使用便捷函数 stock_overview()")
    print("=" * 60)
    for code in codes[:1]:  # 只测试第一个
        print(f"\n股票代码: {code}")
        print(f"市场代码: {convert_stock_code_to_market_code(code)}")
        try:
            result = stock_overview(code, delay_between_requests=1.0)
            print("\n价格数据:")
            if result["price_data"] is not None and not result["price_data"].empty:
                print(format_real_time_prices(result["price_data"]))
            else:
                print("无数据")
            
            print("\n资金流数据:")
            if result["fund_flow_data"] is not None and not result["fund_flow_data"].empty:
                print(format_real_time_fund_flow(result["fund_flow_data"]))
            else:
                print("无数据")
        except Exception as e:
            print(f"✗ 测试失败: {e}")
            import traceback
            traceback.print_exc()
    
    # 测试2: 使用类
    print("\n" + "=" * 60)
    print("测试2: 使用 StockOverview 类")
    print("=" * 60)
    overview = StockOverview()
    try:
        for code in codes[:1]:  # 只测试第一个
            print(f"\n股票代码: {code}")
            overview.collect(code, delay_between_requests=1.0)
            formatted = overview.format()
            print(formatted)
    finally:
        overview.close()
    
    # 测试3: 单独测试实时价格
    print("\n" + "=" * 60)
    print("测试3: 单独测试实时价格")
    print("=" * 60)
    for code in codes[:1]:  # 只测试第一个
        print(f"\n股票代码: {code}")
        try:
            price_df = fetch_real_time_prices(code)
            if not price_df.empty:
                print(format_real_time_prices(price_df))
            else:
                print("无数据")
        except Exception as e:
            print(f"✗ 测试失败: {e}")
    
    # 测试4: 单独测试实时资金流
    print("\n" + "=" * 60)
    print("测试4: 单独测试实时资金流")
    print("=" * 60)
    for code in codes[:1]:  # 只测试第一个
        print(f"\n股票代码: {code}")
        try:
            fund_flow_df = fetch_real_time_fund_flow(code)
            if not fund_flow_df.empty:
                print(format_real_time_fund_flow(fund_flow_df))
            else:
                print("无数据")
        except Exception as e:
            print(f"✗ 测试失败: {e}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
    print("\n提示: 使用 monitor_stocks() 函数可以持续监控多个股票")
    print("示例: monitor_stocks(['600410', '300420'], interval=30)")
    
except ImportError as e:
    print(f"✗ 导入失败: {e}")
    print("请确保已安装项目依赖: pip install -e .")
    sys.exit(1)

