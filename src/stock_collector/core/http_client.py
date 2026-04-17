"""HTTP请求客户端，支持代理、随机请求头、Cookies管理和防采集优化."""

from __future__ import annotations

import random
import time
from typing import Dict, List, Optional, Union

import logging
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ..constants import DEFAULT_USER_AGENTS
from ..config import load_config
from ..utils.Logger import get_logger
from ..utils.interval import Interval, sleep_interval

logger = get_logger(__name__, level=logging.INFO)


class HttpClient:
    """
    HTTP请求客户端类.

    功能特点:
    - 支持代理IP轮换
    - 随机User-Agent
    - Cookies自动管理
    - 防采集优化（延迟、重试、频率控制）
    - 请求会话管理

    示例:
        >>> client = HttpClient()
        >>> response = client.get("https://example.com")
        >>> print(response.text)
    """

    def __init__(
        self,
        proxy: Optional[str] = None,
        proxies: Optional[List[str]] = None,
        load_proxies_from_file: bool = False,
        use_random_ua: bool = True,
        delay_range: tuple[float, float] = (1.0, 3.0),
        timeout: Optional[float] = None,
        max_retries: int = 3,
        retry_backoff_factor: float = 0.3,
        enable_cookies: bool = True,
        verify_ssl: bool = True,
        log_cookies: bool = True,
    ):
        """
        初始化HTTP客户端.

        Args:
            proxy: 单个代理IP（格式: ip:port 或 http://ip:port）
            proxies: 代理IP列表，将自动轮换使用
            load_proxies_from_file: 是否从文件加载代理IP（当日文件）
            use_random_ua: 是否使用随机User-Agent
            delay_range: 请求延迟范围（秒），(min, max)
            timeout: 请求超时时间（秒），如果为None则使用配置中的值
            max_retries: 最大重试次数
            retry_backoff_factor: 重试退避因子
            enable_cookies: 是否启用Cookies管理
            verify_ssl: 是否验证SSL证书
            log_cookies: 是否打印Cookies日志（默认False，避免日志过多）
        """
        # 配置
        config = load_config()
        self.timeout = timeout or config.request.timeout
        self.max_retries = max_retries or config.request.retries
        self.delay_range = delay_range
        self.use_random_ua = use_random_ua
        self.enable_cookies = enable_cookies
        self.verify_ssl = verify_ssl
        self.log_cookies = log_cookies

        # 代理管理
        self.proxies_list: List[str] = []
        self._failed_proxies: set[str] = set()  # 记录失败的代理IP
        if proxy:
            self.proxies_list.append(self._normalize_proxy(proxy))
        if proxies:
            self.proxies_list.extend([self._normalize_proxy(p) for p in proxies])
        if load_proxies_from_file:
            # 延迟导入，避免循环导入
            from ..proxies.proxies_list import read_available_proxies
            file_proxies = read_available_proxies()
            if file_proxies:
                self.proxies_list.extend([self._normalize_proxy(p) for p in file_proxies])
                logger.info(f"从当日文件加载了 {len(file_proxies)} 个代理IP")
        self._current_proxy_index = 0
        self._load_proxies_from_file = load_proxies_from_file

        # 创建会话
        self.session = requests.Session()

        # 配置重试策略
        retry_strategy = Retry(
            total=self.max_retries,
            backoff_factor=retry_backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "PUT", "DELETE", "HEAD", "OPTIONS"],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

        # Cookies管理
        if self.enable_cookies:
            self.cookies = requests.cookies.RequestsCookieJar()
        else:
            self.cookies = None

        # 请求统计
        self.request_count = 0
        self.success_count = 0
        self.fail_count = 0

        # 网络重试间隔（使用递增间隔模式）
        # 基础间隔为2秒，递增模式：第1次2秒，第2次4秒，第3次8秒...
        self._retry_interval = Interval(
            base_interval=2.0,
            incremental=True,
            variance=0.5
        )

        logger.debug(
            f"HTTP客户端初始化完成: "
            f"代理数={len(self.proxies_list)}, "
            f"随机UA={use_random_ua}, "
            f"延迟范围={delay_range}, "
            f"超时={self.timeout}秒"
        )

    def _normalize_proxy(self, proxy: str) -> str:
        """
        规范化代理IP格式.

        Args:
            proxy: 代理IP（格式: ip:port 或 http://ip:port）

        Returns:
            规范化后的代理URL
        """
        if not proxy:
            return ""
        if proxy.startswith(("http://", "https://")):
            return proxy
        return f"http://{proxy}"

    def _get_random_headers(self, url: Optional[str] = None) -> Dict[str, str]:
        """
        生成随机请求头（每次调用都会生成新的随机 User-Agent）.

        Args:
            url: 可选的 URL，用于根据域名设置特定的请求头

        Returns:
            包含随机User-Agent和其他常用请求头的字典
        """
        headers = {}

        # 每次调用都随机选择 User-Agent；东方财富请求仅使用较新的 UA 降低被识别风险
        if self.use_random_ua:
            if url and "eastmoney.com" in url:
                # 东方财富：仅从较新浏览器 UA 中随机，避免老旧 UA 触发反爬
                ua_pool = DEFAULT_USER_AGENTS[:8] if len(DEFAULT_USER_AGENTS) >= 8 else DEFAULT_USER_AGENTS
                user_agent = random.choice(ua_pool)
            else:
                user_agent = random.choice(DEFAULT_USER_AGENTS)
            headers["User-Agent"] = user_agent
        else:
            headers["User-Agent"] = DEFAULT_USER_AGENTS[0]

        # 根据 URL 判断是 API 请求还是页面请求（push2 / push2his 均为东方财富 API）
        is_api_request = url and (
            "/api/" in url or url.endswith(".json") or "push2.eastmoney.com" in url or "push2his.eastmoney.com" in url
        )
        
        if is_api_request:
            # API 请求的请求头
            headers.update(
                {
                    "Accept": "application/json, text/plain, */*",  # API 请求使用 application/json
                    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                    "Accept-Encoding": "gzip, deflate, br",
                    "Connection": "keep-alive",  # API 请求可以使用 keep-alive
                    "Cache-Control": "no-cache",
                }
            )
        else:
            # 页面请求的请求头
            headers.update(
                {
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                    "Accept-Encoding": "gzip, deflate, br",
                    "Connection": "keep-alive",
                    "Upgrade-Insecure-Requests": "1",
                    "Sec-Fetch-Dest": "document",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Site": "none",
                    "Cache-Control": "max-age=0",
                }
            )

        return headers

    def _get_proxy(self) -> Optional[Dict[str, str]]:
        """
        获取当前使用的代理（失败的代理已从列表中移除）.

        Returns:
            代理字典，如果没有可用代理则返回None
        """
        if not self.proxies_list:
            # 如果所有代理都已移除，尝试重置失败列表（如果有的话）
            if self._failed_proxies:
                logger.warning("所有代理IP都已移除，无法获取代理")
            return None

        # 检查索引是否有效
        if self._current_proxy_index >= len(self.proxies_list):
            self._current_proxy_index = 0

        proxy_url = self.proxies_list[self._current_proxy_index]
        return {
            "http": proxy_url,
            "https": proxy_url,
        }

    def _get_proxy_by_index(self, proxy_index: int) -> Optional[Dict[str, str]]:
        """
        根据索引获取指定的代理IP.

        Args:
            proxy_index: 代理索引（从0开始）

        Returns:
            代理字典，如果索引无效或没有可用代理则返回None
        """
        if not self.proxies_list:
            logger.warning("代理列表为空，无法获取代理")
            return None
        
        # 检查索引是否有效
        if proxy_index < 0 or proxy_index >= len(self.proxies_list):
            logger.warning(
                f"代理索引 {proxy_index} 无效，可用索引范围: 0-{len(self.proxies_list)-1}"
            )
            return None
        
        proxy_url = self.proxies_list[proxy_index]
        return {
            "http": proxy_url,
            "https": proxy_url,
        }

    def _remove_failed_proxy(self, proxy_url: str) -> None:
        """
        移除失败的代理IP.

        Args:
            proxy_url: 失败的代理URL
        """
        if proxy_url in self.proxies_list:
            self._failed_proxies.add(proxy_url)
            self.proxies_list.remove(proxy_url)
            # 调整索引，避免越界
            if self._current_proxy_index >= len(self.proxies_list):
                self._current_proxy_index = 0
            logger.warning(f"移除不可用代理IP: {proxy_url}，剩余可用代理数: {len(self.proxies_list)}")
    
    def _rotate_proxy(self) -> None:
        """轮换到下一个代理IP（失败的代理已从列表中移除）."""
        if not self.proxies_list:
            logger.warning("没有可用的代理IP")
            return
        
        # 轮换到下一个代理
        self._current_proxy_index = (self._current_proxy_index + 1) % len(self.proxies_list)
        
        logger.debug(
            f"轮换代理IP: {self.proxies_list[self._current_proxy_index]} "
            f"(可用: {len(self.proxies_list)}, 已移除: {len(self._failed_proxies)})"
        )

    def _random_delay(self) -> None:
        """随机延迟，避免请求过快."""
        if self.delay_range:
            delay = random.uniform(self.delay_range[0], self.delay_range[1])
            sleep_interval(delay, variance=0.0)

    def get(
        self,
        url: str,
        params: Optional[Dict] = None,
        headers: Optional[Dict[str, str]] = None,
        use_proxy: bool = True,
        proxy_index: Optional[int] = None,
        **kwargs,
    ) -> requests.Response:
        """
        发送GET请求.

        Args:
            url: 请求URL
            params: URL参数
            headers: 自定义请求头（会与随机请求头合并）
            use_proxy: 是否使用代理
            proxy_index: 指定使用的代理索引（从0开始），如果为None则使用当前代理或自动轮换
            **kwargs: 其他requests.get()参数

        Returns:
            Response对象

        Raises:
            requests.RequestException: 请求失败时抛出
        """
        return self.request(
            "GET", url, params=params, headers=headers, use_proxy=use_proxy, 
            proxy_index=proxy_index, **kwargs
        )

    def post(
        self,
        url: str,
        data: Optional[Union[Dict, str, bytes]] = None,
        json: Optional[Dict] = None,
        headers: Optional[Dict[str, str]] = None,
        use_proxy: bool = True,
        proxy_index: Optional[int] = None,
        **kwargs,
    ) -> requests.Response:
        """
        发送POST请求.

        Args:
            url: 请求URL
            data: 表单数据
            json: JSON数据
            headers: 自定义请求头（会与随机请求头合并）
            use_proxy: 是否使用代理
            proxy_index: 指定使用的代理索引（从0开始），如果为None则使用当前代理或自动轮换
            **kwargs: 其他requests.post()参数

        Returns:
            Response对象

        Raises:
            requests.RequestException: 请求失败时抛出
        """
        return self.request(
            "POST",
            url,
            data=data,
            json=json,
            headers=headers,
            use_proxy=use_proxy,
            proxy_index=proxy_index,
            **kwargs,
        )

    def request(
        self,
        method: str,
        url: str,
        use_proxy: bool = True,
        headers: Optional[Dict[str, str]] = None,
        proxy_index: Optional[int] = None,
        _retry_on_proxy_error: bool = True,
        _connection_aborted_retries_left: int = 2,
        **kwargs,
    ) -> requests.Response:
        """
        发送HTTP请求.

        Args:
            method: HTTP方法（GET, POST, PUT, DELETE等）
            url: 请求URL
            use_proxy: 是否使用代理
            headers: 自定义请求头（会与随机请求头合并）
            proxy_index: 指定使用的代理索引（从0开始），如果为None则使用当前代理或自动轮换
            _retry_on_proxy_error: 内部参数，用于在检测到代理相关错误时重试一次，外部调用无需设置
            _connection_aborted_retries_left: 内部参数，连接被服务器关闭时剩余重试次数（默认2，共3次请求）
            **kwargs: 其他requests.request()参数

        Returns:
            Response对象

        Raises:
            requests.RequestException: 请求失败时抛出
        """
        self.request_count += 1

        # 合并请求头（每次请求都生成新的随机请求头，确保不重复）
        request_headers = self._get_random_headers(url=url)  # 传入 URL 以便生成合适的请求头
        if headers:
            # 复制 headers 避免修改原始对象
            headers = headers.copy() if isinstance(headers, dict) else headers
            request_headers.update(headers)
        
        # 为东方财富等特定域名添加必要的请求头
        if "eastmoney.com" in url:
            # push2 / push2his 均为 API 子域名，使用 API 请求头
            if "push2.eastmoney.com" in url or "push2his.eastmoney.com" in url:
                request_headers.update({
                    "Referer": "https://quote.eastmoney.com/center/gridlist.html",
                    "Origin": "https://quote.eastmoney.com",
                    "Sec-Fetch-Dest": "empty",
                    "Sec-Fetch-Mode": "cors",
                    "Sec-Fetch-Site": "same-site",
                })
            # 如果是页面请求，使用页面请求头
            else:
                request_headers.update({
                    "Referer": "https://quote.eastmoney.com/",
                    "Origin": "https://quote.eastmoney.com",
                })
        
        # 如果之前设置了 Connection: close（连接被关闭时），保持该设置
        # 否则使用默认的 keep-alive
        if "Connection" not in request_headers:
            # 对于 API 请求，优先使用 keep-alive（除非之前被设置为 close）
            request_headers.setdefault("Connection", "keep-alive")

        # 准备请求参数
        request_kwargs = {
            "timeout": kwargs.pop("timeout", self.timeout),
            "headers": request_headers,
            "verify": kwargs.pop("verify", self.verify_ssl),
        }

        # 使用代理
        if use_proxy and self.proxies_list:
            if proxy_index is not None:
                # 使用指定的代理索引
                proxy = self._get_proxy_by_index(proxy_index)
                if proxy:
                    request_kwargs["proxies"] = proxy
                    logger.debug(f"使用指定代理 (索引 {proxy_index}): {proxy['http']}")
            else:
                # 使用原有逻辑（当前代理或自动轮换）
                proxy = self._get_proxy()
                if proxy:
                    request_kwargs["proxies"] = proxy
                    logger.debug(f"使用代理: {proxy['http']}")

        # 使用Cookies
        if self.enable_cookies and self.cookies:
            request_kwargs["cookies"] = self.cookies
            # 打印Cookies信息
            if self.log_cookies:
                cookies_dict = dict(self.cookies) if self.cookies else {}
                logger.info(f"使用Cookies: {len(cookies_dict)} 个, Cookies内容: {cookies_dict}")

        # 合并其他参数
        request_kwargs.update(kwargs)

        # 随机延迟；东方财富且未使用代理时额外延迟，降低单 IP 被限流概率
        self._random_delay()
        if "eastmoney.com" in url and not (use_proxy and self.proxies_list):
            extra = random.uniform(0.5, 1.5)
            sleep_interval(extra, variance=0.0)
            logger.debug(f"东方财富无代理请求，额外延迟 {extra:.2f} 秒")

        try:
            # DEBUG 日志：记录请求头信息（仅对东方财富 API 请求，避免日志过多）
            if logger.level <= 10 and ("push2.eastmoney.com" in url or "push2his.eastmoney.com" in url):  # DEBUG
                ua = request_headers.get("User-Agent", "N/A")
                logger.debug(
                    f"发送{method}请求: {url}, "
                    f"User-Agent={ua[:60]}..., "
                    f"Referer={request_headers.get('Referer', 'N/A')}, "
                    f"Accept={request_headers.get('Accept', 'N/A')[:50]}"
                )
            else:
                logger.debug(f"发送{method}请求: {url}")
            
            response = self.session.request(method, url, **request_kwargs)

            # 更新Cookies
            if self.enable_cookies:
                old_cookies_count = len(self.cookies) if self.cookies else 0
                self.cookies.update(response.cookies)
                if self.log_cookies:
                    new_cookies_count = len(self.cookies) if self.cookies else 0
                    if response.cookies:
                        new_cookies_dict = dict(response.cookies)
                        logger.info(f"更新Cookies: 新增 {len(new_cookies_dict)} 个, 当前总数: {new_cookies_count}, 新增内容: {new_cookies_dict}")
                    elif new_cookies_count != old_cookies_count:
                        cookies_dict = dict(self.cookies) if self.cookies else {}
                        logger.info(f"当前Cookies: {new_cookies_count} 个, Cookies内容: {cookies_dict}")

            # 更新统计
            if response.status_code == 200:
                self.success_count += 1
                logger.debug(f"请求成功: {url}, 状态码: {response.status_code}")
            else:
                self.fail_count += 1
                logger.warning(
                    f"请求返回非200状态码: {url}, 状态码: {response.status_code}"
                )

            # 检查是否需要轮换代理（防采集优化）
            if response.status_code in [403, 429, 503]:
                logger.warning(
                    f"检测到防采集限制: {url}, 状态码: {response.status_code}, 轮换代理"
                )
                self._rotate_proxy()
                # 使用递增间隔延迟，避免继续被限制
                retry_delay = self._retry_interval.get()
                logger.debug(f"防采集限制延迟: {retry_delay:.2f}秒")
                sleep_interval(retry_delay, variance=0.0)

            # 检查是否被重定向到验证页面
            if response.url != url and any(
                keyword in response.url.lower()
                for keyword in ["captcha", "verify", "challenge", "block"]
            ):
                logger.warning(f"检测到验证页面: {response.url}, 轮换代理")
                self._rotate_proxy()
                # 使用递增间隔延迟
                retry_delay = self._retry_interval.get()
                logger.debug(f"验证页面延迟: {retry_delay:.2f}秒")
                sleep_interval(retry_delay, variance=0.0)

            return response

        except requests.RequestException as e:
            self.fail_count += 1
            err_msg = str(e)
            current_proxy = None
            if use_proxy and self.proxies_list:
                # 如果指定了代理索引，使用指定的代理；否则使用当前代理
                if proxy_index is not None and 0 <= proxy_index < len(self.proxies_list):
                    current_proxy = self.proxies_list[proxy_index]
                elif self._current_proxy_index < len(self.proxies_list):
                    current_proxy = self.proxies_list[self._current_proxy_index]

            # 检测代理相关的错误关键字
            proxy_error_keywords = [
                "Remote end closed connection without response",
                "Connection reset by peer",
                "EOF occurred in violation of protocol",
                "ProxyError",
                "Cannot connect to proxy",
                "Connection refused",
                "timeout",
                "timed out",
                "Name or service not known",  # DNS解析失败
                "nodename nor servname provided",  # 代理地址无法解析
                "Connection aborted",  # 连接被中止（服务器主动关闭）
            ]
            
            # 检测服务器主动关闭连接的错误（可能是反爬虫机制）
            is_connection_aborted = (
                "Connection aborted" in err_msg or
                "Remote end closed connection without response" in err_msg
            )
            
            is_proxy_error = any(keyword.lower() in err_msg.lower() for keyword in proxy_error_keywords)

            # 处理服务器主动关闭连接的错误（可能是反爬虫机制）
            if is_connection_aborted:
                retries_left = _connection_aborted_retries_left
                retry_delay = self._retry_interval.get() + random.uniform(5.0, 10.0)

                logger.warning(
                    f"检测到服务器主动关闭连接（可能是反爬虫机制）: {url}, 错误: {err_msg}, "
                    f"等待 {retry_delay:.1f} 秒后重试（剩余重试 {retries_left} 次）"
                )
                sleep_interval(retry_delay, variance=0.0)

                # 禁用连接复用
                if headers is None:
                    headers = {}
                headers = headers.copy()
                headers["Connection"] = "close"

                if use_proxy and self.proxies_list and current_proxy and is_proxy_error:
                    if _retry_on_proxy_error:
                        logger.warning(f"移除失败的代理: {current_proxy}")
                        self._remove_failed_proxy(current_proxy)
                        if self.proxies_list:
                            self._rotate_proxy()
                elif use_proxy and self.proxies_list:
                    logger.debug("轮换代理，避免继续被限制")
                    self._rotate_proxy()

                if retries_left > 0:
                    try:
                        logger.info(f"开始重试请求: {url}")
                        return self.request(
                            method=method,
                            url=url,
                            use_proxy=use_proxy,
                            headers=headers,
                            proxy_index=proxy_index,
                            _retry_on_proxy_error=False,
                            _connection_aborted_retries_left=retries_left - 1,
                            **kwargs,
                        )
                    except requests.RequestException as retry_e:
                        logger.error(f"重试后仍然失败: {retry_e}")
                        raise
                raise
            
            # 统一处理代理错误
            if use_proxy and self.proxies_list and current_proxy and is_proxy_error:
                if _retry_on_proxy_error:
                    # 首次调用：移除失败的代理并用其他代理重试一次
                    logger.warning(
                        f"请求失败（疑似代理问题），移除当前代理并重试: {url}, "
                        f"代理: {current_proxy}, 错误: {err_msg}"
                    )
                    self._remove_failed_proxy(current_proxy)
                    
                    # 如果还有可用代理，使用递增间隔延迟后重试
                    if self.proxies_list:
                        retry_delay = self._retry_interval.get()
                        logger.debug(
                            f"已移除失败代理，{retry_delay:.2f}秒后开始重试请求一次"
                        )
                        sleep_interval(retry_delay, variance=0.0)
                        return self.request(
                            method=method,
                            url=url,
                            use_proxy=use_proxy,
                            headers=headers,
                            proxy_index=proxy_index,
                            _retry_on_proxy_error=False,
                            **kwargs,
                        )
                    else:
                        logger.error("所有代理都已移除，无法继续重试")
                else:
                    # 重试调用：如果是严重错误（超时、连接失败），移除代理；否则只轮换
                    severe_error_keywords = [
                        "timeout", "timed out",
                        "Cannot connect to proxy",
                        "Connection refused",
                        "Name or service not known",
                    ]
                    is_severe_error = any(
                        keyword.lower() in err_msg.lower() 
                        for keyword in severe_error_keywords
                    )
                    
                    if is_severe_error:
                        logger.warning(f"代理严重错误，移除代理: {current_proxy}, 错误: {err_msg}")
                        self._remove_failed_proxy(current_proxy)
                    else:
                        # 临时错误，只轮换不移除（可能只是暂时性问题）
                        self._rotate_proxy()
                        logger.debug("请求失败，已轮换代理")

            # 非代理错误，只轮换代理（不移除）
            elif use_proxy and self.proxies_list:
                self._rotate_proxy()
                logger.debug("请求失败，已轮换代理")

            # 记录错误日志
            proxy_info = f", 代理IP: {current_proxy}" if current_proxy else ", 代理IP: 无代理"
            logger.error(f"请求失败: {url}, 错误: {err_msg}{proxy_info}")

            raise

    def set_proxy(self, proxy: str) -> None:
        """
        设置单个代理IP.

        Args:
            proxy: 代理IP（格式: ip:port 或 http://ip:port）
        """
        normalized = self._normalize_proxy(proxy)
        if normalized:
            self.proxies_list = [normalized]
            self._current_proxy_index = 0
            logger.info(f"设置代理IP: {normalized}")

    def add_proxies(self, proxies: List[str]) -> None:
        """
        添加代理IP列表.

        Args:
            proxies: 代理IP列表
        """
        normalized = [self._normalize_proxy(p) for p in proxies if p]
        self.proxies_list.extend(normalized)
        logger.info(f"添加 {len(normalized)} 个代理IP")

    def reload_proxies_from_file(self) -> int:
        """
        重新从当日代理IP文件加载代理列表.

        如果初始化时设置了 load_proxies_from_file=True，可以调用此方法刷新代理列表。

        Returns:
            加载的代理IP数量
        """
        # 延迟导入，避免循环导入
        from ..proxies.proxies_list import read_available_proxies
        
        file_proxies = read_available_proxies()
        if file_proxies:
            # 清空现有代理列表（保留手动添加的代理，只清空从文件加载的）
            # 如果希望完全替换，可以改为：self.proxies_list.clear()
            # 这里选择追加，避免覆盖手动设置的代理
            normalized = [self._normalize_proxy(p) for p in file_proxies]
            self.proxies_list.extend(normalized)
            logger.info(f"从当日文件重新加载了 {len(normalized)} 个代理IP，当前总代理数: {len(self.proxies_list)}")
            return len(normalized)
        else:
            logger.warning("当日代理IP文件为空或不存在")
            return 0

    def clear_proxies(self) -> None:
        """清空代理IP列表和失败记录."""
        self.proxies_list.clear()
        self._failed_proxies.clear()
        self._current_proxy_index = 0
        logger.info("已清空代理IP列表和失败记录")
    
    def get_failed_proxies(self) -> List[str]:
        """
        获取已失败的代理IP列表.

        Returns:
            已失败的代理IP列表
        """
        return list(self._failed_proxies)
    
    def reset_failed_proxies(self) -> None:
        """重置失败代理记录（将失败的代理重新加入可用列表）."""
        if self._failed_proxies:
            logger.info(f"重置 {len(self._failed_proxies)} 个失败代理，重新加入可用列表")
            self._failed_proxies.clear()
    
    def get_available_proxies(self) -> List[str]:
        """
        获取当前可用的代理IP列表（失败的代理已从列表中移除）.

        Returns:
            可用的代理IP列表（即 self.proxies_list）
        """
        return self.proxies_list.copy()

    def set_cookies(self, cookies: Union[Dict, requests.cookies.RequestsCookieJar]) -> None:
        """
        设置Cookies.

        Args:
            cookies: Cookies字典或RequestsCookieJar对象
        """
        if isinstance(cookies, dict):
            self.cookies.update(cookies)
            if self.log_cookies:
                logger.info(f"设置Cookies: 更新 {len(cookies)} 个, Cookies内容: {cookies}")
        else:
            self.cookies = cookies
            if self.log_cookies:
                cookies_dict = dict(self.cookies) if self.cookies else {}
                logger.info(f"设置Cookies: {len(cookies_dict)} 个, Cookies内容: {cookies_dict}")

    def clear_cookies(self) -> None:
        """清空Cookies."""
        if self.cookies:
            old_cookies = dict(self.cookies) if self.log_cookies else {}
            self.cookies.clear()
            if self.log_cookies:
                logger.info(f"已清空Cookies: 清空了 {len(old_cookies)} 个, 原内容: {old_cookies}")
        else:
            if self.log_cookies:
                logger.info("已清空Cookies: 当前无Cookies")

    def get_cookies(self) -> Dict[str, str]:
        """
        获取当前Cookies.

        Returns:
            Cookies字典
        """
        if self.cookies:
            return dict(self.cookies)
        return {}

    def get_stats(self) -> Dict[str, int]:
        """
        获取请求统计信息.

        Returns:
            统计信息字典
        """
        return {
            "total_requests": self.request_count,
            "success_count": self.success_count,
            "fail_count": self.fail_count,
            "success_rate": (
                (self.success_count / self.request_count * 100)
                if self.request_count > 0
                else 0
            ),
        }

    def reset_stats(self) -> None:
        """重置统计信息."""
        self.request_count = 0
        self.success_count = 0
        self.fail_count = 0
        # 重置重试间隔计数器
        self._retry_interval.reset()
        logger.debug("已重置请求统计和重试间隔")

    def close(self) -> None:
        """关闭会话."""
        self.session.close()
        logger.debug("HTTP客户端会话已关闭")

    def __enter__(self):
        """上下文管理器入口."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口."""
        self.close()


def create_http_client(
    proxy: Optional[str] = None,
    proxies: Optional[List[str]] = None,
    **kwargs,
) -> HttpClient:
    """
    创建HTTP客户端实例的便捷函数.

    Args:
        proxy: 单个代理IP
        proxies: 代理IP列表
        **kwargs: 其他HttpClient初始化参数

    Returns:
        HttpClient实例

    Example:
        >>> client = create_http_client(proxy="192.168.1.1:8080")
        >>> response = client.get("https://example.com")
    """
    return HttpClient(proxy=proxy, proxies=proxies, **kwargs)

