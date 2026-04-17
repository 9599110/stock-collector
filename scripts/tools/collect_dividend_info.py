#!/usr/bin/env python3
"""
分红信息采集工具脚本
从东方财富API获取股票分红信息，存储到stock_dividends表，用于前复权计算
"""

from __future__ import annotations

import sys
import re
import time
from typing import Optional, List, Dict, Any, Union

import pandas as pd
import typer

# 项目路径设置（必须在最前面）
from stock_collector.utils.script_utils import setup_project_path

setup_project_path()

# 标准库
from datetime import datetime

# 第三方库
# pandas、typer已导入

# 核心模块
from stock_collector.data.dividend_data_manager import DividendDataManager
from stock_collector.utils.Logger import get_logger
from stock_collector.providers.eastmoney.api.dividend_info import (
    get_dividend_info,
    get_dividend_info_hsf10,
    get_dividend_info_datacenter,
)
from stock_collector.core.http_client import HttpClient
from stock_collector.utils.interval import Interval, sleep_interval

logger = get_logger(__name__)

# 预编译正则表达式（性能优化）
_RE_CASH_1 = re.compile(r"每10股派([\d.]+)元")
_RE_CASH_2 = re.compile(r"10派([\d.]+)(?:元)?")
_RE_CASH_3 = re.compile(r"派([\d.]+)元")
_RE_BONUS_1 = re.compile(r"每10股送([\d.]+)股")
_RE_BONUS_2 = re.compile(r"10送([\d.]+)(?:股)?")
_RE_BONUS_3 = re.compile(r"送([\d.]+)股")
_RE_TRANSFER_1 = re.compile(r"每10股转增([\d.]+)股")
_RE_TRANSFER_2 = re.compile(r"10转(?:增)?([\d.]+)(?:股)?")
_RE_TRANSFER_3 = re.compile(r"转增([\d.]+)股")
_RE_TRANSFER_4 = re.compile(r"转([\d.]+)股")
_RE_YEAR = re.compile(r"(\d{4})")

app = typer.Typer(help="分红信息采集工具")


def _parse_date_field(value: Any) -> Optional[str]:
    """
    解析日期字段，支持多种格式
    
    Args:
        value: 日期值（可能是字符串、datetime或None）
    
    Returns:
        格式化的日期字符串（YYYY-MM-DD）或None
    """
    if pd.isna(value) or value is None or str(value).strip() == "" or str(value).strip().lower() == "null":
        return None
    
    try:
        date_str = str(value).strip()
        # 处理 "YYYY-MM-DD HH:mm:ss" 格式
        if " " in date_str:
            date_str = date_str.split(" ")[0]
        
        # 处理 "YYYYMMDD" 格式
        if len(date_str) == 8 and date_str.isdigit():
            return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
        
        # 尝试pandas解析
        dt = pd.to_datetime(date_str)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return None


