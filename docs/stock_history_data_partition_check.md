# stock_history_data 表分区检查报告

## 检查结果

### 1. 表定义和配置

根据代码分析，`stock_history_data` 表**应该使用分区**：

- **默认策略**: `single_table_partitioned`（单表+分区）
- **分区方式**: `PARTITION BY KEY(code) PARTITIONS 100`
- **分区数量**: 100 个分区
- **主键**: `(code, date)`
- **索引**: `date` 字段有索引

### 2. 代码逻辑

在 `src/stock_collector/data/history_data_manager.py` 中：

```python
# 默认配置
sharding_strategy: str = "single_table_partitioned"
partition_count: int = 100

# 创建分区表的 SQL
CREATE TABLE IF NOT EXISTS `stock_history_data` (
    ...
    PRIMARY KEY (`code`, `date`)
    ...
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
PARTITION BY KEY(`code`) PARTITIONS 100
```

### 3. 日志证据

从日志文件中可以看到分区表创建成功的记录：

```
2026-01-14 16:22:40 history_data_manager.py[line:345] DEBUG 尝试创建分区表: stock_history_data，分区数: 100
2026-01-14 16:22:43 history_data_manager.py[line:367] INFO ✓ 成功创建分区表: stock_history_data，分区数: 100
```

## 如何验证实际分区状态

### 方法1: 使用检查脚本

运行检查脚本（需要 MySQL 连接）：

```bash
python scripts/check_table_partition.py
```

### 方法2: 直接查询数据库

连接到 MySQL 数据库，执行以下 SQL：

```sql
-- 检查表是否存在
SELECT COUNT(*) as count
FROM information_schema.tables
WHERE table_schema = DATABASE()
AND table_name = 'stock_history_data';

-- 检查分区信息
SELECT 
    PARTITION_NAME,
    PARTITION_METHOD,
    PARTITION_EXPRESSION,
    TABLE_ROWS,
    DATA_LENGTH,
    INDEX_LENGTH
FROM information_schema.PARTITIONS
WHERE TABLE_SCHEMA = DATABASE()
AND TABLE_NAME = 'stock_history_data'
ORDER BY PARTITION_ORDINAL_POSITION;

-- 查看表的创建语句
SHOW CREATE TABLE `stock_history_data`;
```

### 方法3: 检查分区是否生效

如果表使用了分区，查询 `information_schema.PARTITIONS` 应该返回 100 条记录（每个分区一条）。

如果没有返回任何记录，说明表可能是普通表（没有分区）。

## 性能优化建议

如果表确实使用了分区，但插入仍然很慢，可能的原因和解决方案：

### 1. 分区数量不足

**问题**: 100 个分区可能不足以应对大量数据

**解决方案**: 增加分区数量

```python
# 在创建 HistoryDataManager 时指定更多分区
manager = HistoryDataManager(
    storage=storage,
    partition_count=200  # 增加到 200 个分区
)
```

### 2. 批量插入大小

**问题**: 批量插入的数据量太大或太小

**解决方案**: 优化批量插入的批次大小

- 建议每批插入 1000-5000 条数据
- 避免单条插入（性能最差）
- 避免单次插入超过 10000 条（可能导致锁表时间过长）

### 3. 索引过多

**问题**: 索引过多会影响插入性能

**当前索引**:
- 主键: `(code, date)` - 必需
- 索引: `date` - 用于时间范围查询

**建议**: 如果不需要频繁按日期查询，可以考虑移除 `date` 索引

### 4. 事务提交频率

**问题**: 事务提交过于频繁

**解决方案**: 在批量插入时，确保使用批量提交而不是逐条提交

当前代码已经使用了 `batch_save` 方法，应该已经优化了事务提交。

### 5. 数据库配置

**问题**: MySQL 配置可能不适合大量插入

**建议检查的配置**:

```sql
-- 检查 InnoDB 缓冲池大小
SHOW VARIABLES LIKE 'innodb_buffer_pool_size';

-- 检查日志文件大小
SHOW VARIABLES LIKE 'innodb_log_file_size';

-- 检查刷新日志频率
SHOW VARIABLES LIKE 'innodb_flush_log_at_trx_commit';
```

**优化建议**:
- `innodb_buffer_pool_size`: 建议设置为物理内存的 70-80%
- `innodb_log_file_size`: 建议设置为 256MB 或更大
- `innodb_flush_log_at_trx_commit`: 对于批量插入，可以设置为 2（性能优先）

### 6. 分区键选择

**当前分区键**: `code`（股票代码）

**优点**: 
- 单股票查询时可以直接定位到分区
- 适合按股票代码查询的场景

**缺点**:
- 如果数据分布不均匀（某些股票数据量特别大），可能导致分区不均匀

**建议**: 
- 如果发现分区数据分布不均匀，可以考虑使用 `(code, date)` 作为分区键（需要 MySQL 5.7+）

## 下一步行动

1. **验证分区状态**: 运行 `scripts/check_table_partition.py` 或直接查询数据库
2. **检查数据分布**: 如果使用了分区，检查各分区的数据分布是否均匀
3. **优化配置**: 根据实际情况调整分区数量、批量插入大小等参数
4. **监控性能**: 记录插入性能指标，对比优化前后的效果

## 相关文件

- `src/stock_collector/data/history_data_manager.py` - 表创建和管理逻辑
- `scripts/check_table_partition.py` - 分区检查脚本
- `scripts/collect/collect_kline_from_stock_list.py` - 数据采集脚本

