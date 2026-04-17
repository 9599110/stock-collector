"""MySQL 表元数据定义与建表辅助工具.

本模块集中维护项目中用到的 MySQL 表结构元数据，便于：
- 统一管理字段/类型/中文说明
- 自动生成建表 SQL（通过 MySQLDB.create_table）
- 供业务层或文档参考
"""

from __future__ import annotations

from typing import Dict, List, Mapping

from .mysql_db import MySQLDB
from ..utils.Logger import get_logger

logger = get_logger(__name__)


TableColumnsMeta = Dict[str, Dict[str, object]]


def _simple_column_defs(columns: TableColumnsMeta) -> Dict[str, str]:
    """从字段元数据生成 MySQL 列定义字典.

    约定:
    - meta["type"] 直接为合法的 MySQL 类型定义片段，例如:
      - "VARCHAR(20)"
      - "DATETIME"
      - "DECIMAL(20, 4)"
      - "FLOAT" 或 "FLOAT(20,4)"
      - "BIGINT"
      - "DATE"
    - 其它字段（cn/size/desc 等）仅用于说明，不参与 SQL 生成。
    """
    result = {}
    for name, meta in columns.items():
        col_type = str(meta.get("type", "VARCHAR(255)"))
        # 如果类型是 FLOAT 但没有指定精度，使用默认的 FLOAT
        if col_type == "FLOAT":
            col_type = "FLOAT"
        result[name] = col_type
    return result


# --- 表元数据定义 --------------------------------------------------------- #

TABLE_STOCK_INSTRUMENT = {
    "name": "stock_instrument",
    "cn": "股票基础信息",
    "primary_key": "ii",
    "indexes": ["ei", "updated_at"],
    "columns": {
        "ii": {"type": "VARCHAR(20)", "cn": "证券代码", "size": 20},
        "ei": {"type": "VARCHAR(10)", "cn": "交易所", "size": 10},
        "name": {"type": "VARCHAR(200)", "cn": "名称", "size": 200},
        "od": {"type": "DATE", "cn": "上市日期", "size": 0},
        "pc": {"type": "DECIMAL(20, 4)", "cn": "价格", "size": 0},
        "created_at": {
            "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "cn": "创建时间",
            "size": 0,
        },
        "updated_at": {
            "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP",
            "cn": "更新时间",
            "size": 0,
        },
    },
}


TABLE_STOCK_CODE = {
    "name": "stock_code",
    "cn": "股票代码、名称、交易所",
    "primary_key": ["code", "jys"],  # 联合主键
    "indexes": [],
    "columns": {
        "code": {"type": "VARCHAR(6) NOT NULL", "cn": "代码", "size": 6},
        "name": {"type": "VARCHAR(20)", "cn": "名称", "size": 20},
        "jys": {"type": "CHAR(2) NOT NULL", "cn": "所属交易所", "size": 2},
    },
}


