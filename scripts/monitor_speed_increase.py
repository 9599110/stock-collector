#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
监控涨速大于指定阈值的股票并自动评分

功能描述:
    本脚本用于实时监控股票涨速，自动筛选符合条件的股票，并对这些股票进行深度分析：
    1. 实时监控涨速大于指定阈值的股票
    2. 自动筛选符合条件的股票（创业板/沪市/深市，总市值100-300亿，量比>3）
    3. 对符合条件的股票获取每秒成交数据
    4. 自动分析资金流向并计算购买信号评分
    5. 将股票信息和评分追加到重点关注文件

筛选条件:
    - 市场范围: 创业板(30开头)、沪市(60开头)、深市(00开头)
    - 总市值: 100亿 ~ 300亿
    - 量比: > 3.0
    - 涨速: > 指定阈值（默认5.0%）

输出文件:
    - data/focus_stocks.txt: 重点关注股票文件，包含股票代码、名称、评分、资金流向等信息

使用方法:
    1. 基本用法（使用默认参数）:
       python scripts/monitor_speed_increase.py
    
    2. 指定涨速阈值:
       python scripts/monitor_speed_increase.py --threshold 3.0
    
    3. 指定监控间隔:
       python scripts/monitor_speed_increase.py --threshold 5.0 --interval 2.0
    
    4. 组合使用:
       python scripts/monitor_speed_increase.py --threshold 4.0 --interval 1.5

使用示例:
    # 示例1: 监控涨速大于5%的股票，每1秒检查一次
    python scripts/monitor_speed_increase.py --threshold 5.0 --interval 1.0
    
    # 示例2: 监控涨速大于3%的股票，每2秒检查一次（降低API调用频率）
    python scripts/monitor_speed_increase.py --threshold 3.0 --interval 2.0
    
    # 示例3: 监控涨速大于7%的股票（更严格的筛选）
    python scripts/monitor_speed_increase.py --threshold 7.0

工作流程:
    1. 每N秒获取一次涨速排序的第一页数据（20条）
    2. 筛选符合条件的股票（市场、市值、量比、涨速）
    3. 显示符合条件的股票列表
    4. 对每只符合条件的股票：
       a. 调用 fetch_per_second_trade 获取每秒成交数据
       b. 将数据转换为日志文件格式
       c. 调用 analyze_stock_pattern 分析股票模式
       d. 调用 buy_signal_scorer 计算购买信号评分
       e. 将结果追加到 data/focus_stocks.txt 文件
    5. 继续监控，直到用户中断（Ctrl+C）

重点关注文件格式:
    [2024-01-15 10:30:00] 600977 中国电影
      评分: 55.0/100 (谨慎购买)
      净流入比例: +1.40%
      价格变化: +0.93%
      开盘价: 15.09元, 收盘价: 15.23元
      建议: 资金流向中性，价格走势一般，建议谨慎观察后再决定。
    --------------------------------------------------------------------------------

注意事项:
    - 需要网络连接，依赖东方财富API
    - 大量API调用可能受到频率限制，建议合理设置interval参数
    - 重点关注文件会持续追加，建议定期清理或归档
    - 分析过程可能需要几秒钟，请耐心等待
    - 非交易时间可能无法获取数据
    - 使用 Ctrl+C 可以安全停止监控

参数说明:
    --threshold: 涨速阈值（百分比），默认5.0
                 - 值越大，筛选越严格，符合条件的股票越少
                 - 值越小，筛选越宽松，符合条件的股票越多
    
    --interval: 监控间隔（秒），默认1.0
                - 值越小，监控频率越高，但API调用越多
                - 值越大，监控频率越低，但API调用越少
                - 建议根据实际需求设置，避免过于频繁的API调用
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

import json
import tempfile

from stock_collector.core.http_client import HttpClient
# 使用从 __init__.py 导出的函数和常量（已从子目录导出）
from stock_collector.providers.eastmoney import (
    FIELD_NAME_MAPPING,
    fetch_per_second_trade,
    fetch_today_market_overview_page,
)
from stock_collector.utils.interval import Interval
from stock_collector.utils.stock_code import get_sec_id, normalize_stock_code

