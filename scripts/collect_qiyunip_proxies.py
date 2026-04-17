#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
齐云代理免费IP采集脚本（命令行入口）

从 https://www.qiyunip.com/freeProxy 采集免费代理IP，验证处理逻辑同 proxies_list.py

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

import sys
from pathlib import Path

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

# 导入并运行主函数
from stock_collector.proxies.qiyunip import main

if __name__ == "__main__":
    main()
