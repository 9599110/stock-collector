#!/usr/bin/env python3
"""
查询性能分析工具
分析 stock_history_data 表的查询性能，诊断慢查询原因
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
from stock_collector.data.history_data_manager import HistoryDataManager
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def analyze_query_performance(stock_code: str, table_name: str = "stock_history_data") -> None:
    """
    分析查询性能
    
    Args:
        stock_code: 股票代码
        table_name: 表名
    """
    mysql_db = MySQLDB()
    
    try:
        logger.info("=" * 100)
        logger.info(f"分析股票 {stock_code} 的查询性能")
        logger.info("=" * 100)
        
        # 1. 检查表是否存在
        if not mysql_db.table_exists(table_name):
            logger.error(f"表 {table_name} 不存在")
            return
        
        # 2. 检查表结构和索引
        logger.info("\n" + "-" * 100)
        logger.info("1. 表结构和索引信息")
        logger.info("-" * 100)
        
        # 获取表结构
        desc_sql = f"DESC `{table_name}`"
        columns = mysql_db.execute(desc_sql, fetch=True)
        
        if columns:
            logger.info("表结构:")
            for col in columns:
                col_name = col.get("Field", "")
                col_type = col.get("Type", "")
                col_key = col.get("Key", "")
                logger.info(f"  {col_name:<20} {col_type:<20} {col_key}")
        
        # 获取索引信息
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
            logger.info("\n索引信息:")
            current_index = None
            for idx in indexes:
                index_name = idx.get("INDEX_NAME", "")
                column_name = idx.get("COLUMN_NAME", "")
                seq_in_index = idx.get("SEQ_IN_INDEX", 0)
                non_unique = idx.get("NON_UNIQUE", 0)
                index_type = idx.get("INDEX_TYPE", "")
                
                if index_name != current_index:
                    if current_index is not None:
                        logger.info("")
                    unique_str = "唯一" if non_unique == 0 else "非唯一"
                    logger.info(f"  索引: {index_name} ({unique_str}, {index_type})")
                    current_index = index_name
                
                logger.info(f"    - {column_name} (顺序: {seq_in_index})")
        
        # 3. 检查分区情况
        logger.info("\n" + "-" * 100)
        logger.info("2. 分区信息")
        logger.info("-" * 100)
        
        partition_sql = """
            SELECT 
                PARTITION_NAME,
                PARTITION_METHOD,
                PARTITION_EXPRESSION,
                TABLE_ROWS
            FROM information_schema.PARTITIONS
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_NAME = %s
            AND PARTITION_NAME IS NOT NULL
            ORDER BY PARTITION_ORDINAL_POSITION
        """
        partitions = mysql_db.execute(partition_sql, (table_name,), fetch=True)
        
        if partitions:
            logger.info(f"表使用分区，共 {len(partitions)} 个分区")
            logger.info(f"分区方法: {partitions[0].get('PARTITION_METHOD', 'N/A')}")
            logger.info(f"分区表达式: {partitions[0].get('PARTITION_EXPRESSION', 'N/A')}")
            
            # 计算股票代码对应的分区
            manager = HistoryDataManager()
            if hasattr(manager, '_get_partition_number'):
                partition_num = manager._get_partition_number(stock_code)
                logger.info(f"股票 {stock_code} 应该在分区 p{partition_num}")
        else:
            logger.info("表未使用分区（普通表）")
        
        # 4. 分析不同类型的查询语句
        logger.info("\n" + "-" * 100)
        logger.info("3. 查询性能测试")
        logger.info("-" * 100)
        
        queries = [
            {
                "name": "错误写法（code=002905，无引号，当作数字）",
                "sql": f"SELECT * FROM `{table_name}` WHERE code=002905",
                "params": None,
                "note": "⚠️ 这是错误的写法！002905被当作数字，可能导致类型转换，索引失效"
            },
            {
                "name": "正确写法（code='002905'，字符串）",
                "sql": f"SELECT * FROM `{table_name}` WHERE code=%s",
                "params": (stock_code,),
                "note": "✅ 正确的写法，使用参数化查询"
            },
            {
                "name": "带引号的字符串（code='002905'）",
                "sql": f"SELECT * FROM `{table_name}` WHERE code='{stock_code}'",
                "params": None,
                "note": "⚠️ 虽然正确，但容易SQL注入，建议使用参数化查询"
            },
        ]
        
        for i, query_info in enumerate(queries, 1):
            logger.info(f"\n查询 {i}: {query_info['name']}")
            logger.info(f"SQL: {query_info['sql']}")
            logger.info(f"说明: {query_info['note']}")
            
            # 获取执行计划
            explain_sql = f"EXPLAIN {query_info['sql']}"
            try:
                if query_info['params']:
                    explain_result = mysql_db.execute(explain_sql, query_info['params'], fetch=True)
                else:
                    explain_result = mysql_db.execute(explain_sql, fetch=True)
                
                if explain_result:
                    logger.info("执行计划:")
                    for row in explain_result:
                        logger.info(f"  id: {row.get('id', 'N/A')}")
                        logger.info(f"  select_type: {row.get('select_type', 'N/A')}")
                        logger.info(f"  table: {row.get('table', 'N/A')}")
                        logger.info(f"  type: {row.get('type', 'N/A')} "
                                  f"({_explain_type(row.get('type', ''))})")
                        logger.info(f"  possible_keys: {row.get('possible_keys', 'N/A')}")
                        logger.info(f"  key: {row.get('key', 'N/A')} "
                                  f"({'✅ 使用索引' if row.get('key') else '❌ 未使用索引'})")
                        logger.info(f"  key_len: {row.get('key_len', 'N/A')}")
                        logger.info(f"  ref: {row.get('ref', 'N/A')}")
                        logger.info(f"  rows: {row.get('rows', 'N/A')} "
                                  f"({'⚠️ 扫描行数较多' if row.get('rows', 0) > 1000 else '✅ 扫描行数合理'})")
                        logger.info(f"  Extra: {row.get('Extra', 'N/A')}")
                
                # 执行实际查询并测量时间
                start_time = time.time()
                if query_info['params']:
                    result = mysql_db.execute(query_info['sql'], query_info['params'], fetch=True)
                else:
                    result = mysql_db.execute(query_info['sql'], fetch=True)
                elapsed_time = time.time() - start_time
                
                result_count = len(result) if result else 0
                logger.info(f"执行结果: 找到 {result_count} 条记录，耗时 {elapsed_time:.4f} 秒")
                
                if elapsed_time > 1.0:
                    logger.warning(f"⚠️ 查询耗时较长（>{1.0}秒），可能存在性能问题")
                elif elapsed_time > 0.1:
                    logger.warning(f"⚠️ 查询耗时中等（{elapsed_time:.4f}秒），建议优化")
                else:
                    logger.info(f"✅ 查询耗时正常（{elapsed_time:.4f}秒）")
                
            except Exception as e:
                logger.error(f"查询失败: {str(e)}")
        
        # 5. 数据统计
        logger.info("\n" + "-" * 100)
        logger.info("4. 数据统计")
        logger.info("-" * 100)
        
        # 总数据量
        count_sql = f"SELECT COUNT(*) as total FROM `{table_name}`"
        total_result = mysql_db.execute(count_sql, fetch=True, fetch_one=True)
        if total_result:
            logger.info(f"表总数据量: {total_result.get('total', 0):,} 条")
        
        # 该股票的数据量
        stock_count_sql = f"SELECT COUNT(*) as count FROM `{table_name}` WHERE code=%s"
        stock_count_result = mysql_db.execute(stock_count_sql, (stock_code,), fetch=True, fetch_one=True)
        if stock_count_result:
            logger.info(f"股票 {stock_code} 的数据量: {stock_count_result.get('count', 0):,} 条")
        
        # 6. 优化建议
        logger.info("\n" + "-" * 100)
        logger.info("5. 优化建议")
        logger.info("-" * 100)
        
        # 检查code列的类型
        code_column = next((col for col in columns if col.get("Field") == "code"), None)
        if code_column:
            code_type = code_column.get("Type", "").upper()
            logger.info(f"code列类型: {code_type}")
            
            if "INT" in code_type:
                logger.warning("⚠️ code列是数字类型，但存储的是股票代码字符串")
                logger.warning("  建议：将code列改为VARCHAR类型，避免类型转换")
            elif "VARCHAR" in code_type or "CHAR" in code_type:
                logger.info("✅ code列是字符串类型，类型匹配")
        
        # 检查主键和索引
        code_index = next((idx for idx in indexes if idx.get("COLUMN_NAME") == "code"), None)
        if code_index:
            logger.info(f"✅ code列有索引: {code_index.get('INDEX_NAME')}")
        else:
            logger.warning("⚠️ code列没有索引，可能导致全表扫描")
            logger.warning("  建议：为code列创建索引，或确保(code, date)主键有效")
        
        logger.info("\n" + "=" * 100)
        logger.info("分析完成")
        logger.info("=" * 100)
        
    except Exception as e:
        logger.error(f"分析失败: {str(e)}", exc_info=True)
    finally:
        mysql_db.close()


def _explain_type(type_str: str) -> str:
    """解释EXPLAIN的type字段"""
    type_map = {
        "system": "系统表，只有一行",
        "const": "常量，主键或唯一索引查找，最多一行",
        "eq_ref": "唯一索引查找",
        "ref": "非唯一索引查找",
        "range": "范围索引查找",
        "index": "全索引扫描",
        "ALL": "全表扫描（性能最差）"
    }
    return type_map.get(type_str, "未知类型")


def main():
    """主函数"""
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python analyze_query_performance.py <股票代码> [表名]")
        print("示例: python analyze_query_performance.py 002905")
        print("示例: python analyze_query_performance.py 002905 stock_history_data")
        sys.exit(1)
    
    stock_code = sys.argv[1]
    table_name = sys.argv[2] if len(sys.argv) > 2 else "stock_history_data"
    
    analyze_query_performance(stock_code, table_name)


if __name__ == "__main__":
    main()

