"""东方财富-盘口异动数据获取

获取股票的盘口异动数据（涨跌排行、快速涨跌等）

基于接口文档: /api/qt/pkyd/get
文档位置: docs/api/eastmoney_api_docs.md
"""

from __future__ import annotations

import json
import re
import random
from datetime import datetime
from typing import Any, Dict, List, Optional, Union

import pandas as pd

# 使用相对导入（包内模块标准做法）
from ....core.http_client import HttpClient
from ....utils.Logger import get_logger
from ..utils import (
    convert_stock_code_to_market_code,
    create_http_client_if_needed,
    get_use_proxy_from_config,
)

logger = get_logger(__name__)

# API 配置
EASTMONEY_API_BASE = "push2.eastmoney.com"
EASTMONEY_API_PATH = "/api/qt/pkyd/get"
EASTMONEY_SUBDOMAIN_MIN = 30
EASTMONEY_SUBDOMAIN_MAX = 99
DEFAULT_UT = "fa5fd1943c7b386f172d6893dbfba10b"

# API 字段列表（按文档中的字段顺序）
# 注意：如果需要股票代码，可以添加 f12 字段，但需要根据实际返回结果调整
# 当前根据接口文档，只包含 f1-f7
DEFAULT_FIELDS = "f1,f2,f3,f4,f5,f6,f7"

# 包含股票代码的字段列表（可选，用于全局排行）
FIELDS_WITH_CODE = "f1,f2,f3,f4,f5,f6,f7,f12,f14"

# 字段映射（基于接口文档中的字段说明）
FIELD_MAPPING = {
    "f1": "未知字段1",  # 可能是排名或其他标识
    "f2": "最新价",
    "f3": "涨跌幅",
    "f4": "涨跌额",
    "f5": "成交量",
    "f6": "成交额",
    "f7": "振幅",
    "f12": "代码",  # 股票代码
    "f14": "名称",  # 股票名称
}

# 列名（按字段顺序，基础字段）
BASE_COLUMN_NAMES = [
    "f1",  # 未知字段1，保留原字段名
    "最新价",
    "涨跌幅",
    "涨跌额",
    "成交量",
    "成交额",
    "振幅",
]

# 包含股票代码的列名
COLUMN_NAMES_WITH_CODE = BASE_COLUMN_NAMES + ["代码", "名称"]

# 默认列名（使用基础字段）
COLUMN_NAMES = BASE_COLUMN_NAMES

# 需要转换为数值的列
NUMERIC_COLUMNS = [
    "最新价",
    "涨跌幅",
    "涨跌额",
    "成交量",
    "成交额",
    "振幅",
]


def _parse_jsonp_response(response_text: str) -> Dict[str, Any]:
    """解析 JSONP 响应.

    Args:
        response_text: 响应文本（可能包含 JSONP 包装）

    Returns:
        解析后的 JSON 字典

    Raises:
        ValueError: 如果无法解析响应
    """
    # 尝试直接解析 JSON（如果没有 JSONP 包装）
    try:
        return json.loads(response_text)
    except json.JSONDecodeError:
        pass

    # 尝试提取 JSONP 中的 JSON 部分
    # 格式通常是: callback_name({...}) 或 callback_name(...); 或 jQueryxxx(...)
    patterns = [
        r"jQuery\d+_\d+\((.*)\);?\s*$",  # jQuery35102003712499728182_1767979202667(...)
        r"callback\d*\((.*)\);?\s*$",  # callback(...)
        r"jsonp\d*\((.*)\);?\s*$",  # jsonp(...)
        r"([{[].*[}\]])",  # 直接匹配 JSON 对象或数组
    ]

    for pattern in patterns:
        match = re.search(pattern, response_text, re.DOTALL)
        if match:
            json_str = match.group(1) if len(match.groups()) > 0 else match.group(0)
            try:
                return json.loads(json_str)
            except json.JSONDecodeError:
                continue

    # 如果都失败了，尝试找到第一个 { 和最后一个 }
    start_idx = response_text.find("{")
    end_idx = response_text.rfind("}")
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        json_str = response_text[start_idx : end_idx + 1]
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            pass

    raise ValueError(f"无法解析 JSONP 响应: {response_text[:200]}...")


