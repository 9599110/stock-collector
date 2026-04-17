#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一股票分析工具 - 整合所有高确定性分析

作为资深股票投资经理，整合以下核心分析：
1. 智能分段资金流向分析（高确定性）
2. 主力操作模式识别（高确定性）
3. 价格与资金流向背离分析（高确定性）
4. 走势预测模型（基于量化特征）
5. 多日对比分析（可选）

核心原则：
- 只输出高确定性的分析结果
- 避免冗余和主观判断
- 提供清晰的决策支持

用法:
    # 单日分析
    python scripts/analyze/unified_analyzer.py <log_file> [--market 0|1]
    
    # 多日对比分析
    python scripts/analyze/unified_analyzer.py <log_file> [--market 0|1] --compare
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Any, Optional

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from scripts.analyze.per_second_flow_segments import PerSecondFlowAnalyzer
from scripts.predict.stock_trend_predictor import StockTrendPredictor
from stock_collector.data import split_auction_and_trading_data


def parse_multi_line_log(file_path: str | Path) -> List[Dict[str, Any]]:
    """解析包含多行JSON的日志文件"""
    log_path = Path(file_path)
    if not log_path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")
    
    data_list = []
    with open(log_path, "r", encoding="utf-8") as f:
        content = f.read().strip()
        lines = content.split('\n')
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
                data_list.append(data)
            except json.JSONDecodeError:
                continue
        
        # 如果按行解析失败，尝试按 "}{" 分割
        if not data_list:
            if '}{' in content:
                parts = content.split('}{')
                for i, part in enumerate(parts):
                    try:
                        if i == 0:
                            json_str = part + '}'
                        elif i == len(parts) - 1:
                            json_str = '{' + part
                        else:
                            json_str = '{' + part + '}'
                        data = json.loads(json_str)
                        data_list.append(data)
                    except json.JSONDecodeError:
                        continue
            else:
                try:
                    data = json.loads(content)
                    data_list.append(data)
                except json.JSONDecodeError as e:
                    raise ValueError(f"JSON解析失败: {e}") from e
    
    return data_list


def analyze_single_day(
    data: Dict[str, Any], 
    market: int,
    include_prediction: bool = True
) -> Optional[Dict[str, Any]]:
    """分析单日数据"""
    if 'data' not in data:
        return None
    
    code = data.get('data', {}).get('code', '')
    pre_price = data.get('data', {}).get('prePrice', 0)
    details = data.get('data', {}).get('details', [])
    
    if not details:
        return None
    
    # 拆分集合竞价和交易数据
    auction_data, trading_data_raw = split_auction_and_trading_data(details)
    
    if not trading_data_raw:
        return None
    
    # 1. 资金流向分析
    analyzer = PerSecondFlowAnalyzer()
    flow_result = analyzer.analyze_from_data(code, pre_price, trading_data_raw, auction_data)
    
    # 2. 走势预测（可选）
    prediction_result = None
    if include_prediction:
        try:
            predictor = StockTrendPredictor(lookback_seconds=300)
            # 提取特征并预测
            feature = predictor.extract_features(trading_data_raw, pre_price)
            prediction_result = predictor.predict(feature)
        except Exception as e:
            print(f"警告: 预测模型运行失败: {e}")
    
    return {
        'code': code,
        'pre_price': pre_price,
        'flow_analysis': flow_result,
        'prediction': prediction_result,
    }


