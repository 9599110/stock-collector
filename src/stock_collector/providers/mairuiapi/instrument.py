"""股票基础信息接口 (https://www.mairuiapi.com/hsdata)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ...core.http_client import HttpClient
from .base import MairuiBaseProvider


class InstrumentProvider(MairuiBaseProvider):
    """
    股票基础信息Provider.

    接口: /hsstock/instrument/{股票代码}/{licence}
    功能: 根据股票代码获取股票的基础信息
    数据更新: 每日1点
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
        初始化股票基础信息Provider.

        Args:
            http_client: HTTP客户端实例
            licence: API许可证（必需）
            storage_type: 存储类型 (sqlite/mysql/json)
            auto_save: 是否自动保存数据
            **kwargs: 其他HttpClient初始化参数
        """
        super().__init__(
            name="mairui_instrument",
            endpoint="/hsstock/instrument",
            http_client=http_client,
            licence=licence,
            storage_type=storage_type,
            auto_save=auto_save,
            **kwargs,
        )

    def get_tasks(self) -> List[Dict[str, Any]]:
        """
        获取所有采集任务列表.

        Returns:
            任务列表
        """
        if not self.licence:
            self.logger.error("licence未配置，无法创建任务")
            return []

        # 示例股票代码列表
        stock_codes = ["000001.SZ", "600519.SH", "000002.SZ", "600036.SH"]
        
        tasks = []
        for stock_code in stock_codes:
            tasks.append({
                "name": f"股票基础信息-{stock_code}",
                "endpoint": self.endpoint,
                "method": "GET",
                "description": f"获取股票 {stock_code} 的基础信息",
                "url_params": stock_code,
            })
        
        return tasks

    def build_request(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        构建HTTP请求参数.

        Args:
            task: 任务信息字典

        Returns:
            请求参数字典
        """
        stock_code = task.get("url_params", "")
        if not stock_code:
            self.logger.error("股票代码未指定")
            return {}

        url = f"{self.base_url}{self.endpoint}/{stock_code}/{self.licence}"
        
        headers = {
            "Accept": "application/json",
            "User-Agent": "StockCollector/1.0",
        }

        return {
            "url": url,
            "method": "GET",
            "headers": headers,
        }

    def _save_data(
        self, task: Dict[str, Any], data: Any, status_code: int
    ) -> bool:
        """
        保存股票基础信息数据.

        Args:
            task: 任务信息
            data: 响应数据
            status_code: HTTP状态码

        Returns:
            是否保存成功
        """
        try:
            # 记录API调用
            self.storage.record_api_call(
                provider=self.name,
                endpoint=self.endpoint,
                status_code=status_code,
                success=True,
                data_count=1 if isinstance(data, dict) else len(data) if isinstance(data, list) else 0,
            )

            # 保存股票基础信息
            if isinstance(data, dict):
                self.storage.save("stock_instrument", data)
                self.logger.info(f"已保存股票基础信息: {data.get('ii', 'unknown')}")
            elif isinstance(data, list):
                count = self.storage.batch_save("stock_instrument", data)
                self.logger.info(f"已批量保存 {count} 条股票基础信息")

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

        url = f"{self.base_url}{self.endpoint}/{stock_code}/{self.licence}"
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

