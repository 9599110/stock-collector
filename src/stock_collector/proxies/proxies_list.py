"""代理IP爬取和验证工具.

功能说明:
1. 抓取快代理网站的代理IP
2. 根据指定的目标URL验证代理IP的有效性
3. 将可用代理IP保存到以当日年月日命名的文件中

重构改进:
- 使用 ThreadPoolExecutor 管理线程池
- 使用线程安全的集合跟踪已处理的代理，避免重复验证
- 封装 ProxyCollector 类统一管理状态
- 改进文件读写锁机制（使用 RLock）
- 统一函数命名规范（删除所有旧函数名）

主要接口:
- ProxyCollector: 代理收集器类，统一管理状态
- check_proxy(): 检查代理IP是否可用
- fetch_proxy_list_from_page(): 从快代理网站抓取代理列表
- collect_and_verify_proxies(): 抓取并验证单个页面的代理
- collect_proxies(): 抓取指定范围的代理
- multi_thread_collect_proxies(): 多线程抓取代理（推荐）
- read_available_proxies(): 从文件读取可用代理
- write_proxy_to_file(): 将代理写入文件
"""

from __future__ import annotations

import json
import logging
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

# 尝试使用相对导入（优先，IDE友好）
# 使用相对导入（包内模块标准做法）
from ..utils.Logger import get_logger
from ..utils.interval import sleep_interval

logger = get_logger(__name__, level=logging.INFO)

# HttpClient 延迟导入，避免循环导入

# 获取项目根目录（从 src/stock_collector/proxies/ 到项目根目录需要向上3级）
PROJECT_ROOT = Path(__file__).resolve().parents[3]
# 代理IP文件存储目录
PROXY_DIR = PROJECT_ROOT / "data" / "proxies"
# 确保目录存在
PROXY_DIR.mkdir(parents=True, exist_ok=True)

# 目标URL用于验证代理
TARGET_URL = "https://quote.eastmoney.com"

# 文件读写锁
_file_lock = threading.RLock()  # 使用可重入锁，支持嵌套调用

# 快代理网站URL模板
_KUAIDAILI_BASE_URL = "https://www.kuaidaili.com/free"
_KUAIDAILI_PATTERN = r"fpsList = (.*?);"


class ProxyCollector:
    """代理IP收集器类，统一管理代理收集和验证状态."""

    def __init__(self, target_file: Optional[Path] = None):
        """初始化代理收集器.
        
        Args:
            target_file: 目标文件路径，如果为None则使用当日文件
        """
        self.target_file = target_file or get_proxy_file_path()
        # 线程安全的集合，跟踪已处理的代理（避免重复验证）
        self._processed_proxies: Set[str] = set()
        self._processed_lock = threading.Lock()
        # 统计信息
        self._stats = {
            "total_fetched": 0,
            "total_verified": 0,
            "total_saved": 0,
            "total_failed": 0,
        }
        self._stats_lock = threading.Lock()

    def add_processed_proxy(self, proxy: str) -> bool:
        """添加已处理的代理（线程安全）.
        
        Args:
            proxy: 代理IP地址
            
        Returns:
            True 如果代理是新代理（未处理过），False 如果已处理过
        """
        with self._processed_lock:
            if proxy in self._processed_proxies:
                return False
            self._processed_proxies.add(proxy)
            return True

    def update_stats(self, fetched: int = 0, verified: int = 0, saved: int = 0, failed: int = 0):
        """更新统计信息（线程安全）.
        
        Args:
            fetched: 抓取的代理数量
            verified: 验证的代理数量
            saved: 保存的代理数量
            failed: 失败的代理数量
        """
        with self._stats_lock:
            self._stats["total_fetched"] += fetched
            self._stats["total_verified"] += verified
            self._stats["total_saved"] += saved
            self._stats["total_failed"] += failed

    def get_stats(self) -> Dict[str, int]:
        """获取统计信息（线程安全）.
        
        Returns:
            统计信息字典
        """
        with self._stats_lock:
            return self._stats.copy()

    def save_proxy(self, proxy: str) -> bool:
        """保存代理IP到文件（线程安全）.
        
        Args:
            proxy: 代理IP地址
            
        Returns:
            True 如果保存成功，False 如果失败
        """
        try:
            with _file_lock:
                with self.target_file.open("a", encoding="utf-8") as f:
                    f.write(proxy)
                    f.write("\n")
            logger.debug(f"代理IP已写入文件: {proxy} -> {self.target_file}")
            return True
        except Exception as e:
            logger.error(f"写入代理IP到文件失败: {proxy}, 文件: {self.target_file}, 错误: {e}")
            return False


