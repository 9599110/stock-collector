#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集每秒成交数据的脚本.

功能描述:
    本脚本用于采集股票的每秒成交数据，包括：
    - 获取指定股票的每秒成交明细
    - 支持上交所和深交所股票
    - 支持指定交易日期或使用当前日期
    - 可选择是否使用代理
    - 输出数据预览和统计信息
    - 支持将数据保存为CSV文件
"""

from __future__ import annotations

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

from stock_collector.core.http_client import HttpClient
from stock_collector.providers.eastmoney import fetch_per_second_trade
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def main():
    """主函数：采集每秒成交数据."""
    # 创建HTTP客户端
    client = HttpClient(use_random_ua=True, load_proxies_from_file=True)
    
    try:
        # 配置参数（可根据需要修改）
        sec_id = "0.300521"  # 股票代码（格式：上交所 "1.600519"，深交所 "0.300521"）
        trade_date = None  # 交易日期（格式："YYYY-MM-DD"，None表示当前日期）
        use_proxy = True  # 是否使用代理
        
        logger.info(f"开始采集每秒成交数据: sec_id={sec_id}, trade_date={trade_date}")
        
        # 采集数据
        df = fetch_per_second_trade(
            client=client,
            sec_id=sec_id,
            trade_date=trade_date,
            use_proxy=use_proxy,
        )
        
        if df is None or len(df) == 0:
            logger.warning("未获取到数据")
            return
        
        # 输出统计信息
        logger.info(f"成功采集到 {len(df)} 条每秒成交数据")
        logger.info(f"\n数据预览:\n{df.head(10)}")
        logger.info(f"\n数据统计:\n{df.describe()}")
        
        # 可选：保存数据到CSV文件
        # output_file = f"per_second_trade_{sec_id.replace('.', '_')}.csv"
        # df.to_csv(output_file, index=False, encoding='utf-8-sig')
        # logger.info(f"数据已保存到: {output_file}")
        
    except Exception as e:
        logger.error(f"采集每秒成交数据时发生异常: {str(e)}", exc_info=True)
    finally:
        client.close()


if __name__ == "__main__":
    main()