def fetch_market_abnormal_movement(
    codes: Optional[Union[str, List[str]]] = None,
    limit: int = 100,
    include_code: bool = False,
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
) -> pd.DataFrame:
    """获取盘口异动数据（涨跌排行）.

    此接口可以获取：
    1. 不指定 codes：返回全局的涨跌排行（可能是异动股票排行）
    2. 指定 codes：返回特定股票的涨跌排行数据

    Args:
        codes: 股票代码列表或单个股票代码，例如 "002905" 或 ["002905", "600519"]
               如果为 None，则返回全局的涨跌排行
        limit: 返回数量限制（默认 100）
        include_code: 是否包含股票代码字段（f12, f14），默认 False
                      注意：根据接口文档，默认字段列表不包含代码字段
                      如果为 True，尝试请求包含代码的字段列表（可能不支持）
                      建议使用 today_market_overview 接口获取包含代码的排行数据
        client: HttpClient实例，如果为None则创建一个默认实例
        use_proxy: 是否使用代理，如果为None则从配置读取

    Returns:
        pd.DataFrame: 包含盘口异动数据的DataFrame，包含以下列：
        - f1: 未知字段1（可能是排名或其他标识）
        - 最新价: 当前价格
        - 涨跌幅: 涨跌幅百分比
        - 涨跌额: 涨跌金额
        - 成交量: 成交量（手）
        - 成交额: 成交额（元）
        - 振幅: 振幅百分比

        如果获取失败，返回空的 DataFrame

    示例:
        >>> # 获取全局的涨跌排行
        >>> df = fetch_market_abnormal_movement(limit=50)
        >>>
        >>> # 获取指定股票的涨跌排行
        >>> df = fetch_market_abnormal_movement(codes="002905", limit=10)
        >>> df = fetch_market_abnormal_movement(codes=["002905", "600519"], limit=20)
    """
    # 从配置读取默认值
    use_proxy = get_use_proxy_from_config(use_proxy)
    client, close_client = create_http_client_if_needed(client, use_proxy)

    try:
        # 构建URL（使用随机子域名）
        subdomain = random.randint(EASTMONEY_SUBDOMAIN_MIN, EASTMONEY_SUBDOMAIN_MAX)
        url = f"https://{subdomain}.{EASTMONEY_API_BASE}{EASTMONEY_API_PATH}"

        # 构建参数
        # 根据是否需要股票代码选择字段列表
        fields = FIELDS_WITH_CODE if include_code else DEFAULT_FIELDS
        params: Dict[str, Any] = {
            "fields": fields,
            "lmt": str(limit),
            "ut": DEFAULT_UT,
            "wbp2u": "|0|0|0|web",
            "_": round(datetime.now().timestamp() * 1000),
        }

        # 处理股票代码
        if codes is not None:
            if isinstance(codes, str):
                codes = [codes]

            # 转换为市场代码格式
            market_codes = [
                convert_stock_code_to_market_code(code) for code in codes
            ]
            # 多个股票用逗号分隔
            params["secids"] = ",".join(market_codes)
            logger.debug(f"请求指定股票的盘口异动数据: {codes} ({market_codes})")
        else:
            logger.debug(f"请求全局的盘口异动排行数据 (limit={limit})")

        # 添加 JSONP 回调函数名（用于兼容）
        callback_name = f"jQuery{random.randint(10000000000000000000, 99999999999999999999)}_{int(datetime.now().timestamp() * 1000)}"
        params["cb"] = callback_name

        logger.debug(f"请求盘口异动数据: {url}")
        logger.debug(f"请求参数: {params}")

        try:
            response = client.get(url, params=params, use_proxy=use_proxy)
            response.raise_for_status()

            # 解析 JSONP 响应
            response_text = response.text
            logger.debug(f"响应文本前200字符: {response_text[:200]}...")
            
            data_json = _parse_jsonp_response(response_text)
            logger.debug(f"解析后的数据结构类型: {type(data_json)}")
            if isinstance(data_json, dict):
                logger.debug(f"解析后的字典键: {list(data_json.keys())}")

        except Exception as e:
            logger.error(f"获取盘口异动数据失败: {e}", exc_info=True)
            return pd.DataFrame()

        # 检查数据是否有效
        # 根据接口文档，响应格式可能包含 data 字段，也可能直接是数组
        if not data_json:
            logger.warning("盘口异动数据为空")
            return pd.DataFrame()

        # 提取数据数组
        # 可能的结构：{"data": {"diff": [...]}} 或 {"diff": [...]} 或直接是数组
        # 或者 {"rc": 0, "rt": 6, "data": {"total": 100, "diff": [...]}} 等
        diff = None
        if isinstance(data_json, list):
            diff = data_json
            logger.debug(f"数据是列表类型，长度: {len(diff)}")
        elif isinstance(data_json, dict):
            # 优先查找 data.diff 结构（标准格式）
            if "data" in data_json:
                data_section = data_json["data"]
                logger.debug(f"找到 data 字段，类型: {type(data_section)}")
                
                if isinstance(data_section, dict):
                    logger.debug(f"data 字典的键: {list(data_section.keys())}")
                    if "diff" in data_section:
                        diff = data_section["diff"]
                        logger.debug(f"找到 data.diff，长度: {len(diff) if diff else 0}")
                    elif "pkyd" in data_section:
                        # /api/qt/pkyd/get 接口返回格式: {"data": {"pkyd": ["时间,代码,市场,名称,异动类型,异动值,状态"]}}
                        # 示例: "14:55:46,301510,0,固高科技,101,2688手,2"
                        # 格式说明:
                        # - 时间 (HH:MM:SS)
                        # - 股票代码 (6位数字)
                        # - 市场代码 (0=深市, 1=沪市)
                        # - 股票名称
                        # - 异动类型代码 (101, 202, 502等，具体含义待确认)
                        # - 异动值 (可能是手数、金额、百分比等，带单位)
                        # - 状态或其他标识 (通常是2)
                        pkyd_data = data_section["pkyd"]
                        logger.debug(f"找到 data.pkyd，类型: {type(pkyd_data)}, 长度: {len(pkyd_data) if isinstance(pkyd_data, list) else 0}")
                        
                        if not isinstance(pkyd_data, list):
                            logger.warning(f"data.pkyd 不是列表类型: {type(pkyd_data)}")
                            pkyd_data = []
                        
                        if len(pkyd_data) > 0:
                            parsed_data = []
                            for idx, item in enumerate(pkyd_data):
                                try:
                                    if not isinstance(item, str):
                                        logger.debug(f"跳过非字符串项 (索引 {idx}): {type(item)}")
                                        continue
                                    
                                    parts = [p.strip() for p in item.split(",")]
                                    if len(parts) < 4:
                                        logger.warning(f"pkyd 数据格式异常 (索引 {idx}，字段数 {len(parts)}): {item[:50]}...")
                                        continue
                                    
                                    # 解析为字典
                                    item_dict = {
                                        "time": parts[0],  # 时间
                                        "f12": parts[1],  # 股票代码
                                        "f13": parts[2],  # 市场代码 (0=深市, 1=沪市)
                                        "f14": parts[3],  # 股票名称
                                    }
                                    
                                    # 解析后续字段（根据实际长度）
                                    if len(parts) >= 5:
                                        # 异动类型代码
                                        try:
                                            item_dict["movement_type"] = int(parts[4])
                                        except (ValueError, TypeError):
                                            item_dict["movement_type"] = parts[4]
                                    
                                    if len(parts) >= 6:
                                        # 异动值（可能是手数、金额、百分比等）
                                        value_str = parts[5]
                                        # 提取数值和单位
                                        if "手" in value_str:
                                            value_num = value_str.replace("手", "").strip()
                                            try:
                                                item_dict["f5"] = int(value_num)  # 成交量（手）
                                            except (ValueError, TypeError):
                                                item_dict["f5"] = value_num
                                            item_dict["volume_unit"] = "手"
                                        elif "元" in value_str:
                                            value_num = value_str.replace("元", "").strip()
                                            try:
                                                item_dict["f6"] = float(value_num) if "." in value_num else int(value_num)  # 成交额（元）
                                            except (ValueError, TypeError):
                                                item_dict["f6"] = value_num
                                            item_dict["amount_unit"] = "元"
                                        elif "%" in value_str:
                                            value_num = value_str.replace("%", "").strip()
                                            try:
                                                item_dict["f3"] = float(value_num)  # 涨跌幅（%）
                                            except (ValueError, TypeError):
                                                item_dict["f3"] = value_num
                                            item_dict["change_rate_unit"] = "%"
                                        else:
                                            # 尝试直接转换为数值
                                            try:
                                                item_dict["f1"] = float(value_str) if "." in value_str else int(value_str)
                                            except (ValueError, TypeError):
                                                item_dict["f1"] = value_str
                                    
                                    if len(parts) >= 7:
                                        # 状态或其他标识
                                        try:
                                            item_dict["status"] = int(parts[6])
                                        except (ValueError, TypeError):
                                            item_dict["status"] = parts[6]
                                    
                                    parsed_data.append(item_dict)
                                except Exception as e:
                                    logger.warning(f"解析 pkyd 数据项失败 (索引 {idx}): {e}, 数据: {str(item)[:50]}...")
                                    continue
                            
                            if parsed_data:
                                diff = parsed_data
                                logger.debug(f"解析 data.pkyd 成功，得到 {len(diff)} 条数据（原始 {len(pkyd_data)} 条）")
                                # 打印第一条数据作为示例
                                if len(diff) > 0:
                                    logger.debug(f"第一条数据示例: {diff[0]}")
                            else:
                                logger.warning(f"pkyd 数据解析后为空（原始数据 {len(pkyd_data)} 条）")
                                # 即使解析失败，也尝试直接使用原始数据（如果格式匹配）
                                # 但原始数据是字符串列表，不适合直接使用，所以保持 diff = None
                        else:
                            logger.debug("data.pkyd 是空列表")
                    elif "total" in data_section:
                        # 有些接口返回 {"data": {"total": 100}} 但没有 diff
                        logger.debug(f"找到 data.total: {data_section.get('total')}")
                elif isinstance(data_section, list):
                    diff = data_section
                    logger.debug(f"data 字段是列表，长度: {len(diff)}")
            elif "diff" in data_json:
                diff = data_json["diff"]
                logger.debug(f"找到 diff 字段，长度: {len(diff) if diff else 0}")
            else:
                # 尝试查找包含数组的字段
                logger.debug("尝试查找包含数组的字段...")
                for key, value in data_json.items():
                    if isinstance(value, list) and len(value) > 0:
                        logger.debug(f"找到列表字段 {key}，长度: {len(value)}")
                        if isinstance(value[0], dict):
                            # 检查第一个元素是否包含 f 字段
                            first_item_keys = list(value[0].keys())
                            logger.debug(f"列表第一个元素的键: {first_item_keys}")
                            if any(
                                (str(k).startswith("f") and str(k)[1:].isdigit()) 
                                or str(k) in ["f1", "f2", "f3", "f12", "f14"]
                                for k in first_item_keys
                            ):
                                diff = value
                                logger.debug(f"确认 {key} 字段是股票数据数组")
                                break
                        elif isinstance(value[0], (int, float, str)):
                            # 可能是简单数组，暂时跳过
                            continue
                
                # 如果还没找到，尝试查找其他可能的字段
                if not diff:
                    logger.debug("未找到包含 f 字段的数组，尝试其他字段...")
                    for key, value in data_json.items():
                        if isinstance(value, list) and len(value) > 0:
                            logger.debug(f"尝试字段 {key}（可能是其他格式的数据）")
                            # 放宽条件：只要是有内容的列表就尝试
                            diff = value
                            logger.debug(f"使用字段 {key} 作为数据数组（警告：可能需要验证）")
                            break

        if not diff:
            logger.warning(f"未找到有效的数据数组。响应数据结构: {type(data_json)}")
            if isinstance(data_json, dict):
                logger.warning(f"响应字典的键: {list(data_json.keys())}")
                # 打印部分响应内容用于调试
                import json
                try:
                    logger.warning(f"响应内容: {json.dumps(data_json, ensure_ascii=False, indent=2)[:500]}...")
                except Exception:
                    logger.warning(f"响应内容（无法JSON序列化）: {str(data_json)[:500]}...")
            return pd.DataFrame()
        
        logger.debug(f"成功提取数据数组，长度: {len(diff) if diff else 0}")

        # 转换为 DataFrame
        temp_df = pd.DataFrame(diff)

        if temp_df.empty:
            logger.warning("盘口异动数据为空")
            return pd.DataFrame()

        # 检测数据格式：是否是 pkyd 格式（通过列名判断）
        is_pkyd_format = False
        if len(temp_df.columns) > 0:
            original_columns = list(temp_df.columns)
            # pkyd 格式通常包含这些特征列
            pkyd_indicators = ["time", "movement_type", "status", "volume_unit"]
            if any(col in original_columns for col in pkyd_indicators):
                is_pkyd_format = True
                logger.debug("检测到 pkyd 格式数据，使用专用列名映射")
        
        # 重命名列（根据字段顺序映射）
        # API 返回的字段应该是按照 fields 参数的顺序
        # 基础字段：f1,f2,f3,f4,f5,f6,f7
        # 完整字段：f1,f2,f3,f4,f5,f6,f7,f12,f14
        if len(temp_df.columns) > 0 and not is_pkyd_format:
            original_columns = list(temp_df.columns)
            first_col = str(original_columns[0])
            
            # 根据是否需要代码选择列名列表
            column_names = COLUMN_NAMES_WITH_CODE if include_code else COLUMN_NAMES
            
            if first_col.startswith("f") and first_col[1:].isdigit():
                # 字段是按 f 开头的数字格式，按照顺序映射
                num_cols = len(original_columns)
                min_cols = min(num_cols, len(column_names))
                new_columns = column_names[:min_cols]
                # 如果还有多余的列，保留原始列名
                if num_cols > min_cols:
                    new_columns.extend(original_columns[min_cols:])
                temp_df.columns = new_columns
            else:
                # 如果已经有中文列名或其他格式，尝试根据字段映射
                column_mapping = {}
                for i, col in enumerate(original_columns):
                    if col in FIELD_MAPPING:
                        column_mapping[col] = FIELD_MAPPING[col]
                    elif i < len(column_names):
                        # 如果没有映射，使用位置对应的列名
                        column_mapping[col] = column_names[i]
                if column_mapping:
                    temp_df = temp_df.rename(columns=column_mapping)
        elif is_pkyd_format:
            # pkyd 格式数据：只映射 f 开头的字段，保留其他列名
            column_mapping = {}
            for col in temp_df.columns:
                if col in FIELD_MAPPING:
                    column_mapping[col] = FIELD_MAPPING[col]
            if column_mapping:
                temp_df = temp_df.rename(columns=column_mapping)
                logger.debug(f"pkyd 格式列名映射: {column_mapping}")

        # 批量转换数值类型
        # 对于 pkyd 格式，转换 f 开头的数值字段
        if is_pkyd_format:
            # pkyd 格式的数值字段：f3, f5, f6 等
            numeric_cols = [col for col in temp_df.columns 
                          if (col.startswith("f") and col[1:].isdigit()) 
                          or col in ["movement_type", "status"]]
        else:
            # 标准格式的数值字段
            numeric_cols = [col for col in NUMERIC_COLUMNS if col in temp_df.columns]
        
        if numeric_cols:
            logger.debug(f"转换数值类型: {numeric_cols}")
            for col in numeric_cols:
                if col in temp_df.columns:
                    temp_df[col] = pd.to_numeric(temp_df[col], errors="coerce")

        logger.debug(f"成功获取盘口异动数据: {len(temp_df)} 条")
        return temp_df

    finally:
        if close_client and client:
            client.close()


