#!/usr/bin/env python3
"""修改 market_overview 表结构，扩大市盈率字段的精度.

将 pe9 和 pe 字段从 DECIMAL(10,4) 改为 DECIMAL(15,4)，以支持更大的市盈率值。
这样可以避免写入 NULL，保留实际数据。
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
        logger.info("开始修改 market_overview 表结构，扩大 pe9 和 pe 字段范围...")
        
        db = MySQLDB()
        
        # 需要修改的字段列表（数据库字段名）
        fields_to_alter = [
            {"name": "pe9", "old_type": "DECIMAL(10,4)", "new_type": "DECIMAL(15,4)", "description": "市盈率TTM"},
            {"name": "pe", "old_type": "DECIMAL(10,4)", "new_type": "DECIMAL(15,4)", "description": "市盈率静"},
        ]
        
        with db.get_connection() as conn:
            with conn.cursor() as cursor:
                for field_info in fields_to_alter:
                    field_name = field_info["name"]
                    new_type = field_info["new_type"]
                    description = field_info["description"]
                    
                    try:
                        # 检查字段是否存在
                        check_sql = """
                            SELECT COLUMN_TYPE 
                            FROM INFORMATION_SCHEMA.COLUMNS 
                            WHERE TABLE_SCHEMA = DATABASE() 
                            AND TABLE_NAME = 'market_overview' 
                            AND COLUMN_NAME = %s
                        """
                        cursor.execute(check_sql, (field_name,))
                        result = cursor.fetchone()
                        
                        if not result:
                            logger.warning(f"字段 {field_name} 不存在，跳过")
                            continue
                        
                        # MySQLDB 使用 DictCursor，返回的是字典
                        # 获取 COLUMN_TYPE 字段的值
                        current_type = result.get("COLUMN_TYPE", "")
                        if not current_type:
                            # 如果字典方式获取失败，尝试获取第一个值（兼容性处理）
                            current_type = list(result.values())[0] if result else ""
                        logger.info(f"字段 {field_name} ({description}) 当前类型: {current_type}")
                        
                        # 如果已经是目标类型，跳过
                        if current_type.upper().replace(" ", "") == new_type.upper().replace(" ", ""):
                            logger.info(f"字段 {field_name} 已经是目标类型 {new_type}，跳过")
                            continue
                        
                        # 修改字段类型
                        sql = f"ALTER TABLE market_overview MODIFY COLUMN {field_name} {new_type}"
                        logger.info(f"执行 SQL: {sql}")
                        cursor.execute(sql)
                        conn.commit()
                        logger.info(f"✓ 字段 {field_name} ({description}) 修改成功: {current_type} -> {new_type}")
                    except Exception as e:
                        logger.error(f"✗ 修改字段 {field_name} 失败: {str(e)}", exc_info=True)
                        conn.rollback()
        
        logger.info("=" * 80)
        logger.info("表结构修改完成")
        logger.info("=" * 80)
        logger.info("修改说明:")
        logger.info("  - pe9 (市盈率TTM): DECIMAL(10,4) -> DECIMAL(15,4)")
        logger.info("  - pe (市盈率静): DECIMAL(10,4) -> DECIMAL(15,4)")
        logger.info("")
        logger.info("现在可以存储更大的市盈率值，避免写入 NULL")
        db.close()
        return 0
        
    except Exception as e:
        logger.error(f"修改表结构时发生异常: {str(e)}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())

