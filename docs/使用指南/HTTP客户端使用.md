# HTTP客户端使用指南

## 概述

`HttpClient` 是一个功能完善的HTTP请求客户端类，专门针对防采集网站进行了优化，支持代理IP轮换、随机请求头、Cookies管理和智能重试等功能。

## 主要特性

- ✅ **代理IP支持**：支持单个或多个代理IP，自动轮换
- ✅ **随机User-Agent**：从预定义的User-Agent列表中随机选择
- ✅ **Cookies管理**：自动管理Cookies，支持会话保持
- ✅ **防采集优化**：
  - 随机请求延迟
  - 智能重试机制
  - 自动检测并处理防采集限制
  - 验证页面检测
- ✅ **请求统计**：记录请求成功率和统计信息
- ✅ **上下文管理**：支持 `with` 语句

## 基本使用

### 1. 简单请求

```python
from stock_collector.core import HttpClient

# 创建客户端
client = HttpClient()

# 发送GET请求
response = client.get("https://example.com")
print(response.text)

# 发送POST请求
response = client.post(
    "https://example.com/api",
    json={"key": "value"}
)
```

### 2. 使用代理IP

```python
from stock_collector.core import HttpClient

# 使用单个代理
client = HttpClient(proxy="192.168.1.1:8080")

# 使用多个代理（自动轮换）
client = HttpClient(proxies=[
    "192.168.1.1:8080",
    "192.168.1.2:8080",
    "192.168.1.3:8080"
])

# 从文件加载代理IP（当日文件）
client = HttpClient(load_proxies_from_file=True)

# 动态添加代理
client.add_proxies(["192.168.1.4:8080", "192.168.1.5:8080"])

# 设置单个代理
client.set_proxy("192.168.1.6:8080")

# 清空代理列表
client.clear_proxies()
```

### 3. 自定义配置

```python
from stock_collector.core import HttpClient

client = HttpClient(
    # 代理配置
    proxy="192.168.1.1:8080",
    load_proxies_from_file=True,
    
    # 请求头配置
    use_random_ua=True,  # 使用随机User-Agent
    
    # 延迟配置（秒）
    delay_range=(1.0, 3.0),  # 每次请求前随机延迟1-3秒
    
    # 超时配置
    timeout=10.0,  # 请求超时时间
    
    # 重试配置
    max_retries=3,  # 最大重试次数
    retry_backoff_factor=0.3,  # 重试退避因子
    
    # Cookies配置
    enable_cookies=True,  # 启用Cookies管理
    
    # SSL配置
    verify_ssl=True,  # 验证SSL证书
)
```

### 4. Cookies管理

```python
from stock_collector.core import HttpClient

client = HttpClient(enable_cookies=True)

# 设置Cookies
client.set_cookies({
    "session_id": "abc123",
    "token": "xyz789"
})

# 获取Cookies
cookies = client.get_cookies()
print(cookies)

# 清空Cookies
client.clear_cookies()
```

### 5. 自定义请求头

```python
from stock_collector.core import HttpClient

client = HttpClient()

# 自定义请求头（会与随机请求头合并）
response = client.get(
    "https://example.com",
    headers={
        "X-Custom-Header": "value",
        "Authorization": "Bearer token"
    }
)
```

### 6. 禁用代理

```python
from stock_collector.core import HttpClient

client = HttpClient(proxy="192.168.1.1:8080")

# 单次请求不使用代理
response = client.get("https://example.com", use_proxy=False)
```

### 7. 使用上下文管理器

```python
from stock_collector.core import HttpClient

# 自动关闭会话
with HttpClient(proxy="192.168.1.1:8080") as client:
    response = client.get("https://example.com")
    print(response.text)
```

### 8. 请求统计

```python
from stock_collector.core import HttpClient

client = HttpClient()

# 发送多个请求
for url in ["https://example.com", "https://example.org"]:
    try:
        client.get(url)
    except Exception as e:
        print(f"请求失败: {e}")

# 获取统计信息
stats = client.get_stats()
print(f"总请求数: {stats['total_requests']}")
print(f"成功数: {stats['success_count']}")
print(f"失败数: {stats['fail_count']}")
print(f"成功率: {stats['success_rate']:.2f}%")

# 重置统计
client.reset_stats()
```