def _parse_plan_profile(profile: str) -> Dict[str, float]:
    """
    解析分配方案，提取每10股派现、送股、转增等信息
    
    支持多种格式：
    - "每10股派1.5元"
    - "每10股送2股转增3股"
    - "派1.5元(含税)"
    - "10派1.5"
    - "10送2转3"
    
    Args:
        profile: 分配方案字符串
    
    Returns:
        包含 cash_per_10, stock_bonus_per_10, transfer_per_10 的字典
    """
    result = {
        "cash_per_10": 0.0,
        "stock_bonus_per_10": 0.0,
        "transfer_per_10": 0.0,
    }
    
    if not profile or pd.isna(profile):
        return result
    
    profile_str = str(profile).strip()
    
    # 如果不分配不转增，直接返回
    if "不分配" in profile_str and "不转增" in profile_str:
        return result
    if profile_str.lower() in ["不分配", "不转增", "不分配不转增", ""]:
        return result
    
    # 匹配现金分红（多种格式）- 使用预编译的正则表达式
    # 格式1: "每10股派X元" 或 "每10股派X元(含税)"
    cash_match1 = _RE_CASH_1.search(profile_str)
    if cash_match1:
        try:
            result["cash_per_10"] = float(cash_match1.group(1))
        except ValueError:
            pass
    
    # 格式2: "10派X" 或 "10派X元"
    if not result["cash_per_10"]:
        cash_match2 = _RE_CASH_2.search(profile_str)
        if cash_match2:
            try:
                result["cash_per_10"] = float(cash_match2.group(1))
            except ValueError:
                pass
    
    # 格式3: "派X元(含税)" 或 "派X元"（假设是每10股）
    if not result["cash_per_10"]:
        cash_match3 = _RE_CASH_3.search(profile_str)
        if cash_match3 and "每10股" not in profile_str:  # 避免重复匹配
            try:
                result["cash_per_10"] = float(cash_match3.group(1))
            except ValueError:
                pass
    
    # 匹配送股（多种格式）
    # 格式1: "每10股送X股"
    bonus_match1 = _RE_BONUS_1.search(profile_str)
    if bonus_match1:
        try:
            result["stock_bonus_per_10"] = float(bonus_match1.group(1))
        except ValueError:
            pass
    
    # 格式2: "10送X" 或 "10送X股"
    if not result["stock_bonus_per_10"]:
        bonus_match2 = _RE_BONUS_2.search(profile_str)
        if bonus_match2:
            try:
                result["stock_bonus_per_10"] = float(bonus_match2.group(1))
            except ValueError:
                pass
    
    # 格式3: "送X股"（假设是每10股）
    if not result["stock_bonus_per_10"]:
        bonus_match3 = _RE_BONUS_3.search(profile_str)
        if bonus_match3 and "每10股" not in profile_str:  # 避免重复匹配
            try:
                result["stock_bonus_per_10"] = float(bonus_match3.group(1))
            except ValueError:
                pass
    
    # 匹配转增（多种格式）
    # 格式1: "每10股转增X股" 或 "转增X股"
    transfer_match1 = _RE_TRANSFER_1.search(profile_str)
    if transfer_match1:
        try:
            result["transfer_per_10"] = float(transfer_match1.group(1))
        except ValueError:
            pass
    
    # 格式2: "10转X" 或 "10转增X" 或 "10转X股"
    if not result["transfer_per_10"]:
        transfer_match2 = _RE_TRANSFER_2.search(profile_str)
        if transfer_match2:
            try:
                result["transfer_per_10"] = float(transfer_match2.group(1))
            except ValueError:
                pass
    
    # 格式3: "转增X股"（假设是每10股）
    if not result["transfer_per_10"]:
        transfer_match3 = _RE_TRANSFER_3.search(profile_str)
        if transfer_match3 and "每10股" not in profile_str:  # 避免重复匹配
            try:
                result["transfer_per_10"] = float(transfer_match3.group(1))
            except ValueError:
                pass
    
    # 格式4: "转X股"
    if not result["transfer_per_10"]:
        transfer_match4 = _RE_TRANSFER_4.search(profile_str)
        if transfer_match4 and "转增" not in profile_str and "10转" not in profile_str:  # 避免与转增混淆
            try:
                result["transfer_per_10"] = float(transfer_match4.group(1))
            except ValueError:
                pass
    
    return result