def fetch_abnormal_movement_by_speed(
    page_size: int = 100,
    sort_field: str = "f22",
    order: str = "1",
    client: Optional[HttpClient] = None,
    use_proxy: Optional[bool] = None,
) -> pd.DataFrame:
    """通过涨速排序获取盘口异动股票（推荐方式）.

    此函数使用 `today_market_overview` 接口，按涨速排序获取异动股票，
    返回的数据包含股票代码、名称、涨速等完整信息。

    根据盘口异动页面 (https://quote.eastmoney.com/changes/) 的功能，
    异动类型包括：
    - 上涨异动：火箭发射、快速反弹、大笔买入、封涨停板、竞价上涨等
    - 下跌异动：加速下跌、高台跳水、大笔卖出、封跌停板、竞价下跌等

    这些异动可以通过以下方式识别：
    - 按涨速排序（f22）：快速涨跌
    - 按涨跌幅排序（f3）：大幅涨跌
    - 按成交量排序（f5）：放量异动
    - 按振幅排序（f7）：振幅异常

    Args:
        page_size: 每页大小（默认 100）
        sort_field: 排序字段（默认 "f22"=涨速，可选 "f3"=涨跌幅）
        order: 排序方向（"1"=降序，"0"=升序）
        client: HttpClient实例，如果为None则创建一个默认实例
        use_proxy: 是否使用代理，如果为None则从配置读取

    Returns:
        pd.DataFrame: 包含异动股票数据的DataFrame，包含以下列：
        - code (f12): 股票代码
        - name (f14): 股票名称
        - latest_price (f2): 最新价
        - change_rate (f3): 涨跌幅
        - change_amount (f4): 涨跌额
        - volume (f5): 成交量
        - turnover (f6): 成交额
        - amplitude (f7): 振幅
        - speed_increase (f22): 涨速
        - speed_increase_ratio (f23): 涨速比
        - 以及其他40+个字段（财务指标、技术指标等）

        如果获取失败，返回空的 DataFrame

    示例:
        >>> # 按涨速排序获取异动股票（前100名）
        >>> df = fetch_abnormal_movement_by_speed(page_size=100)
        >>>
        >>> # 按涨跌幅排序获取异动股票
        >>> df = fetch_abnormal_movement_by_speed(
        ...     page_size=100,
        ...     sort_field="f3",  # 涨跌幅
        ...     order="1"  # 降序（涨幅最大的）
        ... )
    """
    from .today_market_overview import fetch_today_market_overview_page

    # 从配置读取默认值
    use_proxy = get_use_proxy_from_config(use_proxy)
    client, close_client = create_http_client_if_needed(client, use_proxy)

    try:
        # 使用 today_market_overview 接口按涨速排序
        result = fetch_today_market_overview_page(
            client=client,
            page_num=1,
            page_size=page_size,
            order=order,
            sort_field=sort_field,
            use_proxy=use_proxy,
        )

        df = result.get("data", pd.DataFrame())
        
        if df.empty:
            logger.warning("未获取到异动股票数据")
            return pd.DataFrame()

        logger.info(
            f"成功获取异动股票数据: {len(df)} 条 (按 {sort_field} 排序)"
        )
        
        return df

    except Exception as e:
        logger.error(f"获取异动股票数据失败: {e}", exc_info=True)
        return pd.DataFrame()

    finally:
        if close_client and client:
            client.close()


