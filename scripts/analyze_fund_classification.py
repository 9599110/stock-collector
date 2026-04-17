#!/usr/bin/env python3
"""
资金分类分析工具 - 命令行工具
根据资金流入数据在秒成交数据中拆解出主力、超大单、大单、中单、小单分布位置，推断其意图
"""

import sys
import argparse
from typing import Optional

from stock_collector.utils.script_utils import setup_project_path
import sys
from pathlib import Path

# 设置项目路径
project_root = setup_project_path()
# 添加项目根目录到sys.path，以便导入scripts模块
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import pandas as pd

from stock_collector.core.http_client import HttpClient
from scripts.collect.quantitative_data_collector import collect_all_data
from scripts.analyze.fund_classification_analyzer import analyze_fund_classification


def format_amount(amount: float) -> str:
    """格式化金额"""
    if amount >= 100000000:
        return f"{amount / 100000000:.2f}亿"
    elif amount >= 10000:
        return f"{amount / 10000:.2f}万"
    else:
        return f"{amount:.2f}"


def print_classification_result(result: dict, stock_code: str):
    """打印分类分析结果"""
    print("=" * 80)
    print(f"股票代码: {stock_code}")
    print("=" * 80)
    print()
    
    classification = result['classification']
    intents = result['intents']
    price_distributions = result['price_distributions']
    time_distributions = result['time_distributions']
    thresholds = result.get('thresholds', {})
    
    # 0. 显示动态阈值
    if thresholds:
        print("【动态分类阈值】")
        super_large_threshold = thresholds.get('super_large', 0)
        large_threshold = thresholds.get('large', 0)
        medium_threshold = thresholds.get('medium', 0)
        print(f"  超大单阈值: > {format_amount(super_large_threshold)} (90分位数)")
        print(f"  大单阈值: {format_amount(large_threshold)} - {format_amount(super_large_threshold)} (70-90分位数)")
        print(f"  中单阈值: {format_amount(medium_threshold)} - {format_amount(large_threshold)} (30-70分位数)")
        print(f"  小单阈值: < {format_amount(medium_threshold)} (< 30分位数)")
        print("  (注：阈值根据当前秒成交数据的成交金额分位数动态计算)")
        print()
    
    # 1. 资金分类统计
    print("【资金分类统计】")
    print()
    
    # 超大单
    super_large_threshold = thresholds.get('super_large', 0)
    print(f"📊 超大单（> {format_amount(super_large_threshold)}）:")
    print(f"  买入: {classification.super_large_buy_count}笔, "
          f"{format_amount(classification.super_large_buy_amount)}, "
          f"{classification.super_large_buy_volume}手")
    print(f"  卖出: {classification.super_large_sell_count}笔, "
          f"{format_amount(classification.super_large_sell_amount)}, "
          f"{classification.super_large_sell_volume}手")
    net_super = classification.super_large_buy_amount - classification.super_large_sell_amount
    print(f"  净流入: {format_amount(net_super)}")
    print()
    
    # 大单
    large_threshold = thresholds.get('large', 0)
    medium_threshold = thresholds.get('medium', 0)
    print(f"📊 大单（{format_amount(medium_threshold)} - {format_amount(large_threshold)}）:")
    print(f"  买入: {classification.large_buy_count}笔, "
          f"{format_amount(classification.large_buy_amount)}, "
          f"{classification.large_buy_volume}手")
    print(f"  卖出: {classification.large_sell_count}笔, "
          f"{format_amount(classification.large_sell_amount)}, "
          f"{classification.large_sell_volume}手")
    net_large = classification.large_buy_amount - classification.large_sell_amount
    print(f"  净流入: {format_amount(net_large)}")
    print()
    
    # 中单
    print(f"📊 中单（{format_amount(medium_threshold)} - {format_amount(large_threshold)}）:")
    print(f"  买入: {classification.medium_buy_count}笔, "
          f"{format_amount(classification.medium_buy_amount)}, "
          f"{classification.medium_buy_volume}手")
    print(f"  卖出: {classification.medium_sell_count}笔, "
          f"{format_amount(classification.medium_sell_amount)}, "
          f"{classification.medium_sell_volume}手")
    net_medium = classification.medium_buy_amount - classification.medium_sell_amount
    print(f"  净流入: {format_amount(net_medium)}")
    print()
    
    # 小单
    print(f"📊 小单（< {format_amount(medium_threshold)}）:")
    print(f"  买入: {classification.small_buy_count}笔, "
          f"{format_amount(classification.small_buy_amount)}, "
          f"{classification.small_buy_volume}手")
    print(f"  卖出: {classification.small_sell_count}笔, "
          f"{format_amount(classification.small_sell_amount)}, "
          f"{classification.small_sell_volume}手")
    net_small = classification.small_buy_amount - classification.small_sell_amount
    print(f"  净流入: {format_amount(net_small)}")
    print()
    
    # 2. 意图分析
    print("【意图分析】")
    print()
    for intent in intents:
        print(f"💰 {intent.fund_type}:")
        print(f"  意图: {intent.intent} (置信度: {intent.confidence * 100:.1f}%)")
        print(f"  主要操作价格区间: {intent.price_range}")
        print(f"  时间模式: {intent.time_pattern}")
        if intent.evidence:
            print("  证据:")
            for evidence in intent.evidence:
                print(f"    - {evidence}")
        print()
    
    # 3. 价格分布（主力资金）
    print("【主力资金价格分布】")
    print()
    main_force_dists = [
        d for d in price_distributions
        if d.fund_type in ['super_large', 'large']
    ]
    
    if main_force_dists:
        # 按净流入金额排序
        main_force_dists.sort(key=lambda x: abs(x.net_amount), reverse=True)
        for dist in main_force_dists[:5]:  # 只显示前5个
            fund_type_name = "超大单" if dist.fund_type == 'super_large' else "大单"
            print(f"  {fund_type_name} - {dist.price_range}:")
            print(f"    买入: {dist.buy_count}笔, {format_amount(dist.buy_amount)}")
            print(f"    卖出: {dist.sell_count}笔, {format_amount(dist.sell_amount)}")
            print(f"    净流入: {format_amount(dist.net_amount)}")
            print(f"    平均价格: {dist.avg_price:.2f}元")
            print()
    else:
        print("  无主力资金交易")
        print()
    
    # 4. 时间分布
    print("【时间分布分析】")
    print()
    for fund_type_key, stats in time_distributions.items():
        fund_type_name = {
            'super_large': '超大单',
            'large': '大单',
            'medium': '中单',
            'small': '小单'
        }.get(fund_type_key, fund_type_key)
        
        print(f"  {fund_type_name}:")
        print(f"    买入: {stats['buy_count']}笔, {format_amount(stats['buy_amount'])}")
        print(f"    卖出: {stats['sell_count']}笔, {format_amount(stats['sell_amount'])}")
        print(f"    净流入: {format_amount(stats['net_amount'])}")
        print(f"    时间集中度: {stats['time_concentration']:.2f}")
        print()
    
    print("=" * 80)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="分析资金分类和意图")
    parser.add_argument("code", help="股票代码（如 688456）")
    parser.add_argument(
        "--segments",
        type=int,
        default=10,
        help="价格分段数量，默认10"
    )
    parser.add_argument(
        "--proxy",
        action="store_true",
        help="使用代理"
    )
    
    args = parser.parse_args()
    
    stock_code = args.code
    num_segments = args.segments
    use_proxy = args.proxy
    
    print(f"\n开始分析股票 {stock_code} 的资金分类和意图...")
    print()
    
    # 创建HttpClient
    client = HttpClient(load_proxies_from_file=True)
    
    try:
        # 收集数据
        print("正在获取秒成交数据...")
        data_result = collect_all_data(
            client=client,
            stock_code=stock_code,
            use_proxy=use_proxy,
            request_interval=0.5
        )
        
        if not data_result['success']:
            print(f"❌ 数据收集失败: {data_result.get('error')}")
            sys.exit(1)
        
        trading_data = data_result.get('per_second_data', [])
        current_price = data_result.get('price_df', {}).iloc[0].get('current_price', 0) if not data_result.get('price_df', pd.DataFrame()).empty else 0
        
        if not trading_data:
            print("❌ 未获取到秒成交数据")
            sys.exit(1)
        
        if current_price == 0:
            # 从交易数据中获取当前价格
            if trading_data:
                current_price = trading_data[-1].get('price', 0)
        
        print(f"✅ 获取到 {len(trading_data)} 条秒成交数据，当前价格: {current_price:.2f}元")
        print()
        
        # 分析资金分类
        print("正在分析资金分类和意图...")
        result = analyze_fund_classification(
            trading_data=trading_data,
            current_price=current_price,
            num_price_segments=num_segments
        )
        
        # 打印结果
        print_classification_result(result, stock_code)
        
    except Exception as e:
        print(f"\n❌ 分析失败: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