def normalize_dividend_data(
    df: pd.DataFrame,
    code: str,
    source: str,
) -> List[Dict[str, Any]]:
    """
    标准化分红数据，转换为数据库格式（支持新接口格式）
    
    Args:
        df: 原始分红数据DataFrame
        code: 股票代码（6位数字）
        source: 数据来源（"hsf10" 或 "datacenter"）
    
    Returns:
        标准化后的分红数据列表
    """
    if df.empty:
        return []
    
    normalized_data = []
    
    for _, row in df.iterrows():
        # 提取基本信息（使用新接口的字段名）
        info_code = str(row.get("INFO_CODE", "")).strip()
        if not info_code or info_code.lower() == "null":
            logger.warning(f"跳过无效记录（缺少INFO_CODE）: {dict(row)}")
            continue
        
        security_name = str(row.get("SECURITY_NAME_ABBR", "")).strip() if pd.notna(row.get("SECURITY_NAME_ABBR")) else None
        
        # 公告日期（必需字段）
        notice_date = _parse_date_field(row.get("NOTICE_DATE"))
        if not notice_date:
            logger.warning(f"跳过无效记录（缺少NOTICE_DATE）: INFO_CODE={info_code}")
            continue
        
        # 除权除息日（可能为null，在预案阶段）
        ex_date = _parse_date_field(row.get("EX_DIVIDEND_DATE"))
        
        # 其他日期字段
        equity_record_date = _parse_date_field(row.get("EQUITY_RECORD_DATE"))
        pay_cash_date = _parse_date_field(row.get("PAY_CASH_DATE"))
        report_time = _parse_date_field(row.get("REPORT_TIME"))
        
        # 分配进度
        assign_progress = str(row.get("ASSIGN_PROGRESS", "")).strip() if pd.notna(row.get("ASSIGN_PROGRESS")) else None
        
        # 是否不分配
        is_unassign = 0
        is_unassign_str = str(row.get("IS_UNASSIGN", "0")).strip()
        if is_unassign_str == "1" or is_unassign_str.lower() == "true":
            is_unassign = 1
        
        # 分配方案（根据东方财富F10页面的处理方式，综合分析三个字段）
        # IMPL_PLAN_NEWPROFILE: 新分配方案（修正后的方案，优先级最高）
        # NEW_PROFILE: 最新分配方案（次优先级）
        # IMPL_PLAN_PROFILE: 原分配方案（预案或实施方案，优先级最低）
        impl_plan_newprofile = str(row.get("IMPL_PLAN_NEWPROFILE", "")).strip() if pd.notna(row.get("IMPL_PLAN_NEWPROFILE")) else None
        new_profile = str(row.get("NEW_PROFILE", "")).strip() if pd.notna(row.get("NEW_PROFILE")) else None
        impl_plan_profile = str(row.get("IMPL_PLAN_PROFILE", "")).strip() if pd.notna(row.get("IMPL_PLAN_PROFILE")) else None
        
        # 解析分配方案，提取每10股派现、送股、转增
        # 优先级：IMPL_PLAN_NEWPROFILE > NEW_PROFILE > IMPL_PLAN_PROFILE
        # 如果前一个字段有数据，就不再使用后面的字段
        plan_info = {}
        if impl_plan_newprofile and impl_plan_newprofile.lower() not in ["", "null", "none", "不分配不转增"]:
            plan_info = _parse_plan_profile(impl_plan_newprofile)
            # 如果解析结果为空，尝试下一个字段
            if not plan_info.get("cash_per_10") and not plan_info.get("stock_bonus_per_10") and not plan_info.get("transfer_per_10"):
                plan_info = {}
        
        if not plan_info.get("cash_per_10") and not plan_info.get("stock_bonus_per_10") and not plan_info.get("transfer_per_10"):
            if new_profile and new_profile.lower() not in ["", "null", "none", "不分配不转增"]:
                plan_info = _parse_plan_profile(new_profile)
                # 如果解析结果为空，尝试下一个字段
                if not plan_info.get("cash_per_10") and not plan_info.get("stock_bonus_per_10") and not plan_info.get("transfer_per_10"):
                    plan_info = {}
        
        if not plan_info.get("cash_per_10") and not plan_info.get("stock_bonus_per_10") and not plan_info.get("transfer_per_10"):
            if impl_plan_profile and impl_plan_profile.lower() not in ["", "null", "none", "不分配不转增"]:
                plan_info = _parse_plan_profile(impl_plan_profile)
        
        # 如果所有字段都解析失败，记录警告
        if not plan_info.get("cash_per_10") and not plan_info.get("stock_bonus_per_10") and not plan_info.get("transfer_per_10"):
            if not is_unassign:  # 如果不分配标志为0，说明应该有分红但解析失败
                logger.warning(f"无法解析分红方案（可能格式不标准）: INFO_CODE={info_code}, IMPL_PLAN_NEWPROFILE={impl_plan_newprofile}, NEW_PROFILE={new_profile}, IMPL_PLAN_PROFILE={impl_plan_profile}")
        
        # 报告期
        report_date = str(row.get("REPORT_DATE", "")).strip() if pd.notna(row.get("REPORT_DATE")) else None
        
        # 从报告期中提取年度（如果可能）
        plan_year = None
        if report_date:
            # 尝试从 "2025半年报" 中提取年份（使用预编译的正则表达式）
            year_match = _RE_YEAR.search(report_date)
            if year_match:
                try:
                    plan_year = int(year_match.group(1))
                except ValueError:
                    pass
            # 如果无法从report_date提取，尝试从notice_date提取
            if not plan_year and notice_date:
                try:
                    plan_year = int(notice_date[:4])
                except ValueError:
                    pass
        
        # 构建标准化数据
        data = {
            "info_code": info_code,
            "security_name": security_name,
            "notice_date": notice_date,
            "report_date": report_date,
            "report_time": report_time,
            "plan_year": plan_year,
            "assign_progress": assign_progress,
            "equity_record_date": equity_record_date,
            "ex_date": ex_date,  # 可能为None
            "pay_cash_date": pay_cash_date,
            "is_unassign": is_unassign,
            "total_dividend": float(row.get("TOTAL_DIVIDEND", 0) or 0),
            "total_dividend_a": float(row.get("TOTAL_DIVIDEND_A", 0) or 0),
            "cash_per_10": plan_info.get("cash_per_10", 0.0),
            "stock_bonus_per_10": plan_info.get("stock_bonus_per_10", 0.0),
            "transfer_per_10": plan_info.get("transfer_per_10", 0.0),
            "impl_plan_profile": impl_plan_profile,
            "new_profile": new_profile or impl_plan_newprofile,  # 保存最有价值的分配方案描述
            "assign_object": str(row.get("ASSIGN_OBJECT", "")).strip() if pd.notna(row.get("ASSIGN_OBJECT")) else None,
            "rights_ratio": float(row.get("RIGHTS_RATIO", 0) or 0),
            "rights_price": float(row.get("RIGHTS_PRICE", 0) or 0),
            "src": source,
        }
        
        normalized_data.append(data)
    
    logger.info(f"标准化分红数据: code={code}, 原始记录数={len(df)}, 有效记录数={len(normalized_data)}")
    return normalized_data


