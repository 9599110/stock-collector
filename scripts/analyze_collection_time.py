#!/usr/bin/env python3
"""分析 collect_kline_from_stock_list.py 的采集耗时.

根据间隔时间设置和检查点文件，估算总耗时。
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from stock_collector.utils.script_utils import setup_project_path

# 设置项目路径
setup_project_path()

from stock_collector.core.mysql_db import MySQLDB
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)


def load_checkpoint(checkpoint_file: Path) -> Optional[dict]:
    """加载检查点文件."""
    if not checkpoint_file.exists():
        return None
    
    try:
        with open(checkpoint_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"加载检查点文件失败: {e}")
        return None


def count_total_stocks(mysql_db: MySQLDB) -> int:
    """统计 market_overview 表中的总股票数量."""
    try:
        sql = """
            SELECT COUNT(DISTINCT code) as total
            FROM market_overview
        """
        result = mysql_db.execute(sql, fetch=True)
        if result and len(result) > 0:
            return result[0].get("total", 0)
        return 0
    except Exception as e:
        logger.error(f"统计总股票数量失败: {e}")
        return 0


def analyze_collection_time(
    checkpoint_file: Optional[Path] = None,
    base_interval: float = 1.0,
    interval_variance: float = 0.3,
    estimated_avg_time_per_stock: float = 10.0,
) -> None:
    """
    分析采集耗时.
    
    Args:
        checkpoint_file: 检查点文件路径，如果为 None 则使用默认路径
        base_interval: 基础间隔时间（秒），默认 1.0
        interval_variance: 间隔时间随机变化范围，默认 0.3（正负30%）
        estimated_avg_time_per_stock: 估算的每只股票平均耗时（秒），默认 10.0
    """
    # 确定检查点文件路径
    if checkpoint_file is None:
        from stock_collector.config import PROJECT_ROOT
        checkpoint_date = datetime.now().date()
        checkpoint_dir = PROJECT_ROOT / "data" / "checkpoints"
        checkpoint_file = (
            checkpoint_dir
            / f"collect_kline_from_stock_list_{checkpoint_date.isoformat()}.json"
        )
    
    # 加载检查点
    checkpoint_data = load_checkpoint(checkpoint_file)
    processed_count = 0
    if checkpoint_data:
        processed_codes = checkpoint_data.get("processed_codes", [])
        processed_count = len(processed_codes)
        end_date = checkpoint_data.get("end_date", "未知")
        updated_at = checkpoint_data.get("updated_at", "未知")
        logger.info(f"检查点文件: {checkpoint_file}")
        logger.info(f"已处理股票数: {processed_count}")
        logger.info(f"结束日期: {end_date}")
        logger.info(f"最后更新: {updated_at}")
    else:
        logger.info("未找到检查点文件，假设从头开始")
    
    # 统计总股票数量
    total_stocks = 0
    try:
        mysql_db = MySQLDB()
        try:
            total_stocks = count_total_stocks(mysql_db)
            logger.info(f"总股票数: {total_stocks}")
        finally:
            mysql_db.close()
    except Exception as e:
        logger.warning(f"查询总股票数量失败: {e}")
        # 使用估算值（A股市场大约有 5000+ 只股票）
        # 如果已处理股票数较多，可以根据经验估算
        if processed_count > 0:
            # 假设已处理了约 10-15% 的股票
            total_stocks = int(processed_count / 0.12)  # 假设已处理12%
            logger.warning(f"使用估算值: {total_stocks} 只股票（基于已处理 {processed_count} 只，假设占比12%）")
        else:
            total_stocks = 5000
            logger.warning(f"使用默认估算值: {total_stocks} 只股票")
    
    # 计算剩余股票数
    remaining_stocks = max(0, total_stocks - processed_count)
    logger.info(f"剩余股票数: {remaining_stocks}")
    
    # 计算间隔时间范围
    min_interval = base_interval * (1 - interval_variance)
    max_interval = base_interval * (1 + interval_variance)
    avg_interval = base_interval  # 平均间隔时间
    
    logger.info("")
    logger.info("=" * 80)
    logger.info("间隔时间分析")
    logger.info("=" * 80)
    logger.info(f"基础间隔: {base_interval:.2f} 秒")
    logger.info(f"随机变化范围: ±{interval_variance * 100:.0f}%")
    logger.info(f"实际间隔范围: {min_interval:.2f} ~ {max_interval:.2f} 秒")
    logger.info(f"平均间隔: {avg_interval:.2f} 秒")
    
    # 计算总耗时
    logger.info("")
    logger.info("=" * 80)
    logger.info("耗时估算")
    logger.info("=" * 80)
    
    if remaining_stocks == 0:
        logger.info("✓ 所有股票已处理完成")
        return
    
    # 计算采集时间（不包括间隔）
    collection_time = estimated_avg_time_per_stock * remaining_stocks
    
    # 计算间隔时间（最后一只股票不需要等待）
    interval_time = avg_interval * (remaining_stocks - 1) if remaining_stocks > 1 else 0
    
    # 总耗时
    total_time = collection_time + interval_time
    
    # 最小和最大耗时（考虑间隔时间的随机性）
    min_collection_time = estimated_avg_time_per_stock * remaining_stocks
    min_interval_time = min_interval * (remaining_stocks - 1) if remaining_stocks > 1 else 0
    min_total_time = min_collection_time + min_interval_time
    
    max_collection_time = estimated_avg_time_per_stock * remaining_stocks
    max_interval_time = max_interval * (remaining_stocks - 1) if remaining_stocks > 1 else 0
    max_total_time = max_collection_time + max_interval_time
    
    # 格式化时间
    def format_time(seconds: float) -> str:
        """格式化时间为可读字符串."""
        if seconds < 60:
            return f"{seconds:.1f} 秒"
        elif seconds < 3600:
            minutes = seconds / 60
            return f"{minutes:.1f} 分钟"
        else:
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            secs = int(seconds % 60)
            return f"{hours} 小时 {minutes} 分钟 {secs} 秒"
    
    logger.info(f"估算的每只股票平均耗时: {estimated_avg_time_per_stock:.2f} 秒")
    logger.info("")
    logger.info("剩余时间估算:")
    logger.info(f"  采集时间: {format_time(collection_time)}")
    logger.info(f"  间隔时间: {format_time(interval_time)}")
    logger.info(f"  总耗时（平均）: {format_time(total_time)}")
    logger.info("")
    logger.info("耗时范围（考虑间隔随机性）:")
    logger.info(f"  最快: {format_time(min_total_time)}")
    logger.info(f"  最慢: {format_time(max_total_time)}")
    
    # 计算吞吐量
    if total_time > 0:
        throughput = remaining_stocks / (total_time / 3600)
        logger.info("")
        logger.info(f"预计吞吐量: {throughput:.2f} 只/小时")
    
    # 如果已处理了一些股票，计算已用时间（如果检查点中有时间信息）
    if processed_count > 0:
        logger.info("")
        logger.info("=" * 80)
        logger.info("进度分析")
        logger.info("=" * 80)
        progress_pct = (processed_count / total_stocks * 100) if total_stocks > 0 else 0
        logger.info(f"完成进度: {progress_pct:.2f}% ({processed_count}/{total_stocks})")
        
        # 尝试从检查点文件的更新时间估算实际运行时间
        if checkpoint_data and "updated_at" in checkpoint_data:
            try:
                updated_at_str = checkpoint_data["updated_at"]
                updated_at = datetime.fromisoformat(updated_at_str)
                now = datetime.now()
                elapsed_since_update = (now - updated_at).total_seconds()
                
                # 如果更新时间很近（比如1小时内），可能是正在运行
                if elapsed_since_update < 3600:
                    logger.info("")
                    logger.info("检查点文件最近更新，脚本可能正在运行中")
                    logger.info(f"最后更新时间: {updated_at_str}")
                    logger.info(f"距离现在: {elapsed_since_update / 60:.1f} 分钟")
            except Exception:
                pass
        
        # 如果知道已用时间，可以计算实际平均耗时
        logger.info("")
        logger.info("提示: 如果知道实际运行时间，可以使用 --avg-time 参数更准确地估算")
        logger.info("例如: 已处理 650 只股票，实际耗时 2 小时")
        logger.info("则实际平均耗时 = 2小时 / 650 = 11.08秒/只")
        logger.info("运行: python scripts/analyze_collection_time.py --avg-time 11.08")
    
    logger.info("=" * 80)
    
    # 输出优化建议
    logger.info("")
    logger.info("=" * 80)
    logger.info("优化建议")
    logger.info("=" * 80)
    
    # 计算间隔时间占比
    if total_time > 0:
        interval_ratio = (interval_time / total_time) * 100
        logger.info(f"间隔时间占比: {interval_ratio:.2f}%")
        
        if interval_ratio > 10:
            logger.info("")
            logger.info("建议:")
            logger.info("1. 间隔时间占比较高，可以考虑适当减少间隔时间")
            logger.info("   例如: --interval 0.5 (减少到0.5秒)")
            logger.info("2. 如果网络稳定，可以降低间隔时间随机变化范围")
            logger.info("   例如: --interval-variance 0.2 (减少到±20%)")
        else:
            logger.info("间隔时间占比合理，主要耗时在数据采集本身")
    
    # 如果平均耗时较长，给出建议
    if estimated_avg_time_per_stock > 15:
        logger.info("")
        logger.info("每只股票平均耗时较长，建议:")
        logger.info("1. 检查网络连接和代理设置")
        logger.info("2. 考虑使用 --fast-insert 参数（首次批量导入时）")
        logger.info("3. 检查数据库性能")
    
    logger.info("=" * 80)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="分析 collect_kline_from_stock_list.py 的采集耗时"
    )
    parser.add_argument(
        "--checkpoint-file",
        type=str,
        default=None,
        help="检查点文件路径，默认为 data/checkpoints/collect_kline_from_stock_list_YYYY-MM-DD.json",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="基础间隔时间（秒），默认 1.0",
    )
    parser.add_argument(
        "--interval-variance",
        type=float,
        default=0.3,
        help="间隔时间随机变化范围，默认 0.3（正负30%）",
    )
    parser.add_argument(
        "--avg-time",
        type=float,
        default=10.0,
        help="估算的每只股票平均耗时（秒），默认 10.0",
    )
    
    args = parser.parse_args()
    
    checkpoint_file = Path(args.checkpoint_file) if args.checkpoint_file else None
    
    analyze_collection_time(
        checkpoint_file=checkpoint_file,
        base_interval=args.interval,
        interval_variance=args.interval_variance,
        estimated_avg_time_per_stock=args.avg_time,
    )

