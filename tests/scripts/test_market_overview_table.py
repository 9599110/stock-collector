#!/usr/bin/env python3
"""测试 market_overview 表的创建和数据写入功能.

此脚本用于测试 TABLE_TODAY_MARKET_OVERVIEW 表结构的创建和数据写入功能。
"""

from __future__ import annotations

import sys
import importlib.util
from datetime import date, datetime
from pathlib import Path

# 添加项目根目录到路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


# 动态导入模块
def _load_module(module_name: str, file_path: str):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec and spec.loader:
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return module
    return None

# 导入 MySQLDB
mysql_db_path = src_path / "stock_collector" / "core" / "mysql_db.py"
mysql_db_module = _load_module("stock_collector.core.mysql_db", str(mysql_db_path))
MySQLDB = mysql_db_module.MySQLDB

# 导入 table_meta
table_meta_path = src_path / "stock_collector" / "core" / "table_meta.py"
table_meta_module = _load_module("stock_collector.core.table_meta", str(table_meta_path))
TABLE_TODAY_MARKET_OVERVIEW = table_meta_module.TABLE_TODAY_MARKET_OVERVIEW
create_all_tables = table_meta_module.create_all_tables

# 导入 MySQLStorage
storage_path = src_path / "stock_collector" / "core" / "storage.py"
storage_module = _load_module("stock_collector.core.storage", str(storage_path))
MySQLStorage = storage_module.MySQLStorage

# 导入 Logger
logger_path = src_path / "stock_collector" / "utils" / "Logger.py"
logger_module = _load_module("stock_collector.utils.Logger", str(logger_path))
get_logger = logger_module.get_logger

logger = get_logger(__name__)


def test_create_table():
    """测试创建表结构."""
    logger.info("=" * 60)
    logger.info("测试1: 创建 market_overview 表结构")
    logger.info("=" * 60)

    db = None
    try:
        db = MySQLDB()
        table_name = TABLE_TODAY_MARKET_OVERVIEW["name"]

        # 检查表是否存在
        if db.table_exists(table_name):
            logger.info(f"表 {table_name} 已存在，先删除...")
            db.drop_table(table_name)

        # 创建表
        logger.info(f"开始创建表: {table_name}")
        create_all_tables(db)

        # 验证表是否存在
        if db.table_exists(table_name):
            logger.info(f"✓ 表 {table_name} 创建成功")
        else:
            logger.error(f"✗ 表 {table_name} 创建失败")
            return False

        # 查询表结构
        logger.info("\n表结构信息:")
        result = db.execute(f"DESCRIBE {table_name}")
        for row in result:
            logger.info(f"  {row}")

        return True

    except Exception as e:
        logger.error(f"创建表失败: {str(e)}", exc_info=True)
        return False
    finally:
        if db:
            db.close()


def test_insert_data():
    """测试插入单条数据."""
    logger.info("\n" + "=" * 60)
    logger.info("测试2: 插入单条测试数据")
    logger.info("=" * 60)

    db = None
    try:
        db = MySQLDB()
        table_name = TABLE_TODAY_MARKET_OVERVIEW["name"]

        # 准备测试数据
        test_data = {
            "date": date.today(),
            "code": "000001",
            "name": "平安银行",
            "new_price": 12.50,
            "change_rate": 2.35,
            "ups_downs": 0.29,
            "volume": 12345678,
            "deal_amount": 154320000,
            "amplitude": 3.20,
            "volume_ratio": 1.25,
            "turnoverrate": 0.65,
            "open_price": 12.30,
            "high_price": 12.60,
            "low_price": 12.20,
            "pre_close_price": 12.21,
            "speed_increase": 0.15,
            "speed_increase_5": 0.05,
            "speed_increase_60": 15.30,
            "speed_increase_all": 25.80,
            "dtsyl": 8.50,
            "pe9": 9.20,
            "pe": 8.80,
            "pbnewmrq": 0.95,
            "basic_eps": 1.42,
            "bvps": 13.20,
            "per_capital_reserve": 2.50,
            "per_unassign_profit": 1.80,
            "roe_weight": 12.50,
            "sale_gpr": 35.60,
            "debt_asset_ratio": 45.30,
            "total_operate_income": 15000000000,
            "toi_yoy_ratio": 8.50,
            "parent_netprofit": 3000000000,
            "netprofit_yoy_ratio": 12.30,
            "report_date": date(2024, 9, 30),
            "total_shares": 19405918000,
            "free_shares": 19405918000,
            "total_market_cap": 242573975000,
            "free_cap": 242573975000,
            "industry": "银行",
            "listing_date": date(1991, 4, 3),
        }

        logger.info(f"插入测试数据到表 {table_name}...")
        db.insert(table_name, test_data)
        logger.info("✓ 单条数据插入成功")

        # 查询验证
        result = db.select_one(table_name, where={"code": "000001", "date": date.today()})
        if result:
            logger.info(f"✓ 数据查询成功: code={result.get('code')}, name={result.get('name')}, new_price={result.get('new_price')}")
            return True
        else:
            logger.error("✗ 数据查询失败，未找到插入的数据")
            return False

    except Exception as e:
        logger.error(f"插入数据失败: {str(e)}", exc_info=True)
        return False
    finally:
        if db:
            db.close()


