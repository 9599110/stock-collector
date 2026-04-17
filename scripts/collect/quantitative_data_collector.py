#!/usr/bin/env python3
"""
量化数据收集模块 - 通用数据收集功能
提供股票数据收集的核心功能，支持并发调用
"""

from __future__ import annotations

from typing import Optional, Dict, Any

from stock_collector.utils.script_utils import setup_project_path


setup_project_path()

from stock_collector.core.http_client import HttpClient
from stock_collector.services.collection_service import CollectionService


def collect_all_data(
        client: HttpClient,
        stock_code: str,
        use_proxy: Optional[bool] = None,
        request_interval: float = 0.5
) -> Dict[str, Any]:
    """收集所有数据：五档价格、资金流、秒成交
    
    Args:
        client: HttpClient实例
        stock_code: 股票代码
        use_proxy: 是否使用代理
        request_interval: 每次请求之间的间隔（秒），默认0.5秒
    
    Returns:
        包含收集到的数据的字典，包含timing字段记录各步骤耗时
    """
    service = CollectionService(client=client)
    return service.collect_quantitative_data(
        stock_code=stock_code,
        use_proxy=use_proxy,
        request_interval=request_interval,
    )

