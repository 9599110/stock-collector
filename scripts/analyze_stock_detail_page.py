#!/usr/bin/env python3
"""分析东方财富股票详情页面的数据请求地址.

本脚本用于分析股票详情页面（如 https://quote.eastmoney.com/sz002905.html），
捕获页面加载过程中的所有网络请求，特别是数据 API 请求和 JS 文件。

使用方法:
    python scripts/analyze_stock_detail_page.py
    python scripts/analyze_stock_detail_page.py --url https://quote.eastmoney.com/sz002905.html
    python scripts/analyze_stock_detail_page.py --url https://quote.eastmoney.com/sz002905.html --output result.json
"""

import sys
import argparse
from pathlib import Path

# 设置项目路径
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from stock_collector.providers.eastmoney.analyze_stock_detail_page import (
    StockDetailPageAnalyzer,
)
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def main():
    """主函数."""
    parser = argparse.ArgumentParser(
        description="分析东方财富股票详情页面的数据请求地址"
    )
    parser.add_argument(
        "--url",
        type=str,
        default="https://quote.eastmoney.com/sz002905.html",
        help="要分析的页面 URL（默认: https://quote.eastmoney.com/sz002905.html）",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="输出文件路径（JSON 格式），如果不指定则打印到控制台",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="使用无头模式（不显示浏览器窗口）",
    )
    parser.add_argument(
        "--wait-time",
        type=int,
        default=10000,
        help="等待时间（毫秒），用于捕获延迟加载的请求（默认: 10000）",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120000,
        help="页面加载超时时间（毫秒，默认: 120000）",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="严格模式：页面加载失败会抛出异常（默认：即使失败也返回已捕获的请求）",
    )

    args = parser.parse_args()

    url = args.url
    output_file = args.output
    headless = args.headless
    wait_time = args.wait_time
    timeout = args.timeout

    logger.info("开始分析股票详情页面...")
    logger.info(f"目标页面: {url}")
    logger.info(f"输出文件: {output_file or '控制台'}")
    logger.info(f"无头模式: {headless}")
    logger.info(f"等待时间: {wait_time}ms")
    logger.info(f"超时时间: {timeout}ms")

    try:
        # 使用上下文管理器确保资源正确释放
        with StockDetailPageAnalyzer(
            headless=headless, timeout=timeout
        ) as analyzer:
            result = analyzer.analyze_and_save(
                url=url,
                output_file=output_file,
                wait_time=wait_time,
                strict_mode=args.strict,
            )

            print("\n" + "=" * 80)
            print("分析完成！")
            print("=" * 80)
            
            if output_file:
                print(f"结果已保存到: {output_file}")
            else:
                print("\n提示: 使用 --output 参数可以将结果保存到文件")

    except KeyboardInterrupt:
        logger.info("用户中断分析")
        sys.exit(0)
    except Exception as e:
        logger.error(f"分析失败: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

