#!/usr/bin/env python3
"""从市场概览缓存文件中读取股票数据，获取每只股票的18日涨跌幅并排序输出.

此脚本会：
1. 读取市场概览缓存文件（market_overview_YYYY-MM-DD.json）
2. 遍历每只股票，调用 fetch_stock_period_change 获取18日涨跌幅
3. 获取股票名称、当前价格、涨跌幅
4. 按涨跌幅从小到大排序
5. 写入JSON文件
6. 每只股票获取涨跌幅信息间隔为3秒
"""

from __future__ import annotations

import json
import signal
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

from stock_collector.providers.eastmoney.api.stock_period_change import (
    fetch_stock_period_high_low_change,
)
from stock_collector.utils.Logger import get_logger
from stock_collector.utils.interval import Interval

logger = get_logger(__name__)

# 缓存文件存储目录
CACHE_DIR = Path(__file__).parent.parent / "cache" / "market_overview"

# 全局变量，用于信号处理
_current_output_file: Optional[Path] = None
_current_results: List[Dict[str, Any]] = []
_current_cache_data: Optional[Dict[str, Any]] = None
_save_progress_flag = False


def load_cache_file(cache_file: Path) -> Optional[Dict[str, Any]]:
    """加载缓存文件.
    
    Args:
        cache_file: 缓存文件路径
        
    Returns:
        缓存数据字典，如果加载失败返回 None
    """
    if not cache_file.exists():
        logger.error(f"缓存文件不存在: {cache_file}")
        return None
    
    try:
        with open(cache_file, 'r', encoding='utf-8') as f:
            cache_data = json.load(f)
        return cache_data
    except json.JSONDecodeError as e:
        logger.error(f"缓存文件JSON解析失败: {cache_file}, 错误: {e}")
        return None
    except Exception as e:
        logger.error(f"加载缓存文件失败: {cache_file}, 错误: {e}")
        return None


def get_cache_file_path(trade_date: Optional[date] = None) -> Path:
    """获取指定日期的缓存文件路径.
    
    Args:
        trade_date: 交易日期，如果为None则使用当前日期
        
    Returns:
        缓存文件路径
    """
    if trade_date is None:
        trade_date = date.today()
    
    date_str = trade_date.isoformat()
    return CACHE_DIR / f"market_overview_{date_str}.json"


def load_progress_file(progress_file: Path) -> Optional[Dict[str, Any]]:
    """加载进度文件.
    
    Args:
        progress_file: 进度文件路径
        
    Returns:
        进度数据字典，如果加载失败返回 None
    """
    if not progress_file.exists():
        return None
    
    try:
        with open(progress_file, 'r', encoding='utf-8') as f:
            progress_data = json.load(f)
        
        # 检查文件是否已完成
        if progress_data.get('is_complete', False):
            logger.info(f"进度文件已完成: {progress_file}")
            return None
        
        return progress_data
    except json.JSONDecodeError as e:
        logger.warning(f"进度文件JSON解析失败: {progress_file}, 错误: {e}")
        return None
    except Exception as e:
        logger.warning(f"加载进度文件失败: {progress_file}, 错误: {e}")
        return None


def save_progress(
    output_file: Path,
    results: List[Dict[str, Any]],
    cache_data: Dict[str, Any],
    is_complete: bool = False,
) -> None:
    """保存进度到文件.
    
    Args:
        output_file: 输出文件路径
        results: 结果列表
        cache_data: 缓存数据
        is_complete: 是否完成
    """
    try:
        output_data = {
            'source_cache_file': str(cache_data.get('source_cache_file', '')),
            'trade_date': cache_data.get('trade_date', ''),
            'is_complete': is_complete,
            'total_count': len(results),
            'success_count': sum(1 for r in results if r.get('change_18day') is not None),
            'failed_count': sum(1 for r in results if r.get('change_18day') is None),
            'stocks': results,
        }
        
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2)
        
        if is_complete:
            logger.info(f"✅ 结果已保存到: {output_file} (已完成)")
        else:
            logger.info(f"💾 进度已保存到: {output_file} (未完成，可继续)")
    except Exception as e:
        logger.error(f"保存进度文件失败: {output_file}, 错误: {e}")


def signal_handler(signum, frame):
    """信号处理函数，用于在中断时保存进度."""
    global _save_progress_flag
    logger.warning(f"\n收到中断信号 ({signum})，正在保存进度...")
    _save_progress_flag = True


