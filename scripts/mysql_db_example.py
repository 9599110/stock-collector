#!/usr/bin/env python3
"""MySQLDB使用示例脚本."""

import sys
from pathlib import Path

# 添加项目根目录到路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


from stock_collector.core import MySQLDB
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def main():
    """主函数."""
    logger.info("=" * 60)
    logger.info("MySQLDB使用示例")
    logger.info("=" * 60)

    try:
        # 创建数据库连接
        with MySQLDB() as db:
            # 1. 创建测试表
            logger.info("\n1. 创建测试表...")
            columns = {
                "id": "INT AUTO_INCREMENT",
                "stock_code": "VARCHAR(20) NOT NULL",
                "stock_name": "VARCHAR(100)",
                "price": "DECIMAL(10, 2)",
                "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            }

            if not db.table_exists("test_stocks"):
                db.create_table(
                    "test_stocks",
                    columns,
                    primary_key="id",
                    indexes=["stock_code"],
                    engine="InnoDB",
                    charset="utf8mb4",
                )
                logger.info("✓ 表创建成功")
            else:
                logger.info("✓ 表已存在")

            # 2. 插入单条数据
            logger.info("\n2. 插入单条数据...")
            data = {
                "stock_code": "000001.SZ",
                "stock_name": "平安银行",
                "price": 10.5,
            }
            rows = db.insert("test_stocks", data)
            logger.info(f"✓ 插入了 {rows} 条数据")

            # 3. 批量插入
            logger.info("\n3. 批量插入数据...")
            data_list = [
                {"stock_code": "600519.SH", "stock_name": "贵州茅台", "price": 1800.0},
                {"stock_code": "000002.SZ", "stock_name": "万科A", "price": 20.5},
                {"stock_code": "600036.SH", "stock_name": "招商银行", "price": 45.8},
            ]
            rows = db.insert_many("test_stocks", data_list)
            logger.info(f"✓ 批量插入了 {rows} 条数据")

            # 4. 查询数据
            logger.info("\n4. 查询数据...")
            all_stocks = db.select("test_stocks")
            logger.info(f"✓ 查询到 {len(all_stocks)} 条数据")

            # 带条件查询
            sz_stocks = db.select("test_stocks", where={"stock_code": "000001.SZ"})
            logger.info(f"✓ 查询到 {len(sz_stocks)} 条深圳股票数据")

            # 查询单条数据
            stock = db.select_one("test_stocks", where={"stock_code": "000001.SZ"})
            if stock:
                logger.info(f"✓ 单条查询: {stock['stock_name']} - {stock['price']}")

            # 5. 统计记录数
            logger.info("\n5. 统计记录数...")
            total = db.count("test_stocks")
            logger.info(f"✓ 总记录数: {total}")

            # 6. 更新数据
            logger.info("\n6. 更新数据...")
            updated_rows = db.update(
                "test_stocks",
                data={"price": 11.0},
                where={"stock_code": "000001.SZ"},
            )
            logger.info(f"✓ 更新了 {updated_rows} 条数据")

            # 验证更新
            updated_stock = db.select_one("test_stocks", where={"stock_code": "000001.SZ"})
            if updated_stock:
                logger.info(f"✓ 更新后的价格: {updated_stock['price']}")

            # 7. Upsert操作
            logger.info("\n7. Upsert操作...")
            upsert_data = {
                "stock_code": "000001.SZ",
                "stock_name": "平安银行股份有限公司",
                "price": 12.0,
            }
            rows = db.upsert("test_stocks", upsert_data, unique_keys=["stock_code"])
            logger.info(f"✓ Upsert了 {rows} 条数据")

            # 验证Upsert
            upserted_stock = db.select_one("test_stocks", where={"stock_code": "000001.SZ"})
            if upserted_stock:
                logger.info(f"✓ Upsert后的名称: {upserted_stock['stock_name']}")

            # 8. 执行自定义SQL
            logger.info("\n8. 执行自定义SQL...")
            sql = "SELECT * FROM test_stocks WHERE price > %s ORDER BY price DESC LIMIT 2"
            results = db.execute(sql, (10.0,), fetch=True)
            logger.info(f"✓ 查询到 {len(results)} 条价格大于10的数据")

            # 9. 事务操作示例（注释掉，避免实际执行）
            logger.info("\n9. 事务操作示例（仅演示）...")
            logger.info("   operations = [")
            logger.info("       ('INSERT INTO test_stocks (stock_code, stock_name) VALUES (%s, %s)', ('000003.SZ', '测试股票')),")
            logger.info("       ('UPDATE test_stocks SET price = %s WHERE stock_code = %s', (15.0, '000003.SZ')),")
            logger.info("   ]")
            logger.info("   db.execute_transaction(operations)")

            logger.info("\n" + "=" * 60)
            logger.info("所有操作完成")
            logger.info("=" * 60)

    except Exception as e:
        logger.error(f"操作失败: {e}", exc_info=True)


if __name__ == "__main__":
    main()

