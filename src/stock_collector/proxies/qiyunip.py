#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
齐云代理免费IP采集脚本

从 https://www.qiyunip.com/freeProxy 采集免费代理IP，验证处理逻辑同 proxies_list.py

功能说明:
1. 抓取齐云代理网站的免费代理IP
2. 根据指定的目标URL验证代理IP的有效性
3. 将可用代理IP保存到以当日年月日命名的文件中

使用方法:
    python scripts/collect_qiyunip_proxies.py [选项]

示例:
    # 采集第1页的代理IP
    python scripts/collect_qiyunip_proxies.py --start-page 1 --end-page 1

    # 采集前10页的代理IP（多线程）
    python scripts/collect_qiyunip_proxies.py --start-page 1 --end-page 10 --threads 5

    # 只验证不采集（从文件读取）
    python scripts/collect_qiyunip_proxies.py --verify-only
"""

from __future__ import annotations

import argparse
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

# 使用相对导入（包内模块标准做法）
# 如果相对导入失败（直接运行文件时），使用绝对导入
try:
    from .proxies_list import (
        ProxyCollector,
        check_proxy,
        get_proxy_file_path,
        read_available_proxies,
    )
    from ..utils.Logger import get_logger
except (ImportError, ValueError):
    # 如果相对导入失败（直接运行文件时），使用绝对导入
    import sys
    from pathlib import Path
    project_root = Path(__file__).resolve().parents[3]
    src_path = project_root / "src"
    if str(src_path) not in sys.path:
        sys.path.insert(0, str(src_path))
    from stock_collector.proxies.proxies_list import (
        ProxyCollector,
        check_proxy,
        get_proxy_file_path,
        read_available_proxies,
    )
    from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)

# 齐云代理网站URL模板
QIYUNIP_BASE_URL = "https://www.qiyunip.com/freeProxy"
QIYUNIP_PAGE_URL = "https://www.qiyunip.com/freeProxy?page={page_num}"


def fetch_proxy_list_from_qiyunip(page_num: int = 1) -> List[dict]:
    """从齐云代理网站抓取指定页面的代理IP列表.

    Args:
        page_num: 页码（从1开始）

    Returns:
        代理IP列表（字典格式，包含 ip 和 port 字段）
    """
    if page_num == 1:
        url = QIYUNIP_BASE_URL
    else:
        url = QIYUNIP_PAGE_URL.format(page_num=page_num)

    logger.debug(f"开始抓取代理IP列表: 页码={page_num}, URL={url}")

    try:
        from ..core.http_client import HttpClient
    except ImportError:
        from stock_collector.core.http_client import HttpClient

    try:
        with HttpClient(
            use_random_ua=True,
            delay_range=(1, 2.5),
            timeout=10,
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

        # 解析HTML表格，提取IP和PORT
        # 表格格式: <tr><th>IP</th><th>PORT</th>...</tr>
        # 使用正则表达式匹配表格行
        proxy_list = []
        
        # 匹配表格行中的IP和PORT（使用th标签）
        # 表格结构: <tr><th>IP</th><th>PORT</th>...</tr>
        # 跳过表头行（第一行）
        pattern = r'<tr><th>(\d+\.\d+\.\d+\.\d+)</th><th>(\d+)</th>'
        matches = re.findall(pattern, html, re.IGNORECASE)
        
        for ip, port in matches:
            proxy_list.append({
                'ip': ip.strip(),
                'port': port.strip()
            })

        if proxy_list:
            logger.info(
                f"成功抓取代理IP列表: 页码={page_num}, 数量={len(proxy_list)}"
            )
        else:
            logger.warning(f"未找到代理IP数据: 页码={page_num}")
            
        return proxy_list
    except RuntimeError:
        # 服务器错误，需要终止采集，重新抛出异常
        raise
    except Exception as e:
        logger.error(
            f"抓取代理IP失败 (页码: {page_num}, URL: {url}): {str(e)}"
        )
        return []


def process_page_task(
    collector: ProxyCollector,
    page_num: int,
) -> Tuple[int, int]:
    """处理单个页面的任务（用于线程池）.

    Args:
        collector: 代理收集器实例
        page_num: 页码

    Returns:
        (成功保存的代理数量, 验证的代理数量)
    """
    thread_name = threading.current_thread().name
    logger.debug(f"[{thread_name}] 开始处理页面: 页码={page_num}")

    try:
        proxy_list = fetch_proxy_list_from_qiyunip(page_num)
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
        f"[{thread_name}] URL: {QIYUNIP_PAGE_URL.format(page_num=page_num)}, "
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


def collect_qiyunip_proxies(
    start_page: int = 1,
    end_page: int = 10,
    thread_count: int = 5,
) -> int:
    """抓取指定范围的齐云代理IP.

    Args:
        start_page: 起始页码
        end_page: 结束页码
        thread_count: 线程数量

    Returns:
        成功保存的代理IP总数
    """
    collector = ProxyCollector()
    proxy_file_path = collector.target_file

    logger.info("=" * 60)
    logger.info("开始采集齐云代理免费IP")
    logger.info(f"起始页: {start_page}, 结束页: {end_page}")
    logger.info(f"线程数量: {thread_count}")
    logger.info(f"保存文件: {proxy_file_path}")
    logger.info("=" * 60)

    start_time = datetime.now()
    total_tasks = end_page - start_page + 1

    # 创建任务列表
    tasks = list(range(start_page, end_page + 1))

    saved_proxies = set()
    completed_tasks = 0

    with ThreadPoolExecutor(max_workers=thread_count) as executor:
        # 提交所有任务
        future_to_page = {
            executor.submit(process_page_task, collector, page_num): page_num
            for page_num in tasks
        }

        # 处理完成的任务
        server_error_occurred = False
        for future in as_completed(future_to_page):
            page_num = future_to_page[future]
            try:
                saved_count, verified_count = future.result()
                completed_tasks += 1
                logger.info(
                    f"任务完成 [{completed_tasks}/{total_tasks}]: "
                    f"页面 {page_num}, 保存 {saved_count} 个代理"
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
                logger.error(f"处理页面 {page_num} 时发生异常: {e}")
                completed_tasks += 1
        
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

    # 读取保存的代理（去重）
    saved_proxies = set(read_available_proxies(proxy_file_path))

    end_time = datetime.now()
    total_seconds = (end_time - start_time).total_seconds()
    time_diff = format_time_diff(start_time, end_time)
    stats = collector.get_stats()

    logger.info("=" * 60)
    logger.info("采集完成")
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


def format_time_diff(start: datetime, end: datetime) -> str:
    """计算并格式化时间差.

    Args:
        start: 开始时间
        end: 结束时间

    Returns:
        时间差字符串 (HH:MM:SS)
    """
    seconds = int((end - start).total_seconds())
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def verify_existing_proxies() -> int:
    """验证现有文件中的代理IP.

    Returns:
        成功验证的代理IP数量
    """
    proxy_file_path = get_proxy_file_path()
    logger.info(f"开始验证现有代理IP文件: {proxy_file_path}")

    existing_proxies = read_available_proxies(proxy_file_path)
    if not existing_proxies:
        logger.warning("文件中没有代理IP")
        return 0

    logger.info(f"找到 {len(existing_proxies)} 个代理IP，开始验证...")

    collector = ProxyCollector()
    verified_count = 0
    invalid_count = 0

    # 清空文件，重新写入有效的代理
    with proxy_file_path.open("w", encoding="utf-8") as f:
        pass

    for proxy in existing_proxies:
        if check_proxy(proxy):
            if collector.save_proxy(proxy):
                verified_count += 1
                logger.info(f"代理IP验证成功: {proxy}")
            else:
                invalid_count += 1
        else:
            invalid_count += 1
            logger.debug(f"代理IP验证失败: {proxy}")

    logger.info(
        f"验证完成: 总数={len(existing_proxies)}, "
        f"有效={verified_count}, 无效={invalid_count}"
    )

    return verified_count


def main():
    """主函数."""
    parser = argparse.ArgumentParser(
        description="齐云代理免费IP采集脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--start-page",
        type=int,
        default=1,
        help="起始页码(默认: 1)",
    )

    parser.add_argument(
        "--end-page",
        type=int,
        default=10,
        help="结束页码(默认: 10)",
    )

    parser.add_argument(
        "--threads",
        type=int,
        default=5,
        help="线程数量(默认: 5)",
    )

    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="只验证现有代理IP，不采集新代理",
    )

    args = parser.parse_args()

    if args.verify_only:
        verify_existing_proxies()
    else:
        if args.start_page > args.end_page:
            logger.error("起始页码不能大于结束页码")
            return

        collect_qiyunip_proxies(
            start_page=args.start_page,
            end_page=args.end_page,
            thread_count=args.threads,
        )


# 如果作为脚本运行（不推荐，应该使用scripts目录中的脚本）
if __name__ == "__main__":
    main()

