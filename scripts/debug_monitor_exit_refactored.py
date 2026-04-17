#!/usr/bin/env python3
"""
量化趋势分析工具 - 重构版
使用通用分析模块，支持并发调用
"""

from __future__ import annotations

import traceback
import time
from typing import Optional, Dict, List, Any
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from stock_collector.utils.script_utils import setup_project_path


setup_project_path()

from stock_collector.utils.interval import sleep_interval

from stock_collector.providers.eastmoney.utils import is_trading_time
from stock_collector.core.http_client import HttpClient

# 导入通用分析模块
from scripts.analyze.quantitative_trend_analyzer import (
    QuantitativeTrendAnalyzer,
    PredictionHistoryManager,
    analyze_stock
)
from scripts.collect.quantitative_data_collector import (
    collect_all_data
)
from stock_collector.utils.stock_code import get_market_code, get_sec_id


def print_quantitative_analysis(
        result: Dict[str, Any],
        history_manager: Optional[PredictionHistoryManager] = None
):
    """打印量化分析结果 - 工整对齐的单行格式"""
    if not result or 'error' in result:
        code = result.get('code', 'UNKNOWN') if result else 'UNKNOWN'
        error = result.get('error', '未知错误') if result else '结果为空'
        print(f"{code:<6} | {'⚠️ 分析失败':<12} | 错误: {error}")
        return

    code = result['code']
    current_price = result['current_price']
    price_change_pct = result['price_change_pct']
    enhanced_feature = result['enhanced_feature']
    prediction = result['prediction']
    timing = result.get('timing', {})

    # 图标映射
    trend_icons = {'up': '📈', 'down': '📉', 'sideways': '➡️'}
    action_icons = {'buy': '🟢', 'sell': '🔴', 'hold': '🟡'}
    risk_icons = {'low': '🟢', 'medium': '🟡', 'high': '🔴'}

    trend_icon = trend_icons.get(prediction['trend_direction'], '➡️')
    action_icon = action_icons.get(prediction['action'], '🟡')
    risk_icon = risk_icons.get(prediction['risk_level'], '🟡')

    # 计算预测涨跌幅
    pred_1min_pct = ((prediction['predicted_price_1min'] / current_price - 1) * 100)
    pred_3min_pct = ((prediction['predicted_price_3min'] / current_price - 1) * 100)
    pred_5min_pct = ((prediction['predicted_price_5min'] / current_price - 1) * 100)

    # 耗时信息
    total_time = timing.get('total', 0) if timing else 0

    # 量化痕迹信息
    trace = enhanced_feature.quantitative_trace
    if trace:
        # 操作区间名称映射
        zone_names = {
            'accumulation': '建仓',
            'wash_trading': '洗盘',
            'lifting': '拉升',
            'distribution': '出货',
            'consolidation': '整理'
        }
        zone_name = zone_names.get(trace.operation_zone, '整理')

        # 下一步动作名称映射
        action_names = {
            'continue_accumulation': '加仓',
            'prepare_lifting': '起涨',
            'continue_lifting': '冲高',
            'prepare_distribution': '减仓',
            'continue_distribution': '下杀',
            'consolidate': '横盘',
            'continue_wash_trading': '洗盘'
        }
        next_action_name = action_names.get(trace.next_action, '横盘')
        
        # 格式化输出
        price_str = f"{current_price:>5.2f}({price_change_pct * 100:>+4.1f}%)"
        pred_1m_str = f"{prediction['predicted_price_1min']:<6.2f}({pred_1min_pct:>+5.2f}%)"
        pred_3m_str = f"{prediction['predicted_price_3min']:<6.2f}({pred_3min_pct:>+5.2f}%)"
        pred_5m_str = f"{prediction['predicted_price_5min']:<6.2f}({pred_5min_pct:>+5.2f}%)"
        action_str = f"{action_icon}{prediction['action'][:1]}({prediction['action_confidence'] * 100:>1.0f}%)"

        # 量化痕迹信息
        trace_info = f"{zone_name[:2]}{trace.zone_confidence * 100:.0f} {next_action_name}{trace.next_action_confidence * 100:.0f}"

        # 添加校正信息
        if history_manager:
            correction = history_manager.get_correction(code)
            if correction.correction_confidence > 0.3:
                trace_info += f" 校{correction.correction_confidence * 100:.0f}"

        line = (
            f"{code:<6} | "
            f"{price_str:<10} | "
            f"情:{enhanced_feature.market_sentiment:<5.2f} "
            f"压:{enhanced_feature.pressure_score:<+5.2f} "
            f"动:{enhanced_feature.momentum_score:<+5.2f} "
            f"主:{enhanced_feature.main_force_net_ratio * 100:<+6.1f}% | "
            f"1m:{pred_1m_str:<12} "
            f"3m:{pred_3m_str:<12} "
            f"5m:{pred_5m_str:<12} | "
            f"{trend_icon}{prediction['trend_direction'][:1]:<1} "
            f"{action_str:<5} "
            f"{risk_icon}{prediction['risk_level'][:1]:<1} | "
            f"{trace_info:<15} | "
            f"{total_time:>5.2f}s"
        )
    else:
        # 如果没有量化痕迹数据
        price_str = f"{current_price:>5.2f}({price_change_pct * 100:>+4.1f}%)"
        pred_1m_str = f"{prediction['predicted_price_1min']:<6.2f}({pred_1min_pct:>+5.2f}%)"
        pred_3m_str = f"{prediction['predicted_price_3min']:<6.2f}({pred_3min_pct:>+5.2f}%)"
        pred_5m_str = f"{prediction['predicted_price_5min']:<6.2f}({pred_5min_pct:>+5.2f}%)"
        action_str = f"{action_icon}{prediction['action'][:1]}({prediction['action_confidence'] * 100:>1.0f}%)"

        trace_info = "无痕迹"
        if history_manager:
            correction = history_manager.get_correction(code)
            if correction.correction_confidence > 0.3:
                trace_info += f" 校{correction.correction_confidence * 100:.0f}"

        line = (
            f"{code:<6} | "
            f"{price_str:<10} | "
            f"情:{enhanced_feature.market_sentiment:<5.2f} "
            f"压:{enhanced_feature.pressure_score:<+5.2f} "
            f"动:{enhanced_feature.momentum_score:<+5.2f} "
            f"主:{enhanced_feature.main_force_net_ratio * 100:<+6.1f}% | "
            f"1m:{pred_1m_str:<12} "
            f"3m:{pred_3m_str:<12} "
            f"5m:{pred_5m_str:<12} | "
            f"{trend_icon}{prediction['trend_direction'][:1]:<1} "
            f"{action_str:<5} "
            f"{risk_icon}{prediction['risk_level'][:1]:<1} | "
            f"{trace_info:<15} | "
            f"{total_time:>5.2f}s"
        )

    print(line)


