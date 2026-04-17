"""价格复权工具函数.

提供前复权、后复权计算功能，基于分红数据。
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from ..utils.Logger import get_logger

logger = get_logger(__name__)


def calculate_forward_adjustment_factors(
    dividend_df: pd.DataFrame,
    kline_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    计算前复权因子.
    
    前复权：保持最新价格不变，将历史价格向前调整。
    复权因子按除权除息日计算，从最新日期往前累乘。
    
    复权因子计算公式（使用除权除息日前一交易日的收盘价）：
    1. 现金分红（每10股派X元）：factor = (前收盘价 - X/10) / 前收盘价
    2. 送股（每10股送Y股）：factor = 1 / (1 + Y/10)
    3. 转增（每10股转增Z股）：factor = 1 / (1 + Z/10)
    4. 同时有现金和送股/转增：factor = (前收盘价 - X/10) / (前收盘价 * (1 + Y/10 + Z/10))
    
    Args:
        dividend_df: 分红数据DataFrame，必须包含以下列：
            - ex_date: 除权除息日（DATE类型）
            - cash_per_10: 每10股派现（元）
            - stock_bonus_per_10: 每10股送股（股）
            - transfer_per_10: 每10股转增（股）
            - is_unassign: 是否不分配（1=不分配，0=分配）
        kline_df: K线数据DataFrame（可选），用于获取除权除息日前一交易日的收盘价，
                  如果提供，将使用实际价格计算复权因子，否则使用简化公式
    
    Returns:
        包含复权因子的DataFrame，列包括：
            - ex_date: 除权除息日
            - adjust_factor: 复权因子
            - cum_factor: 累计复权因子（从最新日期往前累乘）
    
    Note:
        - 复权因子按ex_date升序排列（最早的在前面）
        - 累计复权因子：最新日期的cum_factor=1.0，历史日期往前累乘
    """
    if dividend_df.empty:
        logger.warning("分红数据为空，返回空DataFrame")
        return pd.DataFrame()
    
    # 过滤掉不分配的记录
    dividend_df = dividend_df.copy()
    if "is_unassign" in dividend_df.columns:
        dividend_df = dividend_df[dividend_df["is_unassign"] != 1]
    
    # 过滤掉没有除权除息日的记录（预案阶段的记录）
    dividend_df = dividend_df[dividend_df["ex_date"].notna()]
    
    if dividend_df.empty:
        logger.warning("无有效的分红数据（已排除不分配和预案记录）")
        return pd.DataFrame()
    
    # 按除权除息日升序排列（最早的在前面）
    dividend_df = dividend_df.sort_values("ex_date", ascending=True).reset_index(drop=True)
    
    # 如果有K线数据，用于获取除权除息日前一交易日的收盘价
    price_dict = None
    if kline_df is not None and not kline_df.empty and "close" in kline_df.columns:
        # 确保date列为日期类型，close列为float类型（避免decimal.Decimal类型错误）
        kline_df = kline_df.copy()
        kline_df["date"] = pd.to_datetime(kline_df["date"]).dt.date
        # 确保价格列为数值类型（转换为float，避免decimal.Decimal类型）
        # 使用更彻底的类型转换，确保所有Decimal类型都转换为float
        close_series = pd.to_numeric(kline_df["close"], errors='coerce')
        # 如果还有Decimal类型，手动转换
        if close_series.dtype == 'object':
            # 如果还有object类型（可能包含Decimal），逐个转换
            close_series = close_series.apply(lambda x: float(x) if x is not None and hasattr(x, '__float__') else (float(x) if pd.notna(x) else 0.0))
        kline_df["close"] = close_series.astype(float)
        # 创建日期到收盘价的映射（确保所有值都是float类型）
        price_dict = {date: float(close) for date, close in zip(kline_df["date"], kline_df["close"])}
    
    # 计算每条记录的复权因子
    factors = []
    
    for _, row in dividend_df.iterrows():
        # 检查ex_date是否存在且有效
        ex_date_raw = row.get("ex_date")
        if pd.isna(ex_date_raw) or ex_date_raw is None:
            logger.debug(f"跳过ex_date为null的分红记录: {row.get('info_code', 'N/A')}")
            continue
        
        try:
            ex_date = pd.to_datetime(ex_date_raw).date()
        except (ValueError, TypeError) as e:
            logger.warning(f"无法解析ex_date: {ex_date_raw}, 错误: {e}, 跳过该记录")
            continue
        
        # 确保所有值都转换为float（避免decimal.Decimal类型错误）
        # 使用更可靠的方式：先获取原始值，然后统一转换为float
        def safe_float(value):
            """安全地将值转换为float，处理Decimal、None、字符串等情况"""
            if value is None:
                return 0.0
            try:
                # 如果是Decimal类型，直接转换为float
                if hasattr(value, '__float__'):
                    return float(value)
                # 否则使用pd.to_numeric
                numeric_val = pd.to_numeric(value, errors='coerce')
                return float(numeric_val) if pd.notna(numeric_val) else 0.0
            except (ValueError, TypeError):
                return 0.0
        
        cash_per_10 = safe_float(row.get("cash_per_10", 0))
        stock_bonus_per_10 = safe_float(row.get("stock_bonus_per_10", 0))
        transfer_per_10 = safe_float(row.get("transfer_per_10", 0))
        
        logger.debug(f"处理分红记录: ex_date={ex_date}, cash_per_10={cash_per_10}, stock_bonus_per_10={stock_bonus_per_10}, transfer_per_10={transfer_per_10}")
        
        # 如果现金、送股、转增都为0，复权因子为1（无变化）
        if cash_per_10 == 0 and stock_bonus_per_10 == 0 and transfer_per_10 == 0:
            logger.debug(f"跳过无分红的记录: ex_date={ex_date} (现金、送股、转增都为0)")
            factor = 1.0
        else:
            # 计算每股的现金分红、送股、转增（确保都是float类型）
            cash_per_share = float(cash_per_10 / 10.0)
            bonus_ratio = float(stock_bonus_per_10 / 10.0)
            transfer_ratio = float(transfer_per_10 / 10.0)
            total_ratio = float(bonus_ratio + transfer_ratio)
            
            # 获取除权除息日前一交易日的收盘价
            prev_close = None
            if price_dict:
                # 找到除权除息日之前最近的一个交易日的收盘价
                ex_date_dt = pd.to_datetime(ex_date)
                # 筛选出除权除息日之前的所有交易日
                prev_dates = [(date, close) for date, close in price_dict.items() if pd.to_datetime(date) < ex_date_dt]
                if prev_dates:
                    # 找到最大的日期（最接近除权除息日的交易日）
                    prev_date, prev_close_raw = max(prev_dates, key=lambda x: x[0])
                    # 确保prev_close是float类型（避免decimal.Decimal类型错误）
                    # 使用safe_float函数确保类型正确
                    prev_close = safe_float(prev_close_raw) if prev_close_raw is not None else None
                    logger.debug(f"除权除息日 {ex_date} 的前一交易日: {prev_date}, 收盘价(原始)={prev_close_raw}, 收盘价(转换后)={prev_close}, 类型={type(prev_close)}")
                else:
                    logger.warning(f"未找到除权除息日 {ex_date} 的前一交易日收盘价")
            
            # 前复权因子计算公式（修正版）
            # 前复权：保持最新价格不变，将历史价格向前调整
            # 除权除息日理论价格 = (前收盘价 - 每股现金) / (1 + 送股比例 + 转增比例)
            # 前复权因子 = 前收盘价 / 除权除息日理论价格
            # 这样历史价格乘以这个因子后，就能与最新价格对齐（连续）
            if prev_close and prev_close > 0:
                # 确保所有值都是float类型进行计算（避免decimal.Decimal类型错误）
                # 使用safe_float函数确保类型正确，即使之前已经转换过
                try:
                    prev_close = safe_float(prev_close)
                    cash_per_share = safe_float(cash_per_share)
                    total_ratio = safe_float(total_ratio)
                    
                    # 验证类型（防御性编程）
                    if not isinstance(prev_close, float):
                        raise TypeError(f"prev_close应该是float，实际是{type(prev_close)}")
                    if not isinstance(cash_per_share, float):
                        raise TypeError(f"cash_per_share应该是float，实际是{type(cash_per_share)}")
                    if not isinstance(total_ratio, float):
                        raise TypeError(f"total_ratio应该是float，实际是{type(total_ratio)}")
                except (TypeError, ValueError) as e:
                    logger.error(f"类型转换失败: ex_date={ex_date}, error={e}, prev_close={prev_close} (type: {type(prev_close)}), cash_per_share={cash_per_share} (type: {type(cash_per_share)})")
                    factor = 1.0
                    factors.append({
                        "ex_date": ex_date,
                        "adjust_factor": factor,
                    })
                    continue
                
                # 计算除权除息日理论价格
                try:
                    if total_ratio > 0:
                        # 有送股/转增：除权价 = (前收盘价 - 每股现金) / (1 + 送股比例 + 转增比例)
                        ex_price = float((prev_close - cash_per_share) / (1.0 + total_ratio))
                    else:
                        # 只有现金分红，无送股/转增：除权价 = 前收盘价 - 每股现金
                        ex_price = float(prev_close - cash_per_share)
                except TypeError as e:
                    logger.error(f"计算除权价时类型错误: ex_date={ex_date}, prev_close={prev_close} (type: {type(prev_close)}), cash_per_share={cash_per_share} (type: {type(cash_per_share)}), error={e}")
                    factor = 1.0
                    factors.append({
                        "ex_date": ex_date,
                        "adjust_factor": factor,
                    })
                    continue
                
                # 前复权因子 = 前收盘价 / 除权价
                # 这表示历史价格需要乘以这个因子才能对齐到最新价格水平
                if ex_price > 0:
                    factor = float(prev_close / ex_price)
                    logger.debug(f"除权除息日 {ex_date}: 前收盘价={prev_close:.4f}, 除权价={ex_price:.4f}, 复权因子={factor:.6f}")
                else:
                    logger.warning(f"除权价 <= 0，无法计算复权因子: ex_date={ex_date}, prev_close={prev_close}, ex_price={ex_price}")
                    factor = 1.0
            else:
                # 如果没有前收盘价，使用简化公式（假设基准价格为10元）
                # 注意：这种情况下计算结果可能不够准确，建议提供kline_df
                assumed_prev_close = 10.0
                cash_per_share = float(cash_per_share)
                total_ratio = float(total_ratio)
                
                if total_ratio > 0:
                    # 有送股/转增
                    assumed_ex_price = float((assumed_prev_close - cash_per_share) / (1.0 + total_ratio))
                else:
                    # 只有现金分红
                    assumed_ex_price = float(assumed_prev_close - cash_per_share)
                
                if assumed_ex_price > 0:
                    factor = float(assumed_prev_close / assumed_ex_price)
                else:
                    logger.warning(f"假设除权价 <= 0，使用因子1.0: ex_date={ex_date}")
                    factor = 1.0
        
        factors.append({
            "ex_date": ex_date,
            "adjust_factor": factor,
        })
    
    factor_df = pd.DataFrame(factors)
    
    if factor_df.empty:
        logger.warning(f"未找到有效的除权除息记录，所有复权因子为1.0")
        logger.info(f"分红数据总记录数: {len(dividend_df)}, 有效记录数: 0")
        if not dividend_df.empty:
            logger.debug(f"分红数据示例（前3条）:")
            for idx, (_, row) in enumerate(dividend_df.head(3).iterrows()):
                logger.debug(f"  记录{idx+1}: ex_date={row.get('ex_date')}, cash_per_10={row.get('cash_per_10')}, stock_bonus_per_10={row.get('stock_bonus_per_10')}, transfer_per_10={row.get('transfer_per_10')}")
    else:
        # 计算累计复权因子（从最新日期往前累乘，最新日期为1.0）
        # 因为我们是按日期升序排列的，所以需要从后往前累乘
        factor_df["cum_factor"] = factor_df["adjust_factor"].iloc[::-1].cumprod().iloc[::-1]
        
        logger.info(f"计算前复权因子: {len(factor_df)} 个除权除息日")
        logger.info(f"复权因子详情:")
        for _, row in factor_df.iterrows():
            logger.info(f"  除权除息日: {row['ex_date']}, 单次因子: {row['adjust_factor']:.6f}, 累计因子: {row['cum_factor']:.6f}")
        logger.debug(f"复权因子范围: {factor_df['adjust_factor'].min():.6f} ~ {factor_df['adjust_factor'].max():.6f}")
        logger.debug(f"累计复权因子范围: {factor_df['cum_factor'].min():.6f} ~ {factor_df['cum_factor'].max():.6f}")
    
    return factor_df


