#!/usr/bin/env python3
"""向后兼容脚本：代理IP采集.

此脚本已迁移到 scripts/collect/proxies.py
为了保持向后兼容，此脚本会重定向到新位置。
"""

import sys
from pathlib import Path

# 导入新位置的脚本
new_script = Path(__file__).parent / "collect" / "proxies.py"
if new_script.exists():
    # 执行新脚本
    exec(open(new_script).read())
else:
    print(f"错误: 找不到新脚本 {new_script}")
    sys.exit(1)
