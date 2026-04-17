#!/usr/bin/env python3
from __future__ import annotations

import argparse

from stock_collector.utils.script_utils import setup_project_path

setup_project_path()

from stock_collector.proxies import check_proxy, get_proxy_file_path, write_proxy_to_file  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="检查单个代理是否可用（东方财富目标站）")
    parser.add_argument("--proxy", required=True, help="代理地址，格式 ip:port 或 http://ip:port")
    parser.add_argument(
        "--write",
        action="store_true",
        help="验证成功后写入当日代理文件（供 load_proxies_from_file 使用）",
    )
    args = parser.parse_args()

    ok = check_proxy(args.proxy)
    if not ok:
        raise SystemExit(1)

    if args.write:
        proxy_file = get_proxy_file_path()
        write_proxy_to_file(proxy_file, args.proxy.replace("http://", "").replace("https://", ""))


if __name__ == "__main__":
    main()

