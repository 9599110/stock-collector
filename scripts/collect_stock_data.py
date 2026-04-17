#!/usr/bin/env python3
"""股票数据采集脚本示例."""

import sys
from pathlib import Path

# 添加项目根目录到路径

# 设置项目路径（使用统一工具函数）
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()


from stock_collector.providers import get_provider, list_providers
from stock_collector.core import HttpClient

def main():
    """主函数."""
    # 创建HTTP客户端（使用代理）
    http_client = HttpClient(
        load_proxies_from_file=True,
        delay_range=(1.0, 2.0),
        max_retries=3,
    )
    
    # 处理所有Provider
    for provider_name in list_providers():
        print(f"\n{'='*60}")
        print(f"开始处理: {provider_name}")
        print(f"{'='*60}")
        
        try:
            # 创建Provider
            provider = get_provider(provider_name, http_client=http_client)
            
            # 获取任务列表
            tasks = provider.get_tasks()
            print(f"任务数量: {len(tasks)}")
            
            # 执行所有任务
            results = provider.collect_all()
            
            # 统计结果
            success_count = sum(1 for r in results if r.get("success", False))
            fail_count = len(results) - success_count
            
            print(f"\n结果统计:")
            print(f"  成功: {success_count}")
            print(f"  失败: {fail_count}")
            
            # 显示失败的任务
            if fail_count > 0:
                print(f"\n失败的任务:")
                for result in results:
                    if not result.get("success"):
                        print(f"  - {result['task']['name']}: {result.get('error', 'Unknown')}")
        
        except Exception as e:
            print(f"处理 {provider_name} 时出错: {e}")
    
    # 关闭HTTP客户端
    http_client.close()

if __name__ == "__main__":
    main()

