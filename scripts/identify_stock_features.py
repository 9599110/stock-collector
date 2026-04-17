#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票交易特征识别脚本（重新分析版本）

根据交易日志文件深度识别股票的交易特征，包括：
- 价格走势特征（上涨/下跌/持平比例、波动性）
- 成交量特征（时间段分布、大单分析）
- 资金流向特征（买入卖出对比、大单流向）
- 集合竞价特征（价格波动、趋势）
- 涨停相关特征（是否涨停、涨停时间、涨停后特征）

用法:
    python scripts/identify_stock_features.py <log_file>
    python scripts/identify_stock_features.py 300189.log
"""

import json
import argparse
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass, field
from collections import Counter

import pandas as pd


@dataclass
class PriceFeature:
    """价格特征"""
    opening_price: float
    closing_price: float
    highest_price: float
    lowest_price: float
    price_range: float
    price_std: float
    price_cv: float  # 变异系数
    
    up_count: int
    down_count: int
    flat_count: int
    up_ratio: float
    
    max_single_up_pct: float
    max_single_down_pct: float


@dataclass
class VolumeFeature:
    """成交量特征"""
    total_volume: int
    avg_volume: float
    max_volume: int
    
    # 时间段成交量
    early_volume: int  # 9:30-10:00
    mid_volume: int    # 10:00-10:30
    late_volume: int   # 10:30-11:30
    
    # 成交量集中度
    volume_concentration: float
    
    # 大单特征
    large_order_threshold: int
    large_order_count: int
    large_order_ratio: float
    large_order_volume: int


@dataclass
class FundFlowFeature:
    """资金流向特征"""
    buy_count: int
    sell_count: int
    buy_volume: int
    sell_volume: int
    net_inflow: int
    net_inflow_ratio: float
    
    avg_buy_volume: float
    avg_sell_volume: float
    
    # 大单流向
    large_buy_count: int
    large_sell_count: int
    large_buy_volume: int
    large_sell_volume: int
    large_net_inflow: int


@dataclass
class AuctionFeature:
    """集合竞价特征"""
    price_min: float
    price_max: float
    price_range: float
    price_range_pct: float
    
    total_volume: int
    last_price: float
    price_change_pct: float
    
    up_trend_count: int
    down_trend_count: int
    trend_direction: str  # 'up', 'down', 'neutral'


@dataclass
class LimitUpFeature:
    """涨停特征"""
    is_limit_up: bool
    limit_up_price: float
    limit_up_ratio: float
    
    first_limit_time: Optional[str] = None
    limit_duration: int = 0
    after_limit_volume: int = 0
    after_limit_buy_count: int = 0
    after_limit_sell_count: int = 0


@dataclass
class StockFeatures:
    """股票交易特征集合"""
    code: str
    pre_price: float
    market: int  # 0=创业板/科创板, 1=主板
    
    price_feature: PriceFeature
    volume_feature: VolumeFeature
    fund_flow_feature: FundFlowFeature
    auction_feature: AuctionFeature
    limit_up_feature: LimitUpFeature
    
    # 识别到的特征标签
    feature_tags: List[str] = field(default_factory=list)
    confidence: float = 0.0


def parse_log_file(file_path: str) -> Dict[str, Any]:
    """解析日志文件"""
    log_path = Path(file_path)
    if not log_path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")
    
    try:
        with open(log_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON解析失败: {e}") from e
    except Exception as e:
        raise RuntimeError(f"读取文件失败: {e}") from e


def parse_trade_details(details: List[str]) -> Tuple[List[Dict], List[Dict]]:
    """解析交易明细，分离集合竞价和连续交易数据"""
    auction_data = []
    trading_data = []
    
    for detail in details:
        if not detail or not isinstance(detail, str):
            continue
        
        parts = detail.split(',')
        if len(parts) < 5:
            continue
        
        try:
            time_str = parts[0].strip()
            price = float(parts[1].strip())
            volume = int(parts[2].strip())
            field3 = int(parts[3].strip())
            trade_type = int(parts[4].strip())
            
            record = {
                'time': time_str,
                'price': price,
                'volume': volume,
                'field3': field3,
                'trade_type': trade_type,
            }
            
            if trade_type == 4:  # 集合竞价
                auction_data.append(record)
            else:  # 连续交易
                trading_data.append(record)
        except (ValueError, IndexError) as e:
            continue
    
    return auction_data, trading_data


def analyze_price_feature(trading_data: List[Dict]) -> PriceFeature:
    """分析价格特征"""
    if not trading_data:
        return PriceFeature(
            opening_price=0.0, closing_price=0.0, highest_price=0.0, lowest_price=0.0,
            price_range=0.0, price_std=0.0, price_cv=0.0,
            up_count=0, down_count=0, flat_count=0, up_ratio=0.0,
            max_single_up_pct=0.0, max_single_down_pct=0.0
        )
    
    df = pd.DataFrame(trading_data)
    df = df.sort_values('time')
    
    prices = df['price'].values
    opening_price = prices[0]
    closing_price = prices[-1]
    highest_price = prices.max()
    lowest_price = prices.min()
    price_range = highest_price - lowest_price
    
    # 价格变化
    price_changes = pd.Series(prices).diff().dropna()
    price_change_pct = price_changes / pd.Series(prices[:-1]) * 100
    
    up_count = (price_changes > 0).sum()
    down_count = (price_changes < 0).sum()
    flat_count = (price_changes == 0).sum()
    up_ratio = up_count / len(price_changes) if len(price_changes) > 0 else 0.0
    
    max_single_up_pct = price_change_pct.max() if len(price_change_pct) > 0 else 0.0
    max_single_down_pct = price_change_pct.min() if len(price_change_pct) > 0 else 0.0
    
    # 价格波动性
    price_std = pd.Series(prices).std()
    price_mean = pd.Series(prices).mean()
    price_cv = (price_std / price_mean * 100) if price_mean > 0 else 0.0
    
    return PriceFeature(
        opening_price=opening_price,
        closing_price=closing_price,
        highest_price=highest_price,
        lowest_price=lowest_price,
        price_range=price_range,
        price_std=price_std,
        price_cv=price_cv,
        up_count=up_count,
        down_count=down_count,
        flat_count=flat_count,
        up_ratio=up_ratio,
        max_single_up_pct=max_single_up_pct,
        max_single_down_pct=max_single_down_pct,
    )


def analyze_volume_feature(trading_data: List[Dict]) -> VolumeFeature:
    """分析成交量特征"""
    if not trading_data:
        return VolumeFeature(
            total_volume=0, avg_volume=0.0, max_volume=0,
            early_volume=0, mid_volume=0, late_volume=0,
            volume_concentration=0.0,
            large_order_threshold=0, large_order_count=0,
            large_order_ratio=0.0, large_order_volume=0
        )
    
    df = pd.DataFrame(trading_data)
    volumes = df['volume'].values
    
    total_volume = volumes.sum()
    avg_volume = volumes.mean()
    max_volume = volumes.max()
    
    # 时间段成交量
    def get_period(time_str: str) -> str:
        hour = int(time_str.split(':')[0])
        minute = int(time_str.split(':')[1])
        if hour == 9 and minute >= 30:
            return 'early'
        elif hour == 10 and minute < 30:
            return 'mid'
        elif hour >= 10 and minute >= 30:
            return 'late'
        return 'other'
    
    df['period'] = df['time'].apply(get_period)
    period_volumes = df.groupby('period')['volume'].sum()
    
    early_volume = period_volumes.get('early', 0)
    mid_volume = period_volumes.get('mid', 0)
    late_volume = period_volumes.get('late', 0)
    
    volume_concentration = early_volume / total_volume if total_volume > 0 else 0.0
    
    # 大单分析
    large_order_threshold = avg_volume * 2
    large_orders = df[df['volume'] >= large_order_threshold]
    large_order_count = len(large_orders)
    large_order_ratio = large_order_count / len(df) if len(df) > 0 else 0.0
    large_order_volume = large_orders['volume'].sum() if not large_orders.empty else 0
    
    return VolumeFeature(
        total_volume=total_volume,
        avg_volume=avg_volume,
        max_volume=max_volume,
        early_volume=early_volume,
        mid_volume=mid_volume,
        late_volume=late_volume,
        volume_concentration=volume_concentration,
        large_order_threshold=int(large_order_threshold),
        large_order_count=large_order_count,
        large_order_ratio=large_order_ratio,
        large_order_volume=large_order_volume,
    )


def analyze_fund_flow_feature(
    trading_data: List[Dict],
    large_order_threshold: int
) -> FundFlowFeature:
    """分析资金流向特征"""
    if not trading_data:
        return FundFlowFeature(
            buy_count=0, sell_count=0, buy_volume=0, sell_volume=0,
            net_inflow=0, net_inflow_ratio=0.0,
            avg_buy_volume=0.0, avg_sell_volume=0.0,
            large_buy_count=0, large_sell_count=0,
            large_buy_volume=0, large_sell_volume=0, large_net_inflow=0
        )
    
    buy_data = [t for t in trading_data if t['trade_type'] == 2]
    sell_data = [t for t in trading_data if t['trade_type'] == 1]
    
    buy_count = len(buy_data)
    sell_count = len(sell_data)
    buy_volume = sum(t['volume'] for t in buy_data)
    sell_volume = sum(t['volume'] for t in sell_data)
    net_inflow = buy_volume - sell_volume
    
    total_volume = buy_volume + sell_volume
    net_inflow_ratio = (net_inflow / total_volume * 100) if total_volume > 0 else 0.0
    
    avg_buy_volume = buy_volume / buy_count if buy_count > 0 else 0.0
    avg_sell_volume = sell_volume / sell_count if sell_count > 0 else 0.0
    
    # 大单流向
    large_buy = [t for t in buy_data if t['volume'] >= large_order_threshold]
    large_sell = [t for t in sell_data if t['volume'] >= large_order_threshold]
    
    large_buy_count = len(large_buy)
    large_sell_count = len(large_sell)
    large_buy_volume = sum(t['volume'] for t in large_buy)
    large_sell_volume = sum(t['volume'] for t in large_sell)
    large_net_inflow = large_buy_volume - large_sell_volume
    
    return FundFlowFeature(
        buy_count=buy_count,
        sell_count=sell_count,
        buy_volume=buy_volume,
        sell_volume=sell_volume,
        net_inflow=net_inflow,
        net_inflow_ratio=net_inflow_ratio,
        avg_buy_volume=avg_buy_volume,
        avg_sell_volume=avg_sell_volume,
        large_buy_count=large_buy_count,
        large_sell_count=large_sell_count,
        large_buy_volume=large_buy_volume,
        large_sell_volume=large_sell_volume,
        large_net_inflow=large_net_inflow,
    )


def analyze_auction_feature(
    auction_data: List[Dict],
    pre_price: float
) -> AuctionFeature:
    """分析集合竞价特征"""
    if not auction_data:
        return AuctionFeature(
            price_min=0.0, price_max=0.0, price_range=0.0, price_range_pct=0.0,
            total_volume=0, last_price=0.0, price_change_pct=0.0,
            up_trend_count=0, down_trend_count=0, trend_direction='neutral'
        )
    
    df = pd.DataFrame(auction_data)
    df = df.sort_values('time')
    
    prices = df['price'].values
    price_min = prices.min()
    price_max = prices.max()
    price_range = price_max - price_min
    price_range_pct = (price_range / pre_price * 100) if pre_price > 0 else 0.0
    
    total_volume = df['volume'].sum()
    last_price = prices[-1]
    price_change_pct = ((last_price - pre_price) / pre_price * 100) if pre_price > 0 else 0.0
    
    # 价格趋势
    price_changes = [prices[i] - prices[i-1] for i in range(1, len(prices))]
    up_trend_count = sum(1 for x in price_changes if x > 0)
    down_trend_count = sum(1 for x in price_changes if x < 0)
    
    if up_trend_count > down_trend_count:
        trend_direction = 'up'
    elif down_trend_count > up_trend_count:
        trend_direction = 'down'
    else:
        trend_direction = 'neutral'
    
    return AuctionFeature(
        price_min=price_min,
        price_max=price_max,
        price_range=price_range,
        price_range_pct=price_range_pct,
        total_volume=total_volume,
        last_price=last_price,
        price_change_pct=price_change_pct,
        up_trend_count=up_trend_count,
        down_trend_count=down_trend_count,
        trend_direction=trend_direction,
    )


def analyze_limit_up_feature(
    trading_data: List[Dict],
    pre_price: float,
    market: int
) -> LimitUpFeature:
    """分析涨停特征"""
    if not trading_data:
        return LimitUpFeature(
            is_limit_up=False,
            limit_up_price=0.0,
            limit_up_ratio=0.0
        )
    
    df = pd.DataFrame(trading_data)
    df = df.sort_values('time')
    
    # 计算涨停价
    limit_ratio = 0.20 if market == 0 else 0.10
    limit_up_price = pre_price * (1 + limit_ratio)
    
    highest_price = df['price'].max()
    is_limit_up = highest_price >= limit_up_price * 0.999
    
    first_limit_time = None
    limit_duration = 0
    after_limit_volume = 0
    after_limit_buy_count = 0
    after_limit_sell_count = 0
    
    if is_limit_up:
        # 找到首次触及涨停的时间
        limit_up_records = df[df['price'] >= limit_up_price * 0.999]
        if not limit_up_records.empty:
            first_limit_time = limit_up_records.iloc[0]['time']
            
            # 涨停后的数据
            after_limit_df = df[df['time'] >= first_limit_time]
            limit_duration = len(limit_up_records)
            after_limit_volume = after_limit_df['volume'].sum()
            after_limit_buy_count = len(after_limit_df[after_limit_df['trade_type'] == 2])
            after_limit_sell_count = len(after_limit_df[after_limit_df['trade_type'] == 1])
    
    return LimitUpFeature(
        is_limit_up=is_limit_up,
        limit_up_price=limit_up_price,
        limit_up_ratio=limit_ratio * 100,
        first_limit_time=first_limit_time,
        limit_duration=limit_duration,
        after_limit_volume=after_limit_volume,
        after_limit_buy_count=after_limit_buy_count,
        after_limit_sell_count=after_limit_sell_count,
    )


def identify_features(features: StockFeatures) -> Tuple[List[str], float]:
    """识别特征标签并计算置信度"""
    tags = []
    scores = []
    
    # 1. 涨停特征
    if features.limit_up_feature.is_limit_up:
        tags.append("涨停")
        scores.append(0.9)
    
    # 2. 强势上涨（上涨比例高）
    if features.price_feature.up_ratio > 0.5:
        tags.append("强势上涨")
        scores.append(0.75)
    
    # 3. 成交量集中（早盘成交量占比高）
    if features.volume_feature.volume_concentration > 0.4:
        tags.append("成交量集中")
        scores.append(0.7)
    
    # 4. 资金大幅流入
    if features.fund_flow_feature.net_inflow_ratio > 15:
        tags.append("资金大幅流入")
        scores.append(0.85)
    
    # 5. 大单流入
    if features.fund_flow_feature.large_net_inflow > 0:
        tags.append("大单流入")
        scores.append(0.8)
    
    # 6. 开盘跳涨（开盘价相对前收盘价）
    opening_jump_pct = ((features.price_feature.opening_price - features.pre_price) / 
                       features.pre_price * 100) if features.pre_price > 0 else 0
    if opening_jump_pct > 2:
        tags.append("开盘跳涨")
        scores.append(0.8)
    
    # 7. 集合竞价异动
    if abs(features.auction_feature.price_change_pct) > 2:
        tags.append("集合竞价异动")
        scores.append(0.75)
    
    # 8. 价格波动大
    if features.price_feature.price_cv > 5:
        tags.append("价格波动大")
        scores.append(0.7)
    
    # 9. 涨停吸筹（涨停+资金流入）
    if (features.limit_up_feature.is_limit_up and 
        features.fund_flow_feature.net_inflow_ratio > 10):
        tags.append("涨停吸筹")
        scores.append(0.95)
    
    # 10. 大单集中（大单占比高）
    if features.volume_feature.large_order_ratio > 0.1:
        tags.append("大单集中")
        scores.append(0.75)
    
    # 计算平均置信度
    avg_score = sum(scores) / len(scores) if scores else 0.5
    
    return tags, avg_score


def analyze_stock_features(log_file: str, market: int = 0) -> StockFeatures:
    """分析股票交易特征"""
    # 解析日志文件
    data = parse_log_file(log_file)
    code = data['data']['code']
    pre_price = data['data']['prePrice']
    market_code = data['data'].get('market', market)
    
    # 解析交易明细
    details = data['data']['details']
    auction_data, trading_data = parse_trade_details(details)
    
    if not trading_data:
        raise ValueError("没有找到连续交易数据")
    
    # 分析各项特征
    price_feature = analyze_price_feature(trading_data)
    volume_feature = analyze_volume_feature(trading_data)
    fund_flow_feature = analyze_fund_flow_feature(
        trading_data, volume_feature.large_order_threshold
    )
    auction_feature = analyze_auction_feature(auction_data, pre_price)
    limit_up_feature = analyze_limit_up_feature(trading_data, pre_price, market_code)
    
    # 构建特征对象
    features = StockFeatures(
        code=code,
        pre_price=pre_price,
        market=market_code,
        price_feature=price_feature,
        volume_feature=volume_feature,
        fund_flow_feature=fund_flow_feature,
        auction_feature=auction_feature,
        limit_up_feature=limit_up_feature,
    )
    
    # 识别特征标签
    tags, confidence = identify_features(features)
    features.feature_tags = tags
    features.confidence = confidence
    
    return features


def print_feature_report(features: StockFeatures):
    """打印特征识别报告"""
    print("=" * 80)
    print(f"股票代码: {features.code} | 前收盘价: {features.pre_price:.2f}元")
    print("=" * 80)
    print()
    
    print("【价格特征】")
    pf = features.price_feature
    print(f"  开盘价: {pf.opening_price:.2f}元")
    print(f"  收盘价: {pf.closing_price:.2f}元")
    print(f"  最高价: {pf.highest_price:.2f}元")
    print(f"  最低价: {pf.lowest_price:.2f}元")
    print(f"  价格区间: {pf.price_range:.2f}元")
    print(f"  价格标准差: {pf.price_std:.4f}")
    print(f"  价格变异系数: {pf.price_cv:.2f}%")
    print(f"  上涨次数: {pf.up_count}, 下跌次数: {pf.down_count}, 持平次数: {pf.flat_count}")
    print(f"  上涨比例: {pf.up_ratio:.2%}")
    print(f"  最大单次涨幅: {pf.max_single_up_pct:.2f}%")
    print(f"  最大单次跌幅: {pf.max_single_down_pct:.2f}%")
    print()
    
    print("【成交量特征】")
    vf = features.volume_feature
    print(f"  总成交量: {vf.total_volume:,}手")
    print(f"  平均成交量: {vf.avg_volume:.0f}手")
    print(f"  最大成交量: {vf.max_volume:,}手")
    print(f"  早盘成交量(9:30-10:00): {vf.early_volume:,}手")
    print(f"  中盘成交量(10:00-10:30): {vf.mid_volume:,}手")
    print(f"  尾盘成交量(10:30-11:30): {vf.late_volume:,}手")
    print(f"  成交量集中度: {vf.volume_concentration:.2%}")
    print(f"  大单阈值: {vf.large_order_threshold:,}手")
    print(f"  大单数量: {vf.large_order_count}笔 ({vf.large_order_ratio:.2%})")
    print(f"  大单总成交量: {vf.large_order_volume:,}手")
    print()
    
    print("【资金流向特征】")
    ff = features.fund_flow_feature
    print(f"  买入次数: {ff.buy_count}次, 平均每笔: {ff.avg_buy_volume:.0f}手")
    print(f"  卖出次数: {ff.sell_count}次, 平均每笔: {ff.avg_sell_volume:.0f}手")
    print(f"  买入总量: {ff.buy_volume:,}手")
    print(f"  卖出总量: {ff.sell_volume:,}手")
    print(f"  净流入: {ff.net_inflow:,}手 ({ff.net_inflow_ratio:.2f}%)")
    print(f"  大单买入: {ff.large_buy_count}笔, {ff.large_buy_volume:,}手")
    print(f"  大单卖出: {ff.large_sell_count}笔, {ff.large_sell_volume:,}手")
    print(f"  大单净流入: {ff.large_net_inflow:,}手")
    print()
    
    print("【集合竞价特征】")
    af = features.auction_feature
    print(f"  价格范围: {af.price_min:.2f} - {af.price_max:.2f}元")
    print(f"  价格波动: {af.price_range:.2f}元 ({af.price_range_pct:.2f}%)")
    print(f"  总成交量: {af.total_volume:,}手")
    print(f"  最后价格: {af.last_price:.2f}元")
    print(f"  价格变化: {af.price_change_pct:.2f}%")
    print(f"  上涨趋势次数: {af.up_trend_count}, 下跌趋势次数: {af.down_trend_count}")
    print(f"  趋势方向: {af.trend_direction}")
    print()
    
    print("【涨停特征】")
    lf = features.limit_up_feature
    print(f"  是否涨停: {'是' if lf.is_limit_up else '否'}")
    print(f"  涨停价: {lf.limit_up_price:.2f}元 ({lf.limit_up_ratio:.2f}%)")
    if lf.is_limit_up:
        print(f"  首次触及涨停时间: {lf.first_limit_time}")
        print(f"  涨停持续时间: {lf.limit_duration}笔交易")
        print(f"  涨停后成交量: {lf.after_limit_volume:,}手")
        print(f"  涨停后买入次数: {lf.after_limit_buy_count}")
        print(f"  涨停后卖出次数: {lf.after_limit_sell_count}")
    print()
    
    print("【识别特征】")
    if features.feature_tags:
        print(f"  特征标签: {', '.join(features.feature_tags)}")
        print(f"  置信度: {features.confidence:.2%}")
    else:
        print("  未识别到明显特征")
    print()
    
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description='股票交易特征识别工具（重新分析版本）')
    parser.add_argument('log_file', help='日志文件路径')
    parser.add_argument('--market', type=int, default=0,
                       help='市场代码（0=创业板/科创板，1=主板），默认0')
    
    args = parser.parse_args()
    
    try:
        features = analyze_stock_features(args.log_file, market=args.market)
        print_feature_report(features)
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())
















