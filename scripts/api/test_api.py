#!/usr/bin/env python3
"""测试股票数据 API 服务."""

from __future__ import annotations

import requests
import json
from typing import Dict, Any


BASE_URL = "http://localhost:8000"


def test_health():
    """测试健康检查."""
    print("=" * 60)
    print("测试健康检查...")
    response = requests.get(f"{BASE_URL}/api/health")
    print(f"状态码: {response.status_code}")
    print(f"响应: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    print()


def test_stock_overview():
    """测试股票概览查询."""
    print("=" * 60)
    print("测试股票概览查询...")
    
    # 查询低市盈率股票
    params = {
        "pe_max": 30,
        "order_by": "pe",
        "order_desc": False,
        "limit": 5
    }
    response = requests.get(f"{BASE_URL}/api/stocks/overview", params=params)
    print(f"状态码: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"返回 {len(data)} 条记录")
        if data:
            print("前3条记录:")
            for i, stock in enumerate(data[:3], 1):
                print(f"  {i}. {stock.get('code')} - {stock.get('name')} - PE: {stock.get('pe')}")
    else:
        print(f"错误: {response.text}")
    print()


def test_stock_history():
    """测试股票历史数据查询."""
    print("=" * 60)
    print("测试股票历史数据查询...")
    
    params = {
        "code": "600519",  # 贵州茅台
        "limit": 5
    }
    response = requests.get(f"{BASE_URL}/api/stocks/history", params=params)
    print(f"状态码: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"返回 {len(data)} 条记录")
        if data:
            print("最近5条记录:")
            for i, record in enumerate(data[:5], 1):
                print(f"  {i}. {record.get('date')} - 收盘价: {record.get('close')}")
    else:
        print(f"错误: {response.text}")
    print()


def test_stock_analyze():
    """测试股票分析."""
    print("=" * 60)
    print("测试股票分析...")
    
    payload = {
        "code": "600519",
        "analysis_type": "trend",
        "period": 30
    }
    response = requests.post(
        f"{BASE_URL}/api/stocks/analyze",
        json=payload,
        headers={"Content-Type": "application/json"}
    )
    print(f"状态码: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"分析结果:")
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(f"错误: {response.text}")
    print()


def main():
    """主函数."""
    print("开始测试股票数据 API...")
    print()
    
    try:
        test_health()
        test_stock_overview()
        test_stock_history()
        test_stock_analyze()
        
        print("=" * 60)
        print("所有测试完成！")
    except requests.exceptions.ConnectionError:
        print("错误: 无法连接到 API 服务")
        print("请确保 API 服务正在运行: python scripts/api/stock_data_api.py")
    except Exception as e:
        print(f"测试失败: {str(e)}")


if __name__ == "__main__":
    main()