# 异动类型定义（基于盘口异动页面）
ABNORMAL_MOVEMENT_TYPES = {
    # 上涨异动
    "rocket_launch": "火箭发射",  # 快速上涨
    "rapid_rebound": "快速反弹",  # 快速反弹
    "large_buy": "大笔买入",  # 大笔买入
    "limit_up": "封涨停板",  # 封涨停板
    "open_limit_down": "打开跌停板",  # 打开跌停板
    "large_buy_orders": "有大买盘",  # 有大买盘
    "auction_up": "竞价上涨",  # 竞价上涨
    "gap_up_5day": "高开5日线",  # 高开5日线
    "upward_gap": "向上缺口",  # 向上缺口
    "new_60day_high": "60日新高",  # 60日新高
    "large_60day_gain": "60日大幅上涨",  # 60日大幅上涨
    
    # 下跌异动
    "accelerated_decline": "加速下跌",  # 加速下跌
    "high_platform_dive": "高台跳水",  # 高台跳水
    "large_sell": "大笔卖出",  # 大笔卖出
    "limit_down": "封跌停板",  # 封跌停板
    "open_limit_up": "打开涨停板",  # 打开涨停板
    "large_sell_orders": "有大卖盘",  # 有大卖盘
    "auction_down": "竞价下跌",  # 竞价下跌
    "gap_down_5day": "低开5日线",  # 低开5日线
    "downward_gap": "向下缺口",  # 向下缺口
    "new_60day_low": "60日新低",  # 60日新低
    "large_60day_loss": "60日大幅下跌",  # 60日大幅下跌
}