TABLE_STOCK_DIVIDENDS = {
    "name": "stock_dividends",
    "cn": "股票分红数据",
    "primary_key": "id",
    "indexes": [
        "UNIQUE KEY uk_info_code (info_code)",
        # 前复权计算核心索引：用于查询指定股票的除权除息记录
        "INDEX idx_code_exdate (code, ex_date)",
        # 其他索引
        "INDEX idx_code_notice_date (code, notice_date)",
        "INDEX idx_exdate (ex_date)",
        "INDEX idx_code_year (code, plan_year)",
    ],
    "columns": {
        "id": {"type": "BIGINT AUTO_INCREMENT", "cn": "主键ID", "size": 0},
        "code": {"type": "VARCHAR(6) NOT NULL", "cn": "证券代码", "size": 6},
        "market": {"type": "ENUM('SZ','SH') NOT NULL", "cn": "交易所", "size": 0},
        "info_code": {"type": "VARCHAR(64) NOT NULL", "cn": "信息代码（唯一标识）", "size": 64},
        "security_name": {"type": "VARCHAR(64)", "cn": "证券简称", "size": 64},
        "notice_date": {"type": "DATE NOT NULL", "cn": "公告日期", "size": 0},
        "report_date": {"type": "VARCHAR(32)", "cn": "报告期（如2025半年报）", "size": 32},
        "report_time": {"type": "DATE", "cn": "报告期时间", "size": 0},
        "plan_year": {"type": "INT", "cn": "分红方案所属年度", "size": 0},
        "assign_progress": {"type": "VARCHAR(32)", "cn": "分配进度（如董事会预案）", "size": 32},
        "equity_record_date": {"type": "DATE", "cn": "股权登记日", "size": 0},
        "ex_date": {"type": "DATE", "cn": "除权除息日（可能为null）", "size": 0},
        "pay_cash_date": {"type": "DATE", "cn": "派息日", "size": 0},
        "is_unassign": {"type": "TINYINT(1) DEFAULT 0", "cn": "是否不分配（1=不分配）", "size": 0},
        "total_dividend": {"type": "DECIMAL(20,4) DEFAULT 0", "cn": "总分红", "size": 0},
        "total_dividend_a": {"type": "DECIMAL(20,4) DEFAULT 0", "cn": "总分红A", "size": 0},
        "cash_per_10": {"type": "DECIMAL(12,4) DEFAULT 0", "cn": "每10股派现(元)", "size": 0},
        "stock_bonus_per_10": {"type": "DECIMAL(12,4) DEFAULT 0", "cn": "每10股送股(股)", "size": 0},
        "transfer_per_10": {"type": "DECIMAL(12,4) DEFAULT 0", "cn": "每10股转增(股)", "size": 0},
        "impl_plan_profile": {"type": "VARCHAR(255)", "cn": "分配方案（中文描述）", "size": 255},
        "new_profile": {"type": "VARCHAR(255)", "cn": "新分配方案", "size": 255},
        "assign_object": {"type": "VARCHAR(64)", "cn": "分配对象", "size": 64},
        "rights_ratio": {"type": "DECIMAL(12,6) DEFAULT 0", "cn": "配股比例", "size": 0},
        "rights_price": {"type": "DECIMAL(12,4) DEFAULT 0", "cn": "配股价(元)", "size": 0},
        "progress": {"type": "VARCHAR(32)", "cn": "方案进度/实施状态（兼容字段）", "size": 32},
        "remark": {"type": "VARCHAR(255)", "cn": "备注（兼容字段）", "size": 255},
        "src": {"type": "VARCHAR(32)", "cn": "数据来源标识", "size": 32},
        "fetch_time": {"type": "DATETIME DEFAULT CURRENT_TIMESTAMP", "cn": "抓取时间", "size": 0},
    },
}



TABLE_TRADING_CALENDAR = {
    "name": "trading_calendar",
    "cn": "交易日历",
    "primary_key": "id",
    "indexes": ["trade_date"],
    "columns": {
        "id": {"type": "INT AUTO_INCREMENT", "cn": "主键", "size": 0},
        "trade_date": {"type": "DATE UNIQUE", "cn": "交易日期", "size": 0},
        "is_trading_day": {"type": "TINYINT(1)", "cn": "是否交易日", "size": 0},
        "created_at": {
            "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "cn": "创建时间",
            "size": 0,
        },
    },
}


TABLE_INDUSTRY = {
    "name": "industry",
    "cn": "行业分类",
    "primary_key": "id",
    "indexes": ["industry_code"],
    "columns": {
        "id": {"type": "INT AUTO_INCREMENT", "cn": "主键", "size": 0},
        "industry_code": {"type": "VARCHAR(20)", "cn": "行业代码", "size": 20},
        "industry_name": {"type": "VARCHAR(200)", "cn": "行业名称", "size": 200},
        "created_at": {
            "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "cn": "创建时间",
            "size": 0,
        },
        "updated_at": {
            "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP",
            "cn": "更新时间",
            "size": 0,
        },
    },
}


