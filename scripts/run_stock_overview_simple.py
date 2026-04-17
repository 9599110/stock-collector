#!/usr/bin/env python3
"""运行股票概览模块（简化版，避免导入问题）

使用方法:
    python scripts/run_stock_overview_simple.py [股票代码1] [股票代码2] ...
    
示例:
    python scripts/run_stock_overview_simple.py 600410 300420
"""

from __future__ import annotations

import sys
from stock_collector.utils.script_utils import setup_project_path


setup_project_path()

from stock_collector.utils.interval import sleep_interval


# 直接导入需要的模块，避免导入整个项目
try:
    # 只导入必要的模块，避免导入 scheduler
    # 使用从 __init__.py 导出的函数（已从 api/ 子目录导出）
    from stock_collector.providers.eastmoney import (
        fetch_real_time_prices,
        format_real_time_prices,
        fetch_real_time_fund_flow,
        format_real_time_fund_flow,
    )
    from stock_collector.core.http_client import HttpClient
    from stock_collector.config import load_config
    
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
    
    # 创建 HttpClient
    config = load_config()
    use_proxy = config.eastmoney.use_proxy
    client_kwargs = {}
    if use_proxy:
        client_kwargs["load_proxies_from_file"] = True
    client = HttpClient(**client_kwargs)
    
    try:
        # 获取数据
        for code in codes:
            print(f"\n正在获取股票 {code} 的数据...")
            try:
                # 获取实时价格数据
                print("  获取实时价格数据...")
                price_df = fetch_real_time_prices(
                    code=code,
                    client=client,
                    use_proxy=use_proxy,
                )
                
                # 延迟
                sleep_interval(1.0, variance=0.0)
                
                # 获取实时资金流数据
                print("  获取实时资金流数据...")
                fund_flow_df = fetch_real_time_fund_flow(
                    code=code,
                    client=client,
                    use_proxy=use_proxy,
                )
                
                # 格式化输出
                print("\n" + "=" * 60)
                print("实时价格数据:")
                print("=" * 60)
                if not price_df.empty:
                    print(format_real_time_prices(price_df))
                else:
                    print("无数据")
                
                print("\n" + "=" * 60)
                print("实时资金流数据:")
                print("=" * 60)
                if not fund_flow_df.empty:
                    print(format_real_time_fund_flow(fund_flow_df))
                else:
                    print("无数据")
                
            except Exception as e:
                print(f"✗ 获取股票 {code} 的数据失败: {e}")
                import traceback
                traceback.print_exc()
            
            print("\n" + "=" * 60 + "\n")
    
    finally:
        client.close()
    
except ImportError as e:
    print(f"✗ 导入失败: {e}")
    print("\n请确保已安装项目依赖:")
    print("  pip install -e .")
    print("\n或者安装必要的依赖:")
    print("  pip install pandas requests")
    sys.exit(1)
except Exception as e:
    print(f"✗ 运行失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

