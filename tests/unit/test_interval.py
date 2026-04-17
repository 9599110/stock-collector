#!/usr/bin/env python3
"""测试时间间隔类"""

import time
from interval import Interval, create_interval


def test_fixed_interval():
    """测试固定间隔模式"""
    print("=" * 60)
    print("测试固定间隔模式（base=5.0, variance=0.5）")
    print("=" * 60)
    
    interval = Interval(5.0, incremental=False)
    print(f"初始状态: {interval}")
    
    for i in range(5):
        sleep_time = interval.get()
        min_val, max_val = interval.get_current_range()
        print(f"第{i+1}次调用: {sleep_time:.2f}秒 (范围: [{min_val:.2f}, {max_val:.2f}])")
        # 实际使用时可以：time.sleep(sleep_time)
    
    print()


def test_incremental_interval():
    """测试递增间隔模式"""
    print("=" * 60)
    print("测试递增间隔模式（base=5.0, variance=0.5, incremental=True）")
    print("=" * 60)
    
    interval = Interval(5.0, incremental=True)
    print(f"初始状态: {interval}")
    
    for i in range(5):
        sleep_time = interval.get()
        multiplier = interval.get_current_multiplier()
        min_val, max_val = interval.get_current_range()
        print(
            f"第{i+1}次调用: {sleep_time:.2f}秒 "
            f"(倍数={multiplier}, 范围: [{min_val:.2f}, {max_val:.2f}])"
        )
        # 实际使用时可以：time.sleep(sleep_time)
    
    print()


def test_reset():
    """测试重置功能"""
    print("=" * 60)
    print("测试重置功能")
    print("=" * 60)
    
    interval = Interval(5.0, incremental=True)
    
    print("调用3次后：")
    for i in range(3):
        sleep_time = interval.get()
        print(f"  第{i+1}次: {sleep_time:.2f}秒, 倍数={interval.get_current_multiplier()}")
    
    print("\n重置后：")
    interval.reset()
    print(f"  状态: {interval}")
    
    print("再次调用：")
    sleep_time = interval.get()
    print(f"  第1次: {sleep_time:.2f}秒, 倍数={interval.get_current_multiplier()}")
    
    print()


def test_custom_variance():
    """测试自定义变化范围"""
    print("=" * 60)
    print("测试自定义变化范围（base=10.0, variance=0.3）")
    print("=" * 60)
    
    interval = Interval(10.0, variance=0.3)
    print(f"初始状态: {interval}")
    
    for i in range(3):
        sleep_time = interval.get()
        min_val, max_val = interval.get_current_range()
        print(f"第{i+1}次调用: {sleep_time:.2f}秒 (范围: [{min_val:.2f}, {max_val:.2f}])")
    
    print()


def test_convenience_function():
    """测试便捷函数"""
    print("=" * 60)
    print("测试便捷函数 create_interval")
    print("=" * 60)
    
    interval = create_interval(5.0, incremental=True)
    print(f"创建的对象: {interval}")
    
    sleep_time = interval.get()
    print(f"第1次调用: {sleep_time:.2f}秒")
    
    print()


if __name__ == "__main__":
    test_fixed_interval()
    test_incremental_interval()
    test_reset()
    test_custom_variance()
    test_convenience_function()
    
    print("=" * 60)
    print("所有测试完成")
    print("=" * 60)

