"""东方财富-沪深京 A 股行情总览单页接口封装.

本模块提供单页数据获取功能，多页循环采集功能请参考 market_overview_collector.py。

迁移自旧项目:
    /Users/cy/myProject/python/stock-spider/collect/eastmoney/today_market_overview.py

在保持原有业务逻辑的基础上，做了以下改进:
- 使用项目统一的 HttpClient 封装（随机 UA、代理、重试等）
- 根据实际 API 响应结构处理数据
- 提供单页数据获取接口
"""

from __future__ import annotations

import random
from datetime import datetime
from typing import Any, Dict, Optional

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ....core.http_client import HttpClient
from ....utils.Logger import get_logger
from ..utils import get_use_proxy_from_config

logger = get_logger(__name__)

# 东方财富行情基础配置常量
_EM_QUOTE_HOST_TEMPLATE = "https://{sub}.push2.eastmoney.com"
_EM_QUOTE_PATH = "/api/qt/clist/get"
_EM_DEFAULT_UT = "fa5fd1943c7b386f172d6893dbfba10b"
_EM_DEFAULT_FS_HS_A = "m:0 t:6,m:0 t:80,m:1 t:2,m:1 t:23,m:0 t:81 s:2048"
_EM_FIELDS_HS_A = (
    "f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,"
    "f12,f14,f15,f16,f17,f18,f20,f21,f22,f23,"
    "f24,f25,f26,f37,f38,f39,f40,f41,f45,f46,"
    "f48,f49,f57,f61,f100,f112,f113,f114,f115,f221"
)

def _build_params(
    page_num: int = 1,
    page_size: int = 50000,
    order: str = "1",
    sort_field: str = "f22",
) -> Dict[str, Any]:
    """构建东方财富-沪深京 A 股-实时行情接口参数.
    
    根据实际浏览器请求参数优化：
    - fltt: 数据格式参数，1 表示标准格式（浏览器使用），2 可能是简化格式
    - dect: 解密参数，1 表示需要解密
    - wbp2u: 浏览器标识参数，用于反爬虫检测
    """
    return {
        "pn": page_num,
        "pz": page_size,
        "po": order,
        "np": "1",
        "ut": _EM_DEFAULT_UT,
        "fltt": "1",  # 改为 1，与浏览器请求一致（标准格式）
        "invt": "2",
        "fid": sort_field,
        # 证券过滤器：沪深京 A 股
        # 注意：浏览器使用的格式是 m:0+t:6+f:!2，但实际测试发现 m:0 t:6 格式也能工作
        # 保持原有格式以确保兼容性，如果遇到问题可以尝试浏览器格式
        "fs": _EM_DEFAULT_FS_HS_A,
        # 字段列表与原实现一致，便于后续映射
        "fields": _EM_FIELDS_HS_A,
        # 添加浏览器标识参数，提高请求成功率
        "dect": "1",  # 解密参数
        "wbp2u": "|0|1|0|web",  # 浏览器标识，用于反爬虫检测
        "_": round(datetime.now().timestamp() * 1000),
    }


def fetch_today_market_overview_page(
    client: HttpClient,
    page_num: int = 1,
    page_size: int = 50000,
    order: str = "1",
    sort_field: str = "f22",
    use_proxy: Optional[bool] = None,
) -> Dict[str, Any]:
    """获取东方财富-沪深京 A 股-实时行情（单页数据）.
    
    根据 market_overview.log 中的实际 API 响应结构处理数据：
    {
        "rc": 0,           # 返回码，0 表示成功
        "rt": 6,           # 响应时间（毫秒）
        "svr": 183637385,  # 服务器ID
        "lt": 1,           # 未知字段
        "full": 1,         # 是否完整数据
        "dlmkts": "",      # 未知字段
        "data": {
            "total": 5780,  # 总记录数
            "diff": [...]   # 数据列表，每个元素包含 f2, f3, f12, f14 等字段
        }
    }
    
    Args:
        client: HttpClient实例
        page_num: 页码（从1开始）
        page_size: 每页大小
        order: 排序方向，"1" 为降序，"0" 为升序
        sort_field: 排序字段，例如 f22（涨速）、f3（涨跌幅）等
        use_proxy: 是否使用代理，如果为None则从配置读取
    
    Returns:
        包含以下字段的字典:
        - data: pd.DataFrame - 当前页的数据（diff 字段转换为 DataFrame）
        - page_num: int - 当前页码
        - page_size: int - 每页大小
        - total: int - 总记录数（从 data.total 获取）
        - has_more: bool - 是否还有更多页
        - rc: int - API 返回码（0 表示成功）
        - rt: int - API 响应时间（毫秒）
    """
    # 从配置读取默认值
    use_proxy = get_use_proxy_from_config(use_proxy)
    
    # 东方财富行情接口使用 push2 子域名，通常为 30~99 的随机数
    rand_sub = random.randint(30, 99)
    base_url = _EM_QUOTE_HOST_TEMPLATE.format(sub=rand_sub)
    url = f"{base_url}{_EM_QUOTE_PATH}"
    params = _build_params(
        page_num=page_num,
        page_size=page_size,
        order=order,
        sort_field=sort_field,
    )

    response = client.get(url, params=params, use_proxy=use_proxy)
    response_json = response.json()  # 失败会直接抛出异常，由调用方处理
    
    # 根据实际 API 响应结构解析数据
    # API 响应格式：{"rc": 0, "rt": 6, "svr": ..., "data": {"total": 5780, "diff": [...]}}
    rc = response_json.get("rc", -1)  # 返回码，0 表示成功
    rt = response_json.get("rt", 0)   # 响应时间（毫秒）
    
    # 检查返回码
    if rc != 0:
        logger.warning(f"API 返回非成功状态码: rc={rc}, page_num={page_num}")
    
    # 提取 data 部分
    data_section = response_json.get("data") or {}
    diff = data_section.get("diff") or []
    total = data_section.get("total", 0)  # 总记录数
    
    # 转换为 DataFrame
    if diff:
        df = pd.DataFrame(diff)
    else:
        df = pd.DataFrame()
    
    # 判断是否还有更多页
    # 逻辑：
    # 1. 如果当前页数据量 < page_size，说明是最后一页，has_more=False
    # 2. 如果当前页数据量 == page_size：
    #    - 如果有总数且 total > current_end，has_more=True
    #    - 如果有总数但 total <= current_end，has_more=False（已到最后一页）
    #    - 如果没有总数，has_more=True（保守估计，可能还有更多页）
    current_end = page_num * page_size
    
    if len(df) < page_size:
        # 当前页数据量小于 page_size，肯定是最后一页
        has_more = False
    elif total > 0:
        # 有总数时，判断是否还有更多数据
        has_more = total > current_end
    else:
        # 没有总数时，如果当前页数据量等于 page_size，保守估计可能还有更多页
        has_more = True
    
    result = {
        "data": df,
        "page_num": page_num,
        "page_size": page_size,
        "total": total,
        "has_more": has_more,
        "rc": rc,
        "rt": rt,
    }
    
    logger.debug(
        f"获取第 {page_num} 页: 返回 {len(df)} 条, 总计 {total} 条, "
        f"响应时间 {rt}ms, rc={rc}"
    )
    
    return result


__all__ = [
    "fetch_today_market_overview_page",
]

