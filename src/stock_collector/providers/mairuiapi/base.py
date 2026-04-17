"""麦蕊API基础Provider类."""

from __future__ import annotations

import json
import random
import time
from typing import Any, Dict, List, Optional

from ...config import load_config
from ...core.http_client import HttpClient
from ...core.provider import BaseProvider
from ...core.storage import create_storage, DataStorage
from ...utils.Logger import get_logger
from ...utils.interval import sleep_interval

logger = get_logger(__name__)


class MairuiBaseProvider(BaseProvider):
    """
    麦蕊API基础Provider类.

    提供通用的API调用和数据存储功能.
    """

    def __init__(
        self,
        name: str,
        endpoint: str,
        http_client: HttpClient | None = None,
        licence: str | None = None,
        storage_type: str = "sqlite",
        auto_save: bool = True,
        use_proxy: Optional[bool] = None,
        request_interval_min: Optional[float] = None,
        request_interval_max: Optional[float] = None,
        **kwargs,
    ):
        """
        初始化麦蕊API Provider.

        Args:
            name: Provider名称
            endpoint: API端点路径
            http_client: HTTP客户端实例
            licence: API许可证（必需）
            storage_type: 存储类型 (sqlite/mysql/json)
            auto_save: 是否自动保存数据
            use_proxy: 是否使用代理IP，如果为None则从配置读取
            request_interval_min: 请求间隔最小值（秒），如果为None则从配置读取
            request_interval_max: 请求间隔最大值（秒），如果为None则从配置读取
            **kwargs: 其他HttpClient初始化参数
        """
        # 从配置读取默认值
        config = load_config()
        mairui_config = config.mairui_api
        
        self.use_proxy = use_proxy if use_proxy is not None else mairui_config.use_proxy
        self.request_interval_min = request_interval_min if request_interval_min is not None else mairui_config.request_interval_min
        self.request_interval_max = request_interval_max if request_interval_max is not None else mairui_config.request_interval_max
        
        # 确保最小值不大于最大值
        if self.request_interval_min > self.request_interval_max:
            self.request_interval_min, self.request_interval_max = self.request_interval_max, self.request_interval_min
            logger.warning(
                f"请求间隔最小值({self.request_interval_min})大于最大值({self.request_interval_max})，已自动交换"
            )
        
        # 如果使用代理，初始化HttpClient时加载代理列表
        if self.use_proxy and http_client is None:
            kwargs.setdefault("load_proxies_from_file", True)
        
        super().__init__(
            name=name,
            base_url="https://api.mairuiapi.com",
            http_client=http_client,
            **kwargs,
        )
        self.endpoint = endpoint
        self.licence = licence or mairui_config.licence
        if not self.licence:
            self.logger.warning("未提供licence，API调用可能失败")

        self.storage: DataStorage = create_storage(storage_type=storage_type or mairui_config.storage_type)
        self.auto_save = auto_save if auto_save is not None else mairui_config.auto_save

    def _get_random_interval(self) -> float:
        """
        获取随机请求间隔.

        Returns:
            在 request_interval_min 和 request_interval_max 之间的随机值（秒）
        """
        return random.uniform(self.request_interval_min, self.request_interval_max)

    def build_request(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        构建HTTP请求参数.

        Args:
            task: 任务信息字典

        Returns:
            请求参数字典
        """
        method = task.get("method", "GET").upper()

        # 构建完整URL
        # HSData API格式: /hsstock/{endpoint}/{参数}/{licence}
        url_params = task.get("url_params", "")
        if url_params:
            url = f"{self.base_url}{self.endpoint}/{url_params}/{self.licence}"
        else:
            url = f"{self.base_url}{self.endpoint}/{self.licence}"

        headers = {
            "Accept": "application/json",
            "User-Agent": "StockCollector/1.0",
        }

        request_params = {
            "url": url,
            "method": method,
            "headers": headers,
            "use_proxy": self.use_proxy,  # 添加代理使用配置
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
                "endpoint": self.endpoint,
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

    def collect(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行单个采集任务（重写以添加请求间隔）.

        Args:
            task: 任务信息字典

        Returns:
            采集结果字典
        """
        # 如果设置了请求间隔，在请求前等待随机时间
        if self.request_interval_min > 0:
            interval = self._get_random_interval()
            sleep_interval(interval, variance=0.0)
            self.logger.debug(f"请求间隔: {interval:.2f}秒")
        
        return super().collect(task)

    def collect_all(self) -> List[Dict[str, Any]]:
        """
        执行所有采集任务（重写以添加请求间隔）.

        Returns:
            所有任务的采集结果列表
        """
        tasks = self.get_tasks()
        self.logger.info(
            f"开始执行 {len(tasks)} 个采集任务 (use_proxy={self.use_proxy}, "
            f"request_interval={self.request_interval_min:.2f}-{self.request_interval_max:.2f}s)"
        )
        
        results = []
        for i, task in enumerate(tasks, 1):
            # 第一个任务不需要额外延迟（已经在collect中处理），后续任务需要额外延迟
            if i > 1 and self.request_interval_min > 0:
                interval = self._get_random_interval()
                sleep_interval(interval, variance=0.0)
                self.logger.debug(f"任务间间隔: {interval:.2f}秒")
            
            result = self.collect(task)
            results.append(result)
        
        success_count = sum(1 for r in results if r.get("success", False))
        self.logger.info(
            f"采集完成: 总数={len(tasks)}, 成功={success_count}, 失败={len(tasks) - success_count}"
        )
        
        return results

    def _save_data(
        self, task: Dict[str, Any], data: Any, status_code: int
    ) -> bool:
        """
        保存数据到存储（子类可重写）.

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

            # 默认存储逻辑（子类可重写）
            table_name = self.endpoint.replace("/", "_").strip("_")
            if isinstance(data, list):
                count = self.storage.batch_save(table_name, data)
                self.logger.info(f"已批量保存 {count} 条数据到表 {table_name}")
            else:
                self.storage.save(table_name, data)
                self.logger.info(f"已保存数据到表 {table_name}")

            return True

        except Exception as e:
            self.logger.error(f"保存数据失败: {str(e)}")
            return False