### 9. 便捷函数

```python
from stock_collector.core import create_http_client

# 快速创建客户端
client = create_http_client(
    proxy="192.168.1.1:8080",
    delay_range=(2.0, 5.0)
)

response = client.get("https://example.com")
```

## 防采集优化说明

### 自动检测和处理

`HttpClient` 会自动检测以下情况并采取相应措施：

1. **HTTP状态码检测**：
   - `403 Forbidden`：检测到访问限制，自动轮换代理
   - `429 Too Many Requests`：请求频率过高，自动轮换代理并增加延迟
   - `503 Service Unavailable`：服务不可用，自动轮换代理

2. **验证页面检测**：
   - 自动检测重定向到验证页面（包含 `captcha`、`verify`、`challenge`、`block` 等关键词）
   - 检测到验证页面时自动轮换代理并增加延迟

3. **请求失败处理**：
   - 请求失败时自动轮换代理
   - 支持自动重试（可配置重试次数和退避策略）

### 延迟策略

- 每次请求前随机延迟（可配置范围）
- 检测到防采集限制时额外延迟 3-6 秒
- 检测到验证页面时额外延迟 2-5 秒

## 高级用法

### 批量请求

```python
from stock_collector.core import HttpClient

client = HttpClient(
    proxies=["192.168.1.1:8080", "192.168.1.2:8080"],
    delay_range=(1.0, 2.0)
)

urls = [
    "https://example.com/page1",
    "https://example.com/page2",
    "https://example.com/page3",
]

results = []
for url in urls:
    try:
        response = client.get(url)
        results.append(response.text)
    except Exception as e:
        print(f"请求失败: {url}, 错误: {e}")

print(f"成功获取 {len(results)} 个页面")
```

### 结合代理IP文件

```python
from stock_collector.core import HttpClient
from stock_collector.utils.proxies_list import collect_and_verify_proxies

# 1. 收集并验证代理IP（保存到文件）
collect_and_verify_proxies()

# 2. 使用文件中的代理IP
client = HttpClient(load_proxies_from_file=True)

# 3. 发送请求
response = client.get("https://example.com")
```

## 注意事项

1. **代理IP格式**：
   - 支持格式：`ip:port` 或 `http://ip:port`
   - 自动规范化处理

2. **请求延迟**：
   - 建议根据目标网站的访问频率限制设置合理的延迟范围
   - 过于频繁的请求可能导致IP被封

3. **Cookies管理**：
   - 启用Cookies后，会话会自动保持
   - 某些网站需要Cookies才能正常访问

4. **SSL验证**：
   - 默认验证SSL证书
   - 如果遇到证书问题，可以设置 `verify_ssl=False`（不推荐）

5. **资源清理**：
   - 使用完毕后建议调用 `client.close()` 或使用上下文管理器
   - 长时间运行的程序应定期重置统计信息

## 配置说明

HTTP客户端的默认配置可以通过 `config/settings.yaml` 文件进行设置：

```yaml
default:
  request:
    timeout: 10.0  # 请求超时时间（秒）
    retries: 3     # 最大重试次数
```

也可以通过环境变量覆盖：

```bash
export STOCK_COLLECTOR__REQUEST__TIMEOUT=15.0
export STOCK_COLLECTOR__REQUEST__RETRIES=5
```

## 错误处理

```python
from stock_collector.core import HttpClient
import requests

client = HttpClient()

try:
    response = client.get("https://example.com")
    response.raise_for_status()  # 检查HTTP状态码
except requests.RequestException as e:
    print(f"请求异常: {e}")
except requests.HTTPError as e:
    print(f"HTTP错误: {e}")
except Exception as e:
    print(f"其他错误: {e}")
```

## 性能优化建议

1. **代理IP池**：维护足够大的代理IP池，避免频繁使用同一代理
2. **延迟设置**：根据目标网站调整延迟范围，平衡速度和稳定性
3. **并发控制**：避免同时发起过多请求，建议使用线程池或异步请求
4. **会话复用**：对于同一网站的多次请求，复用同一个 `HttpClient` 实例

