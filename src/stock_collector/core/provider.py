"""Provider基类和接口定义."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from .http_client import HttpClient
from ..utils.Logger import get_logger

logger = get_logger(__name__)


class BaseProvider(ABC):
    """
    采集Provider基类.

    所有具体的采集模块都应该继承此类并实现必要的方法.
    """

    def __init__(
        self,
        name: str,
        base_url: str,
        http_client: Optional[HttpClient] = None,
        **kwargs,
    ):
        """
        初始化Provider.

        Args:
            name: Provider名称
            base_url: 网站基础URL
            http_client: HTTP客户端实例，如果为None则创建新实例
            **kwargs: 其他配置参数
        """
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.http_client = http_client or HttpClient(**kwargs)
        self.logger = get_logger(f"{__name__}.{name}")

    @abstractmethod
    def get_tasks(self) -> List[Dict[str, Any]]:
        """
        获取所有采集任务列表.

        Returns:
            任务列表，每个任务包含任务名称、URL、参数等信息
        """
        pass

    @abstractmethod
    def build_request(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        构建HTTP请求参数.

        Args:
            task: 任务信息字典

        Returns:
            包含URL、方法、参数等请求信息的字典
        """
        pass

    @abstractmethod
    def parse_response(self, response: Any, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        解析HTTP响应数据.

        Args:
            response: HTTP响应对象
            task: 任务信息字典

        Returns:
            解析后的数据字典
        """
        pass

    def collect(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行单个采集任务.

        Args:
            task: 任务信息字典

        Returns:
            采集结果字典，包含任务信息和解析后的数据
        """
        try:
            self.logger.debug(f"开始执行任务: {task.get('name', 'unknown')}")
            
            # 构建请求
            request_params = self.build_request(task)
            
            # 发送请求
            method = request_params.get("method", "GET").upper()
            url = request_params.get("url", "")
            kwargs = {k: v for k, v in request_params.items() if k not in ("method", "url")}
            
            if method == "GET":
                response = self.http_client.get(url, **kwargs)
            elif method == "POST":
                response = self.http_client.post(url, **kwargs)
            else:
                response = self.http_client.request(method, url, **kwargs)
            
            # 解析响应
            data = self.parse_response(response, task)
            
            result = {
                "task": task,
                "success": True,
                "data": data,
                "status_code": response.status_code,
            }
            
            self.logger.info(f"任务完成: {task.get('name', 'unknown')}")
            return result
            
        except Exception as e:
            self.logger.error(f"任务执行失败: {task.get('name', 'unknown')}, 错误: {str(e)}")
            return {
                "task": task,
                "success": False,
                "error": str(e),
                "data": None,
            }

    def collect_all(self) -> List[Dict[str, Any]]:
        """
        执行所有采集任务.

        Returns:
            所有任务的采集结果列表
        """
        tasks = self.get_tasks()
        self.logger.info(f"开始执行 {len(tasks)} 个采集任务")
        
        results = []
        for task in tasks:
            result = self.collect(task)
            results.append(result)
        
        success_count = sum(1 for r in results if r.get("success", False))
        self.logger.info(
            f"采集完成: 总数={len(tasks)}, 成功={success_count}, 失败={len(tasks) - success_count}"
        )
        
        return results

    def close(self):
        """关闭HTTP客户端."""
        if self.http_client:
            self.http_client.close()

    def __enter__(self):
        """上下文管理器入口."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口."""
        self.close()