def get_proxy_file_path() -> Path:
    """获取当日代理IP文件路径（格式：YYYYMMDD-ip.txt）.

    Returns:
        文件路径对象
    """
    date_str = datetime.now().strftime("%Y%m%d")
    return PROXY_DIR / f"{date_str}-ip.txt"


def write_proxy_to_file(file_path: Path, proxy: str) -> None:
    """将代理IP写入文件（线程安全）.

    Args:
        file_path: 文件路径
        proxy: 代理IP地址（格式: ip:port）
    """
    try:
        with _file_lock:
            with file_path.open("a", encoding="utf-8") as f:
                f.write(proxy)
                f.write("\n")
        logger.debug(f"代理IP已写入文件: {proxy} -> {file_path}")
    except Exception as e:
        logger.error(f"写入代理IP到文件失败: {proxy}, 文件: {file_path}, 错误: {e}")
        raise


def read_available_proxies(file_path: Optional[Path] = None) -> List[str]:
    """从文件中读取可用的代理IP列表（线程安全）.

    Args:
        file_path: 文件路径，如果为 None 则使用当日文件

    Returns:
        代理IP列表
    """
    if file_path is None:
        file_path = get_proxy_file_path()

    if not file_path.exists():
        logger.debug(f"代理IP文件不存在: {file_path}")
        return []

    proxies = []
    try:
        with _file_lock:  # 读取时也加锁，保证一致性
            with file_path.open("r", encoding="utf-8") as f:
                for line in f:
                    proxy = line.strip()
                    if proxy:
                        proxies.append(proxy)
        logger.info(f"从文件读取到 {len(proxies)} 个代理IP: {file_path}")
    except Exception as e:
        logger.error(f"读取文件失败: {file_path}, 错误: {e}")
    return proxies


def format_time_diff(start: datetime, end: datetime) -> str:
    """计算并格式化时间差.

    Args:
        start: 开始时间
        end: 结束时间

    Returns:
        时间差字符串 (HH:MM:SS)
    """
    seconds = (end - start).seconds
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def get_random_headers() -> Dict[str, str]:
    """生成随机请求头.

    Returns:
        包含随机User-Agent的请求头字典
    """
    try:
        from ..core.http_client import HttpClient
    except ImportError:
        from stock_collector.core.http_client import HttpClient

    with HttpClient(use_random_ua=True, delay_range=(0, 0)) as temp_client:
        return temp_client._get_random_headers()


def check_proxy(proxy: str, timeout: int = 10) -> bool:
    """检查代理IP是否可用.

    Args:
        proxy: 代理IP地址（格式: ip:port）
        timeout: 请求超时时间（秒）

    Returns:
        True 如果代理可用，False 如果不可用
    """
    try:
        from ..core.http_client import HttpClient
    except ImportError:
        from stock_collector.core.http_client import HttpClient

    try:
        logger.debug(f"检查代理IP: {proxy}")
        with HttpClient(
            proxy=proxy,
            delay_range=(0, 0),
            timeout=timeout,
            max_retries=1,
            enable_cookies=False,
        ) as client:
            response = client.get(TARGET_URL, use_proxy=True)

        if response.status_code == 200:
            logger.info(f"代理IP验证成功: {proxy}")
            return True
        else:
            logger.debug(f"代理IP验证失败: {proxy}, 状态码: {response.status_code}")
            return False
    except Exception as e:
        logger.debug(f"代理IP验证异常: {proxy}, 错误: {str(e)}")
        return False


