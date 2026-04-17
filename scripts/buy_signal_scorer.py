#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
购买信号评分系统

提供股票购买信号的评分功能，根据资金流向、价格走势等多个维度进行综合评分。

评分规则说明：
1. 基础分：50分（中性）
2. 资金净流入分析（权重：30分）
   - 净流入 > 10%: +25分
   - 净流入 > 5%: +15分
   - 净流入 > 0%: +5分
   - 净流出 < -5%: -25分
   - 净流出 -5% ~ 0%: -10分

3. 价格走势分析（权重：20分）
   - 涨幅 > 2%: +15分
   - 涨幅 > 0%: +5分
   - 跌幅 < -2%: -15分
   - 跌幅 -2% ~ 0%: -5分

4. 开盘跳涨分析（权重：15分）
   - 开盘跳涨: +10分
   - 开盘大幅低开(<-2%): -10分

5. 成交量分析（权重：15分）
   - 早盘成交量占比 > 50%: +10分
   - 总成交量 > 10万手: +5分

6. 资金流向趋势分析（权重：20分）
   - 近期平均净流入 > 5%: +15分
   - 近期平均净流入 > 0%: +5分
   - 近期平均净流出 < -5%: -15分
   - 近期平均净流出 -5% ~ 0%: -5分

7. 涨停分析（权重：10分）
   - 触及涨停: +10分

最终得分范围：0-100分
- >= 75分: 强烈建议购买
- >= 60分: 建议购买
- >= 45分: 谨慎购买
- >= 30分: 不建议购买
- < 30分: 强烈不建议购买

用法:
    # 作为模块导入使用
    from buy_signal_scorer import calculate_buy_signal_score, generate_buy_recommendation
    score, reasons = calculate_buy_signal_score(pattern, period_flows)
    recommendation = generate_buy_recommendation(score, pattern)
    
    # 直接运行脚本测试
    python scripts/buy_signal_scorer.py
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from identify_stock_pattern import StockPattern


def calculate_buy_signal_score(
    pattern: StockPattern, 
    period_flows: Dict[str, Any]
) -> Tuple[float, List[str]]:
    """
    计算购买信号得分
    
    Args:
        pattern: 股票模式识别结果
        period_flows: 分时段资金流向数据，格式：
            {
                'early_morning': {'net_flow_ratio': float, ...},
                'morning': {'net_flow_ratio': float, ...},
                'afternoon': {'net_flow_ratio': float, ...},
                'late_afternoon': {'net_flow_ratio': float, ...},
            }
    
    Returns:
        (得分, 理由列表)
        - 得分范围: 0-100，越高越建议购买
        - 理由列表: 包含所有评分依据的字符串列表
    
    Example:
        >>> from identify_stock_pattern import analyze_stock_pattern
        >>> from stock_collector.data import parse_log_file, split_auction_and_trading_data
        >>> 
        >>> pattern = analyze_stock_pattern("600977.log", market=1)
        >>> data = parse_log_file("600977.log")
        >>> details = data['data']['details']
        >>> _, trading_data = split_auction_and_trading_data(details)
        >>> 
        >>> # 计算分时段资金流向（需要从analyze_buy_signal导入analyze_fund_flow_trend）
        >>> period_flows = analyze_fund_flow_trend(trading_data)
        >>> 
        >>> score, reasons = calculate_buy_signal_score(pattern, period_flows)
        >>> print(f"得分: {score:.1f}/100")
        >>> for reason in reasons:
        >>>     print(f"  - {reason}")
    """
    score = 50.0  # 基础分（中性）
    reasons = []
    
    # 1. 资金净流入分析（权重：30分）
    if pattern.net_inflow_ratio > 10:
        score += 25
        reasons.append(f"资金大幅流入（净流入{pattern.net_inflow_ratio:.2f}%）")
    elif pattern.net_inflow_ratio > 5:
        score += 15
        reasons.append(f"资金明显流入（净流入{pattern.net_inflow_ratio:.2f}%）")
    elif pattern.net_inflow_ratio > 0:
        score += 5
        reasons.append(f"资金小幅流入（净流入{pattern.net_inflow_ratio:.2f}%）")
    elif pattern.net_inflow_ratio > -5:
        score -= 10
        reasons.append(f"资金小幅流出（净流出{abs(pattern.net_inflow_ratio):.2f}%）")
    else:
        score -= 25
        reasons.append(f"资金明显流出（净流出{abs(pattern.net_inflow_ratio):.2f}%）")
    
    # 2. 价格走势分析（权重：20分）
    price_change = (pattern.closing_price - pattern.opening_price) / pattern.opening_price * 100
    if price_change > 2:
        score += 15
        reasons.append(f"价格强势上涨（涨幅{price_change:.2f}%）")
    elif price_change > 0:
        score += 5
        reasons.append(f"价格小幅上涨（涨幅{price_change:.2f}%）")
    elif price_change > -2:
        score -= 5
        reasons.append(f"价格小幅下跌（跌幅{abs(price_change):.2f}%）")
    else:
        score -= 15
        reasons.append(f"价格明显下跌（跌幅{abs(price_change):.2f}%）")
    
    # 3. 开盘跳涨分析（权重：15分）
    if pattern.is_opening_jump:
        score += 10
        reasons.append(f"开盘跳涨（跳涨{pattern.opening_jump_pct:.2f}%）")
    elif pattern.opening_jump_pct < -2:
        score -= 10
        reasons.append(f"开盘大幅低开（低开{abs(pattern.opening_jump_pct):.2f}%）")
    
    # 4. 成交量分析（权重：15分）
    if pattern.volume_concentration > 0.5:
        score += 10
        reasons.append(f"成交量集中（早盘占比{pattern.volume_concentration*100:.1f}%）")
    elif pattern.total_volume > 100000:  # 假设10万手为较大成交量
        score += 5
        reasons.append(f"成交量较大（{pattern.total_volume:,}手）")
    
    # 5. 资金流向趋势分析（权重：20分）
    if period_flows:
        # 分析最近时段的资金流向
        recent_periods = ['afternoon', 'late_afternoon', 'morning']
        recent_flows = []
        for period in recent_periods:
            if period in period_flows:
                recent_flows.append(period_flows[period]['net_flow_ratio'])
        
        if recent_flows:
            avg_recent_flow = sum(recent_flows) / len(recent_flows)
            if avg_recent_flow > 5:
                score += 15
                reasons.append(f"近期资金持续流入（平均{avg_recent_flow:.2f}%）")
            elif avg_recent_flow > 0:
                score += 5
                reasons.append(f"近期资金小幅流入（平均{avg_recent_flow:.2f}%）")
            elif avg_recent_flow < -5:
                score -= 15
                reasons.append(f"近期资金持续流出（平均{abs(avg_recent_flow):.2f}%）")
            else:
                score -= 5
                reasons.append(f"近期资金小幅流出（平均{abs(avg_recent_flow):.2f}%）")
    
    # 6. 涨停分析（权重：10分）
    if pattern.is_limit_up:
        score += 10
        reasons.append("触及涨停板")
    
    # 限制得分范围
    score = max(0, min(100, score))
    
    return score, reasons