# ========== 常量定义 ==========
# API字段映射
SPEED_FIELD_API = "f22"  # API中的涨速字段
SPEED_FIELD_DB = "speed_increase"  # 数据库中的涨速字段
SORT_ORDER_DESC = "1"  # 降序排序（1=降序，0=升序）
PAGE_SIZE = 20  # 每页数据量（东方财富API每页最多20条）
SUMMARY_DISPLAY_LIMIT = 20  # 统计摘要显示的最大数量

# 股票市场筛选
VALID_STOCK_PREFIXES = ("60", "00", "30")  # 支持的股票代码前缀
# - "60": 沪市（上海证券交易所）
# - "00": 深市（深圳证券交易所主板）
# - "30": 创业板（深圳证券交易所创业板）

# 总市值筛选范围（单位：元）
MARKET_CAP_MIN = 10_000_000_000  # 最小总市值：100亿（过滤小盘股）
MARKET_CAP_MAX = 500_000_000_000  # 最大总市值：500亿（过滤大盘股）
MARKET_CAP_FIELD_DB = "total_market_cap"  # 数据库中的总市值字段名
MARKET_CAP_FIELD_API = "f20"  # API中的总市值字段名

# 量比筛选阈值
VOLUME_RATIO_MIN = 3.0  # 最小量比：3.0（量比>3表示成交量明显放大）
VOLUME_RATIO_FIELD_DB = "volume_ratio"  # 数据库中的量比字段名
VOLUME_RATIO_FIELD_API = "f10"  # API中的量比字段名

# 重点关注文件路径
# 文件位置: data/focus_stocks.txt
# 格式: 每只符合条件的股票会追加一条记录，包含评分和资金流向信息
FOCUS_STOCKS_FILE = Path(__file__).resolve().parents[1] / "data" / "focus_stocks.txt"
FOCUS_STOCKS_FILE.parent.mkdir(parents=True, exist_ok=True)  # 确保目录存在
# ==============================


def is_valid_stock_code(code: str | Any) -> bool:
    """判断股票代码是否属于创业板、沪市、深市.
    
    Args:
        code: 股票代码（字符串或任意类型）
    
    Returns:
        True 如果是创业板、沪市或深市股票，否则 False
    """
    if not code:
        return False

    # 转换为字符串并去除可能的空格和特殊字符，只保留数字
    code_str = str(code)
    code_clean = "".join(filter(str.isdigit, code_str))

    # 必须是6位数字
    if len(code_clean) != 6:
        return False

    # 检查是否以支持的代码前缀开头
    return code_clean.startswith(VALID_STOCK_PREFIXES)


def get_field_name(df: pd.DataFrame, preferred: str, fallback: str) -> str | None:
    """获取DataFrame中的字段名（优先使用preferred，否则使用fallback）.
    
    Args:
        df: DataFrame对象
        preferred: 优先使用的字段名
        fallback: 备用字段名

    Returns:
        字段名字符串，如果都不存在则返回None
    """
    if preferred in df.columns:
        return preferred
    if fallback in df.columns:
        return fallback
    return None


def format_numeric_value(value: Any, default: str = "N/A", precision: int = 2) -> str:
    """格式化数值字段.
    
    Args:
        value: 要格式化的数值
        default: 默认值，默认 "N/A"
        precision: 小数位数，默认2位

    Returns:
        格式化后的字符串
    """
    if pd.isna(value):
        return default
    try:
        return f"{float(value):.{precision}f}"
    except (ValueError, TypeError):
        return default


def filter_stocks_by_code(df: pd.DataFrame) -> pd.DataFrame:
    """筛选股票代码：只保留创业板、沪市、深市.
    
    Args:
        df: 包含股票数据的DataFrame

    Returns:
        筛选后的DataFrame
    """
    code_field = get_field_name(df, "code", "f12")
    if code_field is None:
        return df

    mask = df[code_field].apply(
        lambda x: is_valid_stock_code(x) if pd.notna(x) else False
    )
    return df[mask].copy()


