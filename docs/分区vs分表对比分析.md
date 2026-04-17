# 分区 vs 分表对比分析

## 概念说明

### 分区（Partitioning）
- **定义**: 单表 + 分区，物理上是一个表，逻辑上分成多个分区
- **表名**: `stock_history_data`（只有一个表）
- **实现**: MySQL 原生支持，使用 `PARTITION BY KEY(code) PARTITIONS 100`
- **查询**: `SELECT * FROM stock_history_data WHERE code = '600519'`（自动分区裁剪）

### 分表（Sharding）
- **定义**: 多个独立的表，每个表存储部分数据
- **表名**: `stock_history_data_000`, `stock_history_data_001`, ... `stock_history_data_099`（100个表）
- **实现**: 应用层实现，需要手动路由到对应的表
- **查询**: `SELECT * FROM stock_history_data_042 WHERE code = '600519'`（需要先计算表名）

## 详细对比

### 1. 单股票查询性能（核心场景）

#### 分区表
```sql
SELECT * FROM stock_history_data 
WHERE code = '600519' 
ORDER BY date ASC;
```
- **分区裁剪**: MySQL 自动识别，只扫描1个分区
- **性能**: 非常快，<0.1秒
- **优势**: MySQL 自动优化，无需应用层处理

#### 分表（by_hash）
```python
# 需要先计算表名
table_name = f"stock_history_data_{hash_code % 100:03d}"
sql = f"SELECT * FROM {table_name} WHERE code = '600519' ORDER BY date ASC"
```
- **表路由**: 应用层计算表名，然后查询
- **性能**: 快，<0.1秒（与分区表相近）
- **劣势**: 需要应用层处理表路由逻辑

**结论**: 两者性能相近，但分区表更简单（MySQL 自动处理）

### 2. 批量插入性能

#### 分区表
```sql
INSERT INTO stock_history_data (...) VALUES (...), (...), ...;
```
- **路由**: MySQL 自动路由到对应分区
- **性能**: 快，MySQL 内部优化
- **优势**: 自动处理，无需应用层逻辑

#### 分表（by_hash）
```python
# 需要按表分组数据
grouped_data = defaultdict(list)
for data in data_list:
    table_name = f"stock_history_data_{hash(data['code']) % 100:03d}"
    grouped_data[table_name].append(data)

# 然后分别插入每个表
for table_name, table_data in grouped_data.items():
    insert_into_table(table_name, table_data)
```
- **路由**: 应用层需要按表分组数据
- **性能**: 快，但需要额外的分组逻辑
- **劣势**: 需要应用层处理，代码复杂度高

**结论**: 分区表更简单，性能相近

### 3. 跨表/跨分区查询

#### 分区表
```sql
-- 查询多只股票的数据
SELECT * FROM stock_history_data 
WHERE code IN ('600519', '000001', '000002');
```
- **处理**: MySQL 自动扫描多个分区并合并结果
- **性能**: 较快，MySQL 内部优化

#### 分表（by_hash）
```python
# 需要查询多个表并合并结果
results = []
for code in codes:
    table_name = f"stock_history_data_{hash(code) % 100:03d}"
    result = query_table(table_name, code)
    results.extend(result)
# 合并结果
```
- **处理**: 应用层需要查询多个表并合并
- **性能**: 较慢，需要多次查询和合并
- **劣势**: 代码复杂度高，性能较差

**结论**: 分区表有明显优势

### 4. COUNT(*) 全表统计

#### 分区表
```sql
SELECT COUNT(*) FROM stock_history_data;
```
- **处理**: MySQL 需要扫描所有分区并聚合
- **性能**: 慢，12秒（230万条）
- **劣势**: 性能较差

#### 分表（by_hash）
```python
# 需要查询所有表并求和
total = 0
for i in range(100):
    table_name = f"stock_history_data_{i:03d}"
    count = query_count(table_name)
    total += count
```
- **处理**: 应用层需要查询所有表并求和
- **性能**: 慢，需要多次查询
- **劣势**: 代码复杂度高，性能较差

**结论**: 两者性能都较差，但分区表更简单

### 5. 表管理复杂度

#### 分区表
- **表数量**: 1个表
- **管理**: MySQL 自动管理分区
- **优势**: 简单，无需额外管理

#### 分表（by_hash）
- **表数量**: 100个表（或更多）
- **管理**: 需要应用层管理所有表
- **劣势**: 复杂，需要管理多个表

**结论**: 分区表明显更简单

### 6. 数据库兼容性

#### 分区表
- **MySQL**: ✅ 完全支持
- **SQLite**: ❌ 不支持
- **PostgreSQL**: ✅ 支持
- **其他**: 取决于数据库

