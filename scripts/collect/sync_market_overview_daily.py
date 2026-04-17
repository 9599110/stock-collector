#!/usr/bin/env python3
"""每日同步行情数据与历史数据脚本.

此脚本用于定时任务，每日执行以下操作：
1. 通过 fetch_today_market_overview_page 获取股票列表
2. 对每个股票，判断是否已经存在历史每日交易数据
3. 如果存在，将当前获取的数据更新到当日交易数据
4. 如果不存在，从上市日期到当前缺失的日期开始采集补齐历史数据

断点续传功能：
- 脚本支持异常退出后从上次采集位置继续
- 进度保存在 data/checkpoints/sync_market_overview_daily_YYYY-MM-DD.json
- 默认自动启用断点续传，如果检测到未完成的采集任务会自动继续
- 使用 --clear-checkpoint 可以清除检查点，从头开始采集

使用方式：
1. 直接运行（手动执行）:
   python scripts/collect/sync_market_overview_daily.py

2. 定时任务（使用 cron）:
   在 crontab 中添加：
   30 23 * * 1-5 /path/to/python /path/to/scripts/collect/sync_market_overview_daily.py
   （每个交易日的 23:30 执行）

3. 使用项目调度器:
   在配置文件中添加任务配置，然后运行 scripts/tasks/scheduler.py

4. 断点续传:
   # 如果上次采集中断，直接运行即可自动从上次位置继续
   python scripts/collect/sync_market_overview_daily.py
   
   # 清除检查点，从头开始采集
   python scripts/collect/sync_market_overview_daily.py --clear-checkpoint
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Optional, Set

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

from stock_collector.providers.eastmoney import (
    sync_market_overview_with_history,
)
from stock_collector.utils.Logger import get_logger
from stock_collector.utils.interval import Interval

logger = get_logger(__name__)

# 全局变量，用于信号处理
_running = True
_checkpoint_file: Optional[Path] = None
_processed_codes: Set[str] = set()
_trade_date: Optional[date] = None
_checkpoint_manager: Optional["CheckpointManager"] = None


class CheckpointManager:
    """进度检查点管理器，用于断点续传."""
    
    def __init__(self, checkpoint_file: Path):
        """
        初始化检查点管理器.
        
        Args:
            checkpoint_file: 检查点文件路径
        """
        self.checkpoint_file = checkpoint_file
        self.checkpoint_file.parent.mkdir(parents=True, exist_ok=True)
    
    def load(self) -> Optional[dict]:
        """
        加载检查点数据.
        
        Returns:
            检查点数据字典，包含 trade_date, processed_codes 等，如果文件不存在则返回 None
        """
        if not self.checkpoint_file.exists():
            return None
        
        try:
            with open(self.checkpoint_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                logger.info(f"成功加载检查点文件: {self.checkpoint_file}")
                logger.info(f"检查点信息: trade_date={data.get('trade_date')}, "
                          f"已处理股票数={len(data.get('processed_codes', []))}")
                return data
        except Exception as e:
            logger.warning(f"加载检查点文件失败: {e}")
            return None
    
    def save(self, trade_date: date, processed_codes: Set[str]) -> None:
        """
        保存检查点数据.
        
        Args:
            trade_date: 交易日期
            processed_codes: 已处理的股票代码集合
        """
        try:
            data = {
                "trade_date": trade_date.isoformat(),
                "processed_codes": list(processed_codes),
                "updated_at": datetime.now().isoformat(),
            }
            with open(self.checkpoint_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.debug(f"已保存检查点: {len(processed_codes)} 个已处理股票")
        except Exception as e:
            logger.error(f"保存检查点文件失败: {e}", exc_info=True)
    
    def clear(self) -> None:
        """清除检查点文件."""
        try:
            if self.checkpoint_file.exists():
                self.checkpoint_file.unlink()
                logger.info(f"已清除检查点文件: {self.checkpoint_file}")
        except Exception as e:
            logger.error(f"清除检查点文件失败: {e}", exc_info=True)


def signal_handler(sig, frame):
    """信号处理函数."""
    global _running, _checkpoint_file, _processed_codes, _trade_date, _checkpoint_manager
    logger.info("接收到停止信号，正在保存进度并停止采集...")
    _running = False
    
    # 保存进度
    if _checkpoint_manager and _processed_codes and _trade_date:
        try:
            _checkpoint_manager.save(_trade_date, _processed_codes)
            logger.info(f"进度已保存，可以从上次位置继续（已处理 {len(_processed_codes)} 只股票）")
        except Exception as e:
            logger.error(f"保存进度失败: {e}", exc_info=True)
    
    # 抛出 KeyboardInterrupt 异常，让主循环捕获并正常退出
    # 这样在调试器中也能正常工作
    raise KeyboardInterrupt("接收到停止信号")


def main():
    """主函数：同步今日行情数据与历史数据."""
    global _running
    
    # 注册信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 解析命令行参数
    parser = argparse.ArgumentParser(
        description="每日同步行情数据与历史数据",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 手动执行（使用默认参数）
  python scripts/collect/sync_market_overview_daily.py

  # 指定交易日期
  python scripts/collect/sync_market_overview_daily.py --date 2024-12-25

  # 指定只采集前10页（测试用）
  python scripts/collect/sync_market_overview_daily.py --max-pages 10

  # 不使用代理
  python scripts/collect/sync_market_overview_daily.py --no-proxy

  # 不自动补齐历史数据
  python scripts/collect/sync_market_overview_daily.py --no-auto-collect

  # 使用 SQLite 存储
  python scripts/collect/sync_market_overview_daily.py --storage-type sqlite

  # 清除检查点，从头开始采集
  python scripts/collect/sync_market_overview_daily.py --clear-checkpoint

  # 指定检查点目录
  python scripts/collect/sync_market_overview_daily.py --checkpoint-dir /path/to/checkpoints

  # 跳过 market_overview 表的数据采集（仅更新日K线数据）
  python scripts/collect/sync_market_overview_daily.py --skip-market-overview

断点续传说明:
  - 脚本默认自动启用断点续传功能
  - 如果检测到未完成的采集任务（检查点文件存在），会自动从上次位置继续
  - 进度文件保存在 data/checkpoints/sync_market_overview_daily_YYYY-MM-DD.json
  - 异常退出（Ctrl+C、系统信号、程序异常）时会自动保存进度
  - 使用 --clear-checkpoint 可以清除检查点，从头开始采集

定时任务配置（crontab）:
  # 每个交易日的 23:30 执行
  30 23 * * 1-5 /path/to/python /path/to/scripts/collect/sync_market_overview_daily.py >> /path/to/logs/sync_daily.log 2>&1
        """,
    )
    
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="交易日期，格式: YYYY-MM-DD，默认为今天",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="最多采集页数，默认为None（采集所有页）",
    )
    parser.add_argument(
        "--page-size",
        type=int,
        default=500,
        help="每页大小，默认500",
    )
    parser.add_argument(
        "--no-proxy",
        action="store_true",
        help="不使用代理",
    )
    parser.add_argument(
        "--no-auto-collect",
        action="store_true",
        help="不自动补齐历史数据（仅更新已存在的股票）",
    )
    parser.add_argument(
        "--storage-type",
        type=str,
        default="mysql",
        choices=["mysql", "sqlite"],
        help="存储类型，默认mysql",
    )
    parser.add_argument(
        "--skip-weekend",
        action="store_true",
        default=True,
        help="跳过周末（默认启用）",
    )
    parser.add_argument(
        "--no-skip-weekend",
        dest="skip_weekend",
        action="store_false",
        help="不跳过周末",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="从上次中断的位置继续（自动启用，除非使用 --clear-checkpoint）",
    )
    parser.add_argument(
        "--clear-checkpoint",
        action="store_true",
        help="清除检查点文件，从头开始采集",
    )
    parser.add_argument(
        "--checkpoint-dir",
        type=str,
        default=None,
        help="检查点文件目录，默认为 data/checkpoints",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="请求间隔（秒），默认1.0秒",
    )
    parser.add_argument(
        "--interval-variance",
        type=float,
        default=0.3,
        help="请求间隔随机变化范围，默认0.3（即正负30%%）",
    )
    parser.add_argument(
        "--skip-market-overview",
        action="store_true",
        help="跳过 market_overview 表的数据采集（仅更新日K线数据）",
    )
    
    args = parser.parse_args()
    
    # 确定交易日期
    if args.date:
        try:
            trade_date = date.fromisoformat(args.date)
        except ValueError:
            logger.error(f"无效的日期格式: {args.date}，请使用 YYYY-MM-DD 格式")
            sys.exit(1)
    else:
        trade_date = date.today()
    
    # 检查是否为周末
    if args.skip_weekend:
        today = datetime.now()
        if today.weekday() >= 5:  # 周六或周日
            logger.info(f"今天是周末 ({today.strftime('%Y-%m-%d %A')})，跳过执行")
            sys.exit(0)
    
    # 设置检查点文件路径
    global _checkpoint_file, _processed_codes, _trade_date, _checkpoint_manager
    if args.checkpoint_dir:
        checkpoint_dir = Path(args.checkpoint_dir)
    else:
        # 默认使用项目根目录下的 data/checkpoints
        from stock_collector.config import PROJECT_ROOT
        checkpoint_dir = PROJECT_ROOT / "data" / "checkpoints"
    
    checkpoint_file = checkpoint_dir / f"sync_market_overview_daily_{trade_date.isoformat()}.json"
    _checkpoint_file = checkpoint_file
    _trade_date = trade_date
    
    # 初始化检查点管理器
    checkpoint_manager = CheckpointManager(checkpoint_file)
    _checkpoint_manager = checkpoint_manager
    
    # 处理检查点
    processed_codes: Set[str] = set()
    if args.clear_checkpoint:
        checkpoint_manager.clear()
        logger.info("已清除检查点文件，将从头开始采集")
    else:
        # 默认启用断点续传（除非明确清除）
        checkpoint_data = checkpoint_manager.load()
        if checkpoint_data:
            checkpoint_trade_date = date.fromisoformat(checkpoint_data["trade_date"])
            if checkpoint_trade_date == trade_date:
                processed_codes = set(checkpoint_data.get("processed_codes", []))
                logger.info(f"检测到未完成的采集任务，将从上次位置继续")
                logger.info(f"已处理股票数: {len(processed_codes)}")
            else:
                logger.info(f"检查点日期 ({checkpoint_trade_date}) 与当前日期 ({trade_date}) 不匹配，"
                          f"将清除旧检查点并从头开始")
                checkpoint_manager.clear()
    
    _processed_codes = processed_codes
    
    logger.info("=" * 80)
    logger.info(f"开始同步行情数据与历史数据: {trade_date.isoformat()}")
    logger.info("=" * 80)
    logger.info(f"参数: max_pages={args.max_pages}, page_size={args.page_size}, "
                f"use_proxy={not args.no_proxy}, auto_collect={not args.no_auto_collect}, "
                f"storage_type={args.storage_type}, interval={args.interval}s, "
                f"skip_market_overview={args.skip_market_overview}")
    if processed_codes:
        logger.info(f"断点续传: 已处理 {len(processed_codes)} 只股票，将从剩余股票继续")
    
    # 初始化时间间隔工具
    interval = Interval(
        base_interval=args.interval, variance=args.interval_variance
    )
    
    # 时间统计（用于计算平均耗时和预估完成时间）
    start_time = time.time()
    elapsed_times: list[float] = []  # 记录每只股票的耗时
    last_checkpoint_time = time.time()  # 上次保存检查点的时间
    
    # 进度回调函数（用于定期保存检查点）
    def on_progress_callback(current_idx: int, total: int, cumulative_processed_codes: Set[str]) -> None:
        """进度回调函数，用于定期保存检查点.
        
        Args:
            current_idx: 当前处理的股票索引（从1开始）
            total: 总待处理股票数
            cumulative_processed_codes: 累积的已处理股票代码集合（包括之前已处理的股票）
        """
        global _processed_codes
        nonlocal last_checkpoint_time
        
        # 更新已处理的股票代码集合（cumulative_processed_codes 已经包含所有已处理的股票）
        _processed_codes = cumulative_processed_codes.copy()
        
        # 每处理50只股票保存一次检查点（减少IO操作）
        if current_idx % 50 == 0:
            try:
                checkpoint_manager.save(trade_date, _processed_codes)
                logger.debug(f"已保存检查点: 已处理 {len(_processed_codes)} 只股票")
                last_checkpoint_time = time.time()
            except Exception as e:
                logger.warning(f"保存检查点失败: {e}")
    
    try:
        # 执行同步
        result = sync_market_overview_with_history(
            client=None,  # 使用默认客户端
            sort_field="f22",
            order="1",
            page_size=args.page_size,
            max_pages=args.max_pages,
            delay_min=None,  # 使用配置中的默认值
            delay_max=None,  # 使用配置中的默认值
            use_proxy=None if not args.no_proxy else False,
            storage_type=args.storage_type,
            trade_date=trade_date,
            auto_collect_history=not args.no_auto_collect,
            processed_codes=processed_codes if processed_codes else None,
            interval=interval,  # 使用 Interval 工具控制请求间隔
            on_progress=on_progress_callback,  # 进度回调，用于定期保存检查点
            running_flag=_running,  # 运行标志，用于支持中断
            skip_market_overview=args.skip_market_overview,  # 是否跳过 market_overview 表数据采集
        )
        
        # 更新已处理的股票代码集合
        if result.get("processed_codes"):
            _processed_codes.update(result["processed_codes"])
        
        # 计算总耗时
        total_elapsed_time = time.time() - start_time
        
        # 输出结果
        logger.info("=" * 80)
        logger.info("同步完成")
        logger.info("=" * 80)
        logger.info(f"总股票数: {result['total_stocks']}")
        logger.info(f"更新当日数据: {result['updated_count']} 只")
        logger.info(f"补齐历史数据: {result['collected_count']} 只")
        logger.info(f"跳过: {result['skipped_count']} 只")
        if result.get('added_to_list_count', 0) > 0:
            logger.info(f"新增到stock_code: {result['added_to_list_count']} 只")
        
        # 输出时间统计
        if total_elapsed_time > 0:
            # 格式化总耗时
            if total_elapsed_time < 60:
                total_time_str = f"{total_elapsed_time:.1f}秒"
            elif total_elapsed_time < 3600:
                total_time_str = f"{total_elapsed_time/60:.1f}分钟"
            else:
                hours = int(total_elapsed_time // 3600)
                minutes = int((total_elapsed_time % 3600) // 60)
                total_time_str = f"{hours}小时{minutes}分钟"
            
            logger.info(f"总耗时: {total_time_str}")
            
            # 计算平均耗时（如果有处理的股票）
            processed_count = result.get('updated_count', 0) + result.get('collected_count', 0)
            if processed_count > 0:
                avg_time = total_elapsed_time / processed_count
                logger.info(f"平均耗时: {avg_time:.2f}秒/只")
        
        if result.get("errors"):
            error_count = len(result["errors"])
            logger.warning(f"处理失败的股票: {error_count} 只")
            if error_count <= 10:
                for error in result["errors"]:
                    logger.warning(f"  - {error}")
            else:
                for error in result["errors"][:10]:
                    logger.warning(f"  - {error}")
                logger.warning(f"  ... 还有 {error_count - 10} 个错误未显示")
        
        # 保存进度（如果成功完成，清除检查点；否则保存进度）
        if result["success"]:
            logger.info("✓ 所有股票处理成功")
            # 清除检查点文件
            checkpoint_manager.clear()
            sys.exit(0)
        else:
            error_msg = result.get("error", "未知错误")
            logger.error(f"✗ 部分股票处理失败: {error_msg}")
            # 保存进度以便下次继续
            if _processed_codes:
                checkpoint_manager.save(trade_date, _processed_codes)
                logger.info(f"已保存进度，下次运行将从上次位置继续（已处理 {len(_processed_codes)} 只股票）")
            sys.exit(1)
            
    except KeyboardInterrupt:
        logger.info("\n接收到中断信号，正在保存进度并停止...")
        _running = False
        # 保存进度
        if _checkpoint_file and _processed_codes:
            checkpoint_manager.save(trade_date, _processed_codes)
            logger.info(f"已保存进度，下次运行将从上次位置继续（已处理 {len(_processed_codes)} 只股票）")
        sys.exit(130)  # 130 是 Ctrl+C 的标准退出码
    except Exception as e:
        logger.error(f"同步行情数据时发生异常: {str(e)}", exc_info=True)
        # 异常时也保存进度
        if _checkpoint_file and _processed_codes:
            try:
                checkpoint_manager.save(trade_date, _processed_codes)
                logger.info(f"异常退出，已保存进度，下次运行将从上次位置继续（已处理 {len(_processed_codes)} 只股票）")
            except Exception as save_error:
                logger.error(f"保存进度失败: {save_error}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