def calculate_statistics_by_ranges(results: List[Dict[str, Any]]) -> Dict[str, int]:
    """按区间统计涨幅分布.
    
    Args:
        results: 结果列表
        
    Returns:
        包含各区间统计的字典
    """
    valid_results = [r for r in results if r.get('change_18day') is not None]
    
    # 定义区间
    ranges = {
        '<=10%': 0,      # 小于等于10%
        '10-20%': 0,     # 大于10%到小于等于20%
        '20-30%': 0,     # 大于20%到小于等于30%
        '30-40%': 0,     # 大于30%到小于等于40%
        '40-50%': 0,     # 大于40%到小于等于50%
        '50-60%': 0,     # 大于50%到小于等于60%
        '60-70%': 0,     # 大于60%到小于等于70%
        '70-80%': 0,     # 大于70%到小于等于80%
        '80-90%': 0,     # 大于80%到小于等于90%
        '>90%': 0,       # 大于90%
    }
    
    for r in valid_results:
        change = r.get('change_18day', 0)
        if change <= 10:
            ranges['<=10%'] += 1
        elif change <= 20:
            ranges['10-20%'] += 1
        elif change <= 30:
            ranges['20-30%'] += 1
        elif change <= 40:
            ranges['30-40%'] += 1
        elif change <= 50:
            ranges['40-50%'] += 1
        elif change <= 60:
            ranges['50-60%'] += 1
        elif change <= 70:
            ranges['60-70%'] += 1
        elif change <= 80:
            ranges['70-80%'] += 1
        elif change <= 90:
            ranges['80-90%'] += 1
        else:
            ranges['>90%'] += 1
    
    return ranges


def print_statistics(results: List[Dict[str, Any]], current_idx: int, total_stocks: int) -> None:
    """打印当前统计信息.
    
    Args:
        results: 当前结果列表
        current_idx: 当前处理的股票索引
        total_stocks: 总股票数
    """
    ranges = calculate_statistics_by_ranges(results)
    
    logger.info(
        f"[{current_idx}/{total_stocks}] 涨幅统计: "
        f"≤10%: {ranges['<=10%']}只, "
        f"10-20%: {ranges['10-20%']}只, "
        f"20-30%: {ranges['20-30%']}只, "
        f"30-40%: {ranges['30-40%']}只, "
        f"40-50%: {ranges['40-50%']}只, "
        f"50-60%: {ranges['50-60%']}只, "
        f"60-70%: {ranges['60-70%']}只, "
        f"70-80%: {ranges['70-80%']}只, "
        f"80-90%: {ranges['80-90%']}只, "
        f">90%: {ranges['>90%']}只"
    )


def safe_convert_price(price: Any) -> float:
    """安全地转换价格为浮点数.
    
    Args:
        price: 价格值，可能是数字、字符串或其他类型
        
    Returns:
        转换后的浮点数，如果无法转换则返回 0.0
    """
    if price is None:
        return 0.0
    
    # 如果是数字类型，直接转换
    if isinstance(price, (int, float)):
        return float(price)
    
    # 如果是字符串
    if isinstance(price, str):
        # 去除空格
        price = price.strip()
        # 如果是空字符串或 '-' 等无效值，返回 0.0
        if not price or price == '-':
            return 0.0
        try:
            return float(price)
        except (ValueError, TypeError):
            return 0.0
    
    # 其他类型尝试转换
    try:
        return float(price)
    except (ValueError, TypeError):
        return 0.0