def identify_abnormal_movement_type(
    row: pd.Series,
    threshold_config: Optional[Dict[str, float]] = None,
) -> List[str]:
    """识别股票的异动类型.

    根据股票的涨跌幅、涨速、成交量等指标，判断属于哪种异动类型。

    Args:
        row: 股票数据行（包含涨跌幅、涨速、成交量等字段）
        threshold_config: 阈值配置，如果不提供则使用默认值

    Returns:
        异动类型列表（可能同时存在多种异动）
    """
    if threshold_config is None:
        threshold_config = {
            "speed_threshold": 3.0,  # 涨速阈值（%）
            "change_rate_threshold": 5.0,  # 涨跌幅阈值（%）
            "amplitude_threshold": 5.0,  # 振幅阈值（%）
            "volume_ratio_threshold": 2.0,  # 量比阈值
        }

    movement_types = []

    # 辅助函数：获取字段值（支持多个可能的字段名）
    def get_field_value(keys: List[str], default: Any = 0.0) -> Any:
        """从 row 中获取字段值，支持多个可能的字段名."""
        for key in keys:
            try:
                # pandas Series 支持字典式访问和 .get() 方法
                if hasattr(row, "get"):
                    value = row.get(key)
                elif hasattr(row, "__getitem__"):
                    value = row[key] if key in row.index else None
                else:
                    value = None
                
                if value is not None and value != "" and not (isinstance(value, float) and pd.isna(value)):
                    return value
            except (KeyError, IndexError, AttributeError, TypeError):
                continue
        return default

    # 获取字段值（支持不同的字段名，优先级从高到低）
    change_rate = get_field_value(["change_rate", "f3", "涨幅", "涨跌幅"], 0.0)
    speed_increase = get_field_value(["speed_increase", "f22", "涨速", "涨速比"], 0.0)
    amplitude = get_field_value(["amplitude", "f7", "振幅"], 0.0)
    volume_ratio = get_field_value(["volume_ratio", "f10", "量比"], 0.0)
    latest_price = get_field_value(["latest_price", "f2", "最新价", "现价"], 0.0)
    open_price = get_field_value(["open_price", "f17", "今开", "开盘价"], 0.0)
    high_price = get_field_value(["high_price", "f15", "最高", "最高价"], 0.0)
    low_price = get_field_value(["low_price", "f16", "最低", "最低价"], 0.0)

    # 转换为数值
    try:
        change_rate = float(change_rate) if change_rate else 0.0
        speed_increase = float(speed_increase) if speed_increase else 0.0
        amplitude = float(amplitude) if amplitude else 0.0
        volume_ratio = float(volume_ratio) if volume_ratio else 0.0
        latest_price = float(latest_price) if latest_price else 0.0
        open_price = float(open_price) if open_price else 0.0
        high_price = float(high_price) if high_price else 0.0
        low_price = float(low_price) if low_price else 0.0
    except (ValueError, TypeError):
        return []

    # 判断上涨异动
    if change_rate >= 9.5:
        movement_types.append("limit_up")  # 封涨停板
    elif change_rate >= threshold_config["change_rate_threshold"]:
        if speed_increase >= threshold_config["speed_threshold"]:
            movement_types.append("rocket_launch")  # 火箭发射
        else:
            movement_types.append("rapid_rebound")  # 快速反弹
    elif speed_increase >= threshold_config["speed_threshold"]:
        movement_types.append("rocket_launch")  # 火箭发射

    # 判断下跌异动
    if change_rate <= -9.5:
        movement_types.append("limit_down")  # 封跌停板
    elif change_rate <= -threshold_config["change_rate_threshold"]:
        if speed_increase <= -threshold_config["speed_threshold"]:
            movement_types.append("accelerated_decline")  # 加速下跌
            movement_types.append("high_platform_dive")  # 高台跳水
        else:
            movement_types.append("accelerated_decline")  # 加速下跌

    # 判断成交量异动
    if volume_ratio >= threshold_config["volume_ratio_threshold"]:
        if change_rate > 0:
            movement_types.append("large_buy")  # 大笔买入
        elif change_rate < 0:
            movement_types.append("large_sell")  # 大笔卖出

    # 判断振幅异动
    if amplitude >= threshold_config["amplitude_threshold"]:
        if change_rate > 0:
            movement_types.append("large_buy_orders")  # 有大买盘
        elif change_rate < 0:
            movement_types.append("large_sell_orders")  # 有大卖盘

    return movement_types


__all__ = [
    "fetch_market_abnormal_movement",
    "fetch_abnormal_movement_by_speed",
    "identify_abnormal_movement_type",
    "ABNORMAL_MOVEMENT_TYPES",
]