def apply_forward_adjustment(
    kline_df: pd.DataFrame,
    dividend_df: pd.DataFrame,
    price_columns: Optional[list[str]] = None,
) -> pd.DataFrame:
    """
    对K线数据应用前复权.
    
    Args:
        kline_df: K线数据DataFrame，必须包含以下列：
            - date: 交易日期（DATE类型或可转换为日期）
            - open, high, low, close: 价格字段
            - 其他字段（volume, amount等）保持不变
        dividend_df: 分红数据DataFrame（传递给calculate_forward_adjustment_factors）
        price_columns: 需要复权的价格列名，默认为 ["open", "high", "low", "close"]
    
    Returns:
        前复权后的K线数据DataFrame
    
    Note:
        - 前复权保持最新价格不变，历史价格向前调整
        - 只有价格字段会被复权，成交量、成交额等保持不变
    """
    if price_columns is None:
        price_columns = ["open", "high", "low", "close"]
    
    # 计算复权因子（传入K线数据以获取准确的除权除息日前收盘价）
    factor_df = calculate_forward_adjustment_factors(dividend_df, kline_df=kline_df)
    
    if factor_df.empty:
        logger.warning("无复权因子，返回原始K线数据")
        return kline_df.copy()
    
    # 复制K线数据
    adjusted_df = kline_df.copy()
    
    # 确保date列为日期类型，价格列为float类型（避免decimal.Decimal类型错误）
    adjusted_df["date"] = pd.to_datetime(adjusted_df["date"]).dt.date
    
    # 确保所有价格列都是float类型（避免decimal.Decimal与float相乘的错误）
    for col in price_columns:
        if col in adjusted_df.columns:
            adjusted_df[col] = pd.to_numeric(adjusted_df[col], errors='coerce').astype(float)
    
    # 合并复权因子（使用最近的有效复权因子）
    # 对于每个交易日，使用该日期之前（含当日）最新的复权因子的累计值
    adjusted_df = adjusted_df.sort_values("date", ascending=True).reset_index(drop=True)
    
    # 创建复权因子映射（日期 -> 累计复权因子）
    # 对于日期d，使用ex_date <= d 的最新复权因子的累计值
    factor_dict = {}
    
    for _, factor_row in factor_df.iterrows():
        ex_date = factor_row["ex_date"]
        cum_factor = factor_row["cum_factor"]
        # 对于所有 >= ex_date 的日期，使用这个累计复权因子
        factor_dict[ex_date] = cum_factor
    
    # 为每个交易日找到对应的累计复权因子
    # 前复权逻辑：对除权除息日之前的历史价格进行复权
    # 方法：找到该日期之后（>= 当日）最近的ex_date对应的cum_factor
    # 如果该日期在所有除权除息日之前，使用最新的（最大的）cum_factor
    def get_cum_factor(date):
        # 前复权逻辑：
        # 1. 如果该日期 >= 某个ex_date，使用该ex_date对应的cum_factor（该ex_date是第一个 >= date 的ex_date）
        # 2. 如果该日期 < 所有ex_date（在所有除权除息日之前），使用最新的（最大的）cum_factor
        
        # 找到 >= date 的所有ex_date中最小的那个（最近的除权除息日）
        future_factors = {
            ex_date: cum_factor
            for ex_date, cum_factor in factor_dict.items()
            if ex_date >= date  # 该日期之后（含当日）的除权除息日
        }
        
        if future_factors:
            # 如果该日期之后有除权除息日，使用最近的那个（最小的ex_date）
            min_ex_date = min(future_factors.keys())
            return future_factors[min_ex_date]
        else:
            # 如果该日期在所有除权除息日之前，使用最新的（最大的）cum_factor
            # 这样可以确保所有历史价格都应用最新的复权因子
            if factor_dict:
                max_cum_factor = max(factor_dict.values())
                return max_cum_factor
        
        return 1.0  # 如果没有找到任何复权因子，使用1.0（不复权）
    
    adjusted_df["_cum_factor"] = adjusted_df["date"].apply(get_cum_factor)
    
    # 调试：显示复权前后价格对比（前5条和后5条）
    # 保存原始价格用于对比
    original_df = kline_df.copy()
    original_df["date"] = pd.to_datetime(original_df["date"]).dt.date
    original_price_dict = dict(zip(original_df["date"], original_df["close"] if "close" in original_df.columns else [0] * len(original_df)))
    
    logger.info("前复权前后价格对比（前5条）:")
    sample_df = adjusted_df.head(5).copy()
    for _, row in sample_df.iterrows():
        date_val = row["date"]
        date_str = date_val.strftime("%Y-%m-%d") if hasattr(date_val, "strftime") else str(date_val)
        close_before = original_price_dict.get(date_val, "N/A")
        close_after = row["close"] if "close" in adjusted_df.columns else "N/A"
        factor = row["_cum_factor"]
        logger.info(f"  {date_str}: 不复权={close_before}, 复权因子={factor:.6f}, 复权后={close_after:.4f}")
    
    logger.info("前复权前后价格对比（后5条）:")
    sample_df = adjusted_df.tail(5).copy()
    for _, row in sample_df.iterrows():
        date_val = row["date"]
        date_str = date_val.strftime("%Y-%m-%d") if hasattr(date_val, "strftime") else str(date_val)
        close_before = original_price_dict.get(date_val, "N/A")
        close_after = row["close"] if "close" in adjusted_df.columns else "N/A"
        factor = row["_cum_factor"]
        logger.info(f"  {date_str}: 不复权={close_before}, 复权因子={factor:.6f}, 复权后={close_after:.4f}")
    
    # 应用复权因子到价格字段
    for col in price_columns:
        if col in adjusted_df.columns:
            adjusted_df[col] = adjusted_df[col] * adjusted_df["_cum_factor"]
    
    # 删除临时列
    adjusted_df = adjusted_df.drop(columns=["_cum_factor"])
    
    logger.info(f"应用前复权完成: {len(adjusted_df)} 条K线数据，{len(factor_df)} 个复权点")
    
    return adjusted_df

