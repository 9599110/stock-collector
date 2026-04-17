#!/usr/bin/env python3
"""测试盘口异动接口.

测试盘口异动数据获取功能。

使用方法:
    python scripts/test_market_abnormal_movement.py
    python scripts/test_market_abnormal_movement.py --code 002905
    python scripts/test_market_abnormal_movement.py --limit 50
"""

import sys
import argparse

# 设置项目路径
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from stock_collector.providers.eastmoney.api.market_abnormal_movement import (
    fetch_market_abnormal_movement,
)
from stock_collector.core.http_client import HttpClient
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def main():
    """主函数."""
    parser = argparse.ArgumentParser(description="测试盘口异动接口")
    parser.add_argument(
        "--code",
        type=str,
        default=None,
        help="股票代码（可选，如果不指定则获取全局排行）",
    )
    parser.add_argument(
        "--codes",
        type=str,
        nargs="+",
        default=None,
        help="多个股票代码（可选）",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=50,
        help="返回数量限制（默认: 50）",
    )
    parser.add_argument(
        "--proxy",
        action="store_true",
        help="使用代理",
    )

    args = parser.parse_args()

    # 确定股票代码
    codes = None
    if args.codes:
        codes = args.codes
    elif args.code:
        codes = args.code

    limit = args.limit
    use_proxy = args.proxy

    logger.info("=" * 80)
    logger.info("测试盘口异动接口")
    logger.info("=" * 80)
    logger.info(f"股票代码: {codes or '全局排行'}")
    logger.info(f"数量限制: {limit}")
    logger.info(f"使用代理: {use_proxy}")

    # 创建HttpClient
    client = HttpClient(load_proxies_from_file=True) if use_proxy else HttpClient()

    try:
        print("\n正在获取盘口异动数据...")
        df = fetch_market_abnormal_movement(
            codes=codes,
            limit=limit,
            client=client,
            use_proxy=use_proxy,
        )

        if df.empty:
            print("\n❌ 未获取到数据")
            sys.exit(1)

        print(f"\n✅ 成功获取 {len(df)} 条数据")
        print("\n" + "=" * 80)
        print("数据预览:")
        print("=" * 80)
        print(df.head(20).to_string())

        print("\n" + "=" * 80)
        print("数据统计:")
        print("=" * 80)
        if "涨跌幅" in df.columns:
            print(f"最大涨跌幅: {df['涨跌幅'].max():.2f}%")
            print(f"最小涨跌幅: {df['涨跌幅'].min():.2f}%")
            print(f"平均涨跌幅: {df['涨跌幅'].mean():.2f}%")

        if "成交量" in df.columns:
            print(f"最大成交量: {df['成交量'].max():,.0f} 手")
            print(f"平均成交量: {df['成交量'].mean():,.0f} 手")

        if "振幅" in df.columns:
            print(f"最大振幅: {df['振幅'].max():.2f}%")
            print(f"平均振幅: {df['振幅'].mean():.2f}%")

        print("\n" + "=" * 80)
        print("测试完成")
        print("=" * 80)

    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    finally:
        client.close()


if __name__ == "__main__":
    main()

