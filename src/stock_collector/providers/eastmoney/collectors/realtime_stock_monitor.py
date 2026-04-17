"""东方财富实时股票列表监控器.

访问页面并实时监控股票列表变化，将更新写入临时文件。
"""

from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ....utils.Logger import get_logger

logger = get_logger(__name__)


class RealtimeStockMonitor:
    """东方财富实时股票列表监控器.

    访问页面，设置排序为涨速，实时监控股票列表变化并写入临时文件。
    """

    def __init__(
        self,
        headless: bool = False,
        timeout: int = 30000,
        output_file: Optional[str] = None,
        sort_by_speed: bool = True,
    ):
        """初始化监控器.

        Args:
            headless: 是否使用无头模式（不显示浏览器窗口）
            timeout: 页面加载超时时间（毫秒）
            output_file: 输出文件路径，如果为 None 则使用临时文件
            sort_by_speed: 是否按涨速排序（默认 True）
        """
        self.headless = headless
        self.timeout = timeout
        self.sort_by_speed = sort_by_speed
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._is_running = False
        self._update_count = 0

        # 设置输出文件
        if output_file:
            self.output_file = Path(output_file)
            self.output_file.parent.mkdir(parents=True, exist_ok=True)
        else:
            # 使用临时文件
            temp_dir = Path(tempfile.gettempdir()) / "stock_collector"
            temp_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.output_file = temp_dir / f"realtime_stock_{timestamp}.json"

        logger.info(f"输出文件: {self.output_file}")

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

    def _extract_stock_data_from_response(self, response) -> Optional[List[Dict[str, Any]]]:
        """从 API 响应中提取股票数据.

        Args:
            response: Playwright Response 对象

        Returns:
            股票数据列表，如果解析失败则返回 None
        """
        try:
            # 获取响应文本（同步方法）
            response_text = response.text()
            
            if not response_text:
                logger.warning("响应文本为空")
                return None
            
            # 处理 JSONP 格式（如果有回调函数）
            # 例如: jQuery1234567890_1234567890({...})
            if "(" in response_text and response_text.strip().endswith(")"):
                # 可能是 JSONP，尝试提取 JSON 部分
                start_idx = response_text.find("(")
                end_idx = response_text.rfind(")")
                if start_idx >= 0 and end_idx > start_idx:
                    json_part = response_text[start_idx + 1 : end_idx]
                    # 检查是否是有效的 JSON 开始
                    json_part = json_part.strip()
                    if json_part.startswith("{") or json_part.startswith("["):
                        response_text = json_part

            # 解析 JSON
            try:
                data = json.loads(response_text)
            except json.JSONDecodeError:
                # 如果直接解析失败，尝试再次处理 JSONP
                if response_text.startswith("jQuery") or response_text.startswith("callback"):
                    start_idx = response_text.find("{")
                    end_idx = response_text.rfind("}") + 1
                    if start_idx >= 0 and end_idx > start_idx:
                        response_text = response_text[start_idx:end_idx]
                        data = json.loads(response_text)
                    else:
                        raise
                else:
                    raise
            
            # 提取股票列表
            if isinstance(data, dict) and "data" in data:
                data_section = data.get("data", {})
                if isinstance(data_section, dict) and "diff" in data_section:
                    stock_list = data_section.get("diff", [])
                    if isinstance(stock_list, list) and stock_list:
                        logger.debug(f"提取到 {len(stock_list)} 条股票数据")
                        return stock_list

            logger.warning(f"响应数据格式不符合预期，data 类型: {type(data)}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"JSON 解析失败: {e}, 响应文本前100字符: {response_text[:100] if 'response_text' in locals() else 'N/A'}")
            return None
        except Exception as e:
            logger.error(f"提取股票数据时出错: {e}")
            return None

    def _write_stock_data(self, stock_data: List[Dict[str, Any]], request_url: str):
        """将股票数据写入文件.

        Args:
            stock_data: 股票数据列表
            request_url: 请求 URL（用于记录）
        """
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            
            # 解析请求 URL 获取参数信息
            parsed = urlparse(request_url)
            params = parse_qs(parsed.query, keep_blank_values=True)
            params_dict = {
                k: v[0] if len(v) == 1 else v for k, v in params.items()
            }

            # 构建记录
            record = {
                "timestamp": timestamp,
                "update_count": self._update_count,
                "request_url": request_url,
                "request_params": params_dict,
                "stock_count": len(stock_data),
                "stocks": stock_data,
            }

            # 读取现有数据（如果文件存在）
            existing_data = []
            if self.output_file.exists():
                try:
                    with open(self.output_file, "r", encoding="utf-8") as f:
                        existing_data = json.load(f)
                    if not isinstance(existing_data, list):
                        existing_data = []
                except (json.JSONDecodeError, IOError) as e:
                    logger.warning(f"读取现有文件失败，将创建新文件: {e}")
                    existing_data = []

            # 追加新记录
            existing_data.append(record)

            # 写入文件
            with open(self.output_file, "w", encoding="utf-8") as f:
                json.dump(existing_data, f, ensure_ascii=False, indent=2)

            self._update_count += 1
            logger.info(
                f"第 {self._update_count} 次更新: 写入 {len(stock_data)} 条股票数据到 {self.output_file}"
            )

        except Exception as e:
            logger.error(f"写入文件时出错: {e}")

    def _setup_sort_by_speed(self):
        """设置页面按涨速排序."""
        try:
            # 等待页面加载完成
            logger.info("等待页面加载完成...")
            self._page.wait_for_load_state("domcontentloaded", timeout=self.timeout)
            self._page.wait_for_timeout(3000)  # 额外等待 3 秒，确保表格渲染完成

            logger.info("尝试设置按涨速排序...")

            # 方法1: 通过 JavaScript 查找并点击涨速列头
            try:
                # 尝试多种选择器查找涨速列
                selectors = [
                    "text=涨速",
                    "th:has-text('涨速')",
                    ".header:has-text('涨速')",
                    "[title*='涨速']",
                ]

                clicked = False
                for selector in selectors:
                    try:
                        element = self._page.locator(selector).first
                        if element.count() > 0:
                            element.scroll_into_view_if_needed()
                            self._page.wait_for_timeout(500)
                            element.click()
                            logger.info(f"已点击涨速列头进行排序 (选择器: {selector})")
                            self._page.wait_for_timeout(2000)  # 等待排序完成
                            clicked = True
                            break
                    except Exception:
                        continue

                if not clicked:
                    # 方法2: 通过 JavaScript 直接查找并点击
                    logger.info("尝试通过 JavaScript 设置排序...")
                    result = self._page.evaluate(
                        """
                        () => {
                            // 查找所有表头元素
                            const selectors = ['th', '.header', '[role="columnheader"]', '.table-header'];
                            for (let sel of selectors) {
                                const headers = document.querySelectorAll(sel);
                                for (let header of headers) {
                                    const text = header.textContent || header.innerText || '';
                                    if (text.includes('涨速')) {
                                        header.click();
                                        return true;
                                    }
                                }
                            }
                            return false;
                        }
                        """
                    )
                    if result:
                        logger.info("已通过 JavaScript 点击涨速列头")
                        self._page.wait_for_timeout(2000)
                    else:
                        logger.warning("未找到涨速列头，将使用页面默认排序")

            except Exception as e:
                logger.warning(f"设置涨速排序失败: {e}，将使用默认排序")

        except Exception as e:
            logger.warning(f"设置排序时出错: {e}")

    def start_monitoring(
        self,
        url: str = "https://quote.eastmoney.com/center/gridlist.html#hs_a_board",
        api_path: str = "/api/qt/clist/get",
        duration: Optional[int] = None,
    ):
        """开始监控股票列表变化.

        Args:
            url: 要访问的页面 URL
            api_path: 要监控的 API 路径（部分匹配）
            duration: 监控持续时间（秒），如果为 None 则持续监控直到手动停止
        """
        self._init_browser()
        self._is_running = True
        self._update_count = 0

        captured_responses: set = set()  # 用于去重

        def handle_response(response):
            """处理网络响应."""
            if not self._is_running:
                return

            request_url = response.url
            if api_path in request_url:
                # 只处理成功的响应
                if response.status != 200:
                    logger.debug(f"跳过非200响应: {response.status} - {request_url}")
                    return

                # 使用 URL 和部分参数作为唯一标识，避免重复处理相同请求
                # 解析 URL 参数，使用关键参数构建唯一标识
                try:
                    parsed = urlparse(request_url)
                    params = parse_qs(parsed.query, keep_blank_values=True)
                    # 使用 pn (页码) 和 pz (每页大小) 以及时间戳参数构建唯一标识
                    pn = params.get("pn", ["0"])[0]
                    pz = params.get("pz", ["0"])[0]
                    timestamp = params.get("_", ["0"])[0]
                    response_id = f"{parsed.path}_{pn}_{pz}_{timestamp}"
                except Exception:
                    # 如果解析失败，使用完整 URL
                    response_id = request_url
                
                if response_id in captured_responses:
                    logger.debug(f"跳过已处理的响应: {response_id}")
                    return  # 已处理过，跳过

                try:
                    stock_data = self._extract_stock_data_from_response(response)
                    if stock_data:
                        captured_responses.add(response_id)
                        self._write_stock_data(stock_data, request_url)
                except Exception as e:
                    logger.error(f"处理响应时出错: {e}")

        # 监听网络响应
        self._page.on("response", handle_response)

        try:
            logger.info(f"正在访问页面: {url}")
            self._page.goto(url, wait_until="networkidle", timeout=self.timeout)

            # 设置按涨速排序
            if self.sort_by_speed:
                self._setup_sort_by_speed()

            logger.info(f"开始监控股票列表变化，数据将写入: {self.output_file}")
            logger.info("按 Ctrl+C 停止监控")

            # 持续监控
            if duration:
                import time

                end_time = time.time() + duration
                while self._is_running and time.time() < end_time:
                    self._page.wait_for_timeout(1000)  # 等待 1 秒
            else:
                # 无限期监控，直到手动停止
                try:
                    while self._is_running:
                        self._page.wait_for_timeout(1000)
                except KeyboardInterrupt:
                    logger.info("收到停止信号，正在停止监控...")
                    self.stop_monitoring()

        except Exception as e:
            logger.error(f"监控过程中出错: {e}")
            raise
        finally:
            logger.info(f"监控结束，共更新 {self._update_count} 次，数据保存在: {self.output_file}")

    def stop_monitoring(self):
        """停止监控."""
        self._is_running = False
        logger.info("已停止监控")

    def close(self):
        """关闭浏览器和 Playwright."""
        self.stop_monitoring()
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


__all__ = ["RealtimeStockMonitor"]

