#!/usr/bin/env python3
"""代理IP采集脚本."""

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

from stock_collector.proxies.proxies_list import multi_thread_collect_proxies

if __name__ == "__main__":
    # 多线程采集代理IP（默认10个线程）
    multi_thread_collect_proxies(thread_count=5)