def analyze_single_stock(
        client: HttpClient,
        stock_code: str,
        history_manager: Optional[PredictionHistoryManager],
        use_proxy: Optional[bool] = None,
        request_interval: float = 2.0
) -> Optional[Dict[str, Any]]:
    """分析单只股票（支持并发调用）
    
    Args:
        client: HttpClient实例
        stock_code: 股票代码
        history_manager: 预测历史管理器
        use_proxy: 是否使用代理
        request_interval: 每次请求之间的间隔（秒）
    
    Returns:
        分析结果字典
    """
    try:
        # 1. 收集数据
        data_result = collect_all_data(
            client=client,
            stock_code=stock_code,
            use_proxy=use_proxy,
            request_interval=request_interval
        )

        if not data_result['success']:
            return {
                'code': stock_code,
                'error': data_result.get('error', '数据收集失败')
            }

        # 2. 执行分析（使用通用分析模块）
        analysis_result = analyze_stock(
            trading_data=data_result['per_second_data'],
            price_df=data_result['price_df'],
            fund_flow_df=data_result['fund_flow_df'],
            pre_price=data_result['pre_price'],
            stock_code=stock_code,
            history_manager=history_manager,
            lookback_seconds=300
        )

        # 合并数据收集的耗时信息
        if 'timing' in analysis_result and 'timing' in data_result:
            analysis_result['timing']['data_collection'] = data_result['timing']
            # 重新计算总耗时
            analysis_result['timing']['total'] = (
                sum(data_result['timing'].values()) +
                analysis_result['timing'].get('analysis', 0)
            )

        return analysis_result

    except Exception as e:
        return {
            'code': stock_code,
            'error': str(e),
            'traceback': traceback.format_exc()
        }


