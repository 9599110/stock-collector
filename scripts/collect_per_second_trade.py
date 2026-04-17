#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
采集每秒成交数据的示例脚本

功能描述:
    本脚本用于采集股票的每秒成交数据，包括：
    - 获取指定股票的每秒成交明细
    - 支持上交所和深交所股票
    - 支持指定交易日期或使用当前日期
    - 可选择是否使用代理
    - 输出数据预览和统计信息
    - 支持将数据保存为CSV文件

数据说明:
    每秒成交数据包含以下字段：
    - time: 交易时间（HH:MM:SS格式）
    - price: 成交价格
    - volume: 成交量（手）
    - amount: 成交金额（元）
    - buy_sell: 买卖方向（买入/卖出）

使用方法:
    1. 基本用法（使用默认参数）:
       python scripts/collect_per_second_trade.py
    
    2. 修改代码中的参数:
       - sec_id: 股票代码（格式：上交所 "1.600519"，深交所 "0.300521"）
       - trade_date: 交易日期（格式："YYYY-MM-DD"，None表示当前日期）
       - use_proxy: 是否使用代理（True/False）
    
    3. 保存数据到文件:
       取消注释文件保存相关代码，数据将保存为CSV格式

使用示例:
    # 示例1: 采集深交所股票300521的当前日期每秒成交数据
    python scripts/collect_per_second_trade.py
    
    # 示例2: 在代码中修改参数采集上交所股票600519
    # 修改 sec_id = "1.600519"
    # 修改 trade_date = "2024-01-15"  # 指定日期
    # 修改 use_proxy = True  # 使用代理
    
    # 示例3: 批量采集多个股票（需要修改代码循环处理）
    # stocks = ["0.300521", "1.600519", "0.000001"]
    # for sec_id in stocks:
    #     df = fetch_per_second_trade(client, sec_id, ...)

注意事项:
    - 股票代码格式：上交所使用 "1.股票代码"，深交所使用 "0.股票代码"
    - 非交易时间可能无法获取数据
    - 使用代理时请确保代理配置正确
    - 大量数据采集时注意API调用频率限制
"""

from __future__ import annotations

import sys
from pathlib import Path

# 添加项目根目录到路径，以便导入项目模块

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


from stock_collector.core.http_client import HttpClient
from stock_collector.providers.eastmoney import fetch_per_second_trade
from stock_collector.utils.Logger import get_logger

# 初始化日志记录器
logger = get_logger(__name__)


def main():
    """
    主函数：采集每秒成交数据
    
    流程：
    1. 创建HTTP客户端实例
    2. 配置股票代码和参数
    3. 调用API获取每秒成交数据
    4. 显示数据预览和统计信息
    5. 可选：保存数据到CSV文件
    """
    # 创建 HttpClient 实例
    # load_proxies_from_file=True 表示从配置文件加载代理列表
    client = HttpClient(load_proxies_from_file=True)
    
    try:
        # ========== 配置参数区域 ==========
        # 股票代码格式说明：
        # - 上交所：使用 "1.股票代码"，例如 "1.600519" 表示600519
        # - 深交所：使用 "0.股票代码"，例如 "0.300521" 表示300521
        sec_id = "0.300521"  # 示例：深交所股票300521
        
        # 交易日期（可选）
        # - None: 使用当前日期
        # - "YYYY-MM-DD": 指定日期，例如 "2024-01-15"
        trade_date = None
        
        # 是否使用代理
        # - False: 不使用代理，直接访问
        # - True: 使用代理池中的代理（需要配置代理）
        use_proxy = False
        # ===================================
        
        logger.info(f"开始采集每秒成交数据")
        logger.info(f"  股票代码: {sec_id}")
        logger.info(f"  交易日期: {trade_date or '当前日期'}")
        logger.info(f"  使用代理: {use_proxy}")
        
        # 调用API获取每秒成交数据
        # fetch_per_second_trade 函数会返回一个pandas DataFrame
        df = fetch_per_second_trade(
            client=client,      # HTTP客户端实例
            sec_id=sec_id,       # 股票代码
            trade_date=trade_date,  # 交易日期
            use_proxy=use_proxy,    # 是否使用代理
        )
        
        # 检查是否获取到数据
        if df.empty:
            logger.warning("未获取到数据，可能原因：")
            logger.warning("  1. 非交易时间")
            logger.warning("  2. 股票代码错误")
            logger.warning("  3. 指定日期无交易数据")
            logger.warning("  4. API访问受限")
            return
        
        # 显示数据基本信息
        logger.info(f"成功获取 {len(df)} 条每秒成交数据")
        logger.info(f"数据时间范围: {df['time'].min()} ~ {df['time'].max()}")
        
        # 显示数据预览（前10条）
        logger.info(f"\n数据预览（前10条）:\n{df.head(10)}")
        
        # 显示数据统计信息
        logger.info(f"\n数据统计信息:\n{df.describe()}")
        
        # ========== 可选：保存数据到文件 ==========
        # 取消下面的注释以保存数据为CSV文件
        # output_file = f"per_second_trade_{sec_id.replace('.', '_')}.csv"
        # df.to_csv(output_file, index=False, encoding='utf-8-sig')
        # logger.info(f"数据已保存到: {output_file}")
        # ==========================================
        
    except Exception as e:
        # 捕获并记录所有异常
        logger.error(f"采集每秒成交数据时发生异常: {str(e)}", exc_info=True)
        sys.exit(1)
    
    finally:
        # 确保关闭HTTP客户端，释放资源
        client.close()
        logger.info("HTTP客户端已关闭")


if __name__ == "__main__":
    main()