def filter_stocks_by_market_cap(df: pd.DataFrame) -> pd.DataFrame:
    """筛选总市值：只保留100亿到300亿之间的股票.
    
    Args:
        df: 包含股票数据的DataFrame

    Returns:
        筛选后的DataFrame
    """
    market_cap_field = get_field_name(df, MARKET_CAP_FIELD_DB, MARKET_CAP_FIELD_API)
    if market_cap_field is None:
        return df

    # 转换为数值类型
    df[market_cap_field] = pd.to_numeric(df[market_cap_field], errors="coerce")

    # 筛选：保留总市值在100亿到300亿之间的股票
    mask = (
        df[market_cap_field].notna()
        & (df[market_cap_field] >= MARKET_CAP_MIN)
        & (df[market_cap_field] <= MARKET_CAP_MAX)
    )
    return df[mask].copy()


def filter_stocks_by_volume_ratio(df: pd.DataFrame) -> pd.DataFrame:
    """筛选量比：只保留量比大于3的股票.
    
    Args:
        df: 包含股票数据的DataFrame

    Returns:
        筛选后的DataFrame
    """
    volume_ratio_field = get_field_name(df, VOLUME_RATIO_FIELD_DB, VOLUME_RATIO_FIELD_API)
    if volume_ratio_field is None:
        return df

    # 转换为数值类型
    df[volume_ratio_field] = pd.to_numeric(df[volume_ratio_field], errors="coerce")

    # 筛选：保留量比大于3的股票
    mask = (
        df[volume_ratio_field].notna()
        & (df[volume_ratio_field] > VOLUME_RATIO_MIN)
    )
    return df[mask].copy()


def update_stock_count(stock_count: dict[str, int], df: pd.DataFrame) -> None:
    """更新股票出现次数统计.
    
    Args:
        stock_count: 股票出现次数字典
        df: 包含股票数据的DataFrame
    """
    code_field = get_field_name(df, "code", "f12")
    if code_field is None:
        return

    for code in df[code_field]:
        if pd.notna(code):
            code_str = str(code)
            stock_count[code_str] = stock_count.get(code_str, 0) + 1


def format_stock_row(
    row: pd.Series, speed_field: str, stock_count: dict[str, int]
) -> str:
    """格式化单只股票的显示行.
    
    Args:
        row: 股票数据行
        speed_field: 涨速字段名
        stock_count: 股票出现次数字典

    Returns:
        格式化后的字符串
    """
    # 获取基本信息
    code = row.get("code") or row.get("f12", "N/A")
    name = row.get("name") or row.get("f14", "N/A")
    speed = row.get(speed_field, 0)

    # 格式化价格和涨跌幅
    price_str = format_numeric_value(row.get("new_price") or row.get("f2"))
    change_str = format_numeric_value(row.get("change_rate") or row.get("f3"))
    
    # 格式化量比
    volume_ratio_field = get_field_name(
        pd.DataFrame([row]), VOLUME_RATIO_FIELD_DB, VOLUME_RATIO_FIELD_API
    )
    volume_ratio = row.get(volume_ratio_field, 0) if volume_ratio_field else 0
    volume_ratio_str = format_numeric_value(volume_ratio, precision=2)

    # 获取出现次数
    count = stock_count.get(str(code), 0)
    count_str = f" [出现{count}次]"

    return (
        f"  {code:10s} {name:15s} 涨速: {speed:>8.2f}%  "
        f"最新价: {price_str:>10s}  涨跌幅: {change_str:>8s}%  "
        f"量比: {volume_ratio_str:>6s}{count_str}"
    )


def display_stocks(
    df: pd.DataFrame, speed_field: str, threshold: float, stock_count: dict[str, int]
) -> None:
    """显示股票列表.
    
    Args:
        df: 股票数据DataFrame
        speed_field: 涨速字段名
        threshold: 涨速阈值
        stock_count: 股票出现次数字典
    """
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total_unique_stocks = len(stock_count)
    print(
        f"\n[{current_time}] 涨速大于 {threshold} 的股票 "
        f"(创业板/沪市/深市, 总市值100亿~300亿, 量比>{VOLUME_RATIO_MIN}, 累计出现{total_unique_stocks}只不同股票):"
    )
    print("-" * 80)

    if df.empty:
        print("  暂无符合条件的股票")
        return

    # 按涨速降序排列
    df_sorted = df.sort_values(by=speed_field, ascending=False)

    # 显示数据
    for _, row in df_sorted.iterrows():
        print(format_stock_row(row, speed_field, stock_count))