def collect_stock_dividend_info(
    stock_code: str,
    use_proxy: bool = True,
    prefer_hsf10: bool = False,  # 默认使用datacenter接口（更稳定、数据更全）
    client: Optional[HttpClient] = None,
    async_exec: bool = False,  # 是否异步执行存库任务
    dividend_manager: Optional[DividendDataManager] = None,  # 分红数据管理器实例，如果为None则创建新实例
) -> Union[int, tuple[int, Optional[Any]]]:
    """
    采集单只股票的分红信息
    
    Args:
        stock_code: 股票代码（6位数字），例如 "600519" 或 "002905"
        use_proxy: 是否使用代理，默认True
        prefer_hsf10: 是否优先使用HSF10接口，默认True
        client: HttpClient实例，如果为None则创建新实例
        async_exec: 是否异步执行存库任务，默认 False
                   - True: 将存库任务提交到线程池异步执行，返回 (success_count, future) 元组
                   - False: 同步执行存库任务，等待完成后返回 success_count
        dividend_manager: 分红数据管理器实例，如果为None则创建新实例（推荐传入复用实例）
    
    Returns:
        如果 async_exec=False，返回成功插入的记录数
        如果 async_exec=True，返回 (success_count, future) 元组，future 可以通过 result() 获取结果
    """
    total_start_time = time.time()
    
    # 初始化分红数据管理器（如果未传入则创建新实例）
    should_close_manager = False
    if dividend_manager is None:
        dividend_manager = DividendDataManager()
        should_close_manager = True
    
    try:
        # 创建或使用传入的HttpClient
        if client is None:
            api_client = HttpClient(load_proxies_from_file=use_proxy)
            should_close = True
        else:
            api_client = client
            should_close = False
        
        try:
            # 获取分红信息（自动选择最佳接口）
            api_start_time = time.time()
            df = get_dividend_info(
                symbol=stock_code,
                client=api_client,
                use_proxy=use_proxy,
                prefer_hsf10=prefer_hsf10,
            )
            api_elapsed = time.time() - api_start_time
            
            if df.empty:
                logger.warning(f"股票 {stock_code} 无分红信息或获取失败")
                # 异步模式固定启用，返回元组格式保持一致
                return (0, None)
            
            # 标准化数据（根据实际使用的接口确定来源）
            normalize_start_time = time.time()
            source = "hsf10" if (prefer_hsf10 and not df.empty) else "datacenter"
            normalized_data = normalize_dividend_data(df, stock_code, source)
            normalize_elapsed = time.time() - normalize_start_time
            
            if not normalized_data:
                logger.warning(f"股票 {stock_code} 的分红数据标准化后为空")
                # 异步模式固定启用，返回元组格式保持一致
                return (0, None)
            
            # 批量插入数据库（使用UPSERT，避免重复）
            db_start_time = time.time()
            result = dividend_manager.batch_insert(
                code=stock_code,
                data_list=normalized_data,
                replace=True,  # 使用ON DUPLICATE KEY UPDATE
                async_exec=async_exec,  # 异步执行存库任务
            )
            db_elapsed = time.time() - db_start_time
            
            total_elapsed = time.time() - total_start_time
            
            # 性能分析日志（仅在DEBUG级别显示详细时间）
            if logger.level <= 10:  # DEBUG
                logger.debug(
                    f"性能分析 - 股票 {stock_code}: "
                    f"API请求={api_elapsed:.2f}s, "
                    f"数据标准化={normalize_elapsed:.2f}s, "
                    f"数据库插入={db_elapsed:.2f}s, "
                    f"总计={total_elapsed:.2f}s"
                )
            
            if async_exec:
                # 异步模式：result 是 Future 对象
                from concurrent.futures import Future
                if isinstance(result, Future):
                    logger.info(f"✓ 存库任务已提交（异步）: {stock_code}, 数据量={len(normalized_data)}")
                    return (len(normalized_data), result)  # 返回数据量和 Future
                else:
                    # Future 为 None 或提交失败
                    logger.warning(f"存库任务提交失败（异步）: {stock_code}")
                    return (0, None)
            else:
                # 同步模式：result 是成功插入的记录数
                success_count = result
                logger.info(f"✓ 成功采集股票 {stock_code} 的分红信息: {success_count} 条记录")
                return success_count
            
        finally:
            # 如果创建了新的HttpClient，关闭它
            if should_close:
                api_client.close()
    
    finally:
        # 只有在函数内部创建的管理器才关闭（避免关闭外部传入的共享实例）
        if should_close_manager:
            dividend_manager.close()


