"""东方财富-沪深京 A 股行情总览批量采集模块.

本模块提供多页循环采集功能，基于 today_market_overview.py 的单页接口实现批量采集。
"""

from __future__ import annotations

import math
import random
import time
from datetime import date, datetime
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ....config import load_config
from ....core.http_client import HttpClient
from ....core.storage import create_storage, MySQLStorage
from ....core.table_meta import TABLE_TODAY_MARKET_OVERVIEW
from ....utils.Logger import get_logger
from ....utils.interval import sleep_interval
from ....utils.stock_code import get_market_code, normalize_stock_code
from ..api.today_market_overview import (
    fetch_today_market_overview_page,
)
from ..utils import create_http_client_if_needed as _create_http_client_if_needed_shared

logger = get_logger(__name__)

# 从表定义中构建字段映射字典（f字段 -> 数据库字段）
# 根据 columns 定义中的 api_field 属性构建映射
FIELD_NAME_MAPPING: Dict[str, str] = {}
columns = TABLE_TODAY_MARKET_OVERVIEW.get("columns", {})
for db_field, field_meta in columns.items():
    api_field = field_meta.get("api_field")
    if api_field:
        FIELD_NAME_MAPPING[api_field] = db_field

if not FIELD_NAME_MAPPING:
    logger.warning("未找到任何 api_field 映射，请检查 TABLE_TODAY_MARKET_OVERVIEW 定义")
else:
    logger.debug(f"构建字段映射: {len(FIELD_NAME_MAPPING)} 个字段")

# 字段类型定义（用于数据清洗）
CHANGE_RATE_FIELDS = [
    "change_rate", "speed_increase_60", "speed_increase_all", 
    "roe_weight", "toi_yoy_ratio", "netprofit_yoy_ratio"
]

FLOAT_FIELDS = [
    "new_price", "ups_downs", "amplitude", "turnoverrate", "dtsyl", "volume_ratio",
    "speed_increase_5", "open_price", "high_price", "low_price", "pre_close_price",
    "speed_increase", "pbnewmrq", "basic_eps", "bvps", "per_capital_reserve",
    "per_unassign_profit", "sale_gpr", "debt_asset_ratio", "pe", "pe9"
]

BIGINT_FIELDS = [
    "volume", "deal_amount", "total_operate_income", "parent_netprofit",
    "total_shares", "free_shares", "total_market_cap", "free_cap"
]

# 无效值标记
INVALID_VALUE_MARKERS = ["-", "--", "N/A", "n/a", "NA", "na", "NULL", "null", ""]

# 涨跌幅字段范围限制
CHANGE_RATE_MIN = -999999
CHANGE_RATE_MAX = 999999

# 市盈率字段范围限制（pe、pe9 和 dtsyl 字段）
# 注意：数据库字段已改为 DECIMAL(15, 4)，理论上最大值为 9999999999999.9999
# 但为了数据合理性，仍然设置一个合理的上限
# 如果数据库字段已修改为 DECIMAL(15, 4)，可以移除或放宽此限制
PE_FIELDS = ["pe", "pe9", "dtsyl"]  # dtsyl 也是市盈率字段，需要同样的范围限制
PE_MAX = 999999999.9999  # 最大市盈率限制（DECIMAL(15, 4) 的最大值）
PE_MIN = -999999999.9999  # 最小市盈率限制（负市盈率表示亏损）

# 经验值：全市场 A 股大致数量，用于估算页数
_ESTIMATED_TOTAL_SIZE = 6000


