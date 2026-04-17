# collect_kline_from_stock_list.py 内存泄漏分析

## 问题现象

运行一段时间后处理速度越来越慢，重启后速度恢复。这是典型的内存泄漏或资源未释放问题。

## 发现的问题

### 1. **`processed_codes` 集合不断增长** ⚠️ 最严重

**问题**：
- `processed_codes` 集合随着处理的股票数量增加而不断增长
- 如果处理 5000 只股票，这个集合会包含 5000 个字符串
- 每个字符串大约占用 20-30 字节，总共约 100-150 KB
- 虽然内存占用不算太大，但会影响集合查找性能（O(1) 但哈希表需要维护）

**代码位置**：
```python
# 第 79 行：全局变量
_processed_codes: Set[str] = set()

# 第 412 行：初始化
processed_codes: Set[str] = set()

# 第 593、538、628 行：不断添加
processed_codes.add(stock_code)
_processed_codes = processed_codes  # 更新全局变量
```

**影响**：
- 内存占用持续增长
- 集合查找性能可能下降（虽然 O(1)，但哈希冲突会增加）
- 检查点保存时，需要序列化整个集合

### 2. **`elapsed_times` 列表不断增长** ⚠️ 次要

**问题**：
- `elapsed_times` 列表记录每只股票的耗时
- 如果处理 5000 只股票，这个列表会有 5000 个浮点数
- 每个浮点数占用 8 字节，总共约 40 KB

**代码位置**：
```python
# 第 498 行：初始化
elapsed_times: list[float] = []

# 第 598、623 行：不断添加
elapsed_times.append(stock_elapsed_time)
```

**影响**：
- 内存占用持续增长
- 计算平均耗时时需要遍历整个列表

### 3. **`errors` 列表不断增长** ⚠️ 次要

**问题**：
- `errors` 列表记录所有错误信息
- 如果有很多错误，这个列表会不断增长
- 每个错误信息可能包含股票代码和错误消息，占用较多内存

**代码位置**：
```python
# 第 494 行：初始化
errors: list[str] = []

# 第 619 行：不断添加
errors.append(error_msg)
```

**影响**：
- 内存占用持续增长
- 如果错误很多，可能占用大量内存

### 4. **`stocks` 和 `remaining_stocks` 列表** ⚠️ 中等

**问题**：
- 一次性加载所有股票到内存
- 如果股票数量很大（5000+），会占用大量内存
- `remaining_stocks` 是过滤后的列表，也会占用内存

**代码位置**：
```python
# 第 456 行：一次性加载所有股票
stocks = get_stock_codes_from_list(mysql_db, limit=args.limit)

# 第 462 行：创建过滤后的列表
remaining_stocks = [
    stock for stock in stocks
    if normalize_stock_code(stock["code"]) not in processed_codes
]
```

**影响**：
- 内存占用较大
- 如果股票数量很大，可能占用数百 MB 内存

### 5. **HistoryDataManager 的 `_created_tables` 缓存** ⚠️ 轻微

**问题**：
- `_created_tables` 缓存会记录所有已创建的表名
- 对于单表策略，实际上只需要一个表名
- 但代码中可能会不断添加表名到缓存

**代码位置**：
```python
# src/stock_collector/data/history_data_manager.py:187
self._created_tables: set[str] = set()
```

**影响**：
- 内存占用较小（每个表名约 20-30 字节）
- 但对于单表策略，这个缓存是多余的

### 6. **HttpClient 的 `_failed_proxies` 集合** ⚠️ 轻微

**问题**：
- `_failed_proxies` 集合记录失败的代理IP
- 如果有很多失败的代理，这个集合会不断增长
- 但通常代理数量有限，影响较小

**代码位置**：
```python
# src/stock_collector/core/http_client.py:81
self._failed_proxies: set[str] = set()
```

**影响**：
- 内存占用较小
- 但如果代理很多且都失败，可能占用一些内存

### 7. **数据库查询结果未及时释放** ⚠️ 可能

**问题**：
- `get_stock_codes_from_list` 返回的结果可能很大
- 如果查询结果很大，会占用大量内存
- 需要及时释放查询结果

**代码位置**：
```python
# 第 210 行：查询结果
result = mysql_db.execute(sql, fetch=True)

# 第 216-248 行：处理结果，创建 stocks 列表
stocks = []
for row in result:
    # ... 处理逻辑
```

**影响**：
- 如果查询结果很大，可能占用数百 MB 内存
- 查询结果在函数返回后应该会被垃圾回收，但可能不及时

## 优化方案

### 方案1: 限制 `elapsed_times` 列表大小（推荐，立即实施）

**问题**：`elapsed_times` 列表不断增长，但只需要最近的数据来计算平均耗时

**解决方案**：只保留最近 N 个耗时记录

