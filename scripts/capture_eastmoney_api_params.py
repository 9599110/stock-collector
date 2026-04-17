#!/usr/bin/env python3
"""采集东方财富页面中的 API 请求参数示例脚本."""

import sys
from pathlib import Path

# 添加项目路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


from stock_collector.providers.eastmoney.api_param_capture import (
    EastMoneyAPIParamCapture,
)
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def main():
    """主函数."""
    url = "https://quote.eastmoney.com/center/gridlist.html#hs_a_board"
    api_path = "/api/qt/clist/get"
    output_file = project_root / "logs" / "captured_api_params.json"

    logger.info("开始采集 API 参数...")
    logger.info(f"目标页面: {url}")
    logger.info(f"API 路径: {api_path}")

    # 使用上下文管理器确保资源正确释放
    with EastMoneyAPIParamCapture(headless=True, timeout=60000) as capture:
        result = capture.capture_and_save(
            url=url,
            api_path=api_path,
            output_file=str(output_file),
            max_requests=10,
        )

        print("\n" + "=" * 80)
        print("采集完成！")
        print("=" * 80)
        print(f"共捕获 {result['total_captured']} 个请求")
        print(f"结果已保存到: {output_file}")

        # 打印第一个请求的详细信息
        if result["requests"]:
            first_request = result["requests"][0]
            print("\n第一个请求的参数:")
            print("-" * 80)
            for key, value in first_request["params"].items():
                print(f"  {key:20} = {value}")


if __name__ == "__main__":
    main()




