def print_unified_report(analysis_result: Dict[str, Any], day_label: str = ""):
    """打印统一分析报告"""
    code = analysis_result['code']
    pre_price = analysis_result['pre_price']
    flow = analysis_result['flow_analysis']
    prediction = analysis_result.get('prediction')
    
    macro = flow.get('macro_analysis', {})
    overall = macro.get('overall_statistics', {})
    advice = macro.get('investment_advice', {})
    
    print("\n" + "="*100)
    if day_label:
        print(f"{day_label} - 股票代码: {code}")
    else:
        print(f"股票代码: {code}")
    print("="*100 + "\n")
    
    # 核心指标（高确定性）
    print("【核心指标】")
    print(f"  前收盘价: {pre_price:.2f}元")
    print(f"  当前价格: {overall.get('current_price', 0):.2f}元")
    print(f"  涨跌幅: {overall.get('price_change_pct', 0):+.2f}%")
    print(f"  振幅: {overall.get('price_amplitude', 0):.2f}%")
    print()
    
    print("【资金流向】")
    print(f"  净流入: {overall.get('total_net_flow', 0):,.0f}手 ({overall.get('overall_net_flow_ratio', 0):+.2f}%)")
    print(f"  总成交量: {overall.get('total_volume', 0):,.0f}手")
    print()
    
    # 主力操作模式（高确定性）
    patterns = macro.get('pattern_statistics', {})
    pattern_names = {
        'accumulation': '建仓',
        'wash_trading': '洗盘',
        'lifting': '拉升',
        'distribution': '出货',
        'consolidation': '整理'
    }
    
    significant_patterns = []
    for key, name in pattern_names.items():
        count = patterns.get(key, 0)
        if count > 0:
            significant_patterns.append(f"{name}: {count}个")
    
    if significant_patterns:
        print("【主力操作模式】")
        for pattern in significant_patterns:
            print(f"  • {pattern}")
        print()
    
    # 关键时间节点（只显示最重要的）
    key_segments = macro.get('key_segments', [])
    high_score_segments = [s for s in key_segments if s.get('score', 0) >= 75]
    large_flow_segments = [s for s in key_segments if abs(s.get('net_flow', 0)) >= 5000]
    
    if high_score_segments or large_flow_segments:
        print("【关键时间节点】")
        for segment in (high_score_segments + large_flow_segments)[:5]:  # 最多显示5个
            if 'score' in segment:
                print(f"  {segment.get('time_range', '')}: 评分{segment['score']:.0f}/100 - {segment.get('description', '')}")
            elif 'net_flow' in segment:
                flow = segment['net_flow']
                direction = "流入" if flow > 0 else "流出"
                print(f"  {segment.get('time_range', '')}: 大额净{direction} {abs(flow):,}手")
        print()
    
    # 投资建议（高确定性）
    if advice:
        rating_names = {
            'buy': '买入',
            'hold': '持有',
            'sell': '卖出',
            'neutral': '观望',
        }
        risk_names = {
            'low': '低',
            'medium': '中',
            'high': '高',
        }
        
        print("【投资建议】")
        print(f"  评级: {rating_names.get(advice.get('overall_rating', 'neutral'), '未知')} (评分: {advice.get('rating_score', 0):.1f}/100)")
        print(f"  风险等级: {risk_names.get(advice.get('risk_level', 'medium'), '中')}")
        print(f"  操作建议: {advice.get('action_recommendation', '')}")
        
        key_points = advice.get('key_points', [])
        if key_points:
            print(f"\n  关键要点:")
            for point in key_points[:5]:  # 最多显示5个
                print(f"    • {point}")
        print()
    
    # 预测结果（如果可用）
    if prediction:
        current_price = overall.get('current_price', 0)
        print("【走势预测】")
        pct_1min = (prediction.predicted_price_1min / current_price - 1) * 100 if current_price > 0 else 0
        pct_3min = (prediction.predicted_price_3min / current_price - 1) * 100 if current_price > 0 else 0
        pct_5min = (prediction.predicted_price_5min / current_price - 1) * 100 if current_price > 0 else 0
        
        print(f"  1分钟后: {prediction.predicted_price_1min:.2f}元 ({pct_1min:+.2f}%)")
        print(f"  3分钟后: {prediction.predicted_price_3min:.2f}元 ({pct_3min:+.2f}%)")
        print(f"  5分钟后: {prediction.predicted_price_5min:.2f}元 ({pct_5min:+.2f}%)")
        
        trend_names = {'up': '📈 上涨', 'down': '📉 下跌', 'sideways': '➡️ 横盘'}
        action_names = {'buy': '🟢 买入', 'sell': '🔴 卖出', 'hold': '🟡 持有'}
        
        print(f"  趋势方向: {trend_names.get(prediction.trend_direction, prediction.trend_direction)} "
              f"(强度: {prediction.trend_strength:.2f}, 置信度: {prediction.trend_confidence*100:.1f}%)")
        print(f"  操作建议: {action_names.get(prediction.action, prediction.action)} "
              f"(置信度: {prediction.action_confidence*100:.1f}%)")
        
        # 显示涨跌概率（只显示1分钟）
        prob = prediction.price_change_prob_1min
        print(f"  涨跌概率: 上涨 {prob.get('up', 0)*100:.1f}% | "
              f"下跌 {prob.get('down', 0)*100:.1f}% | "
              f"横盘 {prob.get('sideways', 0)*100:.1f}%")
        print()


