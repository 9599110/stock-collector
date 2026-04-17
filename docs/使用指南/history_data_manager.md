# 股票历史数据分表管理类使用说明

## 概述

`HistoryDataManager` 是一个统一的分表管理类，用于管理股票历史数据的存储和查询。它封装了分表逻辑，使上层使用时完全透明。

### 分表策略

- **按股票代码分表**（默认策略）：每个股票一个独立表
- 表名格式：`stock_history_data_{code}`
- 例如：`stock_history_data_600519`、`stock_history_data_300521`

### 优势

1. **性能优化**：每个股票的数据存储在独立表中，查询和插入性能更好
2. **数据隔离**：不同股票的数据互不影响
3. **易于维护**：可以针对单个股票进行数据管理
4. **透明使用**：上层代码无需关心分表逻辑

## 基本使用

### 1. 创建管理器实例

```python
from stock_collector.data.history_data_manager import HistoryDataManager
from stock_collector.core.storage import create_storage

# 创建存储实例
storage = create_storage()

# 创建管理器实例
manager = HistoryDataManager(storage=storage)
```

### 2. 检查数据是否存在

```python
from datetime import date

# 检查指定日期的数据是否存在
exists = manager.exists("600519", date(2024, 12, 25))
# 或使用字符串
exists = manager.exists("600519", "2024-12-25")
```

### 3. 插入单条数据

```python
data = {
    "date": "2024-12-25",
    "open": 15.20,
    "close": 15.50,
    "high": 15.60,
    "low": 15.10,
    "volume": 1000000,
    "amount": 15500000.00,
    "amplitude": 3.25,
    "change_pct": 2.15,
    "change_amount": 0.30,
    "turnover_rate": 1.25,
}

success = manager.insert("600519", data)
```

### 4. 批量插入数据

```python
data_list = [
    {"date": "2024-12-25", "open": 15.20, "close": 15.50, ...},
    {"date": "2024-12-26", "open": 15.50, "close": 15.80, ...},
    {"date": "2024-12-27", "open": 15.80, "close": 16.00, ...},
]

# 批量插入（如果数据已存在则忽略）
saved_count = manager.batch_insert("600519", data_list, replace=False)

# 批量插入（如果数据已存在则替换）
saved_count = manager.batch_insert("600519", data_list, replace=True)
```

### 5. 查询数据

```python
from datetime import date

# 查询指定日期范围的数据
results = manager.query(
    code="600519",
    start_date=date(2024, 1, 1),
    end_date=date(2024, 12, 31),
    order_by="date ASC",
    limit=100,
)

# 查询指定条件的数据
results = manager.query(
    code="600519",
    conditions={"change_pct": 5.0},  # 涨跌幅为 5%
    order_by="date DESC",
)
```

### 6. 获取 DataFrame

```python
import pandas as pd

# 查询并返回 DataFrame
df = manager.get_dataframe(
    code="600519",
    start_date="2024-01-01",
    end_date="2024-12-31",
    order_by="date ASC",
)

print(df.head())
```

### 7. 更新数据

```python
# 更新指定日期的数据
updated_count = manager.update(
    code="600519",
    data={"close": 15.60, "volume": 1200000},
    where={"date": "2024-12-25"},
)
```

### 8. 删除数据

```python
# 删除指定日期的数据
deleted_count = manager.delete(
    code="600519",
    where={"date": "2024-12-25"},
)
```

## 高级使用

### 使用上下文管理器

```python
with HistoryDataManager(storage=storage) as manager:
    # 使用管理器
    exists = manager.exists("600519", "2024-12-25")
    if not exists:
        manager.insert("600519", data)
```

### 使用单例模式

```python
from stock_collector.data.history_data_manager import get_history_data_manager

# 获取单例实例
manager = get_history_data_manager(use_singleton=True)

# 后续调用会返回同一个实例
manager2 = get_history_data_manager(use_singleton=True)
# manager 和 manager2 是同一个实例
```

### 自定义分表策略

```python
# 按哈希分表（分成100个表）
manager = HistoryDataManager(
    storage=storage,
    sharding_strategy="by_hash",
)
```

## 在现有代码中使用

### 替换原有的查询逻辑

