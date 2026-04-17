#!/usr/bin/env python3
"""采集今日行情数据并保存到MySQL的脚本.

此脚本用于定时任务，每个交易日的23:30执行，采集当日所有交易数据并存储到MySQL。
"""

from __future__ import annotations

import sys
from datetime import date, datetime

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

from stock_collector.providers.eastmoney import (
    collect_and_save_today_market_overview,
)
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def main():
    """主函数：采集今日行情数据并保存."""
    today = datetime.now()
    logger.info(f"开始采集今日行情数据: {today.strftime('%Y-%m-%d %A')}")

    try:
        result = collect_and_save_today_market_overview(
            trade_date=date.today(),
            storage_type="mysql",
            save_per_page=True,  # 启用逐页保存模式
        )

        if result["success"]:
            logger.info(
                f"采集完成: 交易日期={result['date']}, "
                f"采集={result['total_count']}条, "
                f"保存={result['saved_count']}条, "
                f"新增到stock_code={result.get('added_to_list_count', 0)}只"
            )
        else:
            logger.error(f"采集失败: {result.get('error', '未知错误')}")
            if result.get("errors"):
                logger.error(f"错误详情: {result['errors']}")
            sys.exit(1)

    except Exception as e:
        logger.error(f"采集今日行情数据时发生异常: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

