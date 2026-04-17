#!/usr/bin/env python3
"""每日同步行情数据与历史数据 - 任务函数版本.

此模块提供可以直接用于项目调度器的任务函数。

使用方式：
1. 在配置文件中添加任务配置（参考下面的配置示例）
2. 运行 run_scheduler.py 启动调度器

配置示例（config/settings.yaml）:
  scheduler:
    enabled: true
    timezone: "Asia/Shanghai"
    tasks:
      - id: "sync_market_overview_daily"
        name: "每日同步行情数据与历史数据"
        provider: "eastmoney"
        task_name: "sync_market_overview_with_history"
        enabled: true
        type: "daily"
        daily_time: "23:30:00"
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

# 添加项目根目录到路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


from stock_collector.providers.eastmoney import (
    sync_market_overview_with_history,
)
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def sync_market_overview_daily_task():
    """
    每日同步行情数据与历史数据的任务函数.
    
    此函数可以直接用于项目调度器，也可以被其他脚本调用。
    
    Returns:
        dict: 执行结果字典
    """
    logger.info("=" * 80)
    logger.info("开始执行每日同步行情数据与历史数据任务")
    logger.info("=" * 80)
    
    try:
        # 执行同步
        result = sync_market_overview_with_history(
            client=None,  # 使用默认客户端
            sort_field="f22",
            order="1",
            page_size=500,
            max_pages=None,  # 采集所有页
            delay_min=None,  # 使用配置中的默认值
            delay_max=None,  # 使用配置中的默认值
            use_proxy=None,  # 使用配置中的默认值
            storage_type="mysql",
            trade_date=date.today(),
            auto_collect_history=True,
        )
        
        # 输出结果
        logger.info("=" * 80)
        logger.info("同步完成")
        logger.info("=" * 80)
        logger.info(f"总股票数: {result['total_stocks']}")
        logger.info(f"更新当日数据: {result['updated_count']} 只")
        logger.info(f"补齐历史数据: {result['collected_count']} 只")
        logger.info(f"跳过: {result['skipped_count']} 只")
        
        if result.get("errors"):
            error_count = len(result["errors"])
            logger.warning(f"处理失败的股票: {error_count} 只")
            if error_count <= 10:
                for error in result["errors"]:
                    logger.warning(f"  - {error}")
            else:
                for error in result["errors"][:10]:
                    logger.warning(f"  - {error}")
                logger.warning(f"  ... 还有 {error_count - 10} 个错误未显示")
        
        if result["success"]:
            logger.info("✓ 所有股票处理成功")
        else:
            error_msg = result.get("error", "未知错误")
            logger.error(f"✗ 部分股票处理失败: {error_msg}")
        
        return result
        
    except Exception as e:
        logger.error(f"执行每日同步任务时发生异常: {str(e)}", exc_info=True)
        raise


if __name__ == "__main__":
    # 直接运行此脚本时，执行任务函数
    result = sync_market_overview_daily_task()
    sys.exit(0 if result.get("success", False) else 1)

