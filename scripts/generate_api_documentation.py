#!/usr/bin/env python3
"""生成东方财富 API 接口说明文档.

本脚本整合了页面分析和文档生成功能，可以：
1. 分析股票详情页面，捕获所有数据 API 请求
2. 自动生成详细的接口说明文档（Markdown 格式）

使用方法:
    # 分析页面并生成文档
    python scripts/generate_api_documentation.py

    # 指定股票代码
    python scripts/generate_api_documentation.py --code 002905

    # 指定输出文件
    python scripts/generate_api_documentation.py --output docs/api_docs.md

    # 从已有的分析结果文件生成文档
    python scripts/generate_api_documentation.py --from-file analysis_result.json
"""

import sys
import argparse
import json
from pathlib import Path
from datetime import datetime

# 设置项目路径
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from stock_collector.providers.eastmoney.analyze_stock_detail_page import (
    StockDetailPageAnalyzer,
)
from stock_collector.providers.eastmoney.generate_api_docs import (
    APIDocGenerator,
    generate_docs_from_file,
)
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def main():
    """主函数."""
    parser = argparse.ArgumentParser(
        description="生成东方财富 API 接口说明文档"
    )
    parser.add_argument(
        "--code",
        type=str,
        default="002905",
        help="股票代码（默认: 002905）",
    )
    parser.add_argument(
        "--url",
        type=str,
        default=None,
        help="要分析的页面 URL（如果不指定，则根据股票代码自动生成）",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="输出文档文件路径（Markdown 格式），如果不指定则打印到控制台",
    )
    parser.add_argument(
        "--analysis-output",
        type=str,
        default=None,
        help="分析结果 JSON 文件路径（可选，用于保存中间结果）",
    )
    parser.add_argument(
        "--from-file",
        type=str,
        default=None,
        help="从已有的分析结果文件生成文档（跳过页面分析）",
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
        "--strict",
        action="store_true",
        help="严格模式：页面加载失败会抛出异常（默认：即使失败也返回已捕获的请求）",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120000,
        help="页面加载超时时间（毫秒，默认: 120000）",
    )

    args = parser.parse_args()

    # 如果指定了 from-file，直接从文件生成文档
    if args.from_file:
        logger.info(f"从文件生成文档: {args.from_file}")
        try:
            markdown = generate_docs_from_file(args.from_file, args.output)
            if not args.output:
                print(markdown)
            return
        except Exception as e:
            logger.error(f"生成文档失败: {e}", exc_info=True)
            sys.exit(1)

    # 构建 URL
    if args.url:
        url = args.url
    else:
        # 根据股票代码判断市场
        code = args.code
        if code.startswith("6"):
            market = "sh"
        elif code.startswith("0") or code.startswith("3"):
            market = "sz"
        elif code.startswith("8") or code.startswith("4"):
            market = "bj"
        else:
            market = "sz"  # 默认深圳

        url = f"https://quote.eastmoney.com/{market}{code}.html"

    # 确定输出文件
    if args.output:
        output_file = args.output
    else:
        # 默认输出到 docs 目录
        docs_dir = Path(__file__).parent.parent / "docs" / "api"
        docs_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = str(docs_dir / f"eastmoney_api_docs_{timestamp}.md")

    # 确定分析结果文件
    if args.analysis_output:
        analysis_file = args.analysis_output
    else:
        # 默认保存到 logs 目录
        logs_dir = Path(__file__).parent.parent / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        analysis_file = str(logs_dir / f"api_analysis_{timestamp}.json")

    logger.info("=" * 80)
    logger.info("开始生成 API 接口说明文档")
    logger.info("=" * 80)
    logger.info(f"目标页面: {url}")
    logger.info(f"分析结果文件: {analysis_file}")
    logger.info(f"文档输出文件: {output_file}")
    logger.info(f"无头模式: {args.headless}")
    logger.info(f"等待时间: {args.wait_time}ms")
    logger.info(f"超时时间: {args.timeout}ms")

    try:
        # 步骤1: 分析页面
        logger.info("\n步骤1: 分析页面并捕获 API 请求...")
        with StockDetailPageAnalyzer(
            headless=args.headless, timeout=args.timeout
        ) as analyzer:
            analysis_result = analyzer.analyze_page(
                url=url,
                wait_time=args.wait_time,
                strict_mode=args.strict,
            )

            # 保存分析结果
            output_data = {
                "source_url": url,
                "analysis_time": datetime.now().isoformat(),
                "summary": analysis_result["summary"],
                "data_apis": analysis_result["data_apis"],
                "js_files": analysis_result["js_files"],
            }

            analysis_path = Path(analysis_file)
            analysis_path.parent.mkdir(parents=True, exist_ok=True)
            with open(analysis_path, "w", encoding="utf-8") as f:
                json.dump(output_data, f, ensure_ascii=False, indent=2)
            logger.info(f"分析结果已保存到: {analysis_path}")

        # 步骤2: 生成文档
        logger.info("\n步骤2: 生成接口说明文档...")
        generator = APIDocGenerator()
        docs = generator.generate_docs_from_analysis_result(output_data)

        logger.info(f"共分析 {len(docs)} 个 API 接口")

        # 生成 Markdown 文档
        markdown = generator.generate_markdown(
            output_file=output_file,
            title=f"东方财富 API 接口说明文档 - {args.code}",
        )

        logger.info("\n" + "=" * 80)
        logger.info("文档生成完成！")
        logger.info("=" * 80)
        logger.info(f"分析结果: {analysis_path}")
        logger.info(f"接口文档: {output_file}")
        logger.info(f"共 {len(docs)} 个接口")

        # 打印摘要
        print("\n" + "=" * 80)
        print("生成摘要")
        print("=" * 80)
        print(f"分析页面: {url}")
        print(f"捕获数据 API: {len(analysis_result['data_apis'])} 个")
        print(f"生成接口文档: {len(docs)} 个")
        print(f"文档文件: {output_file}")

    except KeyboardInterrupt:
        logger.info("用户中断操作")
        sys.exit(0)
    except Exception as e:
        logger.error(f"生成文档失败: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

