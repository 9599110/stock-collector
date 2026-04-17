# stock_history_data 写入性能分析

## 问题现象

随着采集数量增加，`collect_kline_from_stock_list.py` 中数据库插入越来越慢。

## 根本原因分析

### 1. **ON DUPLICATE KEY UPDATE 的性能问题** ⚠️ 主要原因

**问题**：
- 每次插入时，MySQL 需要检查主键 `(code, date)` 是否存在
- 随着数据量增长，唯一键索引越来越大，检查成本**指数级增长**
- 如果数据已存在，还需要执行 UPDATE 操作（即使数据没有变化）

**影响**：
- 数据量从 1000 万增长到 1 亿时，索引查找时间可能增加 10-100 倍
- 每次插入都需要遍历 B+ 树索引，数据量越大，树的高度越高，查找越慢

**代码位置**：
```python
# src/stock_collector/core/mysql_db.py:542
def upsert_many(...):
    sql = (
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders}) "
        f"ON DUPLICATE KEY UPDATE {', '.join(update_clauses)}"
    )
```

### 2. **批量插入大小不合理** ⚠️ 主要原因

**问题**：
- 当前代码一次性插入一只股票的所有历史数据（可能几千条）
- 单次插入数据量过大导致：
  - 锁表时间过长（阻塞其他操作）
  - 事务日志过大（影响恢复性能）
  - 内存占用过高（可能导致 OOM）

**代码位置**：
```python
# src/stock_collector/data/history_data_manager.py:791
saved_count = self.storage.batch_save(table_name, data_with_code_list)
# data_with_code_list 可能包含一只股票的所有历史数据（几千条）
```

### 3. **索引维护成本** ⚠️ 次要原因

**问题**：
- 每次插入都需要维护：
  - 主键索引 `(code, date)` - 必需
  - `date` 字段索引 - 可能不必要
- 随着数据量增长，索引维护成本线性增长

**当前索引**：
```sql
PRIMARY KEY (`code`, `date`)
INDEX `idx_date` (`date`)
```

### 4. **分区数据分布不均匀** ⚠️ 可能原因

**问题**：
- 如果某些股票的数据量特别大，可能导致某些分区数据量特别大
- 热点分区会导致锁竞争，影响并发性能

### 5. **事务提交频率** ✅ 已优化

**当前实现**：
- 每只股票的数据在一个事务中提交
- 已经使用了批量提交，这是合理的

## 优化方案

### 方案1: 优化批量插入大小（推荐，立即实施）

**问题**：单次插入数据量过大

**解决方案**：将大批量数据分批插入

```python
# 修改 src/stock_collector/data/history_data_manager.py
def batch_insert(self, code: str, data_list: List[Dict[str, Any]], replace: bool = False) -> int:
    if not data_list:
        return 0
    
    # 优化：分批插入，每批最多 1000 条
    BATCH_SIZE = 1000
    total_saved = 0
    
    for i in range(0, len(data_list), BATCH_SIZE):
        batch = data_list[i:i + BATCH_SIZE]
        saved_count = self.storage.batch_save(table_name, batch)
        total_saved += saved_count
    
    return total_saved
```

**预期效果**：
- 减少单次事务时间（从几秒降到几百毫秒）
- 减少锁表时间，提高并发性能
- 降低内存占用

### 方案2: 使用 INSERT IGNORE 替代 ON DUPLICATE KEY UPDATE（推荐，需要测试）

**问题**：ON DUPLICATE KEY UPDATE 需要检查并更新，性能较差

**解决方案**：对于历史数据采集，如果数据已存在，直接忽略即可

```python
# 修改 src/stock_collector/core/mysql_db.py
def insert_many_ignore(self, table: str, data_list: List[Dict[str, Any]]) -> int:
    """批量插入，忽略重复（使用 INSERT IGNORE）."""
    if not data_list:
        return 0
    
    keys = list(data_list[0].keys())
    columns = ", ".join(keys)
    placeholders = ", ".join(["%s"] * len(keys))
    values = [tuple(data[k] for k in keys) for data in data_list]
    
    sql = f"INSERT IGNORE INTO {table} ({columns}) VALUES ({placeholders})"
    
    with self.get_connection() as conn:
        cursor = conn.cursor()
        try:
            affected_rows = cursor.executemany(sql, values)
            conn.commit()
            return affected_rows
        finally:
            cursor.close()
```