def fetch_proxy_list_from_page(page_num: int, proxy_type: str = "intr") -> List[dict]:
    """从快代理网站抓取指定页面的代理IP列表.

    Args:
        page_num: 页码
        proxy_type: 代理类型
            - "intr": 国内普通代理
            - "inha": 国内高匿代理
            - "dps": 国内透明代理

    Returns:
        代理IP列表（字典格式，包含 ip 和 port 字段）
    """
    url = f"{_KUAIDAILI_BASE_URL}/{proxy_type}/{page_num}"

    logger.debug(f"开始抓取代理IP列表: 页码={page_num}, 类型={proxy_type}, URL={url}")

    try:
        from ..core.http_client import HttpClient
    except ImportError:
        from stock_collector.core.http_client import HttpClient

    try:
        with HttpClient(
            use_random_ua=True,
            delay_range=(3, 2.5),
            timeout=5,
            max_retries=2,
            enable_cookies=False,
        ) as client:
            response = client.get(url, use_proxy=False)

        response.raise_for_status()
        html = response.text
        
        # 检查响应内容中是否包含服务器错误提示
        error_keywords = ["Server Error: Unknown", "拒绝", "Forbidden", "Access Denied", "403", "401"]
        for keyword in error_keywords:
            if keyword.lower() in html.lower():
                error_msg = f"采集源返回错误提示: {keyword}，页码: {page_num}"
                logger.error(error_msg)
                raise RuntimeError(error_msg)

        matches = re.search(_KUAIDAILI_PATTERN, html, re.DOTALL)
        if matches:
            result = matches.group(1)
            proxy_list = json.loads(result)
            logger.debug(
                f"成功抓取代理IP列表: 页码={page_num}, 类型={proxy_type}, 数量={len(proxy_list)}"
            )
            return proxy_list
        else:
            logger.warning(f"未找到代理IP数据: 页码={page_num}, 类型={proxy_type}")
            return []
    except RuntimeError:
        # 服务器错误，需要终止采集，重新抛出异常
        raise
    except Exception as e:
        logger.error(
            f"抓取代理IP失败 (页码: {page_num}, 类型: {proxy_type}, URL: {url}): {str(e)}"
        )
        return []


def process_page_task(
    collector: ProxyCollector,
    page_num: int,
    proxy_type: str = "intr",
) -> Tuple[int, int]:
    """处理单个页面的任务（用于线程池）.

    Args:
        collector: 代理收集器实例
        page_num: 页码
        proxy_type: 代理类型

    Returns:
        (成功保存的代理数量, 验证的代理数量)
    """
    thread_name = threading.current_thread().name
    logger.debug(f"[{thread_name}] 开始处理页面: 页码={page_num}, 类型={proxy_type}")

    try:
        proxy_list = fetch_proxy_list_from_page(page_num, proxy_type)
    except RuntimeError as e:
        # 采集源错误，需要终止采集，重新抛出异常
        logger.error(f"[{thread_name}] {str(e)}")
        raise
    except Exception as e:
        # 其他错误，记录日志但继续
        logger.error(f"[{thread_name}] 页面 {page_num} 获取代理IP列表失败: {e}")
        collector.update_stats(fetched=0, verified=0, saved=0, failed=0)
        return (0, 0)
    
    if not proxy_list:
        logger.warning(f"[{thread_name}] 页面 {page_num} 未获取到代理IP列表")
        collector.update_stats(fetched=0, verified=0, saved=0, failed=0)
        return (0, 0)

    logger.info(
        f"[{thread_name}] URL: {_KUAIDAILI_BASE_URL}/{proxy_type}/{page_num}, "
        f"获取到 {len(proxy_list)} 个代理IP, 开始验证..."
    )

    saved_count = 0
    verified_count = 0
    start_time = datetime.now()

    for proxy_data in proxy_list:
        proxy = f"{proxy_data['ip']}:{proxy_data['port']}"

        # 检查是否已处理过（避免重复验证）
        if not collector.add_processed_proxy(proxy):
            logger.debug(f"[{thread_name}] 代理IP已处理过，跳过: {proxy}")
            continue

        verified_count += 1
        if check_proxy(proxy):
            if collector.save_proxy(proxy):
                saved_count += 1
                logger.info(f"[{thread_name}] 成功保存可用代理IP: {proxy}")
            else:
                logger.warning(f"[{thread_name}] 保存代理IP失败: {proxy}")
        else:
            logger.debug(f"[{thread_name}] 代理IP验证失败: {proxy}")

    end_time = datetime.now()
    elapsed = (end_time - start_time).total_seconds()
    success_rate = (saved_count / len(proxy_list) * 100) if proxy_list else 0

    logger.info(
        f"[{thread_name}] 页面 {page_num} 处理完成: "
        f"总数={len(proxy_list)}, 验证={verified_count}, "
        f"可用={saved_count}, 成功率={success_rate:.2f}%, "
        f"耗时={elapsed:.2f}秒"
    )

    collector.update_stats(
        fetched=len(proxy_list),
        verified=verified_count,
        saved=saved_count,
        failed=len(proxy_list) - verified_count,
    )

    return (saved_count, verified_count)


