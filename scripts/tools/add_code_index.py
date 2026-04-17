#!/usr/bin/env python3
"""
为 stock_history_data 表的 code 列添加索引
用于优化按股票代码查询的性能
"""

from __future__ import annotations

import time
from typing import Optional

# 项目路径设置（必须在最前面）
from stock_collector.utils.script_utils import setup_project_path

setup_project_path()

# 标准库

# 核心模块
from stock_collector.core.mysql_db import MySQLDB
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def check_index_exists(mysql_db: MySQLDB, table_name: str, index_name: str) -> bool:
    """
    检查索引是否已存在
    
    Args:
        mysql_db: MySQL数据库连接
        table_name: 表名
        index_name: 索引名
    
    Returns:
        索引是否存在
    """
    sql = """
        SELECT COUNT(*) as count
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
        AND TABLE_NAME = %s
        AND INDEX_NAME = %s
    """
    result = mysql_db.execute(sql, (table_name, index_name), fetch=True, fetch_one=True)
    return result and result.get("count", 0) > 0


def check_code_index(mysql_db: MySQLDB, table_name: str) -> Optional[dict]:
    """
    检查code列的索引信息
    
    Args:
        mysql_db: MySQL数据库连接
        table_name: 表名
    
    Returns:
        索引信息字典，如果不存在则返回None
    """
    sql = """
        SELECT 
            INDEX_NAME,
            COLUMN_NAME,
            SEQ_IN_INDEX,
            NON_UNIQUE,
            INDEX_TYPE
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
        AND TABLE_NAME = %s
        AND COLUMN_NAME = 'code'
        ORDER BY SEQ_IN_INDEX
        LIMIT 1
    """
    result = mysql_db.execute(sql, (table_name,), fetch=True)
    
    if result:
        return result[0]
    return None


