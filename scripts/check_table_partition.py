#!/usr/bin/env python3
"""检查 stock_history_data 表是否使用了分区.

此脚本用于检查 stock_history_data 表的分区状态，帮助诊断数据库插入性能问题。
"""

from __future__ import annotations

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

from stock_collector.core.mysql_db import MySQLDB
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def check_table_partition(table_name: str = "stock_history_data") -> None:
    """
    检查表是否使用了分区.
    
    Args:
        table_name: 表名，默认为 stock_history_data
    """
    mysql_db = MySQLDB()
    
    try:
        # 1. 检查表是否存在
        check_table_sql = """
            SELECT COUNT(*) as count
            FROM information_schema.tables
            WHERE table_schema = DATABASE()
            AND table_name = %s
        """
        result = mysql_db.execute(check_table_sql, (table_name,), fetch=True, fetch_one=True)
        
        if not result or result.get("count", 0) == 0:
            logger.error(f"表 {table_name} 不存在")
            return
        
        logger.info(f"✓ 表 {table_name} 存在")
        
        # 2. 检查表的分区信息
        partition_sql = """
            SELECT 
                PARTITION_NAME,
                PARTITION_METHOD,
                PARTITION_EXPRESSION,
                PARTITION_DESCRIPTION,
                TABLE_ROWS,
                AVG_ROW_LENGTH,
                DATA_LENGTH,
                INDEX_LENGTH
            FROM information_schema.PARTITIONS
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_NAME = %s
            ORDER BY PARTITION_ORDINAL_POSITION
        """
        
        partitions = mysql_db.execute(partition_sql, (table_name,), fetch=True)
        
        if not partitions:
            logger.warning(f"✗ 表 {table_name} 没有分区信息（可能是普通表）")
            
            # 检查表的创建语句，看是否有分区定义
            show_create_sql = f"SHOW CREATE TABLE `{table_name}`"
            create_result = mysql_db.execute(show_create_sql, fetch=True, fetch_one=True)
            
            if create_result:
                create_statement = create_result.get("Create Table", "")
                if "PARTITION" in create_statement.upper():
                    logger.warning("创建语句中包含 PARTITION 关键字，但查询不到分区信息，可能是分区创建失败")
                    logger.info(f"创建语句片段: {create_statement[:500]}...")
                else:
                    logger.info("确认：表是普通表，没有使用分区")
            
            return
        
        # 3. 显示分区信息
        logger.info("=" * 80)
        logger.info(f"表 {table_name} 分区信息:")
        logger.info("=" * 80)
        
        total_rows = 0
        total_data_length = 0
        total_index_length = 0
        
        for partition in partitions:
            partition_name = partition.get("PARTITION_NAME", "N/A")
            partition_method = partition.get("PARTITION_METHOD", "N/A")
            partition_expression = partition.get("PARTITION_EXPRESSION", "N/A")
            table_rows = partition.get("TABLE_ROWS", 0)
            data_length = partition.get("DATA_LENGTH", 0)
            index_length = partition.get("INDEX_LENGTH", 0)
            
            total_rows += table_rows if table_rows else 0
            total_data_length += data_length if data_length else 0
            total_index_length += index_length if index_length else 0
            
            logger.info(f"分区: {partition_name}")
            logger.info(f"  分区方法: {partition_method}")
            logger.info(f"  分区表达式: {partition_expression}")
            logger.info(f"  行数: {table_rows:,}" if table_rows else "  行数: 估算中...")
            logger.info(f"  数据大小: {data_length / 1024 / 1024:.2f} MB" if data_length else "  数据大小: 0 MB")
            logger.info(f"  索引大小: {index_length / 1024 / 1024:.2f} MB" if index_length else "  索引大小: 0 MB")
            logger.info("")
        
        logger.info("=" * 80)
        logger.info("汇总信息:")
        logger.info(f"  总分区数: {len(partitions)}")
        logger.info(f"  总行数: {total_rows:,}" if total_rows else "  总行数: 估算中...")
        logger.info(f"  总数据大小: {total_data_length / 1024 / 1024:.2f} MB")
        logger.info(f"  总索引大小: {total_index_length / 1024 / 1024:.2f} MB")
        logger.info(f"  总大小: {(total_data_length + total_index_length) / 1024 / 1024:.2f} MB")
        logger.info("=" * 80)
        
        # 4. 检查分区是否均匀分布
        if len(partitions) > 1:
            rows_list = [p.get("TABLE_ROWS", 0) or 0 for p in partitions]
            if rows_list and all(r > 0 for r in rows_list):
                avg_rows = sum(rows_list) / len(rows_list)
                max_rows = max(rows_list)
                min_rows = min(rows_list)
                variance = max_rows - min_rows
                
                logger.info("分区数据分布:")
                logger.info(f"  平均行数: {avg_rows:,.0f}")
                logger.info(f"  最大行数: {max_rows:,}")
                logger.info(f"  最小行数: {min_rows:,}")
                logger.info(f"  差异: {variance:,} ({variance / avg_rows * 100:.1f}%)")
                
                if variance / avg_rows > 0.5:
                    logger.warning("⚠ 分区数据分布不均匀，可能影响查询性能")
                else:
                    logger.info("✓ 分区数据分布相对均匀")
        
        # 5. 显示表的索引信息
        index_sql = """
            SELECT 
                INDEX_NAME,
                COLUMN_NAME,
                SEQ_IN_INDEX,
                NON_UNIQUE,
                INDEX_TYPE
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_NAME = %s
            ORDER BY INDEX_NAME, SEQ_IN_INDEX
        """
        
        indexes = mysql_db.execute(index_sql, (table_name,), fetch=True)
        
        if indexes:
            logger.info("")
            logger.info("=" * 80)
            logger.info("索引信息:")
            logger.info("=" * 80)
            
            current_index = None
            for idx in indexes:
                index_name = idx.get("INDEX_NAME", "N/A")
                column_name = idx.get("COLUMN_NAME", "N/A")
                seq_in_index = idx.get("SEQ_IN_INDEX", 0)
                non_unique = idx.get("NON_UNIQUE", 0)
                index_type = idx.get("INDEX_TYPE", "N/A")
                
                if index_name != current_index:
                    if current_index is not None:
                        logger.info("")
                    logger.info(f"索引: {index_name} ({'唯一' if non_unique == 0 else '非唯一'}, {index_type})")
                    current_index = index_name
                
                logger.info(f"  列: {column_name} (顺序: {seq_in_index})")
        
    except Exception as e:
        logger.error(f"检查表分区失败: {e}", exc_info=True)
    finally:
        mysql_db.close()


if __name__ == "__main__":
    check_table_partition()