def analyze_stocks_concurrent(
        client: HttpClient,
        stock_codes: List[str],
        history_manager: Optional[PredictionHistoryManager],
        max_workers: int = 3,
        use_proxy: Optional[bool] = None,
        request_interval: float = 2.0
) -> List[Dict[str, Any]]:
    """并发分析多只股票
    
    Args:
        client: HttpClient实例
        stock_codes: 股票代码列表
        history_manager: 预测历史管理器
        max_workers: 最大并发数
        use_proxy: 是否使用代理
        request_interval: 每次请求之间的间隔（秒）
    
    Returns:
        分析结果列表（按完成顺序）
    """
    results = []
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # 提交所有任务
        future_to_code = {
            executor.submit(
                analyze_single_stock,
                client,
                code,
                history_manager,
                use_proxy,
                request_interval
            ): code
            for code in stock_codes
        }
        
        # 收集结果（按完成顺序）
        for future in as_completed(future_to_code):
            code = future_to_code[future]
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                results.append({
                    'code': code,
                    'error': str(e),
                    'traceback': traceback.format_exc()
                })
    
    return results


def main():
    """主函数"""
    # 股票代码列表（示例）
    codes = ['002905', '600977', '300345']
    
    # 打印使用说明
    print("=" * 100)
    print("量化趋势分析工具 - 重构版（支持并发）")
    print("=" * 100)
    print()
    print("【列说明】")
    print("  代码      : 股票代码")
    print("  价格      : 当前价格(涨跌幅%)")
    print("  情绪      : 市场情绪评分 (0-1，越高越乐观)")
    print("  压力      : 盘口压力评分 (-1到1，正数表示买盘压力大)")
    print("  动量      : 价格动量评分 (-1到1，正数表示上涨动量)")
    print("  主力      : 主力资金净流入比例 (%)")
    print("  预测1m/3m/5m: 1/3/5分钟后的预测价格(涨跌幅%)")
    print("  趋势      : 趋势方向 (📈上涨/📉下跌/➡️横盘)")
    print("  操作      : 操作建议 (🟢买入/🔴卖出/🟡持有) 及置信度")
    print("  风险      : 风险等级 (🟢低/🟡中/🔴高)")
    print("  量化痕迹  : 操作区间(置信度%) 下一步动作(置信度%) [校正置信度%]")
    print("  耗时      : 完整分析耗时（秒）")
    print()
    print("=" * 100)
    print()

    # 创建共享的HttpClient
    client = HttpClient(load_proxies_from_file=True)

    # 创建预测历史管理器
    history_manager = PredictionHistoryManager(max_records=100)

    # 打印列说明（表头）- 只在程序开始时打印一次
    print("列说明：")
    header = (
        f"{'代码':<6} | "
        f"{'价格':<10} | "
        f"{'情绪':<6} {'压力':<6} {'动量':<6} {'主力':<8} | "
        f"{'预测1m':<12} {'预测3m':<12} {'预测5m':<12} | "
        f"{'趋势':<1} {'操作':<5} {'风险':<1} | "
        f"{'量化痕迹':<15} | "
        f"{'耗时':<8}"
    )
    print(header)
    header_length = len(header)
    print("-" * header_length)
    print()
    
    try:
        loop_count = 0
        while True:
            loop_count += 1
            print(f"第 {loop_count} 轮量化分析循环")

            # 并发分析所有股票
            analysis_results = analyze_stocks_concurrent(
                client=client,
                stock_codes=codes,
                history_manager=history_manager,
                max_workers=3,  # 最大并发数
                use_proxy=None,
                request_interval=2.0
            )

            # 按股票代码顺序输出结果（保持原有格式）
            results_by_code = {r['code']: r for r in analysis_results}
            for code in codes:
                result = results_by_code.get(code)
                if result:
                    print_quantitative_analysis(result, history_manager)

                    # 更新实际价格（用于校正）
                    if 'current_price' in result:
                        current_price = result['current_price']
                        history_manager.update_actual_price(code, 1, current_price)
                        history_manager.update_actual_price(code, 3, current_price)
                        history_manager.update_actual_price(code, 5, current_price)

            # 等待下一轮
            print(f"\n[等待 6 秒后进行下一轮分析...]\n")
            sleep_interval(6.0, variance=0.0)

            # 检查交易时间
            if not is_trading_time():
                current_time = datetime.now()
                print(f"当前不在交易时间，停止监控（当前时间: {current_time.strftime('%Y-%m-%d %H:%M:%S')}）")
                break

    except KeyboardInterrupt:
        print("\n监控被用户中断")
    except Exception as e:
        print(f"\n监控异常退出: {e}")
        print(f"异常类型: {type(e).__name__}")
        traceback.print_exc()
    finally:
        client.close()
        print("HTTP客户端已关闭")


if __name__ == '__main__':
    main()

