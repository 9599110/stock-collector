"""脚本工具模块.

提供脚本运行时的通用工具函数，包括路径设置、导入辅助等。
"""

from __future__ import annotations

import sys
from pathlib import Path


def setup_project_path() -> Path:
    """
    设置项目路径，确保可以正确导入项目模块.
    
    此函数应该在脚本的开头调用，用于设置sys.path。
    注意：在包内模块中不应该使用此函数，应该使用相对导入。
    
    Returns:
        Path: 项目根目录路径
    """
    # 获取当前文件的路径
    current_file = Path(__file__).resolve()
    
    # 计算项目根目录（从 src/stock_collector/utils/script_utils.py 向上3级）
    project_root = current_file.parents[3]
    src_path = project_root / "src"
    
    # 添加到sys.path（如果不存在）
    if str(src_path) not in sys.path:
        sys.path.insert(0, str(src_path))
    
    return project_root


def get_project_root() -> Path:
    """
    获取项目根目录路径.
    
    Returns:
        Path: 项目根目录路径
    """
    current_file = Path(__file__).resolve()
    return current_file.parents[3]


def get_src_path() -> Path:
    """
    获取src目录路径.
    
    Returns:
        Path: src目录路径
    """
    return get_project_root() / "src"


__all__ = [
    "setup_project_path",
    "get_project_root",
    "get_src_path",
]

