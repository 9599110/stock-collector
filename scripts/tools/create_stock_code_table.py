#!/usr/bin/env python3
"""
创建 stock_code 表脚本.

此脚本用于创建 stock_code 表，如果表已存在则跳过。

表结构：
- code: varchar(6) NOT NULL - 代码
- name: varchar(20) DEFAULT NULL - 名称
- jys: char(2) NOT NULL - 所属交易所
- PRIMARY KEY (code, jys) - 联合主键

使用方式：
python scripts/tools/create_stock_code_table.py
"""

from __future__ import annotations

import sys

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

# 核心模块
from stock_collector.core.mysql_db import MySQLDB
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def create_stock_code_table(mysql_db: MySQLDB, force: bool = False) -> bool:
    """
    创建 stock_code 表.
    
    Args:
        mysql_db: MySQLDB 实例
        force: 如果表已存在，是否删除后重新创建（默认False）
        
    Returns:
        是否成功
    """
    try:
        # 检查表是否已存在
        if mysql_db.table_exists("stock_code"):
            if force:
                logger.info("stock_code 表已存在，正在删除...")
                mysql_db.drop_table("stock_code", if_exists=True)
                logger.info("stock_code 表已删除")
            else:
                logger.info("stock_code 表已存在，跳过创建")
                return True
        
        # 创建 stock_code 表
        logger.info("正在创建 stock_code 表...")
        create_table_sql = """
            CREATE TABLE IF NOT EXISTS `stock_code` (
              `code` varchar(6) NOT NULL COMMENT '代码',
              `name` varchar(20) DEFAULT NULL COMMENT '名称',
              `jys` char(2) NOT NULL COMMENT '所属交易所',
              PRIMARY KEY (`code`,`jys`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8 COMMENT='股票代码、名称、交易所'
        """
        
        mysql_db.execute(create_table_sql)
        logger.info("✅ stock_code 表创建成功")
        
        # 验证表结构
        if mysql_db.table_exists("stock_code"):
            count = mysql_db.count("stock_code")
            logger.info(f"表验证成功: stock_code 表已存在，当前记录数: {count}")
            return True
        else:
            logger.error("❌ 表创建失败：表不存在")
            return False
            
    except Exception as e:
        logger.error(f"创建 stock_code 表失败: {str(e)}", exc_info=True)
        return False


def main():
    """主函数."""
    import argparse
    
    parser = argparse.ArgumentParser(description="创建 stock_code 表")
    parser.add_argument(
        "--force",
        action="store_true",
        help="如果表已存在，删除后重新创建",
    )
    
    args = parser.parse_args()
    
    # 初始化数据库连接
    mysql_db = MySQLDB()
    
    try:
        success = create_stock_code_table(mysql_db, force=args.force)
        
        if success:
            logger.info("操作完成")
            sys.exit(0)
        else:
            logger.error("操作失败")
            sys.exit(1)
    
    finally:
        mysql_db.close()


if __name__ == "__main__":
    main()

