#!/usr/bin/env python3
"""修改 today_market_overview 表结构，扩大涨跌幅字段的精度.

将 f24, f25, f37, f38, f39, f40 字段从 DECIMAL(10,4) 改为 DECIMAL(15,4)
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
    """主函数：修改表结构."""
    try:
        logger.info("开始修改 today_market_overview 表结构...")
        
        db = MySQLDB()
        
        # 需要修改的字段列表
        fields_to_alter = ["f24", "f25", "f37", "f38", "f39", "f40"]
        
        with db.get_connection() as conn:
            with conn.cursor() as cursor:
                for field in fields_to_alter:
                    try:
                        # 修改字段类型
                        sql = f"ALTER TABLE today_market_overview MODIFY COLUMN {field} DECIMAL(15,4)"
                        cursor.execute(sql)
                        conn.commit()
                        logger.info(f"字段 {field} 修改成功: DECIMAL(10,4) -> DECIMAL(15,4)")
                    except Exception as e:
                        logger.error(f"修改字段 {field} 失败: {str(e)}")
                        conn.rollback()
        
        logger.info("表结构修改完成")
        db.close()
        return 0
        
    except Exception as e:
        logger.error(f"修改表结构时发生异常: {str(e)}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())