def collect_and_verify_proxies(page_num: int, proxy_type: str = "intr") -> int:
    """从指定页面抓取并验证代理IP，保存可用的代理（兼容旧接口）.

    Args:
        page_num: 页码
        proxy_type: 代理类型

    Returns:
        成功保存的代理IP数量
    """
    collector = ProxyCollector()
    saved_count, _ = process_page_task(collector, page_num, proxy_type)
    return saved_count


def collect_proxies(
    start_page: int = 1,
    end_page: int = 100,
    process_old: bool = True,
    proxy_type: str = "intr",
) -> int:
    """抓取指定范围的代理IP（兼容旧接口）.

    Args:
        start_page: 起始页码
        end_page: 结束页码
        process_old: 是否处理旧的代理IP文件（默认True）
        proxy_type: 代理类型

    Returns:
        成功保存的代理IP总数
    """
    collector = ProxyCollector()

    # 如果是主线程且需要处理旧文件，则先处理旧文件
    if process_old and threading.current_thread().name == "MainThread":
        old_proxies_count = process_old_proxy_files()
        if old_proxies_count > 0:
            logger.info(f"从旧文件中恢复并验证了 {old_proxies_count} 个可用代理IP")

    thread_name = threading.current_thread().name
    logger.info(
        f"线程 {thread_name} 开始抓取代理IP: "
        f"起始页={start_page}, 结束页={end_page}, 总页数={end_page - start_page + 1}"
    )

    total_saved = 0
    total_pages = end_page - start_page + 1
    processed_pages = 0

    for page_num in range(start_page, end_page + 1):
        try:
            saved_count, _ = process_page_task(collector, page_num, proxy_type)
            total_saved += saved_count
            processed_pages += 1
        except RuntimeError as e:
            # 采集源错误，终止继续采集
            logger.error(f"采集源错误，终止继续采集: {e}")
            logger.error("=" * 60)
            logger.error("采集已终止：采集源返回错误提示")
            logger.error("=" * 60)
            break
        except Exception as e:
            # 其他错误，记录日志但继续
            logger.error(f"处理页面 {page_num} 时发生异常: {e}")
            processed_pages += 1

        # 每处理10页记录一次进度
        if processed_pages % 10 == 0:
            progress = (processed_pages / total_pages * 100) if total_pages > 0 else 0
            logger.info(
                f"线程 {thread_name} 进度: "
                f"已处理 {processed_pages}/{total_pages} 页 ({progress:.1f}%), "
                f"已保存 {total_saved} 个可用代理"
            )

        # 避免请求过快
        sleep_interval(random.uniform(0.5, 2.0), variance=0.0)

    logger.info(
        f"线程 {thread_name} 完成: "
        f"处理页数={processed_pages}, 保存代理数={total_saved}"
    )

    return total_saved


def find_old_proxy_files() -> List[Path]:
    """查找所有旧的代理IP文件（排除当日文件）.

    Returns:
        旧文件路径列表
    """
    current_file = get_proxy_file_path()
    old_files = []

    try:
        pattern = "*-ip.txt"
        for file_path in PROXY_DIR.glob(pattern):
            if file_path != current_file and file_path.is_file():
                old_files.append(file_path)

        old_files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        logger.info(f"找到 {len(old_files)} 个旧的代理IP文件")
    except Exception as e:
        logger.error(f"查找旧代理IP文件失败: {e}")

    return old_files