#### 分表（by_hash）
- **所有数据库**: ✅ 都支持（应用层实现）
- **优势**: 兼容性更好

**结论**: 分表兼容性更好，但分区表在 MySQL 中更优

### 7. 数据迁移和维护

#### 分区表
- **迁移**: 单表迁移，简单
- **维护**: MySQL 自动维护分区
- **优势**: 简单

#### 分表（by_hash）
- **迁移**: 需要迁移多个表，复杂
- **维护**: 需要应用层维护所有表
- **劣势**: 复杂

**结论**: 分区表更简单

## 性能对比总结

| 场景 | 分区表 | 分表（by_hash） | 推荐 |
|------|--------|----------------|------|
| 单股票查询 | ⭐⭐⭐⭐⭐ 快，自动优化 | ⭐⭐⭐⭐ 快，需路由 | **分区表** |
| 批量插入 | ⭐⭐⭐⭐⭐ 快，自动路由 | ⭐⭐⭐⭐ 快，需分组 | **分区表** |
| 跨股票查询 | ⭐⭐⭐⭐ 较快，自动合并 | ⭐⭐ 慢，需合并 | **分区表** |
| COUNT(*) | ⭐⭐ 慢 | ⭐⭐ 慢，更复杂 | **分区表**（更简单） |
| 表管理 | ⭐⭐⭐⭐⭐ 简单 | ⭐⭐ 复杂 | **分区表** |
| 兼容性 | ⭐⭐⭐ MySQL支持 | ⭐⭐⭐⭐⭐ 所有数据库 | **分表**（如果需要兼容） |

## 适用场景

### ✅ 推荐使用分区表（single_table_partitioned）

**适合场景**：
1. ✅ 使用 MySQL 数据库
2. ✅ 超大数据量（>1000万条）
3. ✅ 频繁查询单股票数据（核心场景）
4. ✅ 需要跨股票查询
5. ✅ 希望简化代码和维护

**优势**：
- MySQL 自动优化，性能优秀
- 代码简单，无需表路由逻辑
- 维护简单，单表管理

### ✅ 推荐使用分表（by_hash）

**适合场景**：
1. ✅ 数据库不支持分区（如 SQLite）
2. ✅ 需要跨数据库兼容
3. ✅ 需要更细粒度的控制
4. ✅ 需要自定义分表策略

**优势**：
- 兼容性好，所有数据库都支持
- 灵活，可以自定义分表策略

## 最终建议

### 对于你的业务场景

**数据规模**：
- 最终数据量：5200万+条
- 频繁查询个股K线数据
- 使用 MySQL 数据库

**推荐：✅ 分区表（single_table_partitioned）**

**理由**：
1. ✅ **单股票查询是核心场景**，分区表性能优秀
2. ✅ **MySQL 自动优化**，无需应用层处理
3. ✅ **代码简单**，无需表路由逻辑
4. ✅ **维护简单**，单表管理
5. ✅ **跨股票查询**，MySQL 自动处理

**不推荐分表的原因**：
1. ❌ 需要应用层实现表路由逻辑，代码复杂
2. ❌ 跨股票查询需要合并多个表的结果，性能较差
3. ❌ 需要管理100个表，维护复杂
4. ❌ 没有明显优势，反而增加复杂度

## 代码示例

### 分区表（推荐）
```python
from stock_collector.data.history_data_manager import HistoryDataManager

# 使用分区表（推荐）
manager = HistoryDataManager(
    sharding_strategy="single_table_partitioned",
    partition_count=200  # 200个分区
)

# 查询单股票数据（MySQL 自动分区裁剪）
data = manager.query_all_by_code("600519")

# 批量插入（MySQL 自动路由）
manager.batch_insert("600519", data_list)
```

### 分表（不推荐，除非必须）
```python
# 使用分表（仅在数据库不支持分区时使用）
manager = HistoryDataManager(
    sharding_strategy="by_hash",
    partition_count=100  # 100个表
)

# 查询单股票数据（需要应用层路由）
data = manager.query_all_by_code("600519")  # 内部会计算表名

# 批量插入（需要应用层分组）
manager.batch_insert("600519", data_list)  # 内部会按表分组
```

## 总结

**对于你的业务场景（MySQL + 超大数据量 + 频繁单股票查询），强烈推荐使用分区表**：

✅ **分区表优势明显**：
- 性能优秀（MySQL 自动优化）
- 代码简单（无需表路由）
- 维护简单（单表管理）
- 跨股票查询自动处理

❌ **分表没有明显优势**：
- 代码复杂度高
- 跨股票查询性能差
- 维护复杂
- 没有明显性能优势

**结论**: **使用分区表（single_table_partitioned）**

