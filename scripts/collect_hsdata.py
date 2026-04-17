#!/usr/bin/env python3
"""麦蕊API HSData采集脚本."""

import sys
from pathlib import Path

# 添加项目根目录到路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


from stock_collector.providers.mairuiapi import MairuiApiManager
from stock_collector.providers.mairuiapi import (
    InstrumentProvider,
    StockListProvider,
    TradingCalendarProvider,
    IndustryProvider,
    ConceptProvider,
)
from stock_collector.core import HttpClient, create_storage
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def main():
    """主函数."""
    # 从环境变量或配置获取licence
    import os
    licence = os.getenv("MAIRUI_LICENCE")
    
    if not licence:
        logger.error("请设置环境变量 MAIRUI_LICENCE 或修改脚本中的licence")
        logger.info("示例: export MAIRUI_LICENCE='LICENCE-66D8-9F96-0C7F0FBCD073'")
        return

    logger.info("=" * 60)
    logger.info("开始采集麦蕊API HSData数据")
    logger.info("=" * 60)

    try:
        # 创建HTTP客户端（使用代理）
        http_client = HttpClient(
            load_proxies_from_file=True,
            delay_range=(1.0, 2.0),
            max_retries=3,
        )

        # 方式1: 使用统一管理器（推荐）
        logger.info("\n使用统一管理器执行所有接口采集...")
        with MairuiApiManager(
            http_client=http_client,
            licence=licence,
            storage_type="sqlite",
            auto_save=True,
        ) as manager:
            results = manager.collect_all()
            success_count = sum(1 for r in results if r.get("success", False))
            logger.info(f"采集完成: 成功={success_count}/{len(results)}")

        # 方式2: 使用单个接口Provider
        logger.info("\n使用单个接口Provider...")
        instrument_provider = InstrumentProvider(
            http_client=http_client,
            licence=licence,
            storage_type="sqlite",
            auto_save=True,
        )
        
        # 获取指定股票信息
        stock_code = "000001.SZ"
        stock_info = instrument_provider.get_stock_instrument(stock_code)
        if stock_info:
            logger.info(f"股票 {stock_code} 信息: {stock_info.get('name', 'N/A')}")

        # 批量获取股票信息
        stock_codes = ["000001.SZ", "600519.SH", "000002.SZ"]
        batch_results = instrument_provider.batch_get_stock_instruments(stock_codes)
        logger.info(f"批量获取完成: {len(batch_results)} 条")

        # 执行各个接口的采集
        logger.info("\n执行各个接口采集...")
        providers = [
            ("股票列表", StockListProvider),
            ("交易日历", TradingCalendarProvider),
            ("行业分类", IndustryProvider),
            ("概念分类", ConceptProvider),
        ]
        
        for name, provider_class in providers:
            try:
                provider = provider_class(
                    http_client=http_client,
                    licence=licence,
                    storage_type="sqlite",
                    auto_save=True,
                )
                results = provider.collect_all()
                success = sum(1 for r in results if r.get("success", False))
                logger.info(f"{name}: 成功={success}/{len(results)}")
                provider.close()
            except Exception as e:
                logger.error(f"{name}采集失败: {e}")

        # 查询存储的数据
        logger.info("\n查询存储的数据...")
        storage = create_storage(storage_type="sqlite")
        stocks = storage.query("stock_instrument", conditions={"ei": "SZ"})
        logger.info(f"查询到 {len(stocks)} 条深圳股票数据")

        # 查看API调用记录
        api_calls = storage.query("api_calls")
        logger.info(f"API调用记录: {len(api_calls)} 条")

        # 关闭资源
        instrument_provider.close()
        http_client.close()

        logger.info("\n" + "=" * 60)
        logger.info("采集完成")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"采集失败: {e}", exc_info=True)


if __name__ == "__main__":
    main()

