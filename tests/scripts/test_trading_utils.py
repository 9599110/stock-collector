#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试交易工具箱函数

测试 parse_log_file 和 split_auction_and_trading_data 函数的功能。
"""

from stock_collector.data import (
    parse_log_file,
    split_auction_and_trading_data,
)


def test_parse_log_file():
    """测试解析日志文件"""
    print("=" * 80)
    print("测试 parse_log_file 函数")
    print("=" * 80)
    
    try:
        data = parse_log_file("600977.log")
        print(f"✓ 成功解析日志文件")
        print(f"  股票代码: {data['data']['code']}")
        print(f"  前收盘价: {data['data']['prePrice']}")
        print(f"  市场代码: {data['data'].get('market', 'N/A')}")
        print(f"  交易明细总数: {len(data['data']['details'])}")
        return data
    except Exception as e:
        print(f"✗ 解析失败: {e}")
        return None


def test_split_auction_and_trading_data(data):
    """测试拆分集合竞价和交易数据"""
    print("\n" + "=" * 80)
    print("测试 split_auction_and_trading_data 函数")
    print("=" * 80)
    
    if not data:
        print("✗ 无法测试：数据为空")
        return
    
    try:
        details = data['data']['details']
        auction_data, trading_data = split_auction_and_trading_data(details)
        
        print(f"✓ 成功拆分数据")
        print(f"  集合竞价记录数: {len(auction_data)}")
        print(f"  连续交易记录数: {len(trading_data)}")
        
        if auction_data:
            print(f"\n  集合竞价示例（前3条）:")
            for i, record in enumerate(auction_data[:3], 1):
                print(f"    {i}. 时间: {record['time']}, "
                      f"价格: {record['price']}, "
                      f"成交量: {record['volume']}")
        
        if trading_data:
            print(f"\n  连续交易示例（前3条）:")
            for i, record in enumerate(trading_data[:3], 1):
                trade_type_name = {1: "卖出", 2: "买入"}.get(record['trade_type'], "未知")
                print(f"    {i}. 时间: {record['time']}, "
                      f"价格: {record['price']}, "
                      f"成交量: {record['volume']}, "
                      f"类型: {trade_type_name}({record['trade_type']})")
        
        # 统计买入卖出
        buy_count = sum(1 for t in trading_data if t['trade_type'] == 2)
        sell_count = sum(1 for t in trading_data if t['trade_type'] == 1)
        buy_volume = sum(t['volume'] for t in trading_data if t['trade_type'] == 2)
        sell_volume = sum(t['volume'] for t in trading_data if t['trade_type'] == 1)
        
        print(f"\n  交易统计:")
        print(f"    买入次数: {buy_count}, 买入总量: {buy_volume:,}手")
        print(f"    卖出次数: {sell_count}, 卖出总量: {sell_volume:,}手")
        print(f"    净流入: {buy_volume - sell_volume:,}手")
        
    except Exception as e:
        print(f"✗ 拆分失败: {e}")
        import traceback
        traceback.print_exc()


def main():
    """主函数"""
    print("开始测试交易工具箱函数\n")
    
    # 测试解析日志文件
    data = test_parse_log_file()
    
    # 测试拆分数据
    test_split_auction_and_trading_data(data)
    
    print("\n" + "=" * 80)
    print("测试完成")
    print("=" * 80)


if __name__ == "__main__":
    main()

