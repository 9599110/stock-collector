"""麦蕊API HSData采集模块 (https://www.mairuiapi.com/hsdata)."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from ..core.http_client import HttpClient
from ..core.provider import BaseProvider
from ..core.storage import create_storage, DataStorage
from ..utils.Logger import get_logger

logger = get_logger(__name__)


class MairuiHSDataProvider(BaseProvider):
    """
    麦蕊API HSData采集Provider.

    实现麦蕊智数沪深基础数据API的调用和数据存储.
    API文档: https://www.mairuiapi.com/hsdata
    """

    def __init__(
        self,
        http_client: HttpClient | None = None,
        licence: str | None = None,
        storage_type: str = "sqlite",
        auto_save: bool = True,
        **kwargs,
    ):
        """
        初始化麦蕊API HSData Provider.

        Args:
            http_client: HTTP客户端实例
            licence: API许可证（必需）
            storage_type: 存储类型 (sqlite/json)
            auto_save: 是否自动保存数据
            **kwargs: 其他HttpClient初始化参数
        """
        super().__init__(
            name="mairui_hsdata",
            base_url="https://api.mairuiapi.com",
            http_client=http_client,
            **kwargs,
        )
        self.licence = licence
        if not self.licence:
            self.logger.warning("未提供licence，API调用可能失败")

        self.storage: DataStorage = create_storage(storage_type=storage_type)
        self.auto_save = auto_save

    def get_tasks(self) -> List[Dict[str, Any]]:
        """
        获取所有采集任务列表.

        Returns:
            任务列表，包含多个HSData API采集任务
        """
        if not self.licence:
            self.logger.error("licence未配置，无法创建任务")
            return []

        tasks = [
            # 任务1: 获取股票基础信息
            {
                "name": "股票基础信息",
                "endpoint": "/hsstock/instrument",
                "method": "GET",
                "description": "获取股票的基础信息",
                "stock_codes": ["000001.SZ", "600519.SH"],  # 示例股票代码
            },
            # 任务2: 获取股票列表（所有股票）
            {
                "name": "股票列表",
                "endpoint": "/hsstock/list",
                "method": "GET",
                "description": "获取所有股票列表",
            },
            # 任务3: 获取交易日历
            {
                "name": "交易日历",
                "endpoint": "/hsstock/trading_calendar",
                "method": "GET",
                "description": "获取交易日历",
            },
            # 任务4: 获取行业分类
            {
                "name": "行业分类",
                "endpoint": "/hsstock/industry",
                "method": "GET",
                "description": "获取行业分类信息",
            },
            # 任务5: 获取概念分类
            {
                "name": "概念分类",
                "endpoint": "/hsstock/concept",
                "method": "GET",
                "description": "获取概念分类信息",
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

        # 构建完整URL
        # HSData API格式: /hsstock/instrument/{股票代码}/{licence}
        if endpoint == "/hsstock/instrument":
            # 需要股票代码
            stock_codes = task.get("stock_codes", [])
            if stock_codes:
                # 如果有多个股票代码，返回第一个（实际应该分别调用）
                stock_code = stock_codes[0]
                url = f"{self.base_url}{endpoint}/{stock_code}/{self.licence}"
            else:
                # 如果没有指定，使用默认示例
                url = f"{self.base_url}{endpoint}/000001.SZ/{self.licence}"
        else:
            # 其他接口格式: /hsstock/{endpoint}/{licence}
            url = f"{self.base_url}{endpoint}/{self.licence}"

        headers = {
            "Accept": "application/json",
            "User-Agent": "StockCollector/1.0",
        }

        request_params = {
            "url": url,
            "method": method,
            "headers": headers,
        }

        if method == "GET":
            request_params["params"] = task.get("params", {})
        else:
            request_params["json"] = task.get("params", {})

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
                text = response.text
                try:
                    data = json.loads(text)
                except json.JSONDecodeError:
                    data = {"raw_text": text}

            result = {
                "task_name": task.get("name", "unknown"),
                "endpoint": task.get("endpoint", ""),
                "data": data,
                "url": response.url,
                "status_code": response.status_code,
            }

            # 自动保存数据
            if self.auto_save and response.status_code == 200:
                self._save_data(task, data, response.status_code)

            return result

        except Exception as e:
            self.logger.error(f"解析响应失败: {str(e)}")
            return {
                "task_name": task.get("name", "unknown"),
                "error": str(e),
                "raw_response": response.text[:500] if hasattr(response, "text") else None,
            }

    def _save_data(
        self, task: Dict[str, Any], data: Any, status_code: int
    ) -> bool:
        """
        保存数据到存储.

        Args:
            task: 任务信息
            data: 响应数据
            status_code: HTTP状态码

        Returns:
            是否保存成功
        """
        try:
            endpoint = task.get("endpoint", "")
            task_name = task.get("name", "unknown")

            # 记录API调用
            self.storage.record_api_call(
                provider="mairui_hsdata",
                endpoint=endpoint,
                status_code=status_code,
                success=True,
                data_count=1 if isinstance(data, dict) else len(data) if isinstance(data, list) else 0,
            )

            # 根据不同的endpoint选择不同的存储表
            if endpoint == "/hsstock/instrument":
                # 股票基础信息
                if isinstance(data, dict):
                    self.storage.save("stock_instrument", data)
                    self.logger.info(f"已保存股票基础信息: {data.get('ii', 'unknown')}")
                elif isinstance(data, list):
                    count = self.storage.batch_save("stock_instrument", data)
                    self.logger.info(f"已批量保存 {count} 条股票基础信息")
            elif endpoint == "/hsstock/list":
                # 股票列表（保存到 stock_code 表）
                if isinstance(data, list):
                    count = self.storage.batch_save("stock_code", data)
                    self.logger.info(f"已保存股票列表: {count} 条")
            elif endpoint == "/hsstock/trading_calendar":
                # 交易日历
                if isinstance(data, list):
                    count = self.storage.batch_save("trading_calendar", data)
                    self.logger.info(f"已保存交易日历: {count} 条")
            elif endpoint == "/hsstock/industry":
                # 行业分类
                if isinstance(data, list):
                    count = self.storage.batch_save("industry", data)
                    self.logger.info(f"已保存行业分类: {count} 条")
            elif endpoint == "/hsstock/concept":
                # 概念分类
                if isinstance(data, list):
                    count = self.storage.batch_save("concept", data)
                    self.logger.info(f"已保存概念分类: {count} 条")
            else:
                # 通用存储
                table_name = endpoint.replace("/", "_").strip("_")
                if isinstance(data, list):
                    self.storage.batch_save(table_name, data)
                else:
                    self.storage.save(table_name, data)

            return True

        except Exception as e:
            self.logger.error(f"保存数据失败: {str(e)}")
            return False

    def get_stock_instrument(self, stock_code: str) -> Optional[Dict[str, Any]]:
        """
        获取指定股票的基础信息.

        Args:
            stock_code: 股票代码（格式：000001.SZ 或 600519.SH）

        Returns:
            股票基础信息字典
        """
        if not self.licence:
            self.logger.error("licence未配置")
            return None

        url = f"{self.base_url}/hsstock/instrument/{stock_code}/{self.licence}"
        try:
            response = self.http_client.get(url)
            if response.status_code == 200:
                data = response.json()
                if self.auto_save:
                    self.storage.save("stock_instrument", data)
                return data
            else:
                self.logger.error(f"获取股票信息失败: {stock_code}, 状态码: {response.status_code}")
                return None
        except Exception as e:
            self.logger.error(f"获取股票信息异常: {stock_code}, 错误: {str(e)}")
            return None

    def batch_get_stock_instruments(
        self, stock_codes: List[str]
    ) -> List[Dict[str, Any]]:
        """
        批量获取股票基础信息.

        Args:
            stock_codes: 股票代码列表

        Returns:
            股票基础信息列表
        """
        results = []
        for stock_code in stock_codes:
            data = self.get_stock_instrument(stock_code)
            if data:
                results.append(data)
        return results