@app.command()
def collect(
    code: str = typer.Argument(..., help="股票代码（6位数字），例如：600519"),
    use_proxy: bool = typer.Option(True, "--use-proxy/--no-proxy", help="是否使用代理"),
    prefer_hsf10: bool = typer.Option(False, "--prefer-hsf10/--no-prefer-hsf10", help="是否优先使用HSF10接口（默认使用datacenter接口）"),
):
    """
    采集指定股票的分红信息
    """
    try:
        success_count = collect_stock_dividend_info(
            stock_code=code,
            use_proxy=use_proxy,
            prefer_hsf10=prefer_hsf10,
        )
        
        if success_count > 0:
            logger.info(f"✓ 采集完成: 股票 {code}, 成功插入 {success_count} 条记录")
            typer.echo(f"✓ 采集完成: 股票 {code}, 成功插入 {success_count} 条记录")
        else:
            logger.warning(f"✗ 采集失败或无数据: 股票 {code}")
            typer.echo(f"✗ 采集失败或无数据: 股票 {code}")
            sys.exit(1)
    
    except Exception as e:
        logger.error(f"执行失败: {str(e)}", exc_info=True)
        typer.echo(f"✗ 执行失败: {str(e)}")
        sys.exit(1)


@app.command()
def batch(
    codes: str = typer.Argument(..., help="股票代码列表（逗号分隔），例如：600519,002905,300345"),
    use_proxy: bool = typer.Option(True, "--use-proxy/--no-proxy", help="是否使用代理"),
    prefer_hsf10: bool = typer.Option(False, "--prefer-hsf10/--no-prefer-hsf10", help="是否优先使用HSF10接口（默认使用datacenter接口）"),
    interval: float = typer.Option(1.0, "--interval", "-i", help="请求间隔（秒）"),
    variance: float = typer.Option(0.3, "--variance", "-v", help="间隔随机波动范围（0-1）"),
):
    """
    批量采集多只股票的分红信息
    """
    # 解析股票代码列表
    stock_codes = [code.strip() for code in codes.split(",") if code.strip()]
    
    if not stock_codes:
        logger.error("未指定有效的股票代码")
        typer.echo("✗ 未指定有效的股票代码")
        sys.exit(1)
    
    logger.info(f"开始批量采集分红信息: {len(stock_codes)} 只股票")
    typer.echo(f"开始批量采集分红信息: {len(stock_codes)} 只股票")
    
    # 创建HttpClient（共享连接，提高效率）
    api_client = HttpClient(load_proxies_from_file=use_proxy)
    
    # 创建时间间隔工具（避免频繁请求）
    sleep_interval_obj = Interval(base_interval=interval, variance=variance)
    
    total_success = 0
    total_failed = 0
    
    try:
        for i, stock_code in enumerate(stock_codes, 1):
            logger.info(f"[{i}/{len(stock_codes)}] 采集股票 {stock_code} 的分红信息...")
            
            try:
                success_count = collect_stock_dividend_info(
                    stock_code=stock_code,
                    use_proxy=use_proxy,
                    prefer_hsf10=prefer_hsf10,
                    client=api_client,  # 共享HttpClient
                )
                
                if success_count > 0:
                    total_success += success_count
                    logger.info(f"✓ [{i}/{len(stock_codes)}] 股票 {stock_code}: {success_count} 条记录")
                else:
                    total_failed += 1
                    logger.warning(f"✗ [{i}/{len(stock_codes)}] 股票 {stock_code}: 无数据或失败")
            
            except Exception as e:
                total_failed += 1
                logger.error(f"✗ [{i}/{len(stock_codes)}] 股票 {stock_code} 采集失败: {str(e)}")
            
            # 请求间隔（最后一条记录不需要等待）
            if i < len(stock_codes):
                sleep_interval_obj.sleep()
        
        logger.info(f"批量采集完成: 成功 {total_success} 条记录, 失败 {total_failed} 只股票")
        typer.echo(f"批量采集完成: 成功 {total_success} 条记录, 失败 {total_failed} 只股票")
    
    finally:
        api_client.close()


