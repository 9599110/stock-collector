#!/usr/bin/env python3
"""
秒成交数据规律分析工具 - 命令行工具
分析秒成交数据中的隐含规律和信息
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

from stock_collector.core.http_client import HttpClient
from scripts.collect.quantitative_data_collector import collect_all_data
from scripts.analyze.pattern_analyzer import analyze_trading_patterns, TradingPattern


def print_pattern_analysis(pattern: TradingPattern, stock_code: str):
    """打印模式分析结果"""
    print("=" * 80)
    print(f"股票代码: {stock_code}")
    print("=" * 80)
    print()
    
    print("【交易频率分析】")
    print(f"  平均交易间隔: {pattern.avg_interval_seconds:.2f} 秒")
    print(f"  交易节奏: {pattern.trading_rhythm}")
    print()
    
    print("【价格波动分析】")
    print(f"  价格波动率: {pattern.price_volatility:.4f}")
    print(f"  价格跳跃次数: {pattern.price_jump_count}")
    print(f"  价格跳跃比例: {pattern.price_jump_ratio * 100:.2f}%")
    print()
    
    print("【成交量分布分析】")
    print(f"  成交量分布类型: {pattern.volume_distribution}")
    print(f"  成交量集中度: {pattern.volume_concentration:.2f}")
    print()
    
    print("【买卖单模式分析】")
    print(f"  买卖单模式: {pattern.buy_sell_pattern}")
    print(f"  最大连续买入: {pattern.consecutive_buy_count} 笔")
    print(f"  最大连续卖出: {pattern.consecutive_sell_count} 笔")
    print()
    
    print("【大单规律分析】")
    print(f"  大单出现频率: {pattern.large_order_frequency:.2f} 次/分钟")
    print(f"  大单时间模式: {pattern.large_order_timing_pattern}")
    print()
    
    print("【异常检测】")
    if pattern.abnormal_trades_detected:
        print(f"  ⚠️  检测到异常交易")
        for anomaly_type in pattern.abnormal_types:
            print(f"    - {anomaly_type}")
    else:
        print("  ✅ 未检测到异常交易")
    print()
    
    print("【隐含信息】")
    if pattern.implied_info:
        for i, info in enumerate(pattern.implied_info, 1):
            print(f"  {i}. {info}")
    else:
        print("  暂无特殊发现")
    print()
    
    print("【分析置信度】")
    print(f"  置信度: {pattern.confidence * 100:.1f}%")
    print()
    
    print("=" * 80)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="分析秒成交数据规律")
    parser.add_argument("code", help="股票代码（如 688456）")
    parser.add_argument(
        "--threshold",
        type=int,
        default=100,
        help="大单阈值（手），默认100手"
    )
    parser.add_argument(
        "--proxy",
        action="store_true",
        help="使用代理"
    )
    
    args = parser.parse_args()
    
    stock_code = args.code
    large_order_threshold = args.threshold
    use_proxy = args.proxy
    
    print(f"\n开始分析股票 {stock_code} 的秒成交数据规律...")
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
        
        if not trading_data:
            print("❌ 未获取到秒成交数据")
            sys.exit(1)
        
        print(f"✅ 获取到 {len(trading_data)} 条秒成交数据")
        print()
        
        # 分析规律
        print("正在分析数据规律...")
        pattern = analyze_trading_patterns(
            trading_data=trading_data,
            large_order_threshold=large_order_threshold
        )
        
        # 打印结果
        print_pattern_analysis(pattern, stock_code)
        
    except Exception as e:
        print(f"\n❌ 分析失败: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