**原有代码：**
```python
from stock_collector.providers.eastmoney.history_market_trends import is_history_data_exists

exists = is_history_data_exists("600519", "2024-12-25", storage)
```

**新代码（已自动使用分表管理器）：**
```python
# 函数内部已使用 HistoryDataManager，无需修改调用方式
from stock_collector.providers.eastmoney.history_market_trends import is_history_data_exists

exists = is_history_data_exists("600519", "2024-12-25", storage)
```

### 直接使用管理器

```python
from stock_collector.data.history_data_manager import HistoryDataManager
from stock_collector.core.storage import create_storage

storage = create_storage()
manager = HistoryDataManager(storage=storage)

# 检查数据是否存在
if not manager.exists("600519", "2024-12-25"):
    # 采集并保存数据
    data = collect_data("600519", "2024-12-25")
    manager.insert("600519", data)
```

## 表结构

每个分表的结构如下：

| 字段名 | 类型 | 说明 |
|--------|------|------|
| code | VARCHAR(20) | 股票代码（主键） |
| date | DATE | 交易日期（主键） |
| open | DECIMAL(20, 4) | 开盘价 |
| close | DECIMAL(20, 4) | 收盘价 |
| high | DECIMAL(20, 4) | 最高价 |
| low | DECIMAL(20, 4) | 最低价 |
| volume | BIGINT | 成交量（手） |
| amount | DECIMAL(20, 2) | 成交额（元） |
| amplitude | DECIMAL(10, 4) | 振幅（%） |
| change_pct | DECIMAL(10, 4) | 涨跌幅（%） |
| change_amount | DECIMAL(20, 4) | 涨跌额（元） |
| turnover_rate | DECIMAL(10, 4) | 换手率（%） |
| created_at | TIMESTAMP | 创建时间 |
| updated_at | TIMESTAMP | 更新时间 |

**主键**：`(code, date)`

**索引**：
- `date` 索引
- `code` 索引

## 注意事项

1. **表自动创建**：首次使用时会自动创建表，无需手动创建
2. **数据隔离**：每个股票的数据存储在独立表中，互不影响
3. **性能优化**：分表后查询和插入性能显著提升
4. **兼容性**：支持 MySQL 和 SQLite 存储
5. **错误处理**：所有操作都有完善的错误处理和日志记录

## 性能建议

1. **批量操作**：尽量使用 `batch_insert` 而不是多次调用 `insert`
2. **日期范围查询**：使用 `start_date` 和 `end_date` 参数，避免查询全部数据
3. **索引利用**：查询时使用 `order_by` 参数，利用索引提升性能
4. **连接管理**：使用上下文管理器或及时调用 `close()` 方法

## 示例：完整的数据采集和存储流程

```python
from stock_collector.data.history_data_manager import HistoryDataManager
from stock_collector.core.storage import create_storage
from stock_collector.providers.eastmoney.history_market_trends import collect_history_market_trends
from datetime import date, timedelta

storage = create_storage()
manager = HistoryDataManager(storage=storage)

code = "600519"
end_date = date.today()
start_date = end_date - timedelta(days=30)

try:
    # 检查数据是否存在
    if not manager.exists(code, end_date):
        # 采集数据
        data = collect_history_market_trends(
            code=code,
            start_date=start_date.strftime("%Y%m%d"),
            end_date=end_date.strftime("%Y%m%d"),
        )
        
        # 转换为字典列表
        data_list = data.to_dict("records")
        
        # 批量保存
        saved_count = manager.batch_insert(code, data_list, replace=True)
        print(f"成功保存 {saved_count} 条数据")
    else:
        print("数据已存在")
    
    # 查询数据
    df = manager.get_dataframe(
        code=code,
        start_date=start_date,
        end_date=end_date,
    )
    print(f"查询到 {len(df)} 条数据")
    
finally:
    manager.close()
```

## 故障排查

1. **表不存在错误**：首次使用时表会自动创建，如果仍然报错，检查数据库连接和权限
2. **数据插入失败**：检查数据格式是否正确，确保包含必需的字段（date）
3. **查询结果为空**：检查日期格式是否正确，确保使用 "YYYY-MM-DD" 格式
4. **性能问题**：考虑使用批量操作，避免频繁的单条插入

