#!/usr/bin/env python3
"""创建MySQL数据库的脚本.

如果数据库不存在，则创建数据库。
"""

from __future__ import annotations

import sys
from pathlib import Path

# 添加项目根目录到路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


from stock_collector.core.mysql_db import MySQLDB
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def main():
    """主函数：创建数据库."""
    try:
        logger.info("开始创建MySQL数据库...")
        
        # 创建MySQLDB实例（会自动从配置读取数据库信息）
        db = MySQLDB()
        
        # 创建数据库
        success = db.create_database()
        
        if success:
            logger.info(f"数据库 {db.mysql_config.database} 创建成功或已存在")
            return 0
        else:
            logger.error("数据库创建失败")
            return 1
            
    except Exception as e:
        logger.error(f"创建数据库时发生异常: {str(e)}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())