def _convert_market_overview_to_history_data(
    market_overview_data: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """
    将 market_overview 表的数据转换为 stock_history_data 表的格式.
    
    Args:
        market_overview_data: market_overview 表的单条数据记录
        
    Returns:
        转换后的 stock_history_data 格式数据，如果转换失败则返回 None
    """
    try:
        # 字段映射：market_overview -> stock_history_data
        history_data = {
            "code": market_overview_data.get("code"),
            "date": market_overview_data.get("date"),
            "open": market_overview_data.get("open_price"),
            "close": market_overview_data.get("new_price"),  # market_overview 的 new_price 是收盘价
            "high": market_overview_data.get("high_price"),
            "low": market_overview_data.get("low_price"),
            "volume": market_overview_data.get("volume"),  # 单位都是手
            "amount": market_overview_data.get("deal_amount"),  # 成交额（元）
            "amplitude": market_overview_data.get("amplitude"),
            "change_pct": market_overview_data.get("change_rate"),  # 涨跌幅（%）
            "change_amount": market_overview_data.get("ups_downs"),  # 涨跌额（元）
            "turnover_rate": market_overview_data.get("turnoverrate"),  # 换手率（%）
        }
        
        # 检查必要字段是否存在
        if not history_data.get("code") or not history_data.get("date"):
            logger.warning(f"转换失败：缺少必要字段 code 或 date")
            return None
        
        # 过滤掉 None 值（可选字段）
        history_data = {k: v for k, v in history_data.items() if v is not None}
        
        return history_data
        
    except Exception as e:
        logger.error(f"转换 market_overview 数据到 history_data 失败: {str(e)}", exc_info=True)
        return None


def _load_and_validate_config(
    delay_min: Optional[float] = None,
    delay_max: Optional[float] = None,
    use_proxy: Optional[bool] = None,
) -> Tuple[float, float, bool]:
    """加载配置并验证参数.
    
    Args:
        delay_min: 最小延迟秒数，如果为None则从配置读取
        delay_max: 最大延迟秒数，如果为None则从配置读取
        use_proxy: 是否使用代理，如果为None则从配置读取
        
    Returns:
        (delay_min, delay_max, use_proxy) 元组
    """
    config = load_config()
    delay_min = delay_min if delay_min is not None else config.eastmoney.request_interval_min
    delay_max = delay_max if delay_max is not None else config.eastmoney.request_interval_max
    use_proxy = use_proxy if use_proxy is not None else config.eastmoney.use_proxy
    
    # 确保最小值不大于最大值
    if delay_min > delay_max:
        delay_min, delay_max = delay_max, delay_min
        logger.warning(
            f"请求间隔最小值({delay_min})大于最大值({delay_max})，已自动交换"
        )
    
    return delay_min, delay_max, use_proxy


def _create_http_client_if_needed(
    client: Optional[HttpClient],
    use_proxy: bool,
) -> Tuple[HttpClient, bool]:
    """创建HttpClient实例（如果需要）.
    
    此函数内部使用共享的工具函数实现，保持接口一致性。
    
    Args:
        client: 可选的HttpClient实例
        use_proxy: 是否使用代理
        
    Returns:
        (client_instance, should_close) 元组，should_close表示是否需要在finally中关闭client
    """
    return _create_http_client_if_needed_shared(client, use_proxy)


def fetch_today_market_overview_all(
    client: Optional[HttpClient] = None,
    *,
    sort_field: str = "f22",
    order: str = "1",
    page_size: int = 100,
    max_pages: Optional[int] = None,
    delay_min: Optional[float] = None,
    delay_max: Optional[float] = None,
    use_proxy: Optional[bool] = None,
) -> List[Dict[str, Any]]:
    """获取东方财富-沪深京 A 股-实时行情（分页合并去重后的原始数据）.

    Args:
        client: 可选的 HttpClient 实例；如果为 None，则内部创建一个默认实例
        sort_field: 排序字段，例如 f22（涨速）、f3（涨跌幅）等
        order: 排序方向，"1" 为降序，"0" 为升序
        page_size: 每页大小
        max_pages: 最多抓取的页数，None 时按 6000 / page_size 估算
        delay_min: 每页请求之间的最小延迟秒数，如果为None则从配置读取
        delay_max: 每页请求之间的最大延迟秒数，如果为None则从配置读取
        use_proxy: 是否使用代理，如果为None则从配置读取

    Returns:
        List[Dict[str, Any]]: 去重后的原始行情数据列表
    """
    # 东方财富接口单页最大返回约100条数据，超出会被自动截断
    if page_size > 100:
        logger.warning(
            f"东方财富接口单页最大支持100条，实际请求的 page_size={page_size} 已被自动调整为 100"
        )
        page_size = 100

    # 加载并验证配置
    delay_min, delay_max, use_proxy = _load_and_validate_config(
        delay_min=delay_min,
        delay_max=delay_max,
        use_proxy=use_proxy,
    )
    
    # 创建HttpClient（如果需要）
    client, close_client = _create_http_client_if_needed(client, use_proxy)

    try:
        page_num = 1
        all_data: List[Dict[str, Any]] = []
        total_records = 0  # 总记录数，从第一页获取
        total_pages = None  # 总页数，从第一页计算得出
        
        # 最大页数限制：如果max_pages为None或-1，则不设置上限（采集全部数据）
        # 否则，严格按照max_pages指定的页数采集
        if max_pages is None or max_pages == -1:
            upper_pages = None  # 无上限，采集全部数据
            limit_info = "无限制（采集全部数据）"
        else:
            upper_pages = max_pages
            limit_info = f"最多采集{upper_pages}页"

        logger.info(
            f"开始获取今日行情 (use_proxy={use_proxy}, "
            f"delay={delay_min:.2f}-{delay_max:.2f}s, 页数限制={limit_info})"
        )

        while True:
            # 提前判断是否应该停止（在采集当前页之前判断）
            # 如果有max_pages限制（不为None且不为-1），严格按照页数判断
            if upper_pages is not None:
                if page_num > upper_pages:
                    logger.info(f"已超过指定页数上限（当前页{page_num}>{upper_pages}页），停止获取")
                    break
            
            # 如果没有max_pages限制，根据数据量判断
            if upper_pages is None:
                if total_records > 0:
                    # 有总数信息时，根据数据量判断
                    if len(all_data) >= total_records:
                        logger.info(f"已获取全部数据（{len(all_data)}/{total_records}），停止获取")
                        break
                    
                    # 如果已到达总页数，检查数据量
                    if total_pages is not None and page_num > total_pages:
                        # 如果没有达到总数，继续采集（可能是总页数计算错误）
                        if len(all_data) < total_records:
                            logger.warning(
                                f"已超过总页数（当前页{page_num}>{total_pages}）"
                                f"但数据量（{len(all_data)}）少于总数（{total_records}），继续尝试下一页"
                            )
                        # 如果达到总数，会在上面的判断中break，这里不需要额外处理

            # 采集当前页
            try:
                page_result = fetch_today_market_overview_page(
                    client=client,
                    page_num=page_num,
                    page_size=page_size,
                    order=order,
                    sort_field=sort_field,
                    use_proxy=use_proxy,
                )
                
                # 检查 API 返回码
                rc = page_result.get("rc", -1)
                if rc != 0:
                    logger.warning(f"第 {page_num} 页 API 返回非成功状态码: rc={rc}")
                
                page_df = page_result.get("data", pd.DataFrame())
                total = page_result.get("total", 0)
                has_more = page_result.get("has_more", False)
                
            except Exception as e:
                err_msg = str(e)
                # 检查是否是连接被关闭的错误
                is_connection_error = (
                    "Connection aborted" in err_msg or
                    "Remote end closed connection" in err_msg or
                    "ProtocolError" in err_msg
                )
                
                if is_connection_error:
                    # 连接被关闭，等待更长时间后重试当前页
                    logger.warning(
                        f"第 {page_num} 页连接被关闭，等待 5 秒后重试当前页..."
                    )
                    sleep_interval(5.0, variance=0.0)  # 等待5秒
                    # 不增加 page_num，重试当前页
                    continue
                else:
                    # 其他错误，记录并跳过当前页
                    logger.error(
                        f"获取今日行情第 {page_num} 页失败: {e}",
                        exc_info=True
                    )
                    page_num += 1
                    continue

            # 如果返回空数据，说明已到最后一页
            if page_df.empty:
                logger.info(f"第 {page_num} 页返回空数据，停止获取")
                break

            # 如果是第一页，根据返回的total更新总记录数和总页数
            # 如果没有max_pages限制（为None或-1），根据计算的总页数更新上限
            if page_num == 1 and total > 0:
                total_records = total
                total_pages = (total_records + page_size - 1) // page_size  # 向上取整
                
                # 如果没有max_pages限制，根据计算的总页数设置上限（用于参考，不会强制限制）
                if max_pages is None or max_pages == -1:
                    # 采集全部数据，上限仅为参考值，实际根据数据量判断
                    logger.info(
                        f"根据第一页API返回: total={total_records}, "
                        f"计算总页数={total_pages}页 (page_size={page_size}), "
                        f"将采集全部数据"
                    )
                else:
                    # 有max_pages限制，严格按照指定页数采集
                    logger.info(
                        f"根据第一页API返回: total={total_records}, "
                        f"计算总页数={total_pages}页 (page_size={page_size}), "
                        f"将严格按照{max_pages}页采集"
                    )
            elif page_num == 1 and total == 0:
                logger.warning("第一页未返回有效的total，将根据has_more和数据量判断是否继续")

            # 将数据添加到总数据中
            page_data = page_df.to_dict("records")
            all_data.extend(page_data)
            
            # 显示进度
            pages_info = f"{page_num}/{total_pages}" if total_pages else f"{page_num}"
            logger.info(
                f"已获取今日行情数据: 页 {pages_info}, "
                f"当前页 {len(page_df)} 条, 累计 {len(all_data)} 条, "
                f"总计 {total_records} 条"
            )

            # 判断是否应该继续采集
            should_continue = True
            
            # 如果有max_pages限制，先检查是否到达指定页数
            if upper_pages is not None and page_num >= upper_pages:
                # 已到达指定页数，停止采集
                logger.info(f"已到达指定页数上限（{upper_pages}页），停止采集")
                should_continue = False
            # 如果没有max_pages限制（为None），根据数据量判断
            elif upper_pages is None:
                # 如果有总数信息，优先根据数据量判断
                if total_records > 0:
                    if len(all_data) >= total_records:
                        # 数据量已达到总数，停止
                        should_continue = False
                    elif not has_more and len(page_df) < page_size:
                        # has_more=False且数据量<page_size，说明已到最后一页
                        should_continue = False
                else:
                    # 没有总数信息，根据has_more和数据量判断
                    if not has_more:
                        if len(page_df) < page_size:
                            # has_more=False且数据量<page_size，说明已到最后一页
                            should_continue = False
                        elif len(page_df) == page_size:
                            # has_more=False但数据量等于page_size，可能判断错误，继续尝试
                            logger.warning(
                                f"第 {page_num} 页 has_more=False 但数据量={len(page_df)}等于page_size={page_size}，"
                                f"继续尝试下一页"
                            )
            
            if not should_continue:
                break

            page_num += 1
            
            # 在最小值和最大值之间随机延迟（第一页后开始延迟）
            if delay_min > 0 and page_num > 1:
                delay = random.uniform(delay_min, delay_max)
                sleep_interval(delay, variance=0.0)
                logger.debug(f"请求间隔: {delay:.2f}秒")

        # 使用 pandas 去重（按 f12 代码，映射后使用 code）
        if all_data:
            df = pd.DataFrame(all_data)
            # 先映射字段名
            if FIELD_NAME_MAPPING:
                df = df.rename(columns=FIELD_NAME_MAPPING)
            # 使用映射后的 code 字段去重
            if "code" in df.columns:
                df = df.drop_duplicates(subset=["code"], keep="first")
                unique_data = df.to_dict("records")
            elif "f12" in df.columns:
                # 如果映射失败，回退到使用 f12
                df = df.drop_duplicates(subset=["f12"], keep="first")
                unique_data = df.to_dict("records")
            else:
                unique_data = all_data
        else:
            unique_data = []

        logger.info(
            f"今日行情获取完成，共 {len(unique_data)} 条（去重后，按 f12 代码）"
        )
        return unique_data

    finally:
        if close_client:
            client.close()


def _clean_and_transform_data(
    raw_data: List[Dict[str, Any]],
    trade_date_str: str,
) -> List[Dict[str, Any]]:
    """
    使用 pandas 清洗和转换数据.
    
    Args:
        raw_data: 原始数据列表（包含 f 字段）
        trade_date_str: 交易日期字符串
        
    Returns:
        清洗后的数据列表（使用数据库字段名）
    """
    if not raw_data:
        return []
    
    # 转换为 DataFrame
    df = pd.DataFrame(raw_data)
    
    if df.empty:
        return []
    
    # 字段映射：f字段 -> 数据库字段名
    df = df.rename(columns=FIELD_NAME_MAPPING)
    
    # 添加日期字段
    df["date"] = trade_date_str
    
    # 去重：按 code 字段去重（保留第一条）
    if "code" in df.columns:
        df = df.drop_duplicates(subset=["code"], keep="first")
        logger.debug(f"去重后剩余 {len(df)} 条数据")
    
    # 替换无效值标记为 None
    df = df.replace(INVALID_VALUE_MARKERS, None)
    
    # 批量类型转换：FLOAT 字段
    float_cols = [col for col in FLOAT_FIELDS if col in df.columns]
    if float_cols:
        df[float_cols] = df[float_cols].apply(pd.to_numeric, errors="coerce")
    
    # 批量类型转换：BIGINT 字段
    bigint_cols = [col for col in BIGINT_FIELDS if col in df.columns]
    if bigint_cols:
        # 逐列处理，避免类型转换错误
        for col in bigint_cols:
            try:
                # 先转换为 numeric（float64），将无效值转换为 NaN
                numeric_series = pd.to_numeric(df[col], errors="coerce")
                
                # 对于非 NaN 的值，先四舍五入到整数（处理小数情况）
                # 使用 apply 逐值处理，避免类型转换问题
                def convert_to_int(val):
                    """将值转换为整数，NaN 保持为 None"""
                    if pd.isna(val) or val is None:
                        return None
                    try:
                        # 先转换为 float，再四舍五入，最后转换为 int
                        float_val = float(val)
                        if math.isnan(float_val):
                            return None
                        # 四舍五入到整数
                        int_val = int(round(float_val))
                        return int_val
                    except (ValueError, TypeError, OverflowError):
                        return None
                
                # 应用转换函数
                converted_series = numeric_series.apply(convert_to_int)
                # 转换为 Int64（可空整数类型）
                df[col] = converted_series.astype("Int64")
                
            except (TypeError, ValueError, OverflowError) as e:
                logger.warning(f"转换字段 {col} 到 Int64 时出错: {e}，使用备用方案")
                # 备用方案：转换为 numeric，保留为 float64，后续会在清理步骤中将 NaN 转为 None
                try:
                    numeric_series = pd.to_numeric(df[col], errors="coerce")
                    # 对于非 NaN 值，四舍五入
                    numeric_series = numeric_series.round()
                    df[col] = numeric_series
                except Exception as e2:
                    logger.warning(f"备用转换方案也失败: {col}, {e2}，保持原始类型")
    
    # 涨跌幅字段范围检查（批量处理）
    change_rate_cols = [col for col in CHANGE_RATE_FIELDS if col in df.columns]
    if change_rate_cols:
        # 批量检查所有涨跌幅字段
        mask_out_of_range = (
            (df[change_rate_cols] < CHANGE_RATE_MIN) | 
            (df[change_rate_cols] > CHANGE_RATE_MAX)
        ).any(axis=1)
        
        if mask_out_of_range.any():
            # 找出超出范围的字段和数量
            for col in change_rate_cols:
                col_mask = (df[col] < CHANGE_RATE_MIN) | (df[col] > CHANGE_RATE_MAX)
                if col_mask.any():
                    count = col_mask.sum()
                    logger.warning(f"字段 {col} 有 {count} 条数据超出范围，设置为 NULL")
                    df.loc[col_mask, col] = None
    
    # 市盈率字段范围检查（pe 和 pe9 字段）
    # DECIMAL(10, 4) 理论上最大值为 999999.9999，但实际数据库可能限制更小
    # 为了安全，限制在合理范围内（99999.9999）
    pe_cols = [col for col in PE_FIELDS if col in df.columns]
    if pe_cols:
        for col in pe_cols:
            # 检查超出范围的值
            col_mask = (df[col] < PE_MIN) | (df[col] > PE_MAX)
            if col_mask.any():
                count = col_mask.sum()
                # 记录超出范围的值（用于调试）
                out_of_range_values = df.loc[col_mask, col].tolist()[:5]  # 只显示前5个
                logger.warning(
                    f"字段 {col} 有 {count} 条数据超出范围 [{PE_MIN}, {PE_MAX}]，"
                    f"设置为 NULL。超出范围的值示例: {out_of_range_values}"
                )
                df.loc[col_mask, col] = None
    
    def _parse_date_field(val: Any) -> Optional[date]:
        """
        解析日期字段（支持多种格式）.
        
        支持格式：
        - 时间戳（毫秒）：int/float
        - YYYYMMDD 字符串：8位字符串
        - 其他格式：尝试 pandas 解析
        
        Args:
            val: 日期值
            
        Returns:
            解析后的 date 对象，解析失败返回 None
        """
        if pd.isna(val) or val is None:
            return None
        try:
            # 如果是时间戳（毫秒）
            if isinstance(val, (int, float)):
                return datetime.fromtimestamp(val / 1000).date()
            # 如果是字符串 YYYYMMDD 格式
            elif isinstance(val, str) and len(val) == 8 and val.isdigit():
                return datetime.strptime(val, "%Y%m%d").date()
            # 尝试 pandas 解析
            else:
                dt = pd.to_datetime(val, errors="coerce")
                return dt.date() if pd.notna(dt) else None
        except (ValueError, TypeError, OSError) as e:
            logger.debug(f"日期解析失败: {val}, 错误: {e}")
            return None
    
    # 处理日期字段：listing_date (上市时间) 和 report_date (报告期)
    date_fields = ["listing_date", "report_date"]
    for date_field in date_fields:
        if date_field in df.columns:
            df[date_field] = df[date_field].apply(_parse_date_field)
    
    # 将 NaN、NaT、pd.NA 替换为 None（Python 的 None）
    # 使用 replace 一次性处理所有 pandas 的缺失值类型
    df = df.replace({pd.NA: None, pd.NaT: None})
    # 处理剩余的 NaN（float 类型的 NaN）
    df = df.where(pd.notnull(df), None)
    
    # 转换为字典列表
    result = df.to_dict("records")
    
    # 再次清理：确保字典中所有的 NaN、NaT、pd.NA 都被替换为 None
    # 这是因为某些情况下，to_dict 可能仍会保留 NaN
    for record in result:
        for key, value in record.items():
            # 检查是否为 NaN（包括 float('nan') 和 pandas 的 NaN）
            if value is not None:
                if isinstance(value, float) and math.isnan(value):
                    record[key] = None
                elif pd.isna(value):
                    record[key] = None
    
    logger.debug(f"数据清洗完成: {len(result)} 条")
    return result


def _collect_and_save_per_page(
    client: HttpClient,
    storage: Any,
    sort_field: str,
    order: str,
    page_size: int,
    max_pages: Optional[int],
    delay_min: float,
    delay_max: float,
    use_proxy: bool,
    trade_date_str: str,
) -> Dict[str, Any]:
    """
    逐页采集并保存今日行情数据（每采集一页立即保存）.
    
    Args:
        client: HttpClient 实例
        storage: 存储实例
        sort_field: 排序字段
        order: 排序方向
        page_size: 每页大小
        max_pages: 最多页数
        delay_min: 最小延迟
        delay_max: 最大延迟
        use_proxy: 是否使用代理
        trade_date_str: 交易日期字符串
        
    Returns:
        包含统计信息的字典
    """
    from ..api.today_market_overview import fetch_today_market_overview_page
    
    # 检查当日数据是否已存在（默认有当日数据不采集）
    try:
        existing_data = storage.query("market_overview", conditions={"date": trade_date_str})
        if existing_data:
            logger.info(
                f"market_overview 表中已存在 {trade_date_str} 的数据，跳过采集。"
                f"如需重新采集，请先删除当日数据。"
            )
            return {
                "success": True,
                "total_count": 0,
                "saved_count": 0,
                "added_to_list_count": 0,
                "date": trade_date_str,
                "error": None,
                "skipped": True,
                "message": f"当日数据已存在，跳过采集",
            }
    except Exception as e:
        logger.warning(f"检查当日数据是否存在时出错: {e}，将继续采集")
    
    # 东方财富接口单页最大返回约100条数据
    if page_size > 100:
        logger.warning(
            f"东方财富接口单页最大支持100条，实际请求的 page_size={page_size} 已被自动调整为 100"
        )
        page_size = 100
    
    page_num = 1
    total_saved_count = 0
    total_added_to_list_count = 0
    total_collected_count = 0
    total_records = 0
    total_pages = None
    errors = []
    
    # 最大页数限制
    if max_pages is None or max_pages == -1:
        upper_pages = None
        limit_info = "无限制（采集全部数据）"
    else:
        upper_pages = max_pages
        limit_info = f"最多采集{upper_pages}页"
    
    logger.info(f"开始逐页采集并保存 (页数限制={limit_info})")
    
    while True:
        # 检查页数限制
        if upper_pages is not None and page_num > upper_pages:
            logger.info(f"已超过指定页数上限（当前页{page_num}>{upper_pages}页），停止获取")
            break
        
        # 检查数据量限制
        if upper_pages is None and total_records > 0:
            if total_collected_count >= total_records:
                logger.info(f"已获取全部数据（{total_collected_count}/{total_records}），停止获取")
                break
        
        # 采集当前页
        try:
            page_result = fetch_today_market_overview_page(
                client=client,
                page_num=page_num,
                page_size=page_size,
                order=order,
                sort_field=sort_field,
                use_proxy=use_proxy,
            )
            
            rc = page_result.get("rc", -1)
            if rc != 0:
                logger.warning(f"第 {page_num} 页 API 返回非成功状态码: rc={rc}")
            
            page_df = page_result.get("data", pd.DataFrame())
            total = page_result.get("total", 0)
            has_more = page_result.get("has_more", False)
            
        except Exception as e:
            logger.error(f"获取今日行情第 {page_num} 页失败: {e}", exc_info=True)
            errors.append(f"第 {page_num} 页采集失败: {str(e)}")
            page_num += 1
            continue
        
        # 如果返回空数据，说明已到最后一页
        if page_df.empty:
            logger.info(f"第 {page_num} 页返回空数据，停止获取")
            break
        
        # 如果是第一页，更新总记录数和总页数
        if page_num == 1 and total > 0:
            total_records = total
            total_pages = (total_records + page_size - 1) // page_size
            logger.info(
                f"根据第一页API返回: total={total_records}, "
                f"计算总页数={total_pages}页 (page_size={page_size})"
            )
        
        # 处理当前页数据
        try:
            # 转换为字典列表
            page_data = page_df.to_dict("records")
            
            # 字段映射
            if FIELD_NAME_MAPPING:
                page_df_mapped = page_df.rename(columns=FIELD_NAME_MAPPING)
                page_data = page_df_mapped.to_dict("records")
            
            # 清洗和转换数据
            cleaned_data = _clean_and_transform_data(page_data, trade_date_str)
            
            if cleaned_data:
                # 确保所有股票在 stock_code 表中存在
                page_added_count = 0
                for record in cleaned_data:
                    code = record.get("code")
                    name = record.get("name")
                    if code:
                        success, is_new = _ensure_stock_in_list(code, name, storage)
                        if success and is_new:
                            page_added_count += 1
                            total_added_to_list_count += 1
                
                # 保存当前页数据到 market_overview 表
                page_saved_count = storage.batch_save("market_overview", cleaned_data)
                total_saved_count += page_saved_count
                total_collected_count += len(cleaned_data)
                
                # 显示进度
                pages_info = f"{page_num}/{total_pages}" if total_pages else f"{page_num}"
                logger.info(
                    f"第 {pages_info} 页已保存: 采集 {len(cleaned_data)} 条, "
                    f"保存 {page_saved_count} 条, 新增到stock_code {page_added_count} 只, "
                    f"累计保存 {total_saved_count} 条"
                )
            else:
                logger.warning(f"第 {page_num} 页数据清洗后为空")
        
        except Exception as e:
            error_msg = f"第 {page_num} 页数据处理失败: {str(e)}"
            logger.error(error_msg, exc_info=True)
            errors.append(error_msg)
        
        # 判断是否应该继续采集
        should_continue = True
        
        if upper_pages is not None and page_num >= upper_pages:
            should_continue = False
        elif upper_pages is None:
            if total_records > 0:
                if total_collected_count >= total_records:
                    should_continue = False
                elif not has_more and len(page_df) < page_size:
                    should_continue = False
            else:
                if not has_more and len(page_df) < page_size:
                    should_continue = False
        
        if not should_continue:
            break
        
        page_num += 1
        
        # 请求间隔延迟
        if delay_min > 0 and page_num > 1:
            delay = random.uniform(delay_min, delay_max)
            sleep_interval(delay, variance=0.0)
            logger.debug(f"请求间隔: {delay:.2f}秒")
    
    logger.info(
        f"逐页采集完成: 共采集 {total_collected_count} 条, "
        f"保存 {total_saved_count} 条, "
        f"新增到stock_code {total_added_to_list_count} 只"
    )
    
    return {
        "success": len(errors) == 0,
        "total_count": total_collected_count,
        "saved_count": total_saved_count,
        "added_to_list_count": total_added_to_list_count,
        "date": trade_date_str,
        "error": None if not errors else f"部分页面处理失败: {len(errors)} 个错误",
        "errors": errors[:10] if errors else [],
    }


def collect_and_save_today_market_overview(
    client: Optional[HttpClient] = None,
    *,
    sort_field: str = "f22",
    order: str = "1",
    page_size: int = 500,
    max_pages: Optional[int] = None,
    delay_min: Optional[float] = None,
    delay_max: Optional[float] = None,
    use_proxy: Optional[bool] = None,
    storage_type: str = "mysql",
    trade_date: Optional[date] = None,
    save_per_page: bool = True,
) -> Dict[str, Any]:
    """采集今日行情数据并保存到存储.
    
    Args:
        client: 可选的 HttpClient 实例；如果为 None，则内部创建一个默认实例
        sort_field: 排序字段，例如 f22（涨速）、f3（涨跌幅）等
        order: 排序方向，"1" 为降序，"0" 为升序
        page_size: 每页大小
        max_pages: 最多抓取的页数，None 时按 6000 / page_size 估算
        delay_min: 每页请求之间的最小延迟秒数，如果为None则从配置读取
        delay_max: 每页请求之间的最大延迟秒数，如果为None则从配置读取
        use_proxy: 是否使用代理，如果为None则从配置读取
        storage_type: 存储类型，默认为 "mysql"
        trade_date: 交易日期，如果为None则使用当前日期
        save_per_page: 是否每页采集后立即保存，默认 True（逐页保存模式）
    
    Returns:
        包含以下字段的字典:
        - success: bool - 是否成功
        - total_count: int - 总采集数量
        - saved_count: int - 成功保存数量
        - added_to_list_count: int - 新增到 stock_code 的股票数量
        - trade_date: str - 交易日期
        - error: Optional[str] - 错误信息（如果有）
    """
    from datetime import date as date_type
    
    # 确定交易日期
    if trade_date is None:
        trade_date = date_type.today()
    elif isinstance(trade_date, str):
        trade_date = date_type.fromisoformat(trade_date)
    
    trade_date_str = trade_date.isoformat()
    
    # 加载并验证配置
    delay_min, delay_max, use_proxy = _load_and_validate_config(
        delay_min=delay_min,
        delay_max=delay_max,
        use_proxy=use_proxy,
    )
    
    # 创建HttpClient（如果需要）
    client, close_client = _create_http_client_if_needed(client, use_proxy)

    storage = None
    try:
        # 创建存储实例
        storage = create_storage(storage_type=storage_type)
        
        # 检查当日数据是否已存在（默认有当日数据不采集）
        try:
            existing_data = storage.query("market_overview", conditions={"date": trade_date_str})
            if existing_data:
                logger.info(
                    f"market_overview 表中已存在 {trade_date_str} 的数据，跳过采集。"
                    f"如需重新采集，请先删除当日数据。"
                )
                return {
                    "success": True,
                    "total_count": 0,
                    "saved_count": 0,
                    "added_to_list_count": 0,
                    "date": trade_date_str,
                    "error": None,
                    "skipped": True,
                    "message": f"当日数据已存在，跳过采集",
                }
        except Exception as e:
            logger.warning(f"检查当日数据是否存在时出错: {e}，将继续采集")
        
        logger.info(
            f"开始采集今日行情并保存到 {storage_type} (trade_date={trade_date_str}, "
            f"use_proxy={use_proxy}, delay={delay_min:.2f}-{delay_max:.2f}s, "
            f"逐页保存={'是' if save_per_page else '否'})"
        )

        # 如果启用逐页保存模式，使用逐页采集和保存
        if save_per_page:
            return _collect_and_save_per_page(
                client=client,
                storage=storage,
                sort_field=sort_field,
                order=order,
                page_size=page_size,
                max_pages=max_pages,
                delay_min=delay_min,
                delay_max=delay_max,
                use_proxy=use_proxy,
                trade_date_str=trade_date_str,
            )

        # 原有逻辑：采集所有数据后再保存（向后兼容）
        all_data = fetch_today_market_overview_all(
            client=client,
            sort_field=sort_field,
            order=order,
            page_size=page_size,
            max_pages=max_pages,
            delay_min=delay_min,
            delay_max=delay_max,
            use_proxy=use_proxy,
        )

        # 使用 pandas 清洗和转换数据（包含去重、字段映射、类型转换等）
        logger.info(f"采集完成，共 {len(all_data)} 条原始数据，开始数据清洗...")
        data_to_save = _clean_and_transform_data(all_data, trade_date_str)
        
        if not data_to_save:
            logger.warning("数据清洗后为空，可能所有数据都被过滤")
            return {
                "success": False,
                "total_count": len(all_data),
                "saved_count": 0,
                "added_to_list_count": 0,
                "date": trade_date_str,
                "error": "数据清洗后为空",
            }

        # 确保所有股票在 stock_code 表中存在
        added_to_list_count = 0
        for record in data_to_save:
            code = record.get("code")
            name = record.get("name")
            if code:
                success, is_new = _ensure_stock_in_list(code, name, storage)
                if success and is_new:
                    added_to_list_count += 1

        # 批量保存到数据库
        saved_count = storage.batch_save("market_overview", data_to_save)
        
        logger.info(
            f"今日行情数据保存完成: 采集 {len(all_data)} 条, "
            f"清洗后 {len(data_to_save)} 条, "
            f"保存 {saved_count} 条到 {storage_type}, "
            f"新增到stock_code {added_to_list_count} 只"
        )

        return {
            "success": True,
            "total_count": len(data_to_save),
            "saved_count": saved_count,
            "added_to_list_count": added_to_list_count,
            "date": trade_date_str,
            "error": None,
        }

    except Exception as e:
        error_msg = f"采集并保存今日行情失败: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {
            "success": False,
            "total_count": len(all_data) if 'all_data' in locals() else 0,
            "saved_count": 0,
            "added_to_list_count": 0,
            "date": trade_date_str,
            "error": error_msg,
        }

    finally:
        if close_client and client:
            client.close()
        if storage and hasattr(storage, "close"):
            storage.close()


