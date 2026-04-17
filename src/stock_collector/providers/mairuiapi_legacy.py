"""麦蕊API采集模块 (https://www.mairuiapi.com)."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from ..core.http_client import HttpClient
from ..core.provider import BaseProvider


class MairuiApiProvider(BaseProvider):
    """
    麦蕊API采集Provider.

    支持多个采集任务，包括股票数据、行情信息等.
    """

    def __init__(
        self,
        http_client: HttpClient | None = None,
        api_key: str | None = None,
        **kwargs,
    ):
        """
        初始化麦蕊API Provider.

        Args:
            http_client: HTTP客户端实例
            api_key: API密钥（如果需要）
            **kwargs: 其他HttpClient初始化参数
        """
        super().__init__(
            name="mairuiapi",
            base_url="https://www.mairuiapi.com",
            http_client=http_client,
            **kwargs,
        )
        self.api_key = api_key

    def get_tasks(self) -> List[Dict[str, Any]]:
        """
        获取所有采集任务列表.

        Returns:
            任务列表，包含多个采集任务
        """
        tasks = [
            # 任务1: 获取股票列表
            {
                "name": "股票列表",
                "endpoint": "/api/stock/list",
                "method": "GET",
                "params": {"page": 1, "page_size": 100},
            },
            # 任务2: 获取实时行情
            {
                "name": "实时行情",
                "endpoint": "/api/quote/realtime",
                "method": "GET",
                "params": {"symbols": "600519,000001,000002"},
            },
            # 任务3: 获取K线数据
            {
                "name": "K线数据-日线",
                "endpoint": "/api/kline/daily",
                "method": "GET",
                "params": {"symbol": "600519", "period": "1d", "limit": 100},
            },
            # 任务4: K线数据-周线
            {
                "name": "K线数据-周线",
                "endpoint": "/api/kline/weekly",
                "method": "GET",
                "params": {"symbol": "600519", "period": "1w", "limit": 50},
            },
            # 任务5: K线数据-月线
            {
                "name": "K线数据-月线",
                "endpoint": "/api/kline/monthly",
                "method": "GET",
                "params": {"symbol": "600519", "period": "1M", "limit": 20},
            },
            # 任务6: 获取财务数据
            {
                "name": "财务数据",
                "endpoint": "/api/finance/data",
                "method": "GET",
                "params": {"symbol": "600519", "report_type": "annual"},
            },
            # 任务7: 获取公司基本信息
            {
                "name": "公司信息",
                "endpoint": "/api/company/info",
                "method": "GET",
                "params": {"symbol": "600519"},
            },
            # 任务8: 获取资金流向
            {
                "name": "资金流向",
                "endpoint": "/api/money/flow",
                "method": "GET",
                "params": {"symbol": "600519", "date": "latest"},
            },
            # 任务9: 获取龙虎榜数据
            {
                "name": "龙虎榜",
                "endpoint": "/api/lhb/list",
                "method": "GET",
                "params": {"date": "latest", "page": 1},
            },
            # 任务10: 获取新闻资讯
            {
                "name": "新闻资讯",
                "endpoint": "/api/news/list",
                "method": "GET",
                "params": {"symbol": "600519", "page": 1, "page_size": 20},
            },
            # 任务11: 获取公告信息
            {
                "name": "公告信息",
                "endpoint": "/api/announcement/list",
                "method": "GET",
                "params": {"symbol": "600519", "page": 1},
            },
            # 任务12: 获取研报数据
            {
                "name": "研报数据",
                "endpoint": "/api/research/report",
                "method": "GET",
                "params": {"symbol": "600519", "page": 1},
            },
            # 任务13: 获取行业数据
            {
                "name": "行业数据",
                "endpoint": "/api/industry/data",
                "method": "GET",
                "params": {"industry_code": "C39"},
            },
            # 任务14: 获取概念板块
            {
                "name": "概念板块",
                "endpoint": "/api/concept/list",
                "method": "GET",
                "params": {"page": 1},
            },
            # 任务15: 获取涨跌幅排行
            {
                "name": "涨跌幅排行",
                "endpoint": "/api/rank/change",
                "method": "GET",
                "params": {"market": "A", "order": "desc"},
            },
            # 任务16: 获取成交量排行
            {
                "name": "成交量排行",
                "endpoint": "/api/rank/volume",
                "method": "GET",
                "params": {"market": "A", "order": "desc"},
            },
            # 任务17: 获取市值排行
            {
                "name": "市值排行",
                "endpoint": "/api/rank/market_value",
                "method": "GET",
                "params": {"market": "A", "order": "desc"},
            },
            # 任务18: 获取换手率排行
            {
                "name": "换手率排行",
                "endpoint": "/api/rank/turnover",
                "method": "GET",
                "params": {"market": "A", "order": "desc"},
            },
            # 任务19: 获取融资融券数据
            {
                "name": "融资融券",
                "endpoint": "/api/margin/data",
                "method": "GET",
                "params": {"symbol": "600519", "date": "latest"},
            },
            # 任务20: 获取股东信息
            {
                "name": "股东信息",
                "endpoint": "/api/shareholder/list",
                "method": "GET",
                "params": {"symbol": "600519", "report_date": "latest"},
            },
            # 任务21: 获取机构持仓
            {
                "name": "机构持仓",
                "endpoint": "/api/institution/holdings",
                "method": "GET",
                "params": {"symbol": "600519", "date": "latest"},
            },
            # 任务22: 获取大宗交易
            {
                "name": "大宗交易",
                "endpoint": "/api/block/trade",
                "method": "GET",
                "params": {"date": "latest", "page": 1},
            },
            # 任务23: 获取限售股解禁
            {
                "name": "限售股解禁",
                "endpoint": "/api/restricted/unlock",
                "method": "GET",
                "params": {"date": "latest", "page": 1},
            },
            # 任务24: 获取分红送股
            {
                "name": "分红送股",
                "endpoint": "/api/dividend/list",
                "method": "GET",
                "params": {"symbol": "600519", "page": 1},
            },
            # 任务25: 获取业绩预告
            {
                "name": "业绩预告",
                "endpoint": "/api/forecast/list",
                "method": "GET",
                "params": {"symbol": "600519", "page": 1},
            },
            # 任务26: 获取业绩快报
            {
                "name": "业绩快报",
                "endpoint": "/api/express/list",
                "method": "GET",
                "params": {"symbol": "600519", "page": 1},
            },
            # 任务27: 获取业绩报告
            {
                "name": "业绩报告",
                "endpoint": "/api/report/list",
                "method": "GET",
                "params": {"symbol": "600519", "report_type": "quarterly", "page": 1},
            },
            # 任务28: 获取行业对比
            {
                "name": "行业对比",
                "endpoint": "/api/industry/compare",
                "method": "GET",
                "params": {"industry_code": "C39", "metrics": "pe,pb,roe"},
            },
            # 任务29: 获取估值数据
            {
                "name": "估值数据",
                "endpoint": "/api/valuation/data",
                "method": "GET",
                "params": {"symbol": "600519"},
            },
            # 任务30: 获取技术指标
            {
                "name": "技术指标",
                "endpoint": "/api/technical/indicators",
                "method": "GET",
                "params": {"symbol": "600519", "indicators": "macd,kdj,rsi"},
            },
        ]
        return tasks

    def build_request(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        构建HTTP请求参数.

        Args:
            task: 任务信息字典

        Returns:
            请求参数字典
        """
        endpoint = task.get("endpoint", "")
        method = task.get("method", "GET").upper()
        params = task.get("params", {})
        
        # 构建完整URL
        url = f"{self.base_url}{endpoint}"
        
        # 添加API密钥（如果需要）
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        request_params = {
            "url": url,
            "method": method,
            "headers": headers,
        }
        
        if method == "GET":
            request_params["params"] = params
        else:
            request_params["json"] = params
        
        return request_params

    def parse_response(self, response: Any, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        解析HTTP响应数据.

        Args:
            response: HTTP响应对象
            task: 任务信息字典

        Returns:
            解析后的数据字典
        """
        try:
            # 尝试解析JSON
            if response.headers.get("content-type", "").startswith("application/json"):
                data = response.json()
            else:
                # 如果不是JSON，尝试解析文本
                text = response.text
                try:
                    data = json.loads(text)
                except json.JSONDecodeError:
                    data = {"raw_text": text}
            
            return {
                "task_name": task.get("name", "unknown"),
                "data": data,
                "url": response.url,
            }
        except Exception as e:
            self.logger.error(f"解析响应失败: {str(e)}")
            return {
                "task_name": task.get("name", "unknown"),
                "error": str(e),
                "raw_response": response.text[:500] if hasattr(response, "text") else None,
            }