@app.command()
def query(
    code: Optional[str] = typer.Option(None, "--code", "-c", help="股票代码（6位数字）"),
    start_date: Optional[str] = typer.Option(None, "--start-date", "-s", help="开始日期（YYYY-MM-DD）"),
    end_date: Optional[str] = typer.Option(None, "--end-date", "-e", help="结束日期（YYYY-MM-DD）"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="输出文件路径（CSV格式）"),
):
    """
    查询分红信息
    """
    try:
        # 初始化分红数据管理器
        dividend_manager = DividendDataManager()
        
        try:
            # 查询数据
            df = dividend_manager.query(
                code=code,
                start_date=start_date,
                end_date=end_date,
                order_by="ex_date ASC",
            )
            
            if df.empty:
                logger.info("未找到分红数据")
                typer.echo("未找到分红数据")
                return
            
            # 输出到控制台
            logger.info(f"找到 {len(df)} 条分红记录")
            typer.echo(f"\n找到 {len(df)} 条分红记录:\n")
            typer.echo(df.to_string(index=False))
            
            # 如果指定了输出文件，保存为CSV
            if output:
                df.to_csv(output, index=False, encoding="utf-8-sig")
                logger.info(f"数据已保存到: {output}")
                typer.echo(f"\n数据已保存到: {output}")
        
        finally:
            dividend_manager.close()
    
    except Exception as e:
        logger.error(f"查询失败: {str(e)}", exc_info=True)
        typer.echo(f"✗ 查询失败: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    app()

