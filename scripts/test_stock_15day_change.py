#!/usr/bin/env python3
"""测试获取个股近15日涨幅百分比.

示例:
    python scripts/test_stock_15day_change.py --code 600232
"""

from __future__ import annotations

import sys
from pathlib import Path

# 设置项目路径
from stock_collector.utils.script_utils import setup_project_path

setup_project_path()

from stock_collector.providers.eastmoney.api.stock_period_change import (
    fetch_stock_15day_change,
    fetch_stock_period_change,
)
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def main():
    """主函数."""
    import argparse
    
    parser = argparse.ArgumentParser(description="获取个股近15日涨幅百分比")
    parser.add_argument(
        '--code',
        type=str,
        required=True,
        help='股票代码，例如 600232 或 002905'
    )
    parser.add_argument(
        '--days',
        type=int,
        default=15,
        help='天数，默认15（近15日）'
    )
    parser.add_argument(
        '--use-proxy',
        type=bool,
        default=None,
        help='是否使用代理，默认None（从配置读取）'
    )
    
    args = parser.parse_args()
    
    code = args.code.strip()
    days = args.days
    
    logger.info(f"开始获取股票 {code} 近{days}日涨幅...")
    
    # 获取涨幅
    if days == 15:
        change = fetch_stock_15day_change(code, use_proxy=args.use_proxy)
    else:
        change = fetch_stock_period_change(code, days=days, use_proxy=args.use_proxy)
    
    if change is not None:
        print(f"\n✅ 股票 {code} 近{days}日涨幅: {change:.2f}%")
        if change > 0:
            print(f"   上涨 {change:.2f}%")
        elif change < 0:
            print(f"   下跌 {abs(change):.2f}%")
        else:
            print(f"   持平")
        return 0
    else:
        print(f"\n❌ 获取股票 {code} 近{days}日涨幅失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())

