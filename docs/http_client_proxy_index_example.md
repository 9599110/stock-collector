# HttpClient 指定代理索引使用示例

## 功能说明

`HttpClient` 现在支持通过 `proxy_index` 参数为不同的请求指定使用不同的代理IP，同时保持原有的自动轮换功能。

## 使用方法

### 1. 基本用法（原有功能，保持不变）

```python
from stock_collector.core.http_client import HttpClient

# 创建客户端，配置多个代理
client = HttpClient(proxies=[
    "http://proxy1.example.com:8080",
    "http://proxy2.example.com:8080",
    "http://proxy3.example.com:8080"
])

# 使用默认代理（自动轮换）
response1 = client.get("https://api.example.com/data1")
response2 = client.get("https://api.example.com/data2")
# 这两个请求会根据失败情况自动轮换代理
```

### 2. 指定代理索引（新功能）

```python
from stock_collector.core.http_client import HttpClient

# 创建客户端，配置多个代理
client = HttpClient(proxies=[
    "http://proxy1.example.com:8080",  # 索引 0
    "http://proxy2.example.com:8080",  # 索引 1
    "http://proxy3.example.com:8080"   # 索引 2
])

# 为不同请求指定不同的代理
response1 = client.get("https://api.example.com/data1", proxy_index=0)  # 使用代理1
response2 = client.get("https://api.example.com/data2", proxy_index=1)  # 使用代理2
response3 = client.get("https://api.example.com/data3", proxy_index=2)  # 使用代理3
```

### 3. 混合使用

```python
from stock_collector.core.http_client import HttpClient

client = HttpClient(proxies=[
    "http://proxy1.example.com:8080",
    "http://proxy2.example.com:8080",
    "http://proxy3.example.com:8080"
])

# 部分请求指定代理，部分使用自动轮换
response1 = client.get("https://api.example.com/data1", proxy_index=0)  # 指定代理
response2 = client.get("https://api.example.com/data2")  # 自动轮换
response3 = client.get("https://api.example.com/data3", proxy_index=1)  # 指定代理
response4 = client.get("https://api.example.com/data4")  # 自动轮换
```

### 4. 批量请求，每个使用不同代理

```python
from stock_collector.core.http_client import HttpClient

client = HttpClient(proxies=[
    "http://proxy1.example.com:8080",
    "http://proxy2.example.com:8080",
    "http://proxy3.example.com:8080"
])

urls = [
    "https://api.example.com/data1",
    "https://api.example.com/data2",
    "https://api.example.com/data3"
]

# 为每个URL分配不同的代理
for i, url in enumerate(urls):
    proxy_idx = i % len(client.get_available_proxies())  # 循环使用代理
    response = client.get(url, proxy_index=proxy_idx)
    print(f"URL: {url}, 使用代理索引: {proxy_idx}")
```

### 5. POST 请求指定代理

```python
from stock_collector.core.http_client import HttpClient

client = HttpClient(proxies=[
    "http://proxy1.example.com:8080",
    "http://proxy2.example.com:8080"
])

# POST 请求也可以指定代理索引
response = client.post(
    "https://api.example.com/submit",
    json={"data": "example"},
    proxy_index=0  # 使用第一个代理
)
```

## 参数说明

### `proxy_index` 参数

- **类型**: `Optional[int]`
- **默认值**: `None`
- **说明**: 
  - 如果为 `None`，使用原有的自动轮换逻辑（当前代理或失败后自动轮换）
  - 如果指定了索引（从0开始），则使用该索引对应的代理IP
  - 如果索引无效（超出范围），会记录警告并返回 `None`

### 错误处理

当使用指定代理索引时：
- 如果代理失败，错误日志会记录实际使用的代理IP
- 如果指定了 `proxy_index`，重试时会继续使用相同的代理索引
- 如果未指定 `proxy_index`，失败后会按照原有逻辑移除失败代理并轮换

## 注意事项

1. **索引范围**: 代理索引从 0 开始，最大值为 `len(proxies_list) - 1`
2. **代理可用性**: 使用 `get_available_proxies()` 可以获取当前可用的代理列表
3. **失败代理**: 如果某个代理被标记为失败，它会被从列表中移除，索引会相应调整
4. **向后兼容**: 不指定 `proxy_index` 时，行为与原有实现完全一致

## 获取可用代理信息

```python
from stock_collector.core.http_client import HttpClient

client = HttpClient(proxies=[
    "http://proxy1.example.com:8080",
    "http://proxy2.example.com:8080",
    "http://proxy3.example.com:8080"
])

# 获取可用代理列表
available_proxies = client.get_available_proxies()
print(f"可用代理数量: {len(available_proxies)}")
for i, proxy in enumerate(available_proxies):
    print(f"索引 {i}: {proxy}")

# 获取失败的代理列表
failed_proxies = client.get_failed_proxies()
print(f"失败代理数量: {len(failed_proxies)}")
```

