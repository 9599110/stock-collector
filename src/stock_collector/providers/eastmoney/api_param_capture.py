"""东方财富 API 参数采集器.

使用浏览器自动化工具捕获页面中的 API 请求参数。
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

# 使用相对导入（包内模块标准做法）
from ...utils.Logger import get_logger

logger = get_logger(__name__)


class EastMoneyAPIParamCapture:
    """东方财富 API 参数采集器.

    使用 Playwright 打开页面并捕获 /api/qt/clist/get 接口的请求参数。
    """

    def __init__(
        self,
        headless: bool = True,
        timeout: int = 30000,
        wait_for_network_idle: bool = True,
    ):
        """初始化采集器.

        Args:
            headless: 是否使用无头模式（不显示浏览器窗口）
            timeout: 页面加载超时时间（毫秒）
            wait_for_network_idle: 是否等待网络空闲
        """
        self.headless = headless
        self.timeout = timeout
        self.wait_for_network_idle = wait_for_network_idle
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

    def _ensure_playwright(self):
        """确保 Playwright 已安装并初始化."""
        try:
            from playwright.sync_api import sync_playwright

            if self._playwright is None:
                self._playwright = sync_playwright().start()
        except ImportError:
            raise ImportError(
                "Playwright 未安装。请运行: pip install playwright && playwright install chromium"
            )

    def _init_browser(self):
        """初始化浏览器."""
        self._ensure_playwright()
        from playwright.sync_api import sync_playwright

        if self._browser is None:
            self._browser = self._playwright.chromium.launch(headless=self.headless)
            self._context = self._browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
            )
            self._page = self._context.new_page()

    def capture_api_params(
        self,
        url: str = "https://quote.eastmoney.com/center/gridlist.html#hs_a_board",
        api_path: str = "/api/qt/clist/get",
        max_requests: int = 10,
    ) -> List[Dict[str, Any]]:
        """采集指定页面中的 API 请求参数.

        Args:
            url: 要访问的页面 URL
            api_path: 要捕获的 API 路径（部分匹配）
            max_requests: 最多捕获的请求数量

        Returns:
            捕获到的 API 请求参数列表，每个元素包含：
            - url: 完整请求 URL
            - method: HTTP 方法
            - params: URL 参数（字典）
            - headers: 请求头（字典）
            - post_data: POST 数据（如果有）
        """
        self._init_browser()

        captured_requests: List[Dict[str, Any]] = []
        should_stop = False

        def handle_request(request):
            """处理网络请求."""
            nonlocal should_stop
            if should_stop:
                return

            request_url = request.url
            if api_path in request_url:
                try:
                    parsed = urlparse(request_url)
                    params = parse_qs(parsed.query, keep_blank_values=True)
                    # 将列表值转换为单个值（如果只有一个元素）
                    params_dict = {
                        k: v[0] if len(v) == 1 else v for k, v in params.items()
                    }

                    request_info = {
                        "url": request_url,
                        "method": request.method,
                        "params": params_dict,
                        "headers": request.headers,
                    }

                    # 如果有 POST 数据
                    if request.method == "POST" and request.post_data:
                        try:
                            request_info["post_data"] = json.loads(request.post_data)
                        except (json.JSONDecodeError, TypeError):
                            request_info["post_data"] = request.post_data

                    captured_requests.append(request_info)
                    logger.info(
                        f"捕获到 API 请求: {request.method} {parsed.path} "
                        f"(参数数量: {len(params_dict)})"
                    )

                    if len(captured_requests) >= max_requests:
                        logger.warning(
                            f"已达到最大捕获数量 ({max_requests})，停止监听"
                        )
                        should_stop = True
                except Exception as e:
                    logger.error(f"处理请求时出错: {e}")

        # 监听网络请求
        self._page.on("request", handle_request)

        try:
            logger.info(f"正在访问页面: {url}")
            self._page.goto(
                url,
                wait_until="networkidle" if self.wait_for_network_idle else "load",
                timeout=self.timeout,
            )

            # 等待页面初始加载完成
            logger.info("等待页面初始加载...")
            self._page.wait_for_load_state("domcontentloaded", timeout=self.timeout)

            # 模拟页面滚动，触发可能的懒加载请求
            logger.info("模拟页面滚动以触发更多请求...")
            for i in range(3):
                self._page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                self._page.wait_for_timeout(1000)  # 等待 1 秒
                self._page.evaluate("window.scrollTo(0, 0)")
                self._page.wait_for_timeout(1000)

            # 等待网络空闲，确保所有 API 请求都已发出
            if self.wait_for_network_idle:
                logger.info("等待网络空闲...")
                try:
                    self._page.wait_for_load_state("networkidle", timeout=self.timeout)
                except Exception:
                    logger.warning("等待网络空闲超时，继续处理已捕获的请求")
            else:
                # 等待至少 5 秒，让页面有时间发出请求
                logger.info("等待 5 秒以确保所有请求都已发出...")
                self._page.wait_for_timeout(5000)

            logger.info(f"共捕获到 {len(captured_requests)} 个 API 请求")
        except Exception as e:
            logger.error(f"访问页面时出错: {e}")
            raise
        finally:
            # 不关闭浏览器，以便用户可以继续使用
            pass

        return captured_requests

    def capture_and_save(
        self,
        url: str = "https://quote.eastmoney.com/center/gridlist.html#hs_a_board",
        api_path: str = "/api/qt/clist/get",
        output_file: Optional[str] = None,
        max_requests: int = 10,
    ) -> Dict[str, Any]:
        """采集 API 参数并保存到文件.

        Args:
            url: 要访问的页面 URL
            api_path: 要捕获的 API 路径
            output_file: 输出文件路径（JSON 格式），如果为 None 则打印到控制台
            max_requests: 最多捕获的请求数量

        Returns:
            包含捕获结果的字典
        """
        requests = self.capture_api_params(url, api_path, max_requests)

        result = {
            "source_url": url,
            "api_path": api_path,
            "total_captured": len(requests),
            "requests": requests,
        }

        if output_file:
            from pathlib import Path

            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            logger.info(f"结果已保存到: {output_path}")
        else:
            # 打印到控制台
            print("\n" + "=" * 80)
            print("捕获到的 API 请求参数:")
            print("=" * 80)
            print(json.dumps(result, ensure_ascii=False, indent=2))

        return result

    def close(self):
        """关闭浏览器和 Playwright."""
        try:
            if self._page:
                self._page.close()
            if self._context:
                self._context.close()
            if self._browser:
                self._browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception as e:
            logger.error(f"关闭浏览器时出错: {e}")

    def __enter__(self):
        """上下文管理器入口."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口."""
        self.close()


__all__ = ["EastMoneyAPIParamCapture"]