def test_upsert_data():
    """测试 Upsert 功能（插入或更新）."""
    logger.info("\n" + "=" * 60)
    logger.info("测试3: 测试 Upsert 功能（唯一键冲突时更新）")
    logger.info("=" * 60)

    db = None
    try:
        db = MySQLDB()
        table_name = TABLE_TODAY_MARKET_OVERVIEW["name"]
        unique_keys = TABLE_TODAY_MARKET_OVERVIEW["unique_keys"]

        # 准备第一条数据
        data1 = {
            "date": date.today(),
            "code": "000002",
            "name": "万科A",
            "new_price": 8.50,
            "change_rate": 1.20,
        }

        logger.info("第一次插入数据...")
        db.upsert(table_name, data1, unique_keys=unique_keys)
        result1 = db.select_one(table_name, where={"code": "000002", "date": date.today()})
        logger.info(f"✓ 第一次插入成功: new_price={result1.get('new_price')}")

        # 使用相同的唯一键，但不同的价格（应该更新而不是插入新记录）
        data2 = {
            "date": date.today(),
            "code": "000002",
            "name": "万科A",
            "new_price": 8.80,  # 更新价格
            "change_rate": 1.50,  # 更新涨跌幅
        }

        logger.info("第二次 Upsert（应该更新现有记录）...")
        db.upsert(table_name, data2, unique_keys=unique_keys)
        result2 = db.select_one(table_name, where={"code": "000002", "date": date.today()})

        if result2 and result2.get("new_price") == 8.80:
            logger.info(f"✓ Upsert 成功: new_price 已更新为 {result2.get('new_price')}")
            return True
        else:
            logger.error("✗ Upsert 失败，数据未更新")
            return False

    except Exception as e:
        logger.error(f"Upsert 测试失败: {str(e)}", exc_info=True)
        return False
    finally:
        if db:
            db.close()


def test_batch_insert():
    """测试批量插入数据."""
    logger.info("\n" + "=" * 60)
    logger.info("测试4: 批量插入测试数据")
    logger.info("=" * 60)

    storage = None
    try:
        storage = MySQLStorage()
        table_name = TABLE_TODAY_MARKET_OVERVIEW["name"]

        # 准备多条测试数据
        batch_data = []
        codes = ["600000", "600001", "600002", "600003", "600004"]
        names = ["浦发银行", "邯郸钢铁", "齐鲁石化", "东北高速", "白云机场"]

        for i, (code, name) in enumerate(zip(codes, names)):
            data = {
                "date": date.today(),
                "code": code,
                "name": name,
                "new_price": 10.0 + i * 0.5,
                "change_rate": 1.0 + i * 0.2,
                "ups_downs": 0.1 + i * 0.05,
                "volume": 10000000 + i * 1000000,
                "deal_amount": 100000000 + i * 10000000,
            }
            batch_data.append(data)

        logger.info(f"批量插入 {len(batch_data)} 条数据...")
        saved_count = storage.batch_save(table_name, batch_data)
        logger.info(f"✓ 批量插入成功: {saved_count}/{len(batch_data)} 条")

        # 验证数据
        db = storage.db
        count = db.count(table_name, where={"date": date.today()})
        logger.info(f"✓ 表中今日数据总数: {count} 条")

        return saved_count == len(batch_data)

    except Exception as e:
        logger.error(f"批量插入失败: {str(e)}", exc_info=True)
        return False
    finally:
        if storage:
            storage.close()


def test_query_data():
    """测试查询数据."""
    logger.info("\n" + "=" * 60)
    logger.info("测试5: 查询测试数据")
    logger.info("=" * 60)

    db = None
    try:
        db = MySQLDB()
        table_name = TABLE_TODAY_MARKET_OVERVIEW["name"]

        # 查询今日所有数据
        today_data = db.select(table_name, where={"date": date.today()})
        logger.info(f"✓ 查询到今日数据: {len(today_data)} 条")

        # 查询特定代码
        code_data = db.select(table_name, where={"code": "000001"})
        logger.info(f"✓ 查询代码 000001 的数据: {len(code_data)} 条")

        # 查询涨跌幅大于 2% 的数据
        result = db.execute(
            f"SELECT code, name, new_price, change_rate FROM {table_name} "
            f"WHERE `date` = %s AND change_rate > %s ORDER BY change_rate DESC LIMIT 5",
            (date.today(), 2.0),
        )
        logger.info("✓ 涨跌幅 > 2% 的前5条数据:")
        for row in result:
            logger.info(f"  {row}")

        return True

    except Exception as e:
        logger.error(f"查询数据失败: {str(e)}", exc_info=True)
        return False
    finally:
        if db:
            db.close()


def main():
    """主函数：运行所有测试."""
    logger.info("开始测试 market_overview 表的创建和数据写入功能\n")

    results = []

    # 测试1: 创建表
    results.append(("创建表结构", test_create_table()))

    # 测试2: 插入单条数据
    results.append(("插入单条数据", test_insert_data()))

    # 测试3: Upsert 功能
    results.append(("Upsert 功能", test_upsert_data()))

    # 测试4: 批量插入
    results.append(("批量插入数据", test_batch_insert()))

    # 测试5: 查询数据
    results.append(("查询数据", test_query_data()))

    # 汇总结果
    logger.info("\n" + "=" * 60)
    logger.info("测试结果汇总")
    logger.info("=" * 60)
    passed = 0
    failed = 0
    for test_name, result in results:
        status = "✓ 通过" if result else "✗ 失败"
        logger.info(f"{test_name}: {status}")
        if result:
            passed += 1
        else:
            failed += 1

    logger.info(f"\n总计: {passed} 个测试通过, {failed} 个测试失败")
    if failed == 0:
        logger.info("🎉 所有测试通过！")
        return 0
    else:
        logger.error("❌ 部分测试失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())

