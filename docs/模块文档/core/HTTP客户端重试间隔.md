# HTTP客户端重试间隔优化说明

## 概述

`HttpClient` 现在使用 `Interval` 类来管理网络重试间隔，采用递增间隔模式，避免频繁重试导致的问题。

## 重试间隔策略

### 配置

在 `HttpClient` 初始化时创建递增间隔对象：

```python
self._retry_interval = Interval(
    base_interval=2.0,      # 基础间隔2秒
    incremental=True,       # 使用递增模式
    variance=0.5           # 正负0.5倍随机变化
)
```

### 递增模式说明

- **第1次重试**：2秒 × (1 - 0.5) 到 2秒 × (1 + 0.5) = **1秒到3秒**之间随机
- **第2次重试**：4秒 × (1 - 0.5) 到 4秒 × (1 + 0.5) = **2秒到6秒**之间随机
- **第3次重试**：8秒 × (1 - 0.5) 到 8秒 × (1 + 0.5) = **4秒到12秒**之间随机
- **第4次重试**：16秒 × (1 - 0.5) 到 16秒 × (1 + 0.5) = **8秒到24秒**之间随机
- **第n次重试**：2^n秒 × (1 - 0.5) 到 2^n秒 × (1 + 0.5)

## 应用场景

### 1. 代理错误重试

当检测到代理相关错误（如 "Connection reset by peer"）时：

```python
# 移除失败的代理
self._remove_failed_proxy(current_proxy)

# 使用递增间隔延迟后重试
if self.proxies_list:
    retry_delay = self._retry_interval.get()
    logger.debug(f"已移除失败代理，{retry_delay:.2f}秒后开始重试请求一次")
    time.sleep(retry_delay)
    return self.request(...)
```

### 2. 防采集限制（403/429/503）

当检测到防采集限制时：

```python
if response.status_code in [403, 429, 503]:
    self._rotate_proxy()
    # 使用递增间隔延迟
    retry_delay = self._retry_interval.get()
    logger.debug(f"防采集限制延迟: {retry_delay:.2f}秒")
    time.sleep(retry_delay)
```

### 3. 验证页面

当检测到验证页面时：

```python
if "captcha" in response.url.lower() or "verify" in response.url.lower():
    self._rotate_proxy()
    # 使用递增间隔延迟
    retry_delay = self._retry_interval.get()
    logger.debug(f"验证页面延迟: {retry_delay:.2f}秒")
    time.sleep(retry_delay)
```

## 重置机制

调用 `reset_stats()` 方法时，会同时重置重试间隔计数器：

```python
def reset_stats(self) -> None:
    """重置统计信息."""
    self.request_count = 0
    self.success_count = 0
    self.fail_count = 0
    # 重置重试间隔计数器
    self._retry_interval.reset()
    logger.debug("已重置请求统计和重试间隔")
```

## 优势

1. **避免频繁重试**：递增间隔确保重试间隔逐渐增加，避免对服务器造成过大压力
2. **提高成功率**：给服务器更多恢复时间，提高重试成功率
3. **智能退避**：符合指数退避策略，是网络重试的最佳实践
4. **随机化**：每次重试间隔都有随机变化，避免固定模式被识别

## 注意事项

1. **正常请求延迟**：`_random_delay()` 方法仍然使用固定范围的随机延迟，这是正常的请求间隔，不是重试间隔
2. **计数器共享**：所有重试场景共享同一个递增间隔计数器，确保整体重试策略的一致性
3. **重置时机**：建议在成功完成一系列请求后调用 `reset_stats()` 重置计数器

## 示例

```python
from stock_collector.core.http_client import HttpClient

client = HttpClient()

# 第一次请求失败（代理错误）
# 延迟：1-3秒后重试

# 第二次请求失败（防采集限制）
# 延迟：2-6秒后重试

# 第三次请求失败（验证页面）
# 延迟：4-12秒后重试

# 重置统计和重试间隔
client.reset_stats()
# 下次重试将从第1次开始（1-3秒）
```