def verify_and_save_old_proxies(old_files: List[Path], target_file: Path) -> int:
    """验证旧文件中的代理IP并保存到目标文件.

    Args:
        old_files: 旧文件路径列表
        target_file: 目标文件路径（当日文件）

    Returns:
        成功保存的可用代理IP数量
    """
    if not old_files:
        return 0

    logger.info("=" * 60)
    logger.info("开始验证旧文件中的代理IP")
    logger.info(f"旧文件数量: {len(old_files)}")
    logger.info(f"目标文件: {target_file}")
    logger.info("=" * 60)

    collector = ProxyCollector(target_file)
    all_proxies = set()

    # 读取所有旧文件中的IP（去重）
    for old_file in old_files:
        try:
            proxies = read_available_proxies(old_file)
            all_proxies.update(proxies)
            logger.debug(f"从文件 {old_file.name} 读取到 {len(proxies)} 个代理IP")
        except Exception as e:
            logger.warning(f"读取旧文件失败: {old_file}, 错误: {e}")

    if not all_proxies:
        logger.info("旧文件中没有找到代理IP")
        return 0

    logger.info(f"从旧文件中读取到 {len(all_proxies)} 个唯一代理IP，开始验证...")

    # 验证每个代理IP（验证时使用不同代理IP，不需要间隔）
    verified_count = 0
    saved_count = 0
    for proxy in all_proxies:
        # 检查是否已处理过
        if not collector.add_processed_proxy(proxy):
            continue

        verified_count += 1
        if check_proxy(proxy):
            if collector.save_proxy(proxy):
                saved_count += 1
                logger.info(
                    f"[{verified_count}/{len(all_proxies)}] 旧代理IP验证成功并保存: {proxy}"
                )
            else:
                logger.warning(f"[{verified_count}/{len(all_proxies)}] 保存代理IP失败: {proxy}")
        else:
            logger.debug(f"[{verified_count}/{len(all_proxies)}] 旧代理IP验证失败: {proxy}")

    logger.info("=" * 60)
    logger.info(
        f"旧代理IP验证完成: 总数={len(all_proxies)}, 验证={verified_count}, "
        f"可用={saved_count}, 成功率={saved_count/len(all_proxies)*100:.2f}%"
    )
    logger.info("=" * 60)

    return saved_count


def delete_old_proxy_files(old_files: List[Path]) -> int:
    """删除旧的代理IP文件.

    Args:
        old_files: 旧文件路径列表

    Returns:
        成功删除的文件数量
    """
    if not old_files:
        return 0

    deleted_count = 0
    logger.info(f"开始删除 {len(old_files)} 个旧的代理IP文件...")

    for old_file in old_files:
        try:
            old_file.unlink()
            deleted_count += 1
            logger.info(f"已删除旧文件: {old_file.name}")
        except Exception as e:
            logger.error(f"删除旧文件失败: {old_file}, 错误: {e}")

    logger.info(f"删除完成: 成功删除 {deleted_count}/{len(old_files)} 个文件")
    return deleted_count


def process_old_proxy_files() -> int:
    """处理旧的代理IP文件：验证可用IP并保存到当日文件，然后删除旧文件.

    Returns:
        成功保存的可用代理IP数量
    """
    current_file = get_proxy_file_path()
    old_files = find_old_proxy_files()

    if not old_files:
        logger.info("没有找到旧的代理IP文件")
        return 0

    # 验证并保存可用IP
    saved_count = verify_and_save_old_proxies(old_files, current_file)

    # 删除旧文件
    delete_old_proxy_files(old_files)

    return saved_count