TABLE_CONCEPT = {
    "name": "concept",
    "cn": "概念分类",
    "primary_key": "id",
    "indexes": ["concept_code"],
    "columns": {
        "id": {"type": "INT AUTO_INCREMENT", "cn": "主键", "size": 0},
        "concept_code": {"type": "VARCHAR(20)", "cn": "概念代码", "size": 20},
        "concept_name": {"type": "VARCHAR(200)", "cn": "概念名称", "size": 200},
        "created_at": {
            "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "cn": "创建时间",
            "size": 0,
        },
        "updated_at": {
            "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP",
            "cn": "更新时间",
            "size": 0,
        },
    },
}


TABLE_API_CALLS = {
    "name": "api_calls",
    "cn": "API调用记录",
    "primary_key": "id",
    "indexes": ["provider", "created_at"],
    "columns": {
        "id": {"type": "INT AUTO_INCREMENT", "cn": "主键", "size": 0},
        "provider": {"type": "VARCHAR(50)", "cn": "Provider名称", "size": 50},
        "endpoint": {"type": "VARCHAR(200)", "cn": "接口路径", "size": 200},
        "status_code": {"type": "INT", "cn": "HTTP状态码", "size": 0},
        "success": {"type": "TINYINT(1)", "cn": "是否成功", "size": 0},
        "data_count": {"type": "INT DEFAULT 0", "cn": "数据条数", "size": 0},
        "error_message": {"type": "TEXT", "cn": "错误信息", "size": 0},
        "created_at": {
            "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "cn": "创建时间",
            "size": 0,
        },
    },
}


TABLE_CN_STOCK_ATTENTION = {
    "name": "cn_stock_attention",
    "cn": "我的关注",
    "primary_key": "id",
    "indexes": ["datetime", "code"],
    "columns": {
        "id": {"type": "INT AUTO_INCREMENT", "cn": "主键", "size": 0},
        "datetime": {"type": "DATETIME", "cn": "时间", "size": 0},
        "code": {"type": "VARCHAR(60)", "cn": "代码", "size": 60},
    },
}


