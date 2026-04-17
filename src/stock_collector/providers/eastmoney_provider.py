"""东方财富采集模块 (https://www.eastmoney.com)."""

from __future__ import annotations

import json
import random
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.http_client import HttpClient
from ..core.provider import BaseProvider
from ..utils.Logger import get_logger
from ..utils.interval import sleep_interval

logger = get_logger(__name__)


class EastMoneyProvider(BaseProvider):
    """
    东方财富采集Provider.

    支持多个采集任务，包括股票数据、行情信息、资金流向等.
    """

    def __init__(
        self,
        http_client: HttpClient | None = None,
        **kwargs,
    ):
        """
        初始化东方财富Provider.

        Args:
            http_client: HTTP客户端实例
            **kwargs: 其他HttpClient初始化参数
        """
        super().__init__(
            name="eastmoney",
            base_url="https://www.eastmoney.com",
            http_client=http_client,
            **kwargs,
        )

    def get_tasks(self) -> List[Dict[str, Any]]:
        """
        获取所有采集任务列表.

        Returns:
            任务列表，包含多个采集任务
        """
        tasks = [
            # 任务1: 采集今日行情并保存到MySQL
            {
                "name": "collect_today_market_overview",
                "type": "special",  # 特殊任务类型，需要特殊处理
                "function": "collect_and_save_today_market_overview",
                "module": "stock_collector.providers.eastmoney.collectors.market_overview_collector",
            },
            # 任务2: 同步今日行情数据与历史数据
            {
                "name": "sync_market_overview_with_history",
                "type": "special",  # 特殊任务类型，需要特殊处理
                "function": "sync_market_overview_with_history",
                "module": "stock_collector.providers.eastmoney.collectors.market_overview_collector",
            },
            # 任务2: 获取实时行情
            {
                "name": "实时行情",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 20,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f3",
                },
            },
            # 任务2: 获取个股详情
            {
                "name": "个股详情",
                "endpoint": "/api/qt/stock/get",
                "method": "GET",
                "params": {
                    "secid": "1.600519",
                    "fields": "f57,f58,f107,f137,f46,f44,f45,f47,f48,f60,f170,f301,f43",
                },
            },
            # 任务3: 获取K线数据-日线
            {
                "name": "K线数据-日线",
                "endpoint": "/api/qt/stock/kline/get",
                "method": "GET",
                "params": {
                    "secid": "1.600519",
                    "ut": "fa5fd1943c7b386f172d6893dbfba10b",
                    "fields1": "f1,f2,f3,f4,f5,f6",
                    "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
                    "klt": 101,  # 日K线
                    "fqt": 1,
                    "beg": "0",
                    "end": "20500000",
                    "lmt": 100,
                },
            },
            # 任务4: K线数据-周线
            {
                "name": "K线数据-周线",
                "endpoint": "/api/qt/stock/kline/get",
                "method": "GET",
                "params": {
                    "secid": "1.600519",
                    "ut": "fa5fd1943c7b386f172d6893dbfba10b",
                    "fields1": "f1,f2,f3,f4,f5,f6",
                    "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
                    "klt": 103,  # 周K线
                    "fqt": 1,
                    "beg": "0",
                    "end": "20500000",
                    "lmt": 50,
                },
            },
            # 任务5: K线数据-月线
            {
                "name": "K线数据-月线",
                "endpoint": "/api/qt/stock/kline/get",
                "method": "GET",
                "params": {
                    "secid": "1.600519",
                    "ut": "fa5fd1943c7b386f172d6893dbfba10b",
                    "fields1": "f1,f2,f3,f4,f5,f6",
                    "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
                    "klt": 102,  # 月K线
                    "fqt": 1,
                    "beg": "0",
                    "end": "20500000",
                    "lmt": 20,
                },
            },
            # 任务6: 获取资金流向-个股
            {
                "name": "资金流向-个股",
                "endpoint": "/api/qt/stock/fflow/kline/get",
                "method": "GET",
                "params": {
                    "secid": "1.600519",
                    "fields1": "f1,f2,f3,f4",
                    "fields2": "f51,f52,f53,f54,f55",
                    "klt": 101,
                    "lmt": 100,
                },
            },
            # 任务7: 获取资金流向-行业
            {
                "name": "资金流向-行业",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 20,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f62",  # 资金流向
                },
            },
            # 任务8: 获取涨跌幅排行
            {
                "name": "涨跌幅排行",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 100,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f3",  # 涨跌幅
                },
            },
            # 任务9: 获取成交量排行
            {
                "name": "成交量排行",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 100,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f5",  # 成交量
                },
            },
            # 任务10: 获取换手率排行
            {
                "name": "换手率排行",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 100,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f8",  # 换手率
                },
            },
            # 任务11: 获取市值排行
            {
                "name": "市值排行",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 100,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f20",  # 总市值
                },
            },
            # 任务12: 获取财务数据
            {
                "name": "财务数据",
                "endpoint": "/api/qt/stock/finance/get",
                "method": "GET",
                "params": {
                    "secid": "1.600519",
                    "fields": "f58,f107,f137,f46,f44,f45,f47,f48,f60,f170,f301,f43",
                },
            },
            # 任务13: 获取公司基本信息
            {
                "name": "公司信息",
                "endpoint": "/api/qt/stock/company/get",
                "method": "GET",
                "params": {"secid": "1.600519"},
            },
            # 任务14: 获取股东信息
            {
                "name": "股东信息",
                "endpoint": "/api/qt/stock/shareholder/get",
                "method": "GET",
                "params": {"secid": "1.600519", "pn": 1, "pz": 10},
            },
            # 任务15: 获取机构持仓
            {
                "name": "机构持仓",
                "endpoint": "/api/qt/stock/institution/get",
                "method": "GET",
                "params": {"secid": "1.600519", "pn": 1, "pz": 10},
            },
            # 任务16: 获取龙虎榜数据
            {
                "name": "龙虎榜",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 20,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f184",  # 龙虎榜
                },
            },
            # 任务17: 获取新闻资讯
            {
                "name": "新闻资讯",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 20,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f124",  # 新闻
                },
            },
            # 任务18: 获取公告信息
            {
                "name": "公告信息",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 20,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f195",  # 公告
                },
            },
            # 任务19: 获取研报数据
            {
                "name": "研报数据",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 20,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f198",  # 研报
                },
            },
            # 任务20: 获取行业数据
            {
                "name": "行业数据",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 50,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f3",
                    "fs": "m:90+t:3",  # 行业
                },
            },
            # 任务21: 获取概念板块
            {
                "name": "概念板块",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 50,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f3",
                    "fs": "m:90+t:4",  # 概念
                },
            },
            # 任务22: 获取融资融券数据
            {
                "name": "融资融券",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 20,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f183",  # 融资融券
                },
            },
            # 任务23: 获取大宗交易
            {
                "name": "大宗交易",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 20,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f186",  # 大宗交易
                },
            },
            # 任务24: 获取限售股解禁
            {
                "name": "限售股解禁",
                "endpoint": "/api/qt/clist/get",
                "method": "GET",
                "params": {
                    "pn": 1,
                    "pz": 20,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f197",  # 限售股解禁
                },
            },
            # 任务25: 获取分红送股
            {
                "name": "分红送股",
                "endpoint": "/api/qt/stock/dividend/get",
                "method": "GET",
                "params": {"secid": "1.600519", "pn": 1, "pz": 10},
            },
            # 任务26: 获取业绩预告
            {
                "name": "业绩预告",
                "endpoint": "/api/qt/stock/forecast/get",
                "method": "GET",
                "params": {"secid": "1.600519", "pn": 1, "pz": 10},
            },
            # 任务27: 获取业绩快报
            {
                "name": "业绩快报",
                "endpoint": "/api/qt/stock/express/get",
                "method": "GET",
                "params": {"secid": "1.600519", "pn": 1, "pz": 10},
            },
            # 任务28: 获取业绩报告
            {
                "name": "业绩报告",
                "endpoint": "/api/qt/stock/report/get",
                "method": "GET",
                "params": {
                    "secid": "1.600519",
                    "report_type": "quarterly",
                    "pn": 1,
                    "pz": 10,
                },
            },
            # 任务29: 获取行业对比
            {
                "name": "行业对比",
                "endpoint": "/api/qt/stock/industry/compare",
                "method": "GET",
                "params": {"secid": "1.600519", "metrics": "pe,pb,roe,roa"},
            },
            # 任务30: 获取技术指标
            {
                "name": "技术指标",
                "endpoint": "/api/qt/stock/technical/get",
                "method": "GET",
                "params": {
                    "secid": "1.600519",
                    "indicators": "macd,kdj,rsi,boll",
                },
            },
        ]
        return tasks

    def collect(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行单个采集任务（重写以支持特殊任务）.

        Args:
            task: 任务信息字典

        Returns:
            采集结果字典
        """
        # 处理特殊任务类型
        if task.get("type") == "special":
            return self._handle_special_task(task)

        # 调用父类的 collect 方法处理普通任务
        return super().collect(task)

    def _handle_special_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """处理特殊任务类型.

        Args:
            task: 任务信息字典

        Returns:
            执行结果字典
        """
        function_name = task.get("function")
        module_name = task.get("module")

        if not function_name or not module_name:
            return {
                "task": task,
                "success": False,
                "error": "特殊任务缺少 function 或 module 参数",
                "data": None,
            }

        try:
            # 动态导入模块和函数
            import importlib

            module = importlib.import_module(module_name)
            func = getattr(module, function_name)

            # 调用函数
            self.logger.info(f"执行特殊任务: {function_name}")

            # 根据函数签名决定如何调用
            import inspect

            sig = inspect.signature(func)

            # 如果函数接受 client 参数，传入 self.http_client
            if "client" in sig.parameters:
                result = func(client=self.http_client, storage_type="mysql")
            else:
                # 否则直接调用（使用默认参数）
                result = func(storage_type="mysql")

            return {
                "task": task,
                "success": result.get("success", False),
                "data": result,
                "error": result.get("error"),
            }

        except Exception as e:
            self.logger.error(
                f"执行特殊任务失败: {function_name}, 错误: {str(e)}", exc_info=True
            )
            return {
                "task": task,
                "success": False,
                "error": str(e),
                "data": None,
            }

    # ------------------------------------------------------------------
    # 今日 A 股市场概览（迁移自 stock-spider 的 today_market_overview）
    # ------------------------------------------------------------------

    def _build_today_market_overview_params(
        self,
        page_num: int = 1,
        page_size: int = 50000,
        order: str = "1",
        sort_field: str = "f22",
    ) -> Dict[str, Any]:
        """构建东方财富-沪深京 A 股-实时行情接口参数.

        参考自旧项目 `stock-spider/collect/eastmoney/today_market_overview.py`，
        做了简化和结构化处理，避免依赖 pandas。
        """
        return {
            "pn": page_num,
            "pz": page_size,
            "po": order,
            "np": "1",
            "ut": "bd1d9ddb04089700cf9c27f6f7426281",
            "fltt": "2",
            "invt": "2",
            "fid": sort_field,
            # 证券过滤器：沪深京 A 股
            "fs": "m:0 t:6,m:0 t:80,m:1 t:2,m:1 t:23,m:0 t:81 s:2048",
            # 字段列表与原实现一致，便于后续映射
            "fields": (
                "f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,"
                "f12,f14,f15,f16,f17,f18,f20,f21,f22,f23,"
                "f24,f25,f26,f37,f38,f39,f40,f41,f45,f46,"
                "f48,f49,f57,f61,f100,f112,f113,f114,f115,f221"
            ),
            "_": round(datetime.now().timestamp() * 1000),
        }

    def get_today_market_overview_page(
        self,
        page_num: int = 1,
        page_size: int = 50000,
        order: str = "1",
        sort_field: str = "f22",
    ) -> List[Dict[str, Any]]:
        """获取东方财富-沪深京 A 股-实时行情（单页原始数据列表）.

        与旧项目不同，本方法直接返回原始 JSON `data.diff` 列表，不依赖 pandas，
        方便由上层按需做字段映射和类型转换。
        """
        # 东方财富行情接口使用 push2 子域名，通常为 30~99 的随机数
        rand_sub = random.randint(30, 99)
        url = f"https://{rand_sub}.push2.eastmoney.com/api/qt/clist/get"
        params = self._build_today_market_overview_params(
            page_num=page_num,
            page_size=page_size,
            order=order,
            sort_field=sort_field,
        )

        response = self.http_client.get(url, params=params, use_proxy=False)
        data_json = response.json()
        data = data_json.get("data") or {}
        diff = data.get("diff") or []
        if not diff:
            return []
        return diff

    def get_today_market_overview_all(
        self,
        sort_field: str = "f22",
        order: str = "1",
        page_size: int = 500,
        max_pages: Optional[int] = None,
        delay_seconds: float = 0.5,
    ) -> List[Dict[str, Any]]:
        """获取东方财富-沪深京 A 股-实时行情（分页合并去重后的原始数据）.

        - 逻辑参考旧项目 `today_all_market_overview`:
          - 分页抓取
          - 简单重试与延时控制
        - 改动:
          - 使用项目统一的 HttpClient 架构
          - 返回 List[Dict] 而不是 DataFrame
          - 按证券代码字段 f12 做去重
        """
        page_num = 1
        all_data: List[Dict[str, Any]] = []

        estimated_total_size = 6000
        estimated_pages = (estimated_total_size + page_size - 1) // page_size
        upper_pages = max_pages or estimated_pages

        while page_num <= upper_pages:
            try:
                page_data = self.get_today_market_overview_page(
                    page_num=page_num,
                    page_size=page_size,
                    order=order,
                    sort_field=sort_field,
                )
            except Exception as e:
                logger.warning(f"获取今日行情第 {page_num} 页失败，稍后重试一次: {e}")
                sleep_interval(3.0, variance=0.0)
                page_data = self.get_today_market_overview_page(
                    page_num=page_num,
                    page_size=page_size,
                    order=order,
                    sort_field=sort_field,
                )

            if not page_data:
                break

            all_data.extend(page_data)
            logger.debug(f"已获取今日行情数据: 页 {page_num}, 当前累计 {len(all_data)} 条")

            page_num += 1
            sleep_interval(float(delay_seconds), variance=0.0)

        # 按证券代码 f12 去重
        seen: set[str] = set()
        unique_data: List[Dict[str, Any]] = []
        for item in all_data:
            code = str(item.get("f12") or "")
            if not code or code in seen:
                continue
            seen.add(code)
            unique_data.append(item)

        logger.info(f"今日行情获取完成，共 {len(unique_data)} 条（去重后，按 f12 代码）")
        return unique_data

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

        # 东方财富API通常需要特定的请求头
        headers = {
            "Referer": "https://www.eastmoney.com",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }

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
            # 东方财富API通常返回JSON格式
            if response.headers.get("content-type", "").startswith("application/json"):
                data = response.json()
            else:
                # 尝试解析文本
                text = response.text

                # 尝试提取JSON（有些API返回的是包含JSON的字符串）
                json_match = re.search(r"\{.*\}", text, re.DOTALL)
                if json_match:
                    try:
                        data = json.loads(json_match.group())
                    except json.JSONDecodeError:
                        data = {"raw_text": text}
                else:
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