def compare_days(yesterday_result: Dict[str, Any], today_result: Dict[str, Any]):
    """对比两日分析结果"""
    print("\n" + "="*100)
    print("【两日对比分析】")
    print("="*100 + "\n")
    
    y_flow = yesterday_result['flow_analysis']
    t_flow = today_result['flow_analysis']
    
    y_macro = y_flow.get('macro_analysis', {})
    t_macro = t_flow.get('macro_analysis', {})
    
    y_overall = y_macro.get('overall_statistics', {})
    t_overall = t_macro.get('overall_statistics', {})
    
    print("【价格对比】")
    print(f"  昨日: {y_overall.get('current_price', 0):.2f}元 ({y_overall.get('price_change_pct', 0):+.2f}%)")
    print(f"  今日: {t_overall.get('current_price', 0):.2f}元 ({t_overall.get('price_change_pct', 0):+.2f}%)")
    price_change = t_overall.get('current_price', 0) - y_overall.get('current_price', 0)
    print(f"  变化: {price_change:+.2f}元")
    print()
    
    print("【资金流向对比】")
    y_flow_val = y_overall.get('total_net_flow', 0)
    t_flow_val = t_overall.get('total_net_flow', 0)
    print(f"  昨日: {y_flow_val:,.0f}手 ({y_overall.get('overall_net_flow_ratio', 0):+.2f}%)")
    print(f"  今日: {t_flow_val:,.0f}手 ({t_overall.get('overall_net_flow_ratio', 0):+.2f}%)")
    print(f"  变化: {t_flow_val - y_flow_val:+,.0f}手")
    print()
    
    print("【成交量对比】")
    y_vol = y_overall.get('total_volume', 0)
    t_vol = t_overall.get('total_volume', 0)
    print(f"  昨日: {y_vol:,.0f}手")
    print(f"  今日: {t_vol:,.0f}手")
    if y_vol > 0:
        vol_change_pct = (t_vol - y_vol) / y_vol * 100
        print(f"  变化: {vol_change_pct:+.2f}%")
    print()
    
    # 投资建议对比
    y_advice = y_macro.get('investment_advice', {})
    t_advice = t_macro.get('investment_advice', {})
    
    if y_advice and t_advice:
        rating_names = {
            'buy': '买入',
            'hold': '持有',
            'sell': '卖出',
            'neutral': '观望',
        }
        print("【投资建议对比】")
        y_rating = y_advice.get('overall_rating', 'neutral')
        t_rating = t_advice.get('overall_rating', 'neutral')
        y_score = y_advice.get('rating_score', 0)
        t_score = t_advice.get('rating_score', 0)
        
        print(f"  昨日: {rating_names.get(y_rating, y_rating)} ({y_score:.1f}/100)")
        print(f"  今日: {rating_names.get(t_rating, t_rating)} ({t_score:.1f}/100)")
        print(f"  评分变化: {t_score - y_score:+.1f}分")
        print()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='统一股票分析工具')
    parser.add_argument('log_file', help='日志文件路径')
    parser.add_argument('--market', type=int, default=0, 
                       help='市场代码（0=创业板/科创板，1=主板），默认0')
    parser.add_argument('--compare', action='store_true',
                       help='如果文件包含多日数据，进行对比分析')
    parser.add_argument('--no-prediction', action='store_true',
                       help='不运行预测模型')
    
    args = parser.parse_args()
    
    if not Path(args.log_file).exists():
        print(f"错误: 文件 {args.log_file} 不存在")
        return 1
    
    try:
        # 解析日志文件
        data_list = parse_multi_line_log(args.log_file)
        
        if not data_list:
            print("错误: 无法解析日志文件")
            return 1
        
        include_prediction = not args.no_prediction
        
        # 如果只有一条数据或未指定对比，只分析最后一条
        if len(data_list) == 1 or not args.compare:
            result = analyze_single_day(data_list[-1], args.market, include_prediction)
            if result:
                print_unified_report(result)
            return 0
        
        # 多日对比分析
        if len(data_list) >= 2:
            yesterday_result = analyze_single_day(data_list[0], args.market, include_prediction)
            today_result = analyze_single_day(data_list[-1], args.market, include_prediction)
            
            if yesterday_result and today_result:
                print_unified_report(yesterday_result, "【昨日】")
                print_unified_report(today_result, "【今日】")
                compare_days(yesterday_result, today_result)
            return 0
        
        return 0
    except Exception as e:
        print(f"分析失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    exit(main())