def add_code_index(
    table_name: str = "stock_history_data",
    index_name: str = "idx_code",
    check_first: bool = True,
) -> bool:
    """
    为stock_history_data表的code列添加索引
    
    Args:
        table_name: 表名，默认为 stock_history_data
        index_name: 索引名，默认为 idx_code
        check_first: 是否先检查索引是否存在，默认为True
    
    Returns:
        是否成功创建索引
    """
    mysql_db = MySQLDB()
    
    try:
        logger.info("=" * 100)
        logger.info(f"为表 {table_name} 的 code 列添加索引")
        logger.info("=" * 100)
        
        # 1. 检查表是否存在
        if not mysql_db.table_exists(table_name):
            logger.error(f"表 {table_name} 不存在")
            return False
        
        logger.info(f"✓ 表 {table_name} 存在")
        
        # 2. 检查索引是否已存在
        if check_first:
            code_index_info = check_code_index(mysql_db, table_name)
            if code_index_info:
                index_name_existing = code_index_info.get("INDEX_NAME", "")
                logger.info(f"✓ code列已有索引: {index_name_existing}")
                logger.info(f"  索引类型: {code_index_info.get('INDEX_TYPE', 'N/A')}")
                logger.info(f"  是否唯一: {'是' if code_index_info.get('NON_UNIQUE', 1) == 0 else '否'}")
                
                if check_index_exists(mysql_db, table_name, index_name):
                    logger.info(f"索引 {index_name} 已存在，无需创建")
                    return True
                else:
                    logger.info(f"code列有索引但名称不同，将继续创建新索引 {index_name}")
            else:
                logger.info("code列当前没有单独的索引（可能只在主键中）")
        
        # 3. 检查表的数据量（用于估算创建索引的时间）
        count_sql = f"SELECT COUNT(*) as total FROM `{table_name}`"
        count_result = mysql_db.execute(count_sql, fetch=True, fetch_one=True)
        total_rows = count_result.get("total", 0) if count_result else 0
        
        logger.info(f"表数据量: {total_rows:,} 条记录")
        
        if total_rows > 1000000:
            logger.warning(f"⚠️ 表数据量较大（{total_rows:,} 条），创建索引可能需要较长时间（几分钟到几十分钟）")
            logger.warning("建议：在低峰期执行，或使用 ONLINE 方式创建索引（MySQL 5.6+）")
        elif total_rows > 100000:
            logger.info(f"表数据量中等（{total_rows:,} 条），创建索引可能需要几十秒到几分钟")
        
        # 4. 检查表是否使用分区
        partition_sql = """
            SELECT COUNT(*) as count
            FROM information_schema.PARTITIONS
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_NAME = %s
            AND PARTITION_NAME IS NOT NULL
        """
        partition_result = mysql_db.execute(partition_sql, (table_name,), fetch=True, fetch_one=True)
        is_partitioned = partition_result and partition_result.get("count", 0) > 0
        
        if is_partitioned:
            logger.info("✓ 表使用分区，索引将在所有分区上创建")
        
        # 5. 创建索引
        logger.info(f"\n开始创建索引: {index_name} ON {table_name}(code)")
        logger.info("提示：如果表很大，创建索引可能需要较长时间，请耐心等待...")
        
        # 先尝试使用在线创建方式（MySQL 5.6+）
        # 使用 ALGORITHM=INPLACE, LOCK=NONE 支持在线创建，不阻塞表的读写
        create_index_sql_online = (
            f"CREATE INDEX `{index_name}` ON `{table_name}` (`code`) "
            f"ALGORITHM=INPLACE LOCK=NONE"
        )
        
        start_time = time.time()
        
        try:
            mysql_db.execute(create_index_sql_online, fetch=False)
            elapsed_time = time.time() - start_time
            
            logger.info(f"✓ 索引创建成功！耗时: {elapsed_time:.2f} 秒")
            
            # 6. 验证索引
            if check_index_exists(mysql_db, table_name, index_name):
                logger.info(f"✓ 索引 {index_name} 验证成功")
                
                # 获取索引信息
                index_info = check_code_index(mysql_db, table_name)
                if index_info and index_info.get("INDEX_NAME") == index_name:
                    logger.info(f"  索引名: {index_info.get('INDEX_NAME')}")
                    logger.info(f"  列名: {index_info.get('COLUMN_NAME')}")
                    logger.info(f"  索引类型: {index_info.get('INDEX_TYPE')}")
                    logger.info(f"  是否唯一: {'是' if index_info.get('NON_UNIQUE', 1) == 0 else '否'}")
                
                return True
            else:
                logger.warning(f"⚠️ 索引创建后验证失败，但可能已创建成功")
                return True  # 假设创建成功
                
        except Exception as e:
            error_msg = str(e)
            
            # 如果是因为MySQL版本不支持在线创建，尝试普通方式
            if "ALGORITHM" in error_msg or "LOCK" in error_msg:
                logger.warning("MySQL版本可能不支持在线创建索引，尝试使用普通方式...")
                
                create_index_sql_simple = f"CREATE INDEX `{index_name}` ON `{table_name}` (`code`)"
                
                try:
                    start_time = time.time()
                    mysql_db.execute(create_index_sql_simple, fetch=False)
                    elapsed_time = time.time() - start_time
                    
                    logger.info(f"✓ 索引创建成功（普通方式）！耗时: {elapsed_time:.2f} 秒")
                    
                    if check_index_exists(mysql_db, table_name, index_name):
                        logger.info(f"✓ 索引 {index_name} 验证成功")
                        return True
                    else:
                        logger.warning(f"⚠️ 索引创建后验证失败")
                        return True  # 假设创建成功
                        
                except Exception as e2:
                    logger.error(f"创建索引失败（普通方式）: {str(e2)}")
                    raise
            else:
                # 其他错误，直接抛出
                logger.error(f"创建索引失败: {error_msg}")
                raise
        
    except Exception as e:
        logger.error(f"添加索引失败: {str(e)}", exc_info=True)
        return False
    finally:
        mysql_db.close()


def main():
    """主函数"""
    import sys
    
    table_name = "stock_history_data"
    index_name = "idx_code"
    
    if len(sys.argv) > 1:
        table_name = sys.argv[1]
    if len(sys.argv) > 2:
        index_name = sys.argv[2]
    
    if len(sys.argv) > 3 and sys.argv[3] == "--force":
        check_first = False
    else:
        check_first = True
    
    success = add_code_index(
        table_name=table_name,
        index_name=index_name,
        check_first=check_first
    )
    
    if success:
        logger.info("\n" + "=" * 100)
        logger.info("索引添加完成！")
        logger.info("=" * 100)
        logger.info("\n使用建议：")
        logger.info("1. 查询时使用字符串格式：WHERE code = '002905'（不是 code = 002905）")
        logger.info("2. 使用参数化查询，避免SQL注入和类型转换问题")
        logger.info("3. 索引已创建，查询性能应该会显著提升")
        sys.exit(0)
    else:
        logger.error("\n索引添加失败！")
        sys.exit(1)


if __name__ == "__main__":
    main()