def _ensure_stock_in_list(
    code: str,
    name: Optional[str],
    storage: Any,
    existing_stocks_cache: Optional[Set[Tuple[str, str]]] = None,
) -> tuple[bool, bool]:
    """
    确保股票在 stock_code 表中存在，如果不存在则插入.
    
    Args:
        code: 股票代码（6位数字）
        name: 股票名称，如果为None则从行情数据中获取
        storage: 存储实例（DataStorage）
        existing_stocks_cache: 可选的已存在股票缓存集合，格式为 {(code, jys), ...}，用于优化性能
        
    Returns:
        (success, is_new) 元组：
        - success: True 如果股票已存在或成功插入，False 如果插入失败
        - is_new: True 如果是新插入的股票，False 如果股票已存在
    """
    try:
        # 标准化股票代码
        normalized_code = normalize_stock_code(code)
        
        # 根据股票代码判断交易所
        market_code = get_market_code(normalized_code)
        jys = "SH" if market_code == 1 else "SZ"
        
        # 先检查缓存（如果提供了缓存）
        if existing_stocks_cache is not None:
            if (normalized_code, jys) in existing_stocks_cache:
                # 股票已存在于缓存中，不需要查询数据库
                return (True, False)  # 成功，但不是新股票
        
        # 检查股票是否已存在（只按 code 查询，因为 A 股代码在交易所内唯一）
        # 只有在缓存未命中时才查询数据库
        existing = storage.query("stock_code", conditions={"code": normalized_code})
        
        # 准备股票数据（按照 stock_code 表结构：code, name, jys）
        stock_data = {
            "code": normalized_code,
            "jys": jys,
            "name": (name or normalized_code)[:20] if name or normalized_code else None,  # 限制 name 长度最多 20 字符
        }
        
        if existing:
            # 股票已存在，检查是否需要更新名称
            existing_name = existing[0].get("name")
            if name and existing_name != name:
                try:
                    # 使用 upsert 方式更新（storage.save 会根据 unique_keys 自动处理）
                    storage.save("stock_code", stock_data)
                    logger.debug(f"更新股票名称: {normalized_code} -> {name}")
                except Exception as e:
                    logger.warning(f"更新股票名称失败: {normalized_code}, {e}")
            # 更新缓存（如果提供了缓存）
            if existing_stocks_cache is not None:
                existing_stocks_cache.add((normalized_code, jys))
            return (True, False)  # 成功，但不是新股票
        
        # 股票不存在，插入新记录
        try:
            storage.save("stock_code", stock_data)
            logger.debug(f"已添加股票到 stock_code: {normalized_code} ({jys}) - {name or normalized_code}")
            # 更新缓存（如果提供了缓存）
            if existing_stocks_cache is not None:
                existing_stocks_cache.add((normalized_code, jys))
            return (True, True)  # 成功，是新股票
        except Exception as e:
            logger.warning(f"添加股票到 stock_code 失败: {normalized_code}, {e}")
            return (False, False)  # 失败
            
    except Exception as e:
        logger.warning(f"检查/添加股票到 stock_code 失败: {code}, {e}")
        return (False, False)  # 失败