def generate_buy_recommendation(score: float, pattern: StockPattern) -> Tuple[str, str]:
    """
    根据得分生成购买建议
    
    Args:
        score: 购买信号得分（0-100）
        pattern: 股票模式识别结果（用于生成更详细的建议）
    
    Returns:
        (建议等级, 详细说明)
    
    Example:
        >>> score, reasons = calculate_buy_signal_score(pattern, period_flows)
        >>> level, detail = generate_buy_recommendation(score, pattern)
        >>> print(f"建议等级: {level}")
        >>> print(f"详细说明: {detail}")
    """
    if score >= 75:
        level = "强烈建议购买"
        detail = "资金大幅流入，价格走势强劲，技术指标良好，建议积极买入。"
    elif score >= 60:
        level = "建议购买"
        detail = "资金流入明显，价格走势较好，可以考虑买入。"
    elif score >= 45:
        level = "谨慎购买"
        detail = "资金流向中性，价格走势一般，建议谨慎观察后再决定。"
    elif score >= 30:
        level = "不建议购买"
        detail = "资金流出明显，价格走势较弱，建议观望。"
    else:
        level = "强烈不建议购买"
        detail = "资金大幅流出，价格走势疲弱，建议避免买入。"
    
    return level, detail


def get_score_breakdown(
    pattern: StockPattern, 
    period_flows: Dict[str, Any]
) -> Dict[str, Any]:
    """
    获取详细的评分分解
    
    Args:
        pattern: 股票模式识别结果
        period_flows: 分时段资金流向数据
    
    Returns:
        包含各项评分明细的字典
    
    Example:
        >>> breakdown = get_score_breakdown(pattern, period_flows)
        >>> print(f"基础分: {breakdown['base_score']}")
        >>> print(f"资金流向得分: {breakdown['fund_flow_score']}")
        >>> print(f"总得分: {breakdown['total_score']}")
    """
    base_score = 50.0
    fund_flow_score = 0.0
    price_score = 0.0
    opening_score = 0.0
    volume_score = 0.0
    trend_score = 0.0
    limit_up_score = 0.0
    
    # 资金净流入分析
    if pattern.net_inflow_ratio > 10:
        fund_flow_score = 25
    elif pattern.net_inflow_ratio > 5:
        fund_flow_score = 15
    elif pattern.net_inflow_ratio > 0:
        fund_flow_score = 5
    elif pattern.net_inflow_ratio > -5:
        fund_flow_score = -10
    else:
        fund_flow_score = -25
    
    # 价格走势分析
    price_change = (pattern.closing_price - pattern.opening_price) / pattern.opening_price * 100
    if price_change > 2:
        price_score = 15
    elif price_change > 0:
        price_score = 5
    elif price_change > -2:
        price_score = -5
    else:
        price_score = -15
    
    # 开盘跳涨分析
    if pattern.is_opening_jump:
        opening_score = 10
    elif pattern.opening_jump_pct < -2:
        opening_score = -10
    
    # 成交量分析
    if pattern.volume_concentration > 0.5:
        volume_score = 10
    elif pattern.total_volume > 100000:
        volume_score = 5
    
    # 资金流向趋势分析
    if period_flows:
        recent_periods = ['afternoon', 'late_afternoon', 'morning']
        recent_flows = []
        for period in recent_periods:
            if period in period_flows:
                recent_flows.append(period_flows[period]['net_flow_ratio'])
        
        if recent_flows:
            avg_recent_flow = sum(recent_flows) / len(recent_flows)
            if avg_recent_flow > 5:
                trend_score = 15
            elif avg_recent_flow > 0:
                trend_score = 5
            elif avg_recent_flow < -5:
                trend_score = -15
            else:
                trend_score = -5
    
    # 涨停分析
    if pattern.is_limit_up:
        limit_up_score = 10
    
    total_score = base_score + fund_flow_score + price_score + opening_score + volume_score + trend_score + limit_up_score
    total_score = max(0, min(100, total_score))
    
    return {
        'base_score': base_score,
        'fund_flow_score': fund_flow_score,
        'price_score': price_score,
        'opening_score': opening_score,
        'volume_score': volume_score,
        'trend_score': trend_score,
        'limit_up_score': limit_up_score,
        'total_score': total_score,
        'score_details': {
            '资金净流入': fund_flow_score,
            '价格走势': price_score,
            '开盘跳涨': opening_score,
            '成交量': volume_score,
            '资金趋势': trend_score,
            '涨停': limit_up_score,
        }
    }


