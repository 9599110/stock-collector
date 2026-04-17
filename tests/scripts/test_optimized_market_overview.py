#!/usr/bin/env python3
"""测试优化版市场概览模块

使用方法:
    python scripts/test_optimized_market_overview.py
"""

import sys
from pathlib import Path

# 添加项目路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


try:
    from stock_collector.providers.eastmoney.today_market_overview_optimized import (
        today_market_overview_optimized,
        today_all_market_overview_optimized,
    )
    
    print("=" * 60)
    print("测试优化版市场概览模块")
    print("=" * 60)
    
    # 测试单页获取
    print("\n1. 测试单页数据获取...")
    try:
        result = today_market_overview_optimized(
            page_num=1, 
            page_size=5,
            enable_data_validation=True,
            enable_type_conversion=True,
        )
        df = result["data"]
        print(f"✓ 获取到 {len(df)} 条记录")
        print(f"  API返回码: rc={result['rc']}, 响应时间: {result['rt']}ms")
        print(f"  总计: {result['total']} 条, 还有更多: {result['has_more']}")
        if not df.empty:
            print("\n  前5条数据:")
            print(df.head().to_string())
        print("\n✓ 单页获取测试成功")
    except Exception as e:
        print(f"✗ 单页获取测试失败: {e}")
        import traceback
        traceback.print_exc()
    
    # 测试多页获取（限制2页）
    print("\n" + "=" * 60)
    print("2. 测试全部数据获取（限制2页）...")
    try:
        all_df = today_all_market_overview_optimized(
            max_pages=2,
            page_size=10,
            enable_data_validation=True,
            enable_type_conversion=True,
        )
        print(f"✓ 获取到 {len(all_df)} 条唯一记录")
        if not all_df.empty:
            print("\n  前5条数据:")
            print(all_df.head().to_string())
            print(f"\n  字段列表: {list(all_df.columns)}")
        print("\n✓ 多页获取测试成功")
    except Exception as e:
        print(f"✗ 多页获取测试失败: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
    
except ImportError as e:
    print(f"✗ 导入失败: {e}")
    print("请确保已安装项目依赖: pip install -e .")
    sys.exit(1)

