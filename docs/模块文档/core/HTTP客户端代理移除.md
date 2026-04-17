# HttpClient 代理IP移除机制说明

## 功能概述

当代理IP不可用时，HttpClient 会自动检测并移除不可用的代理，避免重复使用无效的代理IP。

## 主要改进

### 1. 失败代理记录

- 新增 `_failed_proxies` 集合，记录已失败的代理IP
- 当代理IP失败时，会被自动标记为失败并从可用列表中移除

### 2. 智能代理选择

- `_get_proxy()` 方法会自动跳过已失败的代理
- 优先使用可用的代理IP
- 如果所有代理都失败，会清空失败记录并重新尝试

### 3. 自动移除机制

当检测到以下代理相关错误时，会自动移除代理：

- `Remote end closed connection without response` - 远端关闭连接
- `Connection reset by peer` - 连接被重置
- `EOF occurred in violation of protocol` - 协议错误
- `ProxyError` - 代理错误
- `Cannot connect to proxy` - 无法连接到代理
- `Connection refused` - 连接被拒绝
- `timeout` / `timed out` - 连接超时
- `Name or service not known` - DNS解析失败
- `nodename nor servname provided` - 代理地址无法解析

### 4. 代理轮换优化

- `_rotate_proxy()` 方法会跳过已失败的代理
- 只轮换到可用的代理IP
- 提供详细的日志信息，显示可用代理数和失败代理数

## 新增方法

### `_remove_failed_proxy(proxy_url: str)`

移除失败的代理IP。

**参数**:
- `proxy_url`: 失败的代理URL

**行为**:
- 将代理添加到失败列表
- 从代理列表中移除
- 调整当前索引，避免越界
- 记录警告日志

### `get_failed_proxies() -> List[str]`

获取已失败的代理IP列表。

**返回**:
- 已失败的代理IP列表

### `reset_failed_proxies() -> None`

重置失败代理记录。

**行为**:
- 清空失败代理集合
- 所有之前失败的代理重新变为可用
- 记录信息日志

### `get_available_proxies() -> List[str]`

获取当前可用的代理IP列表（排除失败的）。

**返回**:
- 可用的代理IP列表

### `clear_proxies()` 方法改进

现在也会清空失败代理记录。

## 使用示例

### 基本使用

```python
from stock_collector.core.http_client import HttpClient

# 创建客户端，包含多个代理
client = HttpClient(
    proxies=["192.168.1.1:8080", "192.168.1.2:8080", "192.168.1.3:8080"],
    load_proxies_from_file=True
)

try:
    response = client.get("https://example.com")
    print(response.text)
except Exception as e:
    # 如果某个代理失败，会自动移除并重试
    print(f"请求失败: {e}")

# 查看可用代理
available = client.get_available_proxies()
print(f"可用代理: {available}")

# 查看失败代理
failed = client.get_failed_proxies()
print(f"失败代理: {failed}")

# 重置失败代理（重新启用）
client.reset_failed_proxies()
```

### 监控代理状态

```python
client = HttpClient(load_proxies_from_file=True)

# 执行多次请求
for i in range(10):
    try:
        response = client.get("https://example.com")
        print(f"请求 {i+1} 成功")
    except Exception as e:
        print(f"请求 {i+1} 失败: {e}")
    
    # 查看代理状态
    available = client.get_available_proxies()
    failed = client.get_failed_proxies()
    print(f"可用: {len(available)}, 失败: {len(failed)}")
```

## 工作流程

1. **请求发送**: 使用当前代理发送请求
2. **错误检测**: 如果请求失败，检查错误类型
3. **代理移除**: 如果是代理相关错误，移除当前代理
4. **自动重试**: 如果有其他可用代理，自动重试一次
5. **代理轮换**: 如果还有其他错误，轮换到下一个可用代理
6. **状态更新**: 更新可用代理和失败代理列表

## 错误处理逻辑

### 代理错误（自动移除）

当检测到代理相关错误时：
1. 立即移除当前代理
2. 如果还有其他可用代理，自动重试一次
3. 记录警告日志

### 其他错误（仅轮换）

对于非代理相关的错误（如404、500等）：
1. 不移除代理（可能只是暂时性问题）
2. 轮换到下一个代理
3. 记录错误日志

### 连接超时

当检测到连接超时时：
- 视为代理问题，移除当前代理
- 自动重试一次

## 日志信息

HttpClient 会记录以下信息：

- **代理移除**: `移除不可用代理IP: {proxy_url}，剩余可用代理数: {count}`
- **代理轮换**: `轮换代理IP: {proxy_url} (可用: {available_count}, 已失败: {failed_count})`
- **代理错误**: `请求失败（疑似代理问题），移除当前代理并重试`
- **所有代理失败**: `所有代理IP都已标记为不可用，清空失败列表并重新尝试`

## 注意事项

1. **自动重试**: 移除代理后会自动重试一次，避免因单个代理失败而立即返回错误

2. **失败记录清理**: 如果所有代理都失败，会自动清空失败记录，给代理重新尝试的机会

3. **索引管理**: 移除代理时会自动调整当前索引，确保不会越界

4. **性能考虑**: 
   - 失败代理会被立即移除，不会重复尝试
   - 避免浪费时间在无效代理上

5. **手动重置**: 如果希望重新尝试失败的代理，可以调用 `reset_failed_proxies()` 方法

## 向后兼容性

- 所有改动都是向后兼容的
- 现有代码无需修改即可享受新功能
- 新增的方法都是可选的，不影响现有功能

## 测试建议

建议在以下场景测试：

1. **单个代理失败**: 验证是否正确移除
2. **多个代理失败**: 验证是否继续使用可用代理
3. **所有代理失败**: 验证是否清空失败记录并重新尝试
4. **非代理错误**: 验证是否只轮换不移除
5. **连接超时**: 验证是否视为代理问题并移除