def main():
    """主函数：用于测试评分系统"""
    from stock_collector.utils.script_utils import setup_project_path
    setup_project_path()
    
    # 动态导入scripts目录下的模块（这些模块尚未迁移）
    import importlib.util
    from pathlib import Path
    
    scripts_dir = Path(__file__).resolve().parent
    
    # 导入 identify_stock_pattern
    pattern_module_path = scripts_dir / "identify_stock_pattern.py"
    if pattern_module_path.exists():
        spec = importlib.util.spec_from_file_location("identify_stock_pattern", pattern_module_path)
        if spec and spec.loader:
            identify_stock_pattern = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(identify_stock_pattern)
            analyze_stock_pattern = identify_stock_pattern.analyze_stock_pattern
    
    # 导入 analyze_buy_signal
    buy_signal_module_path = scripts_dir / "analyze_buy_signal.py"
    if buy_signal_module_path.exists():
        spec = importlib.util.spec_from_file_location("analyze_buy_signal", buy_signal_module_path)
        if spec and spec.loader:
            analyze_buy_signal = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(analyze_buy_signal)
            analyze_fund_flow_trend = analyze_buy_signal.analyze_fund_flow_trend
    
    from stock_collector.data import parse_log_file, split_auction_and_trading_data
    
    if len(sys.argv) < 2:
        print("用法: python scripts/buy_signal_scorer.py <log_file> [--market 0|1]")
        print("示例: python scripts/buy_signal_scorer.py 600977.log --market 1")
        return 1
    
    log_file = sys.argv[1]
    market = 1 if '--market' in sys.argv and sys.argv[sys.argv.index('--market') + 1] == '1' else 0
    
    try:
        # 分析股票模式
        pattern = analyze_stock_pattern(log_file, market=market)
        
        # 解析交易数据
        data = parse_log_file(log_file)
        details = data['data']['details']
        _, trading_data = split_auction_and_trading_data(details)
        
        # 分析资金流向趋势
        period_flows = analyze_fund_flow_trend(trading_data)
        
        # 计算评分
        score, reasons = calculate_buy_signal_score(pattern, period_flows)
        recommendation = generate_buy_recommendation(score, pattern)
        breakdown = get_score_breakdown(pattern, period_flows)
        
        # 打印结果
        print("=" * 80)
        print(f"股票代码: {pattern.code} - 购买信号评分")
        print("=" * 80)
        print()
        print(f"【综合得分】: {score:.1f}/100")
        print(f"【建议等级】: {recommendation[0]}")
        print(f"【详细说明】: {recommendation[1]}")
        print()
        print("【评分明细】")
        print(f"  基础分: {breakdown['base_score']:.1f}")
        for item, value in breakdown['score_details'].items():
            print(f"  {item}: {value:+.1f}")
        print(f"  总得分: {breakdown['total_score']:.1f}")
        print()
        print("【评分理由】")
        for i, reason in enumerate(reasons, 1):
            print(f"  {i}. {reason}")
        print("=" * 80)
        
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())

