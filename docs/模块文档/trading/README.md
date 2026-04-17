# 交易分析模块

## 模块概述

`trading` 模块提供股票交易数据分析功能，包括：
- 集合竞价分析
- 交易行为分析（对倒、出货、吸筹）
- 交易模式判断

## 模块结构

```
trading/
├── __init__.py          # 模块导出
├── auction_analyzer.py  # 集合竞价分析
├── behavior_analyzer.py # 交易行为分析
├── utils.py             # 工具函数
├── example.py           # 使用示例
└── README.md            # 说明文档
```

## 主要功能

### 1. 集合竞价分析

#### `analyze_auction_pattern()`
分析集合竞价数据，判断模式：**不一般**、**抢筹**、**逃逸**

```python
from stock_collector.trading import analyze_auction_pattern, extract_auction_data

# 提取集合竞价数据（9:20:00到9:25:00）
auction_data = extract_auction_data(details, "09:20:00", "09:25:00")

# 分析模式
result = analyze_auction_pattern(auction_data, pre_price)
print(f"模式: {result.pattern}, 置信度: {result.confidence}")
```

#### `analyze_auction_game()`
分析集合竞价博弈数据，预测当日趋势

```python
from stock_collector.trading import analyze_auction_game

result = analyze_auction_game(auction_data, pre_price)
if result.prediction:
    print(f"预测趋势: {result.prediction['trend']}")
```

### 2. 交易行为分析

#### `analyze_trading_behavior()`
分析交易行为：对倒、出货、吸筹

```python
from stock_collector.trading import analyze_trading_behavior
import pandas as pd

# 准备数据
df = pd.DataFrame({
    'datetime': [...],
    'price': [...],
    'volume': [...],
    'trade_type': [...]  # 1=卖出, 2=买入, 4=集合竞价
})

# 分析
result = analyze_trading_behavior(df, pre_price, code)
print(f"主要行为: {result.main_behavior}")
print(f"行为评分: {result.behavior_scores}")
```

### 3. 工具函数

#### `extract_auction_data()`
从交易明细中提取集合竞价数据

```python
from stock_collector.trading import extract_auction_data

auction_data = extract_auction_data(details, "09:20:00", "09:25:00")
```

#### `extract_trading_data()`
从交易明细中提取交易数据

```python
from stock_collector.trading import extract_trading_data

trading_data = extract_trading_data(details, exclude_auction_before_920=True)
```

#### `prepare_trading_dataframe()`
准备交易数据DataFrame

```python
from stock_collector.trading import prepare_trading_dataframe

df = prepare_trading_dataframe(trading_data, "2024-01-01")
```

## 使用示例

### 完整示例

```python
from stock_collector.trading import (
    analyze_auction_pattern,
    analyze_trading_behavior,
    extract_auction_data,
)
from stock_collector.providers.eastmoney.per_second_trade import (
    fetch_per_second_trade,
)
from stock_collector.core.http_client import HttpClient

# 1. 获取数据
client = HttpClient()
result = fetch_per_second_trade(client, "1.600977")

if result["success"]:
    code = result["code"]
    pre_price = result["pre_price"]
    df = result["data"]
    
    # 2. 提取集合竞价数据
    details = [...]  # 从API响应中提取details
    auction_data = extract_auction_data(details, "09:20:00", "09:25:00")
    
    # 3. 分析集合竞价模式
    pattern_result = analyze_auction_pattern(auction_data, pre_price)
    print(f"集合竞价模式: {pattern_result.pattern}")
    
    # 4. 分析交易行为
    behavior_result = analyze_trading_behavior(df, pre_price, code)
    print(f"主要行为: {behavior_result.main_behavior}")
```

## 数据格式说明

### 集合竞价数据格式

```python
{
    "time": "09:20:03",      # 时间 HH:MM:SS
    "price": 16.88,          # 价格
    "volume": 1460,          # 成交量（手）
    "field3": 0,             # 字段3
    "trade_type": 4          # 交易类型（4=集合竞价）
}
```

### 交易数据DataFrame格式

| 列名 | 类型 | 说明 |
|------|------|------|
| datetime | datetime | 成交时间 |
| price | float | 成交价格 |
| volume | int | 成交数量（手） |
| trade_type | int | 交易类型（1=卖出，2=买入，4=集合竞价） |

## 返回值说明

### AuctionPatternResult
集合竞价模式分析结果，包含：
- `pattern`: 模式（不一般、抢筹、逃逸）
- `confidence`: 置信度（高、中、低）
- `pattern_scores`: 各模式评分
- `price_change_pct`: 价格变化百分比
- `open_change_pct`: 开盘涨幅
- 等详细统计数据

### TradingBehaviorResult
交易行为分析结果，包含：
- `main_behavior`: 主要行为
- `behavior_scores`: 行为评分
- `buy_volume`: 买入总量
- `sell_volume`: 卖出总量
- `net_buy_volume`: 净买入量
- 等详细统计数据

## 注意事项

1. **集合竞价数据**：9:20:00之前的数据无意义，会被自动过滤
2. **开盘价**：集合竞价最后一笔才是真正的开盘价
3. **交易类型**：1=卖出，2=买入，4=集合竞价
4. **时间范围**：集合竞价分析默认使用9:20:00到9:25:00之间的数据

## 相关文档

- 集合竞价模式分析指南：`scripts/auction_pattern_analysis_guide.md`
- 交易行为分析报告：`600977_trading_behavior_analysis.md`

