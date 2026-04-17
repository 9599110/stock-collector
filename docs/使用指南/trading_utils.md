# 数据解析工具箱使用指南

## 概述

`stock_collector.data` 模块提供了股票数据解析相关的工具函数，包括日志文件解析和数据拆分功能。

这些函数已经从 `stock_collector.trading.utils` 迁移到 `stock_collector.data` 模块，以更好地组织代码结构。

## 功能函数

### 1. parse_log_file

解析股票交易日志文件（JSON格式）。

**函数签名：**
```python
def parse_log_file(file_path: str | Path) -> dict[str, Any]
```

**参数：**
- `file_path`: 日志文件路径（相对路径或绝对路径）

**返回值：**
- 解析后的JSON数据字典，包含以下字段：
  - `data.code`: 股票代码
  - `data.prePrice`: 前收盘价
  - `data.market`: 市场代码（0=创业板/科创板，1=主板）
  - `data.details`: 交易明细列表

**异常：**
- `FileNotFoundError`: 文件不存在
- `ValueError`: JSON解析失败
- `RuntimeError`: 读取文件失败

**示例：**
```python
from stock_collector.data import parse_log_file

# 解析日志文件
data = parse_log_file("600977.log")
code = data['data']['code']
pre_price = data['data']['prePrice']
details = data['data']['details']
```

### 2. split_auction_and_trading_data

拆分交易明细为集合竞价数据和连续交易数据。

**函数签名：**
```python
def split_auction_and_trading_data(
    details: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]
```

**参数：**
- `details`: 交易明细列表，每个元素格式为 `"时间,价格,成交量,字段3,交易类型"`
  - 例如: `"09:30:01,15.25,100,0,2"` 表示 09:30:01 时刻，价格15.25，成交量100手，买入

**返回值：**
- `(auction_data, trading_data)` 元组：
  - `auction_data`: 集合竞价数据列表（`trade_type == 4`）
  - `trading_data`: 连续交易数据列表（`trade_type == 1` 卖出，`trade_type == 2` 买入）

**数据格式：**
每个记录包含以下字段：
- `time`: 时间字符串（HH:MM:SS）
- `price`: 价格（float）
- `volume`: 成交量（int）
- `field3`: 字段3（int）
- `trade_type`: 交易类型（int）

**示例：**
```python
from stock_collector.data import (
    parse_log_file,
    split_auction_and_trading_data,
)

# 解析日志文件
data = parse_log_file("600977.log")
details = data['data']['details']

# 拆分集合竞价和交易数据
auction_data, trading_data = split_auction_and_trading_data(details)

print(f"集合竞价记录数: {len(auction_data)}")
print(f"连续交易记录数: {len(trading_data)}")

# 统计买入卖出
buy_volume = sum(t['volume'] for t in trading_data if t['trade_type'] == 2)
sell_volume = sum(t['volume'] for t in trading_data if t['trade_type'] == 1)
net_inflow = buy_volume - sell_volume
print(f"净流入: {net_inflow:,}手")
```

## 完整使用示例

```python
#!/usr/bin/env python3
"""完整的交易数据分析示例"""

from stock_collector.data import (
    parse_log_file,
    split_auction_and_trading_data,
)

def analyze_stock_log(log_file: str):
    """分析股票日志文件"""
    # 1. 解析日志文件
    data = parse_log_file(log_file)
    code = data['data']['code']
    pre_price = data['data']['prePrice']
    
    print(f"股票代码: {code}")
    print(f"前收盘价: {pre_price}元")
    
    # 2. 拆分数据
    details = data['data']['details']
    auction_data, trading_data = split_auction_and_trading_data(details)
    
    # 3. 分析集合竞价
    if auction_data:
        auction_prices = [a['price'] for a in auction_data]
        auction_volumes = [a['volume'] for a in auction_data]
        print(f"\n集合竞价:")
        print(f"  记录数: {len(auction_data)}")
        print(f"  价格范围: {min(auction_prices):.2f} - {max(auction_prices):.2f}元")
        print(f"  总成交量: {sum(auction_volumes):,}手")
    
    # 4. 分析连续交易
    if trading_data:
        buy_data = [t for t in trading_data if t['trade_type'] == 2]
        sell_data = [t for t in trading_data if t['trade_type'] == 1]
        
        buy_volume = sum(t['volume'] for t in buy_data)
        sell_volume = sum(t['volume'] for t in sell_data)
        net_inflow = buy_volume - sell_volume
        
        print(f"\n连续交易:")
        print(f"  买入次数: {len(buy_data)}, 买入总量: {buy_volume:,}手")
        print(f"  卖出次数: {len(sell_data)}, 卖出总量: {sell_volume:,}手")
        print(f"  净流入: {net_inflow:,}手 ({net_inflow/(buy_volume+sell_volume)*100:.2f}%)")
        
        # 价格走势
        prices = [t['price'] for t in trading_data]
        opening_price = trading_data[0]['price']
        closing_price = trading_data[-1]['price']
        print(f"\n价格走势:")
        print(f"  开盘价: {opening_price:.2f}元")
        print(f"  收盘价: {closing_price:.2f}元")
        print(f"  最高价: {max(prices):.2f}元")
        print(f"  最低价: {min(prices):.2f}元")

if __name__ == "__main__":
    analyze_stock_log("600977.log")
```

## 注意事项

1. **集合竞价数据**：`trade_type == 4` 的数据被归类为集合竞价，通常发生在 09:15-09:25 时间段
2. **连续交易数据**：`trade_type == 1` 表示卖出，`trade_type == 2` 表示买入
3. **数据格式**：交易明细字符串格式必须为 `"时间,价格,成交量,字段3,交易类型"`
4. **错误处理**：函数会自动跳过无法解析的记录，不会抛出异常

## 相关脚本

- `scripts/identify_stock_pattern.py`: 股票交易模式识别
- `scripts/analyze_buy_signal.py`: 基于资金流向的购买信号分析
- `scripts/test_trading_utils.py`: 工具箱函数测试脚本