def analyze_stocks_18day_change(
    cache_file: Path,
    output_file: Optional[Path] = None,
    interval_seconds: float = 0,
    use_proxy: Optional[bool] = None,
    processed_codes: Optional[Set[str]] = None,
    existing_results: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """分析缓存文件中的股票18日涨跌幅.
    
    Args:
        cache_file: 缓存文件路径
        output_file: 输出文件路径，如果为None则不保存
        interval_seconds: 每只股票获取涨跌幅信息的间隔（秒），默认3.0秒
        use_proxy: 是否使用代理，如果为None则从配置读取
        processed_codes: 已处理的股票代码集合，如果提供则跳过这些股票
        existing_results: 已有的结果列表，如果提供则合并到结果中
        
    Returns:
        包含股票信息的列表，每个元素包含：code, name, current_price, change_18day
    """
    global _current_output_file, _current_results, _current_cache_data, _save_progress_flag
    
    # 设置全局变量，用于信号处理
    _current_output_file = output_file
    _current_results = existing_results.copy() if existing_results else []
    _save_progress_flag = False
    
    # 加载缓存文件
    cache_data = load_cache_file(cache_file)
    if cache_data is None:
        return []
    
    _current_cache_data = {
        'source_cache_file': str(cache_file),
        'trade_date': cache_data.get('trade_date', ''),
    }
    
    stocks_data = cache_data.get('data', [])
    if not stocks_data:
        logger.warning(f"缓存文件中没有股票数据: {cache_file}")
        return []
    
    # 如果没有提供已处理代码集合，创建空集合
    if processed_codes is None:
        processed_codes = set()
    
    # 统计需要处理的股票数量
    total_stocks = len(stocks_data)
    processed_count = len(processed_codes)
    remaining_count = total_stocks - processed_count
    
    if processed_count > 0:
        logger.info(
            f"发现未完成进度: 已处理 {processed_count} 只，"
            f"剩余 {remaining_count} 只，将继续处理..."
        )
    else:
        logger.info(f"开始分析 {total_stocks} 只股票的18日最低到最高涨幅差...")
    
    # 创建时间间隔对象
    interval = Interval(base_interval=interval_seconds, variance=0.1)
    
    # 遍历每只股票
    current_idx = 0
    for stock in stocks_data:
        code = stock.get('code', '')
        name = stock.get('name', '')
        current_price = stock.get('new_price', 0.0)
        
        if not code:
            continue
        
        # 如果已处理过，跳过
        if code in processed_codes:
            continue
        
        # 检查是否为停牌期（价格为 '-'）
        if isinstance(current_price, str) and current_price.strip() == '-':
            logger.info(f"⏸️  股票 {code} ({name}) 处于停牌期，跳过处理")
            continue
        
        current_idx += 1
        actual_idx = processed_count + current_idx
        
        # 安全转换价格
        safe_price = safe_convert_price(current_price)
        
        # 获取18日最低到最高涨幅差
        logger.info(
            f"[{actual_idx}/{total_stocks}] 正在获取股票 {code} ({name}) 的18日最低到最高涨幅差..."
        )
        change_18day = fetch_stock_period_high_low_change(code, days=18, use_proxy=use_proxy)
        
        if change_18day is not None:
            result = {
                'code': code,
                'name': name,
                'current_price': round(safe_price, 2),
                'change_18day': round(change_18day, 2),
            }
            _current_results.append(result)
            logger.info(
                f"✅ 股票 {code} ({name}): 当前价 {safe_price:.2f}, "
                f"18日最低到最高涨幅差 {change_18day:.2f}%"
            )
        else:
            logger.warning(f"❌ 股票 {code} ({name}) 获取18日最低到最高涨幅差失败")
            # 即使失败也记录基本信息
            result = {
                'code': code,
                'name': name,
                'current_price': round(safe_price, 2),
                'change_18day': None,
            }
            _current_results.append(result)
        
        # 每处理完一只股票，打印统计信息
        print_statistics(_current_results, actual_idx, total_stocks)
        
        # 每隔10条保存一次进度
        if current_idx % 10 == 0 and output_file:
            # 合并并排序结果
            all_results = _current_results.copy()
            all_results.sort(key=lambda x: (x.get('change_18day') is None, x.get('change_18day') or 0))
            
            save_progress(
                output_file=output_file,
                results=all_results,
                cache_data=_current_cache_data,
                is_complete=False,
            )
            logger.info(f"💾 已处理 {current_idx} 条，进度已自动保存")
        
        # 检查是否需要保存进度（仅中断信号）
        if _save_progress_flag:
            logger.warning("收到中断信号，正在保存进度...")
            
            # 合并并排序结果
            all_results = _current_results.copy()
            all_results.sort(key=lambda x: (x.get('change_18day') is None, x.get('change_18day') or 0))
            
            if output_file:
                save_progress(
                    output_file=output_file,
                    results=all_results,
                    cache_data=_current_cache_data,
                    is_complete=False,
                )
            
            logger.info("进度已保存，退出程序")
            sys.exit(0)
        
        # 等待间隔（最后一只股票不需要等待）
        if actual_idx < total_stocks:
            # 在等待前也检查中断信号
            if _save_progress_flag:
                logger.warning("收到中断信号，正在保存进度...")
                all_results = _current_results.copy()
                all_results.sort(key=lambda x: (x.get('change_18day') is None, x.get('change_18day') or 0))
                if output_file:
                    save_progress(
                        output_file=output_file,
                        results=all_results,
                        cache_data=_current_cache_data,
                        is_complete=False,
                    )
                logger.info("进度已保存，退出程序")
                sys.exit(0)
            interval.sleep()
    
    # 按涨跌幅从小到大排序（None值排在最后）
    _current_results.sort(key=lambda x: (x.get('change_18day') is None, x.get('change_18day') or 0))
    
    # 统计涨幅区间
    ranges = calculate_statistics_by_ranges(_current_results)
    
    logger.info(f"分析完成，共获取 {len(_current_results)} 只股票的18日最低到最高涨幅差数据")
    logger.info(
        f"涨幅统计: ≤10%: {ranges['<=10%']}只, "
        f"10-20%: {ranges['10-20%']}只, "
        f"20-30%: {ranges['20-30%']}只, "
        f"30-40%: {ranges['30-40%']}只, "
        f"40-50%: {ranges['40-50%']}只, "
        f"50-60%: {ranges['50-60%']}只, "
        f"60-70%: {ranges['60-70%']}只, "
        f"70-80%: {ranges['70-80%']}只, "
        f"80-90%: {ranges['80-90%']}只, "
        f">90%: {ranges['>90%']}只"
    )
    
    # 保存最终结果
    if output_file:
        save_progress(
            output_file=output_file,
            results=_current_results,
            cache_data=_current_cache_data,
            is_complete=True,
        )
    
    return _current_results


def main():
    """主函数."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="从市场概览缓存文件中读取股票数据，获取每只股票的18日最低到最高涨幅差并排序输出"
    )
    parser.add_argument(
        '--date',
        type=str,
        default=None,
        help='交易日期（YYYY-MM-DD），默认为今日'
    )
    parser.add_argument(
        '--cache-file',
        type=str,
        default=None,
        help='缓存文件路径，如果指定则忽略 --date 参数'
    )
    parser.add_argument(
        '--output',
        type=str,
        default=None,
        help='输出JSON文件路径，如果为None则不保存'
    )
    parser.add_argument(
        '--interval',
        type=float,
        default=0.5,
        help='每只股票获取涨跌幅信息的间隔（秒），默认0.5秒'
    )
    parser.add_argument(
        '--use-proxy',
        type=bool,
        default=None,
        help='是否使用代理，默认None（从配置读取）'
    )
    parser.add_argument(
        '--force-restart',
        action='store_true',
        help='强制重新开始，忽略未完成的进度文件'
    )
    
    args = parser.parse_args()
    
    # 注册信号处理函数
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 确定缓存文件路径
    if args.cache_file:
        cache_file = Path(args.cache_file)
    else:
        trade_date = None
        if args.date:
            try:
                trade_date = date.fromisoformat(args.date)
            except ValueError:
                logger.error(f"日期格式错误: {args.date}，请使用 YYYY-MM-DD 格式")
                sys.exit(1)
        cache_file = get_cache_file_path(trade_date)
    
    if not cache_file.exists():
        logger.error(f"缓存文件不存在: {cache_file}")
        sys.exit(1)
    
    # 确定输出文件路径
    output_file = None
    if args.output:
        output_file = Path(args.output)
    else:
        # 默认输出到 cache 目录下
        trade_date_str = cache_file.stem.replace('market_overview_', '')
        output_file = CACHE_DIR / f"stock_18day_change_{trade_date_str}.json"
    
    # 检查是否有未完成的进度文件
    processed_codes: Set[str] = set()
    existing_results: List[Dict[str, Any]] = []
    
    # 获取总股票数（用于统计显示）
    cache_data = load_cache_file(cache_file)
    total_stocks = len(cache_data.get('data', [])) if cache_data else 0
    
    if not args.force_restart and output_file.exists():
        progress_data = load_progress_file(output_file)
        if progress_data:
            logger.info(f"发现未完成的进度文件: {output_file}")
            existing_stocks = progress_data.get('stocks', [])
            
            # 分离有有效数据和没有有效数据的股票
            valid_results = []
            invalid_codes = []
            
            for stock in existing_stocks:
                code = stock.get('code', '')
                change_18day = stock.get('change_18day')
                
                if not code:
                    continue
                
                # 如果涨跌幅数据有效，保留并跳过
                if change_18day is not None:
                    valid_results.append(stock)
                else:
                    # 如果涨跌幅数据无效，需要重新获取
                    invalid_codes.append(code)
            
            # 只保留有有效数据的股票
            existing_results = valid_results
            # 只将有有效数据的股票加入 processed_codes（跳过）
            processed_codes = {stock['code'] for stock in valid_results if 'code' in stock}
            
            valid_count = len(valid_results)
            invalid_count = len(invalid_codes)
            
            logger.info(
                f"已加载历史数据: {valid_count} 只有效数据（将跳过）, "
                f"{invalid_count} 只无效数据（将重新获取）"
            )
            
            # 如果有无效数据，列出需要重新获取的股票代码（最多显示前10个）
            if invalid_codes:
                display_codes = list(invalid_codes)[:10]
                logger.info(
                    f"需要重新获取的股票代码（共{invalid_count}只，显示前{len(display_codes)}只）: "
                    f"{', '.join(display_codes)}"
                )
            
            # 如果有历史数据，打印初始统计信息
            if existing_results and total_stocks > 0:
                print_statistics(existing_results, valid_count, total_stocks)
    
    # 执行分析
    results = analyze_stocks_18day_change(
        cache_file=cache_file,
        output_file=output_file,
        interval_seconds=args.interval,
        use_proxy=args.use_proxy,
        processed_codes=processed_codes,
        existing_results=existing_results,
    )
    
    if not results:
        logger.error("未获取到任何数据")
        sys.exit(1)
    
    # 打印统计信息
    success_count = sum(1 for r in results if r['change_18day'] is not None)
    failed_count = len(results) - success_count
    
    # 统计涨幅区间
    ranges = calculate_statistics_by_ranges(results)
    
    print(f"\n{'='*80}")
    print(f"分析完成统计")
    print(f"{'='*80}")
    print(f"总股票数: {len(results)}")
    print(f"成功获取: {success_count}")
    print(f"获取失败: {failed_count}")
    print(f"\n涨幅区间统计:")
    print(f"  ≤10%: {ranges['<=10%']} 只")
    print(f"  10-20%: {ranges['10-20%']} 只")
    print(f"  20-30%: {ranges['20-30%']} 只")
    print(f"  30-40%: {ranges['30-40%']} 只")
    print(f"  40-50%: {ranges['40-50%']} 只")
    print(f"  50-60%: {ranges['50-60%']} 只")
    print(f"  60-70%: {ranges['60-70%']} 只")
    print(f"  70-80%: {ranges['70-80%']} 只")
    print(f"  80-90%: {ranges['80-90%']} 只")
    print(f"  >90%: {ranges['>90%']} 只")
    print(f"\n涨幅差排名（从小到大）:")
    print(f"{'='*80}")
    
    # 同时在日志中记录
    logger.info(
        f"涨幅统计: ≤10%: {ranges['<=10%']}只, "
        f"10-20%: {ranges['10-20%']}只, "
        f"20-30%: {ranges['20-30%']}只, "
        f"30-40%: {ranges['30-40%']}只, "
        f"40-50%: {ranges['40-50%']}只, "
        f"50-60%: {ranges['50-60%']}只, "
        f"60-70%: {ranges['60-70%']}只, "
        f"70-80%: {ranges['70-80%']}只, "
        f"80-90%: {ranges['80-90%']}只, "
        f">90%: {ranges['>90%']}只"
    )
    
    # 打印前10名和后10名
    print("\n📉 涨幅差最小的10只股票:")
    for i, stock in enumerate(results[:10], 1):
        change = stock['change_18day']
        if change is not None:
            print(
                f"{i:2d}. {stock['code']:6s} {stock['name']:10s} "
                f"当前价: {stock['current_price']:8.2f} "
                f"18日最低到最高涨幅差: {change:7.2f}%"
            )
        else:
            print(
                f"{i:2d}. {stock['code']:6s} {stock['name']:10s} "
                f"当前价: {stock['current_price']:8.2f} "
                f"18日最低到最高涨幅差: 获取失败"
            )
    
    print("\n📈 涨幅差最大的10只股票:")
    for i, stock in enumerate(results[-10:][::-1], 1):
        change = stock['change_18day']
        if change is not None:
            print(
                f"{i:2d}. {stock['code']:6s} {stock['name']:10s} "
                f"当前价: {stock['current_price']:8.2f} "
                f"18日最低到最高涨幅差: {change:7.2f}%"
            )
        else:
            print(
                f"{i:2d}. {stock['code']:6s} {stock['name']:10s} "
                f"当前价: {stock['current_price']:8.2f} "
                f"18日最低到最高涨幅差: 获取失败"
            )
    
    print(f"\n结果已保存到: {output_file}")
    print(f"{'='*80}\n")


if __name__ == "__main__":
    main()

