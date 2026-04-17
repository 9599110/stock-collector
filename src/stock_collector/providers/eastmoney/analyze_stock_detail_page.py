"""分析东方财富股票详情页面的数据请求地址.

本脚本用于分析 https://quote.eastmoney.com/sz002905.html 等股票详情页面，
捕获页面加载过程中的所有网络请求，特别是数据 API 请求和 JS 文件。
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from urllib.parse import parse_qs, urlparse

from ...utils.Logger import get_logger

logger = get_logger(__name__)

# 数据 API 的关键词（用于识别数据请求）
DATA_API_KEYWORDS = [
    "/api/",
    "/qt/",
    "/datacenter/",
    "/data/",
    "get?",
    "post?",
    ".json",
    ".jsonp",
]

# JS 文件的关键词
JS_KEYWORDS = [
    ".js",
    "javascript",
    "script",
]

# 静态资源（通常不是数据请求）
STATIC_RESOURCE_PATTERNS = [
    r"\.(css|png|jpg|jpeg|gif|svg|ico|woff|woff2|ttf|eot)$",
    r"/static/",
    r"/assets/",
    r"/images/",
]


class StockDetailPageAnalyzer:
    """股票详情页面分析器.

    使用 Playwright 打开页面并捕获所有网络请求，特别关注数据 API 请求。
    """

    def __init__(
        self,
        headless: bool = True,
        timeout: int = 120000,  # 默认增加到120秒
        wait_for_network_idle: bool = False,  # 默认改为False，避免超时
    ):
        """初始化分析器.

        Args:
            headless: 是否使用无头模式（不显示浏览器窗口）
            timeout: 页面加载超时时间（毫秒），默认120秒
            wait_for_network_idle: 是否等待网络空闲，默认False（避免超时）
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

    def _is_static_resource(self, url: str) -> bool:
        """判断是否为静态资源."""
        for pattern in STATIC_RESOURCE_PATTERNS:
            if re.search(pattern, url, re.IGNORECASE):
                return True
        return False

    def _is_data_api(self, url: str) -> bool:
        """判断是否为数据 API 请求."""
        url_lower = url.lower()
        for keyword in DATA_API_KEYWORDS:
            if keyword in url_lower:
                return True
        return False

    def _is_js_file(self, url: str) -> bool:
        """判断是否为 JS 文件."""
        url_lower = url.lower()
        for keyword in JS_KEYWORDS:
            if keyword in url_lower:
                return True
        return False

    def analyze_page(
        self,
        url: str,
        wait_time: int = 10000,
        strict_mode: bool = False,
    ) -> Dict[str, Any]:
        """分析页面并捕获所有网络请求.

        Args:
            url: 要分析的页面 URL
            wait_time: 等待时间（毫秒），用于捕获延迟加载的请求
            strict_mode: 严格模式，如果为True，页面加载失败会抛出异常；如果为False，即使失败也返回已捕获的请求

        Returns:
            包含分析结果的字典:
            - all_requests: 所有请求列表
            - data_apis: 数据 API 请求列表
            - js_files: JS 文件列表
            - other_requests: 其他请求列表
            - summary: 统计摘要
        """
        self._init_browser()

        all_requests: List[Dict[str, Any]] = []
        data_apis: List[Dict[str, Any]] = []
        js_files: List[Dict[str, Any]] = []
        other_requests: List[Dict[str, Any]] = []

        def handle_request(request):
            """处理网络请求."""
            try:
                request_url = request.url
                method = request.method
                headers = dict(request.headers)

                # 跳过静态资源
                if self._is_static_resource(request_url):
                    return

                # 解析 URL
                parsed = urlparse(request_url)
                params = parse_qs(parsed.query, keep_blank_values=True)
                params_dict = {
                    k: v[0] if len(v) == 1 else v for k, v in params.items()
                }

                request_info = {
                    "url": request_url,
                    "method": method,
                    "domain": parsed.netloc,
                    "path": parsed.path,
                    "params": params_dict,
                    "headers": headers,
                }

                # 获取 POST 数据
                if method == "POST" and request.post_data:
                    try:
                        request_info["post_data"] = json.loads(request.post_data)
                    except (json.JSONDecodeError, TypeError):
                        request_info["post_data"] = request.post_data

                all_requests.append(request_info)

                # 分类请求
                if self._is_data_api(request_url):
                    data_apis.append(request_info)
                    logger.info(f"发现数据 API: {method} {parsed.path}")
                elif self._is_js_file(request_url):
                    js_files.append(request_info)
                    logger.debug(f"发现 JS 文件: {parsed.path}")
                else:
                    other_requests.append(request_info)

            except Exception as e:
                logger.error(f"处理请求时出错: {e}")

        def handle_response(response):
            """处理响应，获取响应内容类型."""
            try:
                request = response.request
                content_type = response.headers.get("content-type", "")
                
                # 更新对应的请求信息
                for req_info in all_requests:
                    if req_info["url"] == request.url:
                        req_info["content_type"] = content_type
                        req_info["status"] = response.status
                        break
            except Exception as e:
                logger.debug(f"处理响应时出错: {e}")

        # 监听网络请求和响应
        self._page.on("request", handle_request)
        self._page.on("response", handle_response)

        try:
            logger.info(f"正在访问页面: {url}")
            
            # 使用更宽松的等待条件，避免超时
            # 先尝试 "load"，如果成功再尝试 "networkidle"
            try:
                self._page.goto(
                    url,
                    wait_until="load",  # 使用 load 而不是 networkidle，更宽松
                    timeout=self.timeout,
                )
                logger.info("页面基本加载完成")
            except Exception as e:
                logger.warning(f"页面加载超时，但继续处理已捕获的请求: {e}")
                # 即使超时，也尝试等待一下，可能已经加载了部分内容
                try:
                    self._page.wait_for_load_state("domcontentloaded", timeout=5000)
                except Exception:
                    pass

            # 等待页面初始加载完成（使用更短的超时时间）
            try:
                logger.info("等待页面 DOM 加载...")
                self._page.wait_for_load_state("domcontentloaded", timeout=10000)
            except Exception:
                logger.warning("等待 DOM 加载超时，继续处理")

            # 模拟页面交互，触发可能的懒加载请求
            logger.info("模拟页面交互以触发更多请求...")
            
            try:
                # 滚动页面
                for i in range(3):
                    try:
                        self._page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        self._page.wait_for_timeout(2000)
                        self._page.evaluate("window.scrollTo(0, 0)")
                        self._page.wait_for_timeout(1000)
                    except Exception as e:
                        logger.debug(f"滚动页面时出错: {e}")
                        break
            except Exception as e:
                logger.warning(f"模拟页面交互时出错: {e}")

            # 等待额外时间，捕获延迟加载的请求
            if wait_time > 0:
                logger.info(f"等待 {wait_time/1000} 秒以捕获延迟加载的请求...")
                try:
                    self._page.wait_for_timeout(wait_time)
                except Exception as e:
                    logger.warning(f"等待时出错: {e}")

            # 尝试等待网络空闲（使用更短的超时时间，失败也不影响）
            if self.wait_for_network_idle:
                logger.info("尝试等待网络空闲（可选步骤）...")
                try:
                    # 使用较短的超时时间，避免长时间等待
                    network_idle_timeout = min(30000, self.timeout // 2)  # 最多30秒
                    self._page.wait_for_load_state("networkidle", timeout=network_idle_timeout)
                    logger.info("网络已空闲")
                except Exception:
                    logger.warning("等待网络空闲超时，继续处理已捕获的请求（这是正常的）")

            logger.info(
                f"捕获完成: 总计 {len(all_requests)} 个请求, "
                f"数据 API {len(data_apis)} 个, JS 文件 {len(js_files)} 个"
            )

        except Exception as e:
            # 即使出错，也返回已捕获的请求（除非是严格模式）
            if strict_mode:
                logger.error(f"页面访问失败（严格模式）: {e}")
                raise
            else:
                logger.warning(f"页面访问过程中出现错误: {e}")
                logger.info(f"但已捕获 {len(all_requests)} 个请求，将继续处理")
                # 不抛出异常，继续处理已捕获的数据

        # 统计摘要
        domain_stats = defaultdict(int)
        api_paths = defaultdict(int)
        for req in data_apis:
            domain_stats[req["domain"]] += 1
            api_paths[req["path"]] += 1

        summary = {
            "total_requests": len(all_requests),
            "data_api_count": len(data_apis),
            "js_file_count": len(js_files),
            "other_count": len(other_requests),
            "domains": dict(domain_stats),
            "api_paths": dict(api_paths),
        }

        return {
            "all_requests": all_requests,
            "data_apis": data_apis,
            "js_files": js_files,
            "other_requests": other_requests,
            "summary": summary,
        }

    def analyze_and_save(
        self,
        url: str,
        output_file: Optional[str] = None,
        wait_time: int = 10000,
        strict_mode: bool = False,
    ) -> Dict[str, Any]:
        """分析页面并保存结果到文件.

        Args:
            url: 要分析的页面 URL
            output_file: 输出文件路径（JSON 格式），如果为 None 则打印到控制台
            wait_time: 等待时间（毫秒）
            strict_mode: 严格模式，如果为True，页面加载失败会抛出异常

        Returns:
            包含分析结果的字典
        """
        result = self.analyze_page(url, wait_time=wait_time, strict_mode=strict_mode)

        # 构建输出结果
        output = {
            "source_url": url,
            "summary": result["summary"],
            "data_apis": result["data_apis"],
            "js_files": result["js_files"],
            "other_requests": result["other_requests"][:50],  # 只保存前50个其他请求
        }

        if output_file:
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(output, f, ensure_ascii=False, indent=2)
            logger.info(f"结果已保存到: {output_path}")
        else:
            # 打印摘要到控制台
            self._print_summary(output)

        return output

    def _print_summary(self, result: Dict[str, Any]):
        """打印分析结果摘要."""
        print("\n" + "=" * 80)
        print("股票详情页面分析结果")
        print("=" * 80)
        print(f"\n源页面: {result['source_url']}")
        
        summary = result["summary"]
        print(f"\n📊 统计摘要:")
        print(f"  总请求数: {summary['total_requests']}")
        print(f"  数据 API: {summary['data_api_count']}")
        print(f"  JS 文件: {summary['js_file_count']}")
        print(f"  其他请求: {summary['other_count']}")
        
        if summary["domains"]:
            print(f"\n🌐 数据 API 域名分布:")
            for domain, count in sorted(
                summary["domains"].items(), key=lambda x: x[1], reverse=True
            ):
                print(f"  {domain}: {count} 个请求")
        
        if summary["api_paths"]:
            print(f"\n📡 数据 API 路径:")
            for path, count in sorted(
                summary["api_paths"].items(), key=lambda x: x[1], reverse=True
            ):
                print(f"  {path}: {count} 次")
        
        print(f"\n🔗 数据 API 请求详情 ({len(result['data_apis'])} 个):")
        print("-" * 80)
        for i, api in enumerate(result["data_apis"], 1):
            print(f"\n{i}. {api['method']} {api['url']}")
            if api.get("params"):
                print(f"   参数: {json.dumps(api['params'], ensure_ascii=False)}")
            if api.get("post_data"):
                print(f"   POST 数据: {json.dumps(api['post_data'], ensure_ascii=False)}")
        
        print(f"\n📜 JS 文件列表 ({len(result['js_files'])} 个):")
        print("-" * 80)
        for i, js in enumerate(result["js_files"], 1):
            print(f"{i}. {js['url']}")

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


def main():
    """主函数 - 分析股票详情页面."""
    url = "https://quote.eastmoney.com/sz002905.html"
    
    with StockDetailPageAnalyzer(headless=False, timeout=60000) as analyzer:
        result = analyzer.analyze_and_save(
            url=url,
            output_file=None,  # 打印到控制台
            wait_time=10000,  # 等待10秒
        )
        
        # 也可以保存到文件
        # result = analyzer.analyze_and_save(
        #     url=url,
        #     output_file="stock_detail_analysis.json",
        #     wait_time=10000,
        # )


if __name__ == "__main__":
    main()