TABLE_TODAY_MARKET_OVERVIEW = {
    "name": "market_overview",
    "cn": "每日股票数据",
    "primary_key": "id",
    "unique_keys": ["date", "code"],  # 日期 + 代码作为唯一键
    "indexes": ["date", "code", "change_rate", "new_price"],
    # 注意：id 和 date 字段不在 API 返回中，需要单独处理
    # 每个字段的 api_field 属性指定对应的 API 返回字段（f 字段）
    "columns": {
        "id": {"type": "INT AUTO_INCREMENT", "cn": "主键", "size": 0},
        "date": {"type": "DATE", "cn": "日期", "size": 0},
        "code": {"type": "VARCHAR(60)", "cn": "代码", "size": 60, "api_field": "f12"},
        "name": {"type": "VARCHAR(70)", "cn": "名称", "size": 70, "api_field": "f14"},
        "new_price": {"type": "DECIMAL(20, 4)", "cn": "最新价", "size": 70, "api_field": "f2"},
        "change_rate": {"type": "DECIMAL(15, 4)", "cn": "涨跌幅", "size": 70, "api_field": "f3"},
        "ups_downs": {"type": "DECIMAL(20, 4)", "cn": "涨跌额", "size": 70, "api_field": "f4"},
        "volume": {"type": "BIGINT", "cn": "成交量", "size": 90, "api_field": "f5"},
        "deal_amount": {"type": "BIGINT", "cn": "成交额", "size": 100, "api_field": "f6"},
        "amplitude": {"type": "DECIMAL(10, 4)", "cn": "振幅", "size": 70, "api_field": "f7"},
        "volume_ratio": {"type": "DECIMAL(10, 4)", "cn": "量比", "size": 70, "api_field": "f10"},
        "turnoverrate": {"type": "DECIMAL(10, 4)", "cn": "换手率", "size": 70, "api_field": "f8"},
        "open_price": {"type": "DECIMAL(20, 4)", "cn": "今开", "size": 70, "api_field": "f17"},
        "high_price": {"type": "DECIMAL(20, 4)", "cn": "最高", "size": 70, "api_field": "f15"},
        "low_price": {"type": "DECIMAL(20, 4)", "cn": "最低", "size": 70, "api_field": "f16"},
        "pre_close_price": {"type": "DECIMAL(20, 4)", "cn": "昨收", "size": 70, "api_field": "f18"},
        "speed_increase": {"type": "DECIMAL(10, 4)", "cn": "涨速", "size": 70, "api_field": "f22"},
        "speed_increase_5": {"type": "DECIMAL(10, 4)", "cn": "5分钟涨跌", "size": 70, "api_field": "f11"},
        "speed_increase_60": {"type": "DECIMAL(15, 4)", "cn": "60日涨跌幅", "size": 70, "api_field": "f24"},
        "speed_increase_all": {"type": "DECIMAL(15, 4)", "cn": "年初至今涨跌幅", "size": 70, "api_field": "f25"},
        "dtsyl": {"type": "DECIMAL(15, 4)", "cn": "市盈率动", "size": 70, "api_field": "f9"},  # 扩大范围以支持更大的市盈率值（包括负值）
        "pe9": {"type": "DECIMAL(15, 4)", "cn": "市盈率TTM", "size": 70, "api_field": "f115"},  # 扩大范围以支持更大的市盈率值
        "pe": {"type": "DECIMAL(15, 4)", "cn": "市盈率静", "size": 70, "api_field": "f114"},  # 扩大范围以支持更大的市盈率值
        "pbnewmrq": {"type": "DECIMAL(10, 4)", "cn": "市净率", "size": 70, "api_field": "f23"},
        "basic_eps": {"type": "DECIMAL(20, 4)", "cn": "每股收益", "size": 70, "api_field": "f112"},
        "bvps": {"type": "DECIMAL(20, 4)", "cn": "每股净资产", "size": 70, "api_field": "f113"},
        "per_capital_reserve": {"type": "DECIMAL(20, 4)", "cn": "每股公积金", "size": 70, "api_field": "f61"},
        "per_unassign_profit": {"type": "DECIMAL(20, 4)", "cn": "每股未分配利润", "size": 70, "api_field": "f48"},
        "roe_weight": {"type": "DECIMAL(15, 4)", "cn": "加权净资产收益率", "size": 70, "api_field": "f37"},
        "sale_gpr": {"type": "DECIMAL(10, 4)", "cn": "毛利率", "size": 70, "api_field": "f49"},
        "debt_asset_ratio": {"type": "DECIMAL(10, 4)", "cn": "资产负债率", "size": 70, "api_field": "f57"},
        "total_operate_income": {"type": "BIGINT", "cn": "营业收入", "size": 120, "api_field": "f40"},
        "toi_yoy_ratio": {"type": "DECIMAL(15, 4)", "cn": "营业收入同比增长", "size": 70, "api_field": "f41"},
        "parent_netprofit": {"type": "BIGINT", "cn": "归属净利润", "size": 110, "api_field": "f45"},
        "netprofit_yoy_ratio": {"type": "DECIMAL(15, 4)", "cn": "归属净利润同比增长", "size": 70, "api_field": "f46"},
        "report_date": {"type": "DATE", "cn": "报告期", "size": 110, "api_field": "f221"},
        "total_shares": {"type": "BIGINT", "cn": "总股本", "size": 120, "api_field": "f38"},
        "free_shares": {"type": "BIGINT", "cn": "已流通股份", "size": 120, "api_field": "f39"},
        "total_market_cap": {"type": "BIGINT", "cn": "总市值", "size": 120, "api_field": "f20"},
        "free_cap": {"type": "BIGINT", "cn": "流通市值", "size": 120, "api_field": "f21"},
        "industry": {"type": "VARCHAR(100)", "cn": "所处行业", "size": 100, "api_field": "f100"},
        "listing_date": {"type": "DATE", "cn": "上市时间", "size": 110, "api_field": "f26"},
        "created_at": {
            "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "cn": "创建时间",
            "size": 0,
        },
        "updated_at": {
            "type": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP",
            "cn": "更新时间",
            "size": 0,
        },
    },
}

