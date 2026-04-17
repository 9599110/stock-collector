#!/usr/bin/env python3
"""分析股票涨跌幅数据，筛选出符合条件的个股.

此脚本会：
1. 读取 stock_18day_change_*.json 文件
2. 筛选出符合条件的个股（可筛选涨幅大于、小于或指定范围内的股票）
3. 统计数量并输出结果
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def load_stock_data(json_file: Path) -> Dict[str, Any]:
    """加载股票数据文件.
    
    Args:
        json_file: JSON文件路径
        
    Returns:
        股票数据字典
    """
    if not json_file.exists():
        logger.error(f"文件不存在: {json_file}")
        sys.exit(1)
    
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data
    except json.JSONDecodeError as e:
        logger.error(f"JSON解析失败: {json_file}, 错误: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"加载文件失败: {json_file}, 错误: {e}")
        sys.exit(1)


def filter_stocks_by_change(
    stocks: List[Dict[str, Any]],
    min_change: float | None = 20.0,
    max_change: float | None = None,
    below_threshold: float | None = None,
) -> List[Dict[str, Any]]:
    """筛选出涨幅在指定范围内的股票.
    
    Args:
        stocks: 股票列表
        min_change: 最小涨幅（百分比），默认20.0，如果为None则不限制下限
        max_change: 最大涨幅（百分比），如果为None则不限制上限
        below_threshold: 涨幅上限阈值（百分比），如果指定则只显示涨幅低于此值的股票
        
    Returns:
        筛选后的股票列表
    """
    filtered = []
    for stock in stocks:
        change_18day = stock.get('change_18day')
        
        # 跳过无效数据
        if change_18day is None:
            continue
        
        # 如果指定了 below_threshold，只筛选低于该阈值的股票
        if below_threshold is not None:
            if change_18day >= below_threshold:
                continue
            filtered.append(stock)
            continue
        
        # 检查涨幅范围（原有逻辑）
        if min_change is not None and change_18day < min_change:
            continue
        
        if max_change is not None and change_18day > max_change:
            continue
        
        filtered.append(stock)
    
    return filtered


def analyze_stock_change(
    json_file: Path,
    min_change: float | None = 20.0,
    max_change: float | None = None,
    below_threshold: float | None = None,
) -> None:
    """分析股票涨跌幅数据.
    
    Args:
        json_file: JSON文件路径
        min_change: 最小涨幅（百分比），默认20.0，如果为None则不限制下限
        max_change: 最大涨幅（百分比），如果为None则不限制上限
        below_threshold: 涨幅上限阈值（百分比），如果指定则只显示涨幅低于此值的股票
    """
    logger.info(f"正在加载文件: {json_file}")
    data = load_stock_data(json_file)
    
    stocks = data.get('stocks', [])
    total_count = len(stocks)
    logger.info(f"总股票数: {total_count}")
    
    # 筛选股票
    filtered_stocks = filter_stocks_by_change(
        stocks, min_change, max_change, below_threshold
    )
    filtered_count = len(filtered_stocks)
    
    # 输出统计信息
    print(f"\n{'='*80}")
    print(f"股票涨跌幅分析结果")
    print(f"{'='*80}")
    print(f"数据文件: {json_file}")
    print(f"交易日期: {data.get('trade_date', 'N/A')}")
    print(f"总股票数: {total_count}")
    
    # 根据筛选条件显示不同的提示信息
    if below_threshold is not None:
        print(f"筛选条件: 涨幅 < {below_threshold}%")
    elif max_change is not None and min_change is not None:
        print(f"筛选条件: 涨幅在 {min_change}% 到 {max_change}% 之间")
    elif max_change is not None:
        print(f"筛选条件: 涨幅 <= {max_change}%")
    elif min_change is not None:
        print(f"筛选条件: 涨幅 >= {min_change}%")
    else:
        print(f"筛选条件: 无限制")
    
    print(f"符合条件的股票数: {filtered_count}")
    print(f"占比: {filtered_count / total_count * 100:.2f}%")
    
    # 按涨幅排序
    # 如果筛选低于阈值的股票，从低到高排序；否则从高到低排序
    reverse_sort = below_threshold is None
    filtered_stocks.sort(
        key=lambda x: x.get('change_18day', 0), reverse=reverse_sort
    )
    
    # 显示前20名
    sort_desc = "从高到低" if reverse_sort else "从低到高"
    print(f"\n涨幅排名前20名 ({sort_desc}):")
    print(f"{'='*80}")
    print(f"{'排名':<6} {'代码':<10} {'名称':<15} {'当前价':<10} {'18日涨幅':<10}")
    print(f"{'-'*80}")
    
    for i, stock in enumerate(filtered_stocks[:20], 1):
        code = stock.get('code', '')
        name = stock.get('name', '')
        current_price = stock.get('current_price', 0.0)
        change_18day = stock.get('change_18day', 0.0)
        print(
            f"{i:<6} {code:<10} {name:<15} {current_price:<10.2f} {change_18day:<10.2f}%"
        )
    
    if filtered_count > 20:
        print(f"\n... 还有 {filtered_count - 20} 只股票未显示")
    
    print(f"\n{'='*80}\n")
    
    # 同时在日志中记录
    if below_threshold is not None:
        logger.info(
            f"分析完成: 总股票数 {total_count}, "
            f"涨幅 < {below_threshold}% 的股票数: {filtered_count} "
            f"({filtered_count / total_count * 100:.2f}%)"
        )
    elif min_change is not None:
        logger.info(
            f"分析完成: 总股票数 {total_count}, "
            f"涨幅 >= {min_change}% 的股票数: {filtered_count} "
            f"({filtered_count / total_count * 100:.2f}%)"
        )
    else:
        logger.info(
            f"分析完成: 总股票数 {total_count}, "
            f"符合条件的股票数: {filtered_count} "
            f"({filtered_count / total_count * 100:.2f}%)"
        )


def main():
    """主函数."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="分析股票涨跌幅数据，筛选出符合条件的个股"
    )
    parser.add_argument(
        '--file',
        type=str,
        required=True,
        help='JSON文件路径'
    )
    parser.add_argument(
        '--min-change',
        type=float,
        default=20.0,
        help='最小涨幅（百分比），默认20.0'
    )
    parser.add_argument(
        '--max-change',
        type=float,
        default=None,
        help='最大涨幅（百分比），如果指定则只显示涨幅在此范围内的股票'
    )
    parser.add_argument(
        '--below',
        type=float,
        default=None,
        help='涨幅上限阈值（百分比），如果指定则只显示涨幅低于此值的股票'
    )
    
    args = parser.parse_args()
    
    # 如果指定了 --below，则忽略 --min-change 和 --max-change
    if args.below is not None:
        min_change = None
        max_change = None
        below_threshold = args.below
    else:
        min_change = args.min_change
        max_change = args.max_change
        below_threshold = None
    
    json_file = Path(args.file)
    if not json_file.is_absolute():
        # 如果是相对路径，尝试从 cache 目录查找
        cache_dir = Path(__file__).parent.parent / "cache" / "market_overview"
        json_file = cache_dir / args.file
    
    analyze_stock_change(
        json_file=json_file,
        min_change=min_change,
        max_change=max_change,
        below_threshold=below_threshold,
    )


if __name__ == "__main__":
    main()