def sync_market_overview_with_history(
    client: Optional[HttpClient] = None,
    *,
    sort_field: str = "f22",
    order: str = "1",
    page_size: int = 500,
    max_pages: Optional[int] = None,
    delay_min: Optional[float] = None,
    delay_max: Optional[float] = None,
    use_proxy: Optional[bool] = None,
    storage_type: str = "mysql",
    trade_date: Optional[date] = None,
    auto_collect_history: bool = True,
    processed_codes: Optional[set[str]] = None,
    interval: Optional[Any] = None,  # Interval 实例，用于控制请求间隔
    on_progress: Optional[Callable[[int, int, Set[str]], None]] = None,  # 进度回调函数，接收 (current_idx, total, processed_codes) 参数
    running_flag: Optional[Any] = None,  # 运行标志，用于支持中断（检查 running_flag 是否为 False）
    skip_market_overview: bool = False,  # 是否跳过 market_overview 表的数据采集
) -> Dict[str, Any]:
    """
    同步今日行情数据与历史数据.
    
    流程：
    1. 如果 skip_market_overview=False（默认）：
       - 通过 fetch_today_market_overview_page 获取股票列表
       - 对每个股票，确保在 stock_code 表中存在（如果不存在则自动添加）
       - 判断是否已经存在历史每日交易数据（检查今日数据是否存在）
       - 如果存在，将当前获取的数据更新到当日交易数据
       - 如果不存在，从上市日期到当前缺失的日期开始采集补齐历史数据
    2. 如果 skip_market_overview=True：
       - 跳过获取今日行情数据并保存到 market_overview 表的操作
       - 直接从 stock_code 表获取股票列表
       - 对每个股票，判断是否已经存在历史每日交易数据
       - 如果不存在且 auto_collect_history=True，从上市日期到当前日期开始采集补齐历史数据
    
    Args:
        client: 可选的 HttpClient 实例；如果为 None，则内部创建一个默认实例
        sort_field: 排序字段，例如 f22（涨速）、f3（涨跌幅）等
        order: 排序方向，"1" 为降序，"0" 为升序
        page_size: 每页大小
        max_pages: 最多抓取的页数，None 时按 6000 / page_size 估算
        delay_min: 每页请求之间的最小延迟秒数，如果为None则从配置读取
        delay_max: 每页请求之间的最大延迟秒数，如果为None则从配置读取
        use_proxy: 是否使用代理，如果为None则从配置读取
        storage_type: 存储类型，默认为 "mysql"
        trade_date: 交易日期，如果为None则使用当前日期
        auto_collect_history: 如果历史数据不存在，是否自动采集补齐，默认 True
        processed_codes: 已处理的股票代码集合，如果提供，将跳过这些股票（用于断点续传）
        interval: 可选的 Interval 实例，用于控制每只股票处理之间的请求间隔
        on_progress: 可选的进度回调函数，接收 (current_idx, total, processed_codes) 参数，用于定期保存检查点
        running_flag: 可选的运行标志对象，如果为 False 则停止处理（用于支持中断）
        skip_market_overview: 是否跳过 market_overview 表的数据采集，默认 False。当为 True 时：
            - 跳过获取今日行情数据并保存到 market_overview 表的操作
            - 直接从 stock_code 表获取股票列表
            - 直接进入日K线数据补齐流程（如果历史数据不存在且 auto_collect_history=True）
    
    Returns:
        包含以下字段的字典:
        - success: bool - 是否成功
        - total_stocks: int - 总股票数量
        - updated_count: int - 更新当日数据的股票数量
        - collected_count: int - 补齐历史数据的股票数量
        - skipped_count: int - 跳过的股票数量（历史数据存在但未更新）
        - added_to_list_count: int - 新增到 stock_code 表的股票数量
        - processed_codes: set[str] - 本次处理的所有股票代码集合（用于断点续传）
        - error: Optional[str] - 错误信息（如果有）
    """
    from datetime import date as date_type
    from .history_market_trends import (
        is_history_data_exists,
        collect_history_market_trends,
    )
    
    # 确定交易日期
    if trade_date is None:
        trade_date = date_type.today()
    elif isinstance(trade_date, str):
        trade_date = date_type.fromisoformat(trade_date)
    
    trade_date_str = trade_date.isoformat()
    
    # 加载并验证配置
    delay_min, delay_max, use_proxy = _load_and_validate_config(
        delay_min=delay_min,
        delay_max=delay_max,
        use_proxy=use_proxy,
    )
    
    # 创建HttpClient（如果需要）
    client, close_client = _create_http_client_if_needed(client, use_proxy)

    storage = None
    batch_saved_count = 0  # 批量保存的数量，用于统计
    try:
        # 创建存储实例
        storage = create_storage(storage_type=storage_type)
        
        # 如果跳过 market_overview 表数据采集，直接从 stock_code 表获取股票列表
        if skip_market_overview:
            logger.info(f"跳过 market_overview 表数据采集，直接从 stock_code 表获取股票列表 (trade_date={trade_date_str})")
            
            # 从 stock_code 表获取所有股票
            stock_list = storage.query("stock_code", conditions={})
            if not stock_list:
                logger.warning("stock_code 表中没有股票数据")
                return {
                    "success": False,
                    "total_stocks": 0,
                    "updated_count": 0,
                    "collected_count": 0,
                    "skipped_count": 0,
                    "error": "stock_code 表中没有股票数据",
                }
            
            logger.info(f"从 stock_code 表获取到 {len(stock_list)} 只股票")
            
            # 转换为 DataFrame，保留所有字段（包括 code, name, listing_date 等）
            df = pd.DataFrame(stock_list)
            if "code" not in df.columns:
                logger.error("stock_code 表中没有 code 字段")
                return {
                    "success": False,
                    "total_stocks": len(stock_list),
                    "updated_count": 0,
                    "collected_count": 0,
                    "skipped_count": 0,
                    "error": "stock_code 表中没有 code 字段",
                }
        else:
            # 逐页采集并立即保存今日行情数据
            logger.info(f"开始逐页采集并保存今日行情数据 (trade_date={trade_date_str})")
            
            # 东方财富接口单页最大返回约100条数据
            if page_size > 100:
                logger.warning(
                    f"东方财富接口单页最大支持100条，实际请求的 page_size={page_size} 已被自动调整为 100"
                )
                page_size = 100
            
            # 用于收集所有数据，用于后续处理
            all_today_data = []
            page_num = 1
            total_records = 0
            total_pages = None
            
            # 最大页数限制
            if max_pages is None or max_pages == -1:
                upper_pages = None
            else:
                upper_pages = max_pages
            
            while True:
                # 检查页数限制
                if upper_pages is not None and page_num > upper_pages:
                    logger.info(f"已超过指定页数上限（当前页{page_num}>{upper_pages}页），停止获取")
                    break
                
                # 检查数据量限制
                if upper_pages is None and total_records > 0:
                    if len(all_today_data) >= total_records:
                        logger.info(f"已获取全部数据（{len(all_today_data)}/{total_records}），停止获取")
                        break
                
                # 采集当前页
                try:
                    page_result = fetch_today_market_overview_page(
                        client=client,
                        page_num=page_num,
                        page_size=page_size,
                        order=order,
                        sort_field=sort_field,
                        use_proxy=use_proxy,
                    )
                    
                    rc = page_result.get("rc", -1)
                    if rc != 0:
                        logger.warning(f"第 {page_num} 页 API 返回非成功状态码: rc={rc}")
                    
                    page_df = page_result.get("data", pd.DataFrame())
                    total = page_result.get("total", 0)
                    has_more = page_result.get("has_more", False)
                    
                except Exception as e:
                    logger.error(f"获取今日行情第 {page_num} 页失败: {e}", exc_info=True)
                    page_num += 1
                    continue
                
                # 如果返回空数据，说明已到最后一页
                if page_df.empty:
                    logger.info(f"第 {page_num} 页返回空数据，停止获取")
                    break
                
                # 如果是第一页，更新总记录数和总页数
                if page_num == 1 and total > 0:
                    total_records = total
                    total_pages = (total_records + page_size - 1) // page_size
                    logger.info(
                        f"根据第一页API返回: total={total_records}, "
                        f"计算总页数={total_pages}页 (page_size={page_size})"
                    )
                
                # 处理当前页数据：立即保存到 market_overview 表
                try:
                    # 转换为字典列表
                    page_data = page_df.to_dict("records")
                    
                    # 字段映射
                    if FIELD_NAME_MAPPING:
                        page_df_mapped = page_df.rename(columns=FIELD_NAME_MAPPING)
                        page_data = page_df_mapped.to_dict("records")
                    
                    # 添加日期字段
                    for record in page_data:
                        record["date"] = trade_date_str
                    
                    # 清洗和转换数据
                    cleaned_data = _clean_and_transform_data(page_data, trade_date_str)
                    
                    if cleaned_data:
                        # 确保所有股票在 stock_code 表中存在
                        for record in cleaned_data:
                            code = record.get("code")
                            name = record.get("name")
                            if code:
                                _ensure_stock_in_list(code, name, storage)
                        
                        # 立即保存当前页数据到 market_overview 表
                        page_saved_count = storage.batch_save("market_overview", cleaned_data)
                        batch_saved_count += page_saved_count
                        
                        # 收集数据用于后续处理
                        all_today_data.extend(cleaned_data)
                        
                        # 显示进度
                        pages_info = f"{page_num}/{total_pages}" if total_pages else f"{page_num}"
                        logger.info(
                            f"第 {pages_info} 页已保存: 采集 {len(cleaned_data)} 条, "
                            f"保存 {page_saved_count} 条到 market_overview 表, "
                            f"累计保存 {batch_saved_count} 条"
                        )
                    else:
                        logger.warning(f"第 {page_num} 页数据清洗后为空")
                
                except Exception as e:
                    logger.error(f"第 {page_num} 页数据处理失败: {str(e)}", exc_info=True)
                    # 继续处理下一页，不中断流程
                
                # 判断是否应该继续采集
                should_continue = True
                
                if upper_pages is not None and page_num >= upper_pages:
                    should_continue = False
                elif upper_pages is None:
                    if total_records > 0:
                        if len(all_today_data) >= total_records:
                            should_continue = False
                        elif not has_more and len(page_df) < page_size:
                            should_continue = False
                    else:
                        if not has_more and len(page_df) < page_size:
                            should_continue = False
                
                if not should_continue:
                    break
                
                page_num += 1
                
                # 请求间隔延迟（第一页后开始延迟）
                if delay_min > 0 and page_num > 1:
                    delay = random.uniform(delay_min, delay_max)
                    sleep_interval(delay, variance=0.0)
                    logger.debug(f"请求间隔: {delay:.2f}秒")
            
            if not all_today_data:
                logger.warning("未获取到今日行情数据")
                return {
                    "success": False,
                    "total_stocks": 0,
                    "updated_count": 0,
                    "collected_count": 0,
                    "skipped_count": 0,
                    "error": "未获取到今日行情数据",
                }
            
            logger.info(f"逐页采集完成: 共采集 {len(all_today_data)} 只股票的今日行情数据，累计保存 {batch_saved_count} 条到 market_overview 表")
            
            # 转换为 DataFrame 便于后续处理
            df = pd.DataFrame(all_today_data)
            
            # 确保有 code 字段
            if "code" not in df.columns:
                logger.error("无法找到股票代码字段（code）")
                return {
                    "success": False,
                    "total_stocks": len(all_today_data),
                    "updated_count": 0,
                    "collected_count": 0,
                    "skipped_count": 0,
                    "error": "无法找到股票代码字段",
                }
        
        # 初始化已处理股票集合（用于断点续传）
        if processed_codes is None:
            processed_codes = set()
        else:
            processed_codes = set(processed_codes)  # 确保是可变的集合
        
        # 批量加载所有已存在的股票代码到内存（优化：避免每个股票都查询数据库）
        existing_stocks_cache: Set[Tuple[str, str]] = set()  # (code, jys) 元组集合
        try:
            all_existing_stocks = storage.query("stock_code", conditions={})
            for stock in all_existing_stocks:
                stock_code = stock.get("code")
                stock_jys = stock.get("jys")
                if stock_code and stock_jys:
                    existing_stocks_cache.add((stock_code, stock_jys))
            logger.info(f"已加载 {len(existing_stocks_cache)} 只已存在的股票到内存缓存")
        except Exception as e:
            logger.warning(f"批量加载已存在股票失败: {e}，将使用逐个查询方式")
            existing_stocks_cache = None  # 如果加载失败，回退到逐个查询
        
        # 统计数据
        total_stocks = len(df)
        # 初始化 updated_count：如果批量保存成功，计入批量保存的数量
        # 注意：batch_save 返回的是实际保存的数量（包括新增和更新），所以这里不会重复计数
        updated_count = batch_saved_count
        collected_count = 0
        skipped_count = 0
        added_to_list_count = 0  # 添加到 stock_code 的股票数量
        errors = []
        current_processed_codes = set()  # 本次处理的股票代码
        
        # 过滤已处理的股票，获取待处理的股票列表
        remaining_stocks = []
        for idx, row in df.iterrows():
            code = str(row["code"]).strip()
            if code and code not in processed_codes:
                remaining_stocks.append((idx, row))
        
        total_remaining = len(remaining_stocks)
        logger.info(f"总股票数: {total_stocks}, 已处理: {len(processed_codes)}, 待处理: {total_remaining}")
        
        # 处理每个股票
        for stock_idx, (idx, row) in enumerate(remaining_stocks, 1):
            # 检查运行标志（支持中断）
            if running_flag is not None and not running_flag:
                logger.info("接收到停止信号，停止处理")
                break
            code = str(row["code"]).strip()
            if not code:
                skipped_count += 1
                continue
            
            try:
                # 记录当前处理的股票代码
                current_processed_codes.add(code)
                
                # 确保股票在 stock_code 表中存在（使用缓存优化）
                stock_name = row.get("name") if "name" in row else None
                success, is_new = _ensure_stock_in_list(
                    code, stock_name, storage, existing_stocks_cache=existing_stocks_cache
                )
                if success and is_new:
                    added_to_list_count += 1
                    # 更新缓存（如果是新股票）
                    if existing_stocks_cache is not None:
                        normalized_code = normalize_stock_code(code)
                        market_code = get_market_code(normalized_code)
                        jys = "SH" if market_code == 1 else "SZ"
                        existing_stocks_cache.add((normalized_code, jys))
                
                # 检查今日历史数据是否存在
                history_exists = is_history_data_exists(code, trade_date, storage)
                
                if skip_market_overview:
                    # 跳过 market_overview 表数据采集，直接进入日K线数据补齐流程
                    if not history_exists and auto_collect_history:
                        # 历史数据不存在，需要补齐
                        # 获取上市日期
                        listing_date = None
                        if "listing_date" in row and pd.notna(row["listing_date"]):
                            listing_date = row["listing_date"]
                            if isinstance(listing_date, str):
                                try:
                                    listing_date = date_type.fromisoformat(listing_date)
                                except ValueError:
                                    listing_date = None
                            elif isinstance(listing_date, date_type):
                                pass
                            else:
                                listing_date = None
                        
                        # 如果没有上市日期，跳过历史数据采集
                        if listing_date is None:
                            logger.warning(
                                f"股票 {code} 无上市日期，跳过历史数据采集。"
                                "请检查数据库中该股票的 listing_date 字段是否正确。"
                            )
                            skipped_count += 1
                        else:
                            # 补齐历史数据（从上市日期到今天）
                            try:
                                logger.info(f"开始补齐历史数据: {code}, 从 {listing_date} 到 {trade_date}")
                                collect_history_market_trends(
                                    code=code,
                                    start_date=listing_date,
                                    end_date=trade_date,
                                    client=client,
                                    storage=storage,
                                    use_proxy=use_proxy,
                                    replace_existing=True,
                                )
                                collected_count += 1
                                logger.info(f"成功补齐历史数据: {code}")
                            except Exception as e:
                                error_msg = f"{code}: 补齐历史数据失败 - {str(e)}"
                                logger.error(error_msg)
                                errors.append(error_msg)
                    else:
                        if history_exists:
                            skipped_count += 1
                            logger.debug(f"历史数据已存在，跳过: {code}")
                        else:
                            skipped_count += 1
                            logger.debug(f"跳过补齐历史数据: {code} (auto_collect_history=False)")
                elif history_exists:
                    # 历史数据存在，更新当日数据
                    # 将当前行数据转换为字典，添加日期字段
                    stock_data = row.to_dict()
                    stock_data["date"] = trade_date_str
                    
                    # 清洗和转换数据
                    cleaned_data = _clean_and_transform_data([stock_data], trade_date_str)
                    
                    if cleaned_data:
                        # 保存到数据库（会覆盖已存在的数据）
                        saved = storage.batch_save("market_overview", cleaned_data)
                        if saved > 0:
                            updated_count += 1
                            logger.debug(f"已更新当日数据: {code}")
                        else:
                            logger.warning(f"更新当日数据失败: {code}")
                            errors.append(f"{code}: 更新失败")
                    else:
                        logger.warning(f"数据清洗后为空: {code}")
                        errors.append(f"{code}: 数据清洗后为空")
                else:
                    # 历史数据不存在，需要补齐
                    if auto_collect_history:
                        # 优化：先检查 market_overview 表中是否有当天的数据
                        market_overview_exists = False
                        try:
                            # 规范化股票代码（确保格式一致）
                            normalized_code = normalize_stock_code(code)
                            
                            # 添加调试日志
                            logger.debug(f"查询 market_overview 表: code={code}, normalized_code={normalized_code}, date={trade_date_str}")
                            
                            # 先尝试使用原始 code 查询
                            market_overview_records = storage.query(
                                "market_overview",
                                conditions={"code": code, "date": trade_date_str}
                            )
                            
                            # 如果没找到，尝试使用规范化后的 code 查询
                            if not market_overview_records or len(market_overview_records) == 0:
                                if normalized_code != code:
                                    logger.debug(f"使用原始 code 未找到，尝试规范化 code: {normalized_code}")
                                    market_overview_records = storage.query(
                                        "market_overview",
                                        conditions={"code": normalized_code, "date": trade_date_str}
                                    )
                            
                            logger.debug(f"查询结果: 找到 {len(market_overview_records) if market_overview_records else 0} 条记录")
                            
                            if market_overview_records and len(market_overview_records) > 0:
                                market_overview_exists = True
                                market_overview_data = market_overview_records[0]
                                
                                # 将 market_overview 数据转换为日K线数据
                                history_data = _convert_market_overview_to_history_data(market_overview_data)
                                
                                if history_data:
                                    # 使用 HistoryDataManager 保存到日K线表
                                    from ....data.history_data_manager import HistoryDataManager
                                    
                                    # 复用 storage 的 mysql_db，避免重复创建连接池
                                    mysql_db = None
                                    if isinstance(storage, MySQLStorage) and hasattr(storage, 'db'):
                                        mysql_db = storage.db
                                    
                                    manager = HistoryDataManager(mysql_db=mysql_db, storage=storage)
                                    try:
                                        # 保存单条数据到日K线表
                                        manager.insert(code, history_data)
                                        collected_count += 1
                                        logger.info(f"已从 market_overview 表更新日K线数据: {code}, date={trade_date_str}")
                                        
                                        # 更新当日行情数据（使用当前获取的最新数据）
                                        if not skip_market_overview:
                                            stock_data = row.to_dict()
                                            stock_data["date"] = trade_date_str
                                            cleaned_data = _clean_and_transform_data([stock_data], trade_date_str)
                                            if cleaned_data:
                                                saved = storage.batch_save("market_overview", cleaned_data)
                                                if saved > 0:
                                                    updated_count += 1
                                                    logger.debug(f"已更新当日行情数据: {code}")
                                        else:
                                            logger.debug(f"跳过 market_overview 表数据保存: {code}")
                                            updated_count += 1  # 仍然计数为已更新，因为逻辑上已处理
                                    finally:
                                        manager.close()
                                else:
                                    logger.warning(f"转换 market_overview 数据失败: {code}, 将重新采集")
                                    market_overview_exists = False  # 转换失败，降级为重新采集
                            else:
                                logger.debug(f"market_overview 表中不存在当天数据: {code}, date={trade_date_str}")
                        except Exception as e:
                            logger.warning(f"检查 market_overview 表数据失败: {code}, error={str(e)}, 将重新采集")
                            market_overview_exists = False  # 检查失败，降级为重新采集
                        
                        # 如果 market_overview 表中没有当天数据，才从上市日期开始全部重新采集
                        if not market_overview_exists:
                            # 获取上市日期
                            listing_date = None
                            if "listing_date" in row and pd.notna(row["listing_date"]):
                                listing_date = row["listing_date"]
                                if isinstance(listing_date, str):
                                    try:
                                        listing_date = date_type.fromisoformat(listing_date)
                                    except ValueError:
                                        listing_date = None
                                elif isinstance(listing_date, date_type):
                                    pass
                                else:
                                    listing_date = None
                            
                            # 如果没有上市日期，跳过历史数据采集
                            if listing_date is None:
                                logger.warning(
                                    f"股票 {code} 无上市日期，跳过历史数据采集。"
                                    "请检查数据库中该股票的 listing_date 字段是否正确。"
                                )
                                skipped_count += 1
                                # 即使没有历史数据，仍然尝试更新当日行情数据
                                if not skip_market_overview:
                                    stock_data = row.to_dict()
                                    stock_data["date"] = trade_date_str
                                    cleaned_data = _clean_and_transform_data([stock_data], trade_date_str)
                                    if cleaned_data:
                                        saved = storage.batch_save("market_overview", cleaned_data)
                                        if saved > 0:
                                            updated_count += 1
                                            logger.debug(f"已更新当日数据（无上市日期）: {code}")
                                else:
                                    logger.debug(f"跳过 market_overview 表数据保存: {code}")
                                    updated_count += 1  # 仍然计数为已更新，因为逻辑上已处理
                            else:
                                # 补齐历史数据（从上市日期到今天）
                                try:
                                    logger.info(f"开始补齐历史数据: {code}, 从 {listing_date} 到 {trade_date}")
                                    collect_history_market_trends(
                                        code=code,
                                        start_date=listing_date,
                                        end_date=trade_date,
                                        client=client,
                                        storage=storage,
                                        use_proxy=use_proxy,
                                        replace_existing=True,
                                    )
                                    collected_count += 1
                                    logger.info(f"成功补齐历史数据: {code}")
                                    
                                    # 补齐历史数据后，也更新当日行情数据
                                    if not skip_market_overview:
                                        stock_data = row.to_dict()
                                        stock_data["date"] = trade_date_str
                                        cleaned_data = _clean_and_transform_data([stock_data], trade_date_str)
                                        if cleaned_data:
                                            saved = storage.batch_save("market_overview", cleaned_data)
                                            if saved > 0:
                                                updated_count += 1
                                                logger.debug(f"补齐历史数据后，已更新当日数据: {code}")
                                    else:
                                        logger.debug(f"跳过 market_overview 表数据保存: {code}")
                                        updated_count += 1  # 仍然计数为已更新，因为逻辑上已处理
                                except Exception as e:
                                    error_msg = f"{code}: 补齐历史数据失败 - {str(e)}"
                                    logger.error(error_msg)
                                errors.append(error_msg)
                    else:
                        skipped_count += 1
                        logger.debug(f"跳过补齐历史数据: {code} (auto_collect_history=False)")
                
            except Exception as e:
                error_msg = f"{code}: 处理失败 - {str(e)}"
                logger.error(error_msg, exc_info=True)
                errors.append(error_msg)
                skipped_count += 1
            
            # 调用进度回调（用于定期保存检查点）
            if on_progress and callable(on_progress):
                try:
                    # 传递累积的已处理股票代码集合（包括之前已处理的股票）
                    cumulative_processed_codes = processed_codes | current_processed_codes
                    on_progress(stock_idx, total_remaining, cumulative_processed_codes)
                except Exception as e:
                    logger.warning(f"进度回调执行失败: {e}")
            
            # 请求间隔（最后一只股票不需要等待）
            if interval and stock_idx < total_remaining:
                interval.sleep()
        
        # 汇总结果
        result = {
            "success": len(errors) == 0,
            "total_stocks": total_stocks,
            "updated_count": updated_count,
            "collected_count": collected_count,
            "skipped_count": skipped_count,
            "added_to_list_count": added_to_list_count,  # 添加到 stock_code 的股票数量
            "processed_codes": current_processed_codes,  # 本次处理的所有股票代码集合（用于断点续传）
            "error": None if not errors else f"部分股票处理失败: {len(errors)} 个错误",
            "errors": errors[:10] if errors else [],  # 只返回前10个错误
        }
        
        logger.info(
            f"同步完成: 总数={total_stocks}, 更新={updated_count}, "
            f"补齐={collected_count}, 跳过={skipped_count}, "
            f"新增到stock_code={added_to_list_count}, 错误={len(errors)}"
        )
        
        return result

    except Exception as e:
        error_msg = f"同步今日行情与历史数据失败: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {
            "success": False,
            "total_stocks": 0,
            "updated_count": 0,
            "collected_count": 0,
            "skipped_count": 0,
            "error": error_msg,
        }

    finally:
        if close_client and client:
            client.close()
        if storage and hasattr(storage, "close"):
            storage.close()


__all__ = [
    "fetch_today_market_overview_all",
    "collect_and_save_today_market_overview",
    "sync_market_overview_with_history",
    "_clean_and_transform_data",
]