def multi_thread_collect_proxies(
    thread_count: int = 10,
    start_page: int = 7300,
    end_page: int = 1,
    proxy_type: str = "intr",
    process_old: bool = True,
) -> int:
    """多线程抓取代理IP（重构版本，使用线程池和队列）.

    Args:
        thread_count: 线程数量
        start_page: 起始页码
        end_page: 结束页码
        proxy_type: 代理类型
        process_old: 是否处理旧的代理IP文件

    Returns:
        成功保存的代理IP总数
    """
    start_time = datetime.now()
    proxy_file_path = get_proxy_file_path()

    logger.info("=" * 60)
    logger.info("开始多线程爬取代理IP（重构版本）")
    logger.info(f"启动时间: {start_time}")
    logger.info(f"线程数量: {thread_count}")
    logger.info(f"页面范围: {start_page} -> {end_page}")
    logger.info(f"代理类型: {proxy_type}")
    logger.info(f"代理IP保存路径: {proxy_file_path}")
    logger.info(f"目标URL: {TARGET_URL}")
    logger.info("=" * 60)

    # 创建代理收集器
    collector = ProxyCollector(proxy_file_path)

    # 处理旧的代理IP文件
    if process_old:
        old_proxies_count = process_old_proxy_files()
        if old_proxies_count > 0:
            logger.info(f"从旧文件中恢复并验证了 {old_proxies_count} 个可用代理IP")

    # 创建所有任务
    tasks = []
    for page_num in range(start_page, end_page - 1, -1):
        tasks.append((page_num, proxy_type))

    total_tasks = len(tasks)
    logger.info(f"创建了 {total_tasks} 个任务")

    # 使用线程池执行任务
    completed_tasks = 0
    with ThreadPoolExecutor(max_workers=thread_count) as executor:
        # 提交所有任务
        future_to_page = {
            executor.submit(process_page_task, collector, page_num, proxy_type): page_num
            for page_num, proxy_type in tasks
        }

        # 等待所有任务完成并收集结果
        server_error_occurred = False
        for future in as_completed(future_to_page):
            page_num = future_to_page[future]
            try:
                saved_count, verified_count = future.result()
                completed_tasks += 1
                logger.debug(
                    f"任务完成: 页面={page_num}, 保存={saved_count}, "
                    f"验证={verified_count}, 进度={completed_tasks}/{total_tasks}"
                )
            except RuntimeError as e:
                # 采集源错误，需要终止所有任务
                server_error_occurred = True
                logger.error(f"采集源错误，终止继续采集: 页面={page_num}, 错误: {e}")
                # 取消所有未完成的任务
                for f in future_to_page:
                    if not f.done():
                        f.cancel()
                break
            except Exception as e:
                logger.error(f"任务失败: 页面={page_num}, 错误: {e}", exc_info=True)
        
        # 如果发生服务器错误，提前终止
        if server_error_occurred:
            logger.error("=" * 60)
            logger.error("采集已终止：采集源返回错误提示")
            logger.error("=" * 60)
            # 等待已取消的任务完成
            for f in future_to_page:
                try:
                    f.result(timeout=1)
                except:
                    pass
            # 提前返回，不再继续统计
            return len(read_available_proxies(proxy_file_path))

    # 统计结果
    end_time = datetime.now()
    time_diff = format_time_diff(start_time, end_time)
    total_seconds = (end_time - start_time).total_seconds()
    stats = collector.get_stats()
    saved_proxies = read_available_proxies(proxy_file_path)

    logger.info("=" * 60)
    logger.info("多线程爬取完成")
    logger.info(f"结束时间: {end_time}")
    logger.info(f"总耗时: {time_diff} ({total_seconds:.2f} 秒)")
    logger.info(f"线程数量: {thread_count}")
    logger.info(f"完成任务数: {completed_tasks}/{total_tasks}")
    logger.info(f"统计信息:")
    logger.info(f"  - 抓取总数: {stats['total_fetched']}")
    logger.info(f"  - 验证总数: {stats['total_verified']}")
    logger.info(f"  - 保存总数: {stats['total_saved']}")
    logger.info(f"  - 失败总数: {stats['total_failed']}")
    logger.info(f"成功保存代理IP数量: {len(saved_proxies)}")
    logger.info(
        f"平均速度: {len(saved_proxies) / total_seconds:.2f} 个/秒"
        if total_seconds > 0
        else "平均速度: N/A"
    )
    logger.info(f"文件路径: {proxy_file_path}")
    logger.info("=" * 60)

    return len(saved_proxies)


# 便捷函数：提供不同代理类型的加载接口
def load_proxy_list(page_num: int, proxy_type: str = "intr") -> List[dict]:
    """从快代理网站加载代理IP列表（不验证）.

    Args:
        page_num: 页码
        proxy_type: 代理类型 ("intr"/"inha"/"dps")

    Returns:
        代理IP列表（字典格式）
    """
    return fetch_proxy_list_from_page(page_num, proxy_type)


def load_inha_proxy_list(page_num: int) -> List[dict]:
    """从快代理网站加载国内高匿代理IP列表.

    Args:
        page_num: 页码

    Returns:
        代理IP列表（字典格式）
    """
    return fetch_proxy_list_from_page(page_num, "inha")


def load_dps_proxy_list(page_num: int) -> List[dict]:
    """从快代理网站加载国内透明代理IP列表.

    Args:
        page_num: 页码

    Returns:
        代理IP列表（字典格式）
    """
    return fetch_proxy_list_from_page(page_num, "dps")


# 主程序入口
if __name__ == "__main__":
    # 多线程爬取（默认10个线程）
    multi_thread_collect_proxies(thread_count=3)
