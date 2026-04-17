"""EastMoney 量化采集 collector.

将 providers/eastmoney 的 API 调用封装为 services 可复用的采集入口，
使 services 不再直接依赖某个 provider 的具体函数实现。
"""

from __future__ import annotations

import time
import traceback
from typing import Any, Dict, Optional

import pandas as pd

from stock_collector.core.http_client import HttpClient
from stock_collector.providers.eastmoney import fetch_per_second_trade
from stock_collector.providers.eastmoney.api.real_time_fund_flow import fetch_real_time_fund_flow
from stock_collector.providers.eastmoney.api.real_time_prices import fetch_real_time_prices
from stock_collector.utils.interval import sleep_interval
from stock_collector.utils.stock_code import get_sec_id


class EastMoneyQuantitativeCollector:
    def collect_quantitative_data(
        self,
        *,
        stock_code: str,
        client: HttpClient,
        use_proxy: Optional[bool] = None,
        request_interval: float = 0.5,
    ) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "code": stock_code,
            "success": False,
            "price_df": pd.DataFrame(),
            "fund_flow_df": pd.DataFrame(),
            "per_second_data": None,
            "pre_price": 0.0,
            "error": None,
            "timing": {},
        }

        try:
            # 1) 五档价格
            start_time = time.time()
            price_df = fetch_real_time_prices(
                code=stock_code,
                client=client,
                use_proxy=use_proxy,
            )
            result["price_df"] = price_df
            result["timing"]["fetch_prices"] = time.time() - start_time
            if price_df.empty:
                result["error"] = "无法获取五档价格数据"
                return result

            if request_interval > 0:
                sleep_interval(request_interval, variance=0.0)

            # 2) 资金流
            start_time = time.time()
            fund_flow_df = fetch_real_time_fund_flow(
                code=stock_code,
                client=client,
                use_proxy=use_proxy,
            )
            result["fund_flow_df"] = fund_flow_df
            result["timing"]["fetch_fund_flow"] = time.time() - start_time

            if request_interval > 0:
                sleep_interval(request_interval, variance=0.0)

            # 3) 秒成交
            start_time = time.time()
            sec_id = get_sec_id(stock_code)
            per_second_result = fetch_per_second_trade(
                client=client,
                sec_id=sec_id,
                trade_date=None,
                use_proxy=use_proxy,
            )
            result["timing"]["fetch_per_second"] = time.time() - start_time

            if not per_second_result.get("success", False):
                result["error"] = (
                    f"无法获取秒成交数据: {per_second_result.get('error', '未知错误')}"
                )
                return result

            data_section = per_second_result.get("data")
            if data_section is None or (
                hasattr(data_section, "empty") and data_section.empty
            ):
                result["error"] = "秒成交数据为空"
                return result

            pre_price = per_second_result.get("pre_price", 0)
            if pre_price == 0:
                result["error"] = "前收盘价为0"
                return result

            # 4) 组装交易数据（List[Dict]）
            start_time = time.time()
            trading_data = []
            for _, row in data_section.iterrows():
                dt = row.get("datetime")
                if pd.isna(dt):
                    continue

                time_str = dt.strftime("%H:%M:%S") if hasattr(dt, "strftime") else str(dt)
                trade_type = int(row.get("trade_type", 0))

                # 跳过集合竞价
                if trade_type == 4:
                    continue

                trading_data.append(
                    {
                        "time": time_str,
                        "price": float(row.get("price", 0)),
                        "volume": int(row.get("volume", 0)),
                        "field3": int(row.get("field3", 0)),
                        "trade_type": trade_type,
                    }
                )

            result["timing"]["process_data"] = time.time() - start_time
            if not trading_data:
                result["error"] = "没有有效的交易数据"
                return result

            result["per_second_data"] = trading_data
            result["pre_price"] = pre_price
            result["success"] = True
            result["daily_total_volume"] = sum(t.get("volume", 0) for t in trading_data)
            return result

        except Exception as e:
            result["error"] = str(e)
            traceback.print_exc()
            return result