def convert_code_to_sec_id(code: str) -> str:
    """兼容旧接口：请改用 `stock_collector.utils.stock_code.get_sec_id`."""
    code_clean = normalize_stock_code(code)
    return get_sec_id(code_clean)


def save_trade_data_to_log(trade_data: dict, output_path: Path) -> bool:
    """将交易数据保存为日志文件格式.
    
    Args:
        trade_data: fetch_per_second_trade返回的数据字典
        output_path: 输出文件路径
    
    Returns:
        True如果保存成功，False如果失败
    """
    try:
        # 构建日志文件格式的JSON数据
        log_data = {
            "rc": trade_data.get("rc", 0),
            "rt": trade_data.get("rt", 0),
            "svr": 0,
            "lt": 1,
            "full": 1,
            "dlmkts": "",
            "data": {
                "code": trade_data.get("code", ""),
                "market": trade_data.get("market", 0),
                "decimal": trade_data.get("decimal", 2),
                "prePrice": trade_data.get("pre_price", 0.0),
                "details": trade_data.get("details", []),
            }
        }
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(log_data, f, ensure_ascii=False, indent=2)
        
        return True
    except Exception as e:
        print(f"保存交易数据失败: {e}")
        return False


def analyze_stock_and_get_score(
    client: HttpClient, code: str, name: str
) -> dict[str, Any] | None:
    """分析股票并获取购买信号评分.
    
    Args:
        client: HTTP客户端实例
        code: 股票代码
        name: 股票名称
    
    Returns:
        包含评分信息的字典，如果分析失败返回None
    """
    try:
        # ========== 步骤1: 转换股票代码格式 ==========
        # 将标准股票代码（如"600977"）转换为API所需的sec_id格式（如"1.600977"）
        sec_id = convert_code_to_sec_id(code)
        if not sec_id:
            return None  # 代码格式错误，无法继续
        # ============================================
        
        # ========== 步骤2: 获取每秒成交数据 ==========
        # 调用东方财富API获取股票的每秒成交明细数据
        trade_result = fetch_per_second_trade(
            client=client,
            sec_id=sec_id,
            trade_date=None,  # None表示使用当前日期
            use_proxy=False,  # 不使用代理，直接访问
        )
        
        # 检查API调用是否成功
        if not trade_result.get("success", False):
            return None  # API调用失败，无法继续
        # ============================================
        
        # ========== 步骤3: 数据格式转换 ==========
        # fetch_per_second_trade返回的是DataFrame格式，需要转换为日志文件格式
        # 日志文件格式需要details字符串列表，格式: "时间,价格,成交量,字段3,交易类型"
        df = trade_result.get("data", pd.DataFrame())
        if df.empty:
            return None  # 没有交易数据，无法分析
        
        # 将DataFrame转换为details字符串列表
        details = []
        for _, row in df.iterrows():
            # 提取时间字符串（从datetime列）
            if "datetime" in df.columns and pd.notna(row["datetime"]):
                dt = row["datetime"]
                if hasattr(dt, "strftime"):
                    # datetime对象，直接格式化
                    time_str = dt.strftime("%H:%M:%S")
                elif isinstance(dt, str):
                    # 字符串格式，提取时间部分
                    time_str = dt.split()[-1][:8] if " " in dt else dt[:8]
                else:
                    # 其他格式，尝试转换
                    time_str = str(dt)[-8:] if len(str(dt)) >= 8 else "00:00:00"
            else:
                time_str = "00:00:00"  # 默认时间
            
            # 提取其他字段
            price = float(row.get("price", 0.0))
            volume = int(row.get("volume", 0))
            field3 = int(row.get("field3", 0))
            trade_type = int(row.get("trade_type", 0))  # 1=卖出, 2=买入, 4=集合竞价
            
            # 构建details字符串，格式: "时间,价格,成交量,字段3,交易类型"
            detail = f"{time_str},{price:.2f},{volume},{field3},{trade_type}"
            details.append(detail)
        
        if not details:
            return None  # 转换后没有数据，无法分析
        # ============================================
        
        # ========== 步骤4: 保存为临时日志文件 ==========
        # 创建临时日志文件，格式与600977.log相同，供分析模块使用
        with tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False, encoding="utf-8") as tmp_file:
            tmp_path = Path(tmp_file.name)
            
            # 构建日志文件格式的JSON数据
            log_data = {
                "rc": trade_result.get("rc", 0),  # API返回码
                "rt": trade_result.get("rt", 0),  # API响应时间
                "svr": 0,  # 服务器ID（占位符）
                "lt": 1,  # 未知字段（占位符）
                "full": 1,  # 是否完整数据
                "dlmkts": "",  # 未知字段（占位符）
                "data": {
                    "code": trade_result.get("code", code),  # 股票代码
                    "market": trade_result.get("market", 1 if code.startswith("60") else 0),  # 市场代码
                    "decimal": trade_result.get("decimal", 2),  # 价格小数位数
                    "prePrice": trade_result.get("pre_price", 0.0),  # 前收盘价
                    "details": details,  # 交易明细列表
                }
            }
            
            # 写入JSON文件
            json.dump(log_data, tmp_file, ensure_ascii=False, indent=2)
            tmp_file.flush()  # 确保数据写入磁盘
        # ============================================
        
        # ========== 步骤5: 导入分析模块 ==========
        # 注意：这些模块应该在scripts目录下，暂时使用动态导入
        # TODO: 迁移这些模块到合适的包位置
        scripts_dir = Path(__file__).resolve().parent
        import importlib.util
        
        # 动态导入 identify_stock_pattern
        pattern_module_path = scripts_dir / "identify_stock_pattern.py"
        if pattern_module_path.exists():
            spec = importlib.util.spec_from_file_location("identify_stock_pattern", pattern_module_path)
            if spec and spec.loader:
                identify_stock_pattern = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(identify_stock_pattern)
                analyze_stock_pattern = identify_stock_pattern.analyze_stock_pattern
        
        # 动态导入 analyze_buy_signal
        buy_signal_module_path = scripts_dir / "analyze_buy_signal.py"
        if buy_signal_module_path.exists():
            spec = importlib.util.spec_from_file_location("analyze_buy_signal", buy_signal_module_path)
            if spec and spec.loader:
                analyze_buy_signal = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(analyze_buy_signal)
                analyze_fund_flow_trend = analyze_buy_signal.analyze_fund_flow_trend
        
        # 动态导入 buy_signal_scorer
        scorer_module_path = scripts_dir / "buy_signal_scorer.py"
        if scorer_module_path.exists():
            spec = importlib.util.spec_from_file_location("buy_signal_scorer", scorer_module_path)
            if spec and spec.loader:
                buy_signal_scorer = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(buy_signal_scorer)
                calculate_buy_signal_score = buy_signal_scorer.calculate_buy_signal_score
                generate_buy_recommendation = buy_signal_scorer.generate_buy_recommendation
        
        # 从包内导入
        from stock_collector.data import parse_log_file, split_auction_and_trading_data
        # ============================================
        
        # ========== 步骤6: 分析股票模式 ==========
        # 确定市场代码（1=主板，0=创业板/科创板）
        market = 1 if code.startswith("60") else 0
        
        # 调用分析函数，识别股票的交易模式（涨停、跳涨、资金流向等）
        pattern = analyze_stock_pattern(str(tmp_path), market=market)
        # ============================================
        
        # ========== 步骤7: 解析交易数据 ==========
        # 重新解析日志文件（虽然已经解析过，但为了保持一致性）
        data = parse_log_file(str(tmp_path))
        details_list = data['data']['details']
        
        # 拆分集合竞价和连续交易数据
        # auction_data: 集合竞价数据（trade_type=4）
        # trading_data: 连续交易数据（trade_type=1卖出, 2买入）
        _, trading_data = split_auction_and_trading_data(details_list)
        # ============================================
        
        # ========== 步骤8: 分析资金流向趋势 ==========
        # 将交易数据按时间段分组，分析每个时段的资金流向
        # 返回各时段的买入量、卖出量、净流入等信息
        period_flows = analyze_fund_flow_trend(trading_data)
        # ============================================
        
        # ========== 步骤9: 计算购买信号评分 ==========
        # 根据资金流向、价格走势等多个维度计算综合评分（0-100分）
        score, reasons = calculate_buy_signal_score(pattern, period_flows)
        
        # 根据评分生成购买建议（如"强烈建议购买"、"谨慎购买"等）
        level, detail = generate_buy_recommendation(score, pattern)
        # ============================================
        
        # ========== 步骤10: 清理临时文件 ==========
        # 删除临时日志文件，释放磁盘空间
        try:
            tmp_path.unlink()
        except:
            pass  # 如果删除失败，忽略错误（可能是文件已被删除）
        # ============================================
        
        # 获取当前价格（最新成交价，即DataFrame中最后一条记录的price）
        current_price = 0.0
        if not df.empty and "price" in df.columns:
            # 获取最后一条记录的price作为当前价格
            current_price = float(df.iloc[-1]["price"])
        elif pattern.closing_price > 0:
            # 如果没有DataFrame数据，使用收盘价作为当前价格
            current_price = pattern.closing_price
        
        return {
            "code": code,
            "name": name,
            "score": score,
            "level": level,
            "detail": detail,
            "reasons": reasons,
            "net_inflow_ratio": pattern.net_inflow_ratio,
            "price_change": (pattern.closing_price - pattern.opening_price) / pattern.opening_price * 100 if pattern.opening_price > 0 else 0,
            "opening_price": pattern.opening_price,
            "closing_price": pattern.closing_price,
            "current_price": current_price,
        }
        
    except Exception as e:
        print(f"分析股票 {code} 失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def append_to_focus_file(stock_info: dict[str, Any]) -> None:
    """将股票信息追加到重点关注文件.
    
    Args:
        stock_info: 股票信息字典
    """
    try:
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        with open(FOCUS_STOCKS_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n[{current_time}] {stock_info['code']} {stock_info['name']}\n")
            f.write(f"  当前价格: {stock_info['current_price']:.2f}元\n")
            f.write(f"  评分: {stock_info['score']:.1f}/100 ({stock_info['level']})\n")
            f.write(f"  净流入比例: {stock_info['net_inflow_ratio']:+.2f}%\n")
            f.write(f"  价格变化: {stock_info['price_change']:+.2f}%\n")
            f.write(f"  开盘价: {stock_info['opening_price']:.2f}元, 收盘价: {stock_info['closing_price']:.2f}元\n")
            f.write(f"  建议: {stock_info['detail']}\n")
            f.write("-" * 80 + "\n")
        
        print(f"  ✓ 已追加到重点关注文件: {FOCUS_STOCKS_FILE}")
    except Exception as e:
        print(f"  ✗ 追加到重点关注文件失败: {e}")


def display_summary(stock_count: dict[str, int]) -> None:
    """显示统计摘要.
    
    Args:
        stock_count: 股票出现次数字典
    """
    print("\n\n监控已停止")
    print("\n统计摘要:")
    print("-" * 80)

    if not stock_count:
        print("  未监控到任何股票")
        print("=" * 80)
        return

    # 按出现次数排序
    sorted_stocks = sorted(stock_count.items(), key=lambda x: x[1], reverse=True)
    print(f"共监控到 {len(sorted_stocks)} 只不同的股票:")

    # 显示前N只
    display_count = min(len(sorted_stocks), SUMMARY_DISPLAY_LIMIT)
    for code, count in sorted_stocks[:display_count]:
        print(f"  {code:10s}: 出现 {count:>4d} 次")

    if len(sorted_stocks) > SUMMARY_DISPLAY_LIMIT:
        print(f"  ... 还有 {len(sorted_stocks) - SUMMARY_DISPLAY_LIMIT} 只股票")

    print("=" * 80)


def fetch_and_process_data(
    client: HttpClient, threshold: float
) -> tuple[pd.DataFrame, str]:
    """获取并处理股票数据.
    
    Args:
        client: HTTP客户端实例
        threshold: 涨速阈值（百分比）

    Returns:
        (筛选后的DataFrame, 涨速字段名) 元组
    """
    # 获取数据
    result = fetch_today_market_overview_page(
        client=client,
        page_num=1,
        page_size=PAGE_SIZE,
        order=SORT_ORDER_DESC,
        sort_field=SPEED_FIELD_API,
        use_proxy=False,
    )

    page_df = result.get("data", pd.DataFrame())
    if page_df.empty:
        return pd.DataFrame(), ""

    # 字段映射
    if FIELD_NAME_MAPPING:
        page_df = page_df.rename(columns=FIELD_NAME_MAPPING)

    # 确定涨速字段名
    speed_field = get_field_name(page_df, SPEED_FIELD_DB, SPEED_FIELD_API)
    if speed_field is None:
        return pd.DataFrame(), ""

    # 转换为数值类型并筛选
    page_df[speed_field] = pd.to_numeric(page_df[speed_field], errors="coerce")
    filtered_df = page_df[page_df[speed_field] > threshold].copy()

    # 筛选股票代码
    filtered_df = filter_stocks_by_code(filtered_df)

    # 筛选总市值
    filtered_df = filter_stocks_by_market_cap(filtered_df)

    # 筛选量比
    filtered_df = filter_stocks_by_volume_ratio(filtered_df)

    return filtered_df, speed_field


def monitor_speed_increase(threshold: float = 5.0, interval: float = 1.0) -> None:
    """监控涨速大于指定阈值的股票.
    
    Args:
        threshold: 涨速阈值（百分比），默认5.0
        interval: 基础获取间隔（秒），默认1.0秒
    """
    # 初始化HTTP客户端（用于API请求）
    client = HttpClient()
    
    # 股票出现次数统计（用于跟踪哪些股票频繁出现）
    stock_count: dict[str, int] = {}
    
    # ========== 间隔控制策略 ==========
    # 成功获取数据时：使用固定间隔，保持稳定监控频率
    success_interval = Interval(base_interval=interval, incremental=False, variance=0.0)
    
    # 未获取到数据时：使用递增退避，避免无效API调用
    # variance=0.5 表示有0.5秒的随机浮动，避免请求过于规律
    fail_interval = Interval(base_interval=interval, incremental=False, variance=0.5)
    
    # 连续未获取到符合条件数据的次数（用于计算退避倍数）
    fail_count = 0
    # ================================

    try:
        print(f"开始监控涨速大于 {threshold} 的股票（基础间隔 {interval} 秒）")
        print("筛选范围:")
        print("  - 市场: 创业板(30开头)、沪市(60开头)、深市(00开头)")
        print(
            f"  - 总市值: {MARKET_CAP_MIN/100_000_000:.0f}亿 ~ {MARKET_CAP_MAX/100_000_000:.0f}亿"
        )
        print(f"  - 量比: > {VOLUME_RATIO_MIN}")
        print("=" * 80)

        # ========== 主监控循环 ==========
        while True:
            try:
                # 步骤1: 获取并处理数据
                # 从东方财富API获取涨速排序的第一页数据（20条）
                filtered_df, speed_field = fetch_and_process_data(client, threshold)

                # 步骤2: 判定是否有符合条件的数据
                has_valid_data = speed_field != "" and not filtered_df.empty
                
                if not has_valid_data:
                    # 没有符合条件的数据
                    if speed_field == "":
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] 未找到涨速字段")
                    else:
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] 本次未找到符合条件的股票")
                    fail_count += 1  # 增加失败计数，触发退避策略
                    
                else:
                    # 有符合条件的数据，进行处理
                    
                    # 步骤3: 更新统计信息（记录股票出现次数）
                    update_stock_count(stock_count, filtered_df)
                    
                    # 步骤4: 显示符合条件的股票列表
                    display_stocks(filtered_df, speed_field, threshold, stock_count)
                    
                    # 步骤5: 对符合条件的股票进行深度分析和评分
                    code_field = get_field_name(filtered_df, "code", "f12")
                    name_field = get_field_name(filtered_df, "name", "f14")
                    
                    if code_field and name_field:
                        print("\n开始分析符合条件的股票...")
                        
                        # 遍历每只符合条件的股票
                        for _, row in filtered_df.iterrows():
                            code = str(row.get(code_field, "")).strip()
                            name = str(row.get(name_field, "")).strip()
                            
                            # 跳过无效的股票代码或名称
                            if not code or not name:
                                continue
                            
                            # 显示分析进度
                            print(f"  分析 {code} {name}...", end=" ", flush=True)
                            
                            # 调用分析函数获取评分
                            stock_info = analyze_stock_and_get_score(client, code, name)
                            
                            if stock_info:
                                # 分析成功，显示结果
                                print(f"✓ 评分: {stock_info['score']:.1f}/100 ({stock_info['level']})")
                                
                                # 只输出可购买标的（评分>=60分，即"建议购买"或"强烈建议购买"）
                                if stock_info['score'] >= 60:
                                    # 将结果追加到重点关注文件
                                    append_to_focus_file(stock_info)
                                else:
                                    print(f"  (评分低于60分，未写入重点关注文件)")
                            else:
                                # 分析失败
                                print("✗ 分析失败")
                    
                    print("=" * 80)
                    
                    # 成功后重置失败计数，使用固定间隔
                    fail_count = 0

            except KeyboardInterrupt:
                # 用户中断（Ctrl+C），安全退出
                display_summary(stock_count)
                break
                
            except Exception as e:
                # 捕获其他异常，记录错误但继续监控
                print(
                    f"\n[{datetime.now().strftime('%H:%M:%S')}] 获取数据失败: {e}"
                )
                fail_count += 1  # 异常也视为未获取到符合条件数据

            # 步骤6: 计算下一次的等待间隔
            try:
                if fail_count == 0:
                    # 成功获取数据：使用固定间隔模式（无浮动）
                    success_interval.sleep()
                else:
                    # 未获取到数据：使用递增退避策略
                    # 退避倍数：1x、2x、4x，超过3次后固定4x
                    multiplier = min(2 ** (fail_count - 1), 4)
                    fail_interval.sleep(multiplier)
            except KeyboardInterrupt:
                # 在等待期间用户中断（Ctrl+C），安全退出
                display_summary(stock_count)
                break
            except Exception as e:
                # 等待期间发生异常（如系统错误），记录但继续监控
                print(
                    f"\n[{datetime.now().strftime('%H:%M:%S')}] 等待期间发生异常: {e}"
                )
                # 继续循环，不增加fail_count，避免无限退避
        # ================================

    finally:
        client.close()


def main() -> None:
    """主函数：解析命令行参数并启动监控."""
    parser = argparse.ArgumentParser(
        description="监控涨速大于指定阈值的股票并自动评分",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 监控涨速大于5%的股票，每1秒检查一次
  python scripts/monitor_speed_increase.py --threshold 5.0 --interval 1.0
  
  # 监控涨速大于3%的股票，每2秒检查一次
  python scripts/monitor_speed_increase.py --threshold 3.0 --interval 2.0
  
  # 使用默认参数（threshold=5.0, interval=1.0）
  python scripts/monitor_speed_increase.py

输出文件:
  重点关注股票信息会保存到: data/focus_stocks.txt
        """
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=5.0,
        help="涨速阈值（百分比），默认: 5.0。值越大筛选越严格",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="监控间隔（秒），默认: 1.0。值越小监控频率越高",
    )

    args = parser.parse_args()
    
    # 启动监控
    monitor_speed_increase(threshold=args.threshold, interval=args.interval)


if __name__ == "__main__":
    main()