**预期效果**：
- INSERT IGNORE 比 ON DUPLICATE KEY UPDATE 快 2-5 倍
- 不需要执行 UPDATE 操作，减少 I/O

**注意事项**：
- 需要确认业务逻辑：如果数据已存在，是否需要更新？
- 如果数据可能变化（如修正历史数据），不能使用 INSERT IGNORE

### 方案3: 先检查数据是否存在，再决定插入或更新（不推荐）

**问题**：先 SELECT 再 INSERT 会导致两次数据库操作，性能更差

**不推荐原因**：
- 需要两次数据库往返（SELECT + INSERT）
- 并发情况下可能出现竞态条件
- 性能比 ON DUPLICATE KEY UPDATE 更差

### 方案4: 增加分区数量（长期优化）

**问题**：100 个分区可能不足以应对大量数据

**解决方案**：增加到 200-500 个分区

```python
# 修改创建 HistoryDataManager 的地方
manager = HistoryDataManager(
    storage=storage,
    partition_count=200  # 从 100 增加到 200
)
```

**预期效果**：
- 每个分区的数据量减少，索引查找更快
- 提高并发性能（减少锁竞争）

### 方案5: 移除不必要的索引（谨慎）

**问题**：`date` 索引可能不必要

**解决方案**：如果不需要频繁按日期查询，可以移除 `date` 索引

**注意事项**：
- 需要确认业务需求：是否需要按日期范围查询？
- 如果移除索引，按日期查询的性能会下降

### 方案6: 优化 MySQL 配置（数据库层面）

**配置优化**：

```sql
-- 增加 InnoDB 缓冲池大小（建议设置为物理内存的 70-80%）
SET GLOBAL innodb_buffer_pool_size = 8589934592;  -- 8GB

-- 增加日志文件大小（建议 256MB 或更大）
SET GLOBAL innodb_log_file_size = 268435456;  -- 256MB

-- 对于批量插入，可以设置（性能优先，但降低数据安全性）
SET GLOBAL innodb_flush_log_at_trx_commit = 2;

-- 增加批量插入缓冲区
SET GLOBAL bulk_insert_buffer_size = 67108864;  -- 64MB
```

## 立即实施的优化（优先级排序）

### 优先级1: 分批插入（立即实施）

修改 `batch_insert` 方法，将大批量数据分批插入：

```python
# 在 src/stock_collector/data/history_data_manager.py 中修改
BATCH_SIZE = 1000  # 每批最多 1000 条
```

### 优先级2: 使用 INSERT IGNORE（需要测试）

如果业务逻辑允许（历史数据不需要更新），使用 INSERT IGNORE 替代 ON DUPLICATE KEY UPDATE。

### 优先级3: 增加分区数量（长期优化）

将分区数量从 100 增加到 200-500。

### 优先级4: 优化 MySQL 配置（数据库层面）

根据服务器配置，优化 MySQL 参数。

## 性能监控

建议添加性能监控，记录：
- 每次批量插入的数据量
- 每次批量插入的耗时
- 数据库连接数
- 锁等待时间

## 测试建议

1. **测试分批插入**：
   - 对比单次插入 5000 条 vs 分 5 批插入（每批 1000 条）的性能
   - 预期：分批插入总时间可能略长，但单次操作时间大幅减少，并发性能更好

2. **测试 INSERT IGNORE**：
   - 对比 INSERT IGNORE vs ON DUPLICATE KEY UPDATE 的性能
   - 预期：INSERT IGNORE 快 2-5 倍

3. **测试分区数量**：
   - 对比 100 分区 vs 200 分区 vs 500 分区的性能
   - 预期：分区数量增加，单分区数据量减少，查找更快

## 相关文件

- `src/stock_collector/data/history_data_manager.py` - 批量插入逻辑
- `src/stock_collector/core/storage.py` - batch_save 实现
- `src/stock_collector/core/mysql_db.py` - upsert_many 实现
- `scripts/collect/collect_kline_from_stock_list.py` - 数据采集脚本