TABLE_DEFINITIONS: List[Mapping[str, object]] = [
    TABLE_STOCK_INSTRUMENT,
    TABLE_STOCK_CODE,
    TABLE_STOCK_DIVIDENDS,
    TABLE_TRADING_CALENDAR,
    TABLE_INDUSTRY,
    TABLE_CONCEPT,
    TABLE_API_CALLS,
    TABLE_CN_STOCK_ATTENTION,
    TABLE_TODAY_MARKET_OVERVIEW,
]


def create_all_tables(mysql_db: MySQLDB | None = None) -> None:
    """根据元数据创建/更新所有 MySQL 表结构.

    Args:
        mysql_db: 可选的 MySQLDB 实例；如果不传，则内部创建一个临时实例。
    """
    close_after = False
    if mysql_db is None:
        mysql_db = MySQLDB()
        close_after = True

    try:
        for table_meta in TABLE_DEFINITIONS:
            name = str(table_meta["name"])
            columns_meta: TableColumnsMeta = table_meta["columns"]  # type: ignore[assignment]
            primary_key = table_meta.get("primary_key")
            indexes = table_meta.get("indexes", [])
            unique_keys = table_meta.get("unique_keys", [])

            columns = _simple_column_defs(columns_meta)

            # 处理唯一键：将 unique_keys 转换为 UNIQUE KEY 格式并添加到 indexes 中
            all_indexes = list(indexes) if isinstance(indexes, (list, tuple)) else []
            if unique_keys:
                if isinstance(unique_keys, (list, tuple)):
                    # 如果是列表，创建联合唯一键
                    # 例如: ["date", "code"] -> "UNIQUE KEY uk_date_code (`date`, `code`)"
                    unique_key_name = f"uk_{'_'.join(unique_keys)}"
                    # 为字段名添加反引号，避免关键字冲突
                    quoted_keys = [f"`{key}`" for key in unique_keys]
                    unique_key_def = f"UNIQUE KEY {unique_key_name} ({','.join(quoted_keys)})"
                    all_indexes.insert(0, unique_key_def)  # 将唯一键放在最前面
                else:
                    logger.warning(f"表 {name} 的 unique_keys 格式不正确，应为列表或元组")

            if not mysql_db.table_exists(name):
                mysql_db.create_table(
                    table=name,
                    columns=columns,
                    primary_key=str(primary_key) if primary_key else None,
                    indexes=all_indexes,
                    engine="InnoDB",
                    charset="utf8mb4",
                )
                logger.info(f"已根据元数据创建表: {name}")
            else:
                # 当前版本只在不存在时创建，后续可扩展为自动变更表结构
                logger.debug(f"表已存在，跳过创建: {name}")
    finally:
        if close_after and mysql_db is not None:
            mysql_db.close()


__all__ = [
    "TABLE_STOCK_INSTRUMENT",
    "TABLE_STOCK_CODE",
    "TABLE_STOCK_DIVIDENDS",
    "TABLE_TRADING_CALENDAR",
    "TABLE_INDUSTRY",
    "TABLE_CONCEPT",
    "TABLE_API_CALLS",
    "TABLE_CN_STOCK_ATTENTION",
    "TABLE_TODAY_MARKET_OVERVIEW",
    "TABLE_DEFINITIONS",
    "create_all_tables",
]