```python
# 修改第 498 行
MAX_ELAPSED_TIMES = 100  # 只保留最近 100 个耗时记录
elapsed_times: list[float] = []

# 修改第 598、623 行
elapsed_times.append(stock_elapsed_time)
if len(elapsed_times) > MAX_ELAPSED_TIMES:
    elapsed_times.pop(0)  # 移除最旧的记录
```

**预期效果**：
- 内存占用固定（最多 100 个浮点数，约 800 字节）
- 计算平均耗时仍然准确（使用最近的数据）

### 方案2: 限制 `errors` 列表大小（推荐，立即实施）

**问题**：`errors` 列表不断增长，但只需要记录最近的错误

**解决方案**：只保留最近 N 个错误

```python
# 修改第 494 行
MAX_ERRORS = 100  # 只保留最近 100 个错误
errors: list[str] = []

# 修改第 619 行
errors.append(error_msg)
if len(errors) > MAX_ERRORS:
    errors.pop(0)  # 移除最旧的错误
```

**预期效果**：
- 内存占用固定（最多 100 个错误信息）
- 仍然可以查看最近的错误

### 方案3: 优化 `processed_codes` 集合（推荐，需要测试）

**问题**：`processed_codes` 集合不断增长

**解决方案**：
1. **方案3a**: 定期清理已保存到检查点的股票代码（推荐）
   - 每保存一次检查点，就清理一部分已保存的股票代码
   - 但需要保留最近处理的股票代码，避免重复处理

2. **方案3b**: 使用 Bloom Filter（高级方案）
   - 使用布隆过滤器代替集合，内存占用更小
   - 但需要额外的库支持

**方案3a 实现**：
```python
# 修改检查点保存逻辑
# 每保存一次检查点，清理已保存的股票代码（但保留最近 100 个）
if len(processed_codes) % 50 == 0:
    checkpoint_manager.save(processed_codes, end_date)
    # 清理已保存的股票代码，但保留最近 100 个
    if len(processed_codes) > 100:
        # 保留最近处理的 100 个股票代码
        recent_codes = list(processed_codes)[-100:]
        processed_codes.clear()
        processed_codes.update(recent_codes)
        _processed_codes = processed_codes
```

**预期效果**：
- `processed_codes` 集合大小固定（最多 100 个）
- 内存占用固定
- 但需要确保不会重复处理已处理的股票（通过检查点文件）

### 方案4: 使用生成器代替列表（长期优化）

**问题**：`stocks` 和 `remaining_stocks` 列表占用大量内存

**解决方案**：使用生成器，按需加载股票

**注意**：这个方案比较复杂，需要重构代码，可能影响性能。

### 方案5: 定期清理 HistoryDataManager 缓存（轻微优化）

**问题**：`_created_tables` 缓存对于单表策略是多余的

**解决方案**：对于单表策略，不需要维护 `_created_tables` 缓存

**代码位置**：`src/stock_collector/data/history_data_manager.py`

**预期效果**：
- 内存占用减少（但很小）
- 代码更简洁

### 方案6: 定期清理 HttpClient 的失败代理集合（轻微优化）

**问题**：`_failed_proxies` 集合可能不断增长

**解决方案**：定期清理失败的代理集合

**代码位置**：`src/stock_collector/core/http_client.py`

**预期效果**：
- 内存占用减少（但很小）

### 方案7: 强制垃圾回收（不推荐）

**问题**：Python 的垃圾回收可能不及时

**解决方案**：定期调用 `gc.collect()`

**注意**：不推荐，因为：
- Python 的垃圾回收通常是自动的
- 强制垃圾回收可能影响性能
- 应该先解决根本问题（内存泄漏）

## 立即实施的优化（优先级排序）

### 优先级1: 限制 `elapsed_times` 列表大小（立即实施）

只保留最近 100 个耗时记录。

### 优先级2: 限制 `errors` 列表大小（立即实施）

只保留最近 100 个错误。

### 优先级3: 优化 `processed_codes` 集合（需要测试）

定期清理已保存到检查点的股票代码，但保留最近处理的股票代码。

### 优先级4: 优化数据库查询（长期优化）

使用生成器或分批查询，避免一次性加载所有股票。

## 测试建议

1. **内存监控**：
   - 使用 `memory_profiler` 或 `tracemalloc` 监控内存使用
   - 观察内存是否持续增长

2. **性能测试**：
   - 对比优化前后的处理速度
   - 观察长时间运行后的性能变化

3. **功能测试**：
   - 确保优化后功能正常
   - 确保断点续传功能正常

## 相关文件

- `scripts/collect/collect_kline_from_stock_list.py` - 主脚本
- `src/stock_collector/data/history_data_manager.py` - 历史数据管理器
- `src/stock_collector/core/http_client.py` - HTTP 客户端

