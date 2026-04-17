# HTTP客户端日志级别配置说明

## 概述

`HttpClient` 中的日志分为两个级别：
- **INFO 级别**：重要操作（代理加载、设置等）
- **DEBUG 级别**：详细操作（请求发送、代理轮换、会话管理等）

## 默认行为

根据 `config.py` 中的配置：
- **生产环境（PRODUCTION）**：默认日志级别为 **INFO**，会屏蔽 DEBUG 日志
- **开发环境（DEVELOPMENT）**：默认日志级别为 **DEBUG**，会显示所有日志

## 如何控制日志级别

### 方法1: 通过配置文件

编辑 `config/settings.yaml`：

```yaml
log:
  level: INFO  # 设置为 INFO 屏蔽 DEBUG 日志
  # level: DEBUG  # 设置为 DEBUG 显示所有日志
```

### 方法2: 通过环境变量

设置环境变量 `STOCK_COLLECTOR_LOG_LEVEL`：

```bash
export STOCK_COLLECTOR_LOG_LEVEL=INFO  # 屏蔽 DEBUG 日志
# 或
export STOCK_COLLECTOR_LOG_LEVEL=DEBUG  # 显示所有日志
```

### 方法3: 在代码中动态设置

```python
from stock_collector.utils.Logger import get_logger
import logging

# 获取 logger
logger = get_logger(__name__)

# 设置为 INFO 级别（屏蔽 DEBUG）
logger.setLevel(logging.INFO)

# 设置为 DEBUG 级别（显示所有日志）
logger.setLevel(logging.DEBUG)
```

### 方法4: 临时启用 DEBUG 日志

如果需要在运行时临时查看 DEBUG 日志，可以在代码中设置：

```python
from stock_collector.core.http_client import HttpClient
from stock_collector.utils.Logger import get_logger
import logging

# 获取 http_client 模块的 logger
http_client_logger = get_logger('stock_collector.core.http_client')
http_client_logger.setLevel(logging.DEBUG)

# 现在 HttpClient 的 DEBUG 日志会显示
client = HttpClient()
```

## 日志级别说明

### INFO 级别日志（默认显示）
- 从文件加载代理IP
- 设置代理IP
- 添加代理IP
- 清空代理IP列表
- 重置失败代理

### DEBUG 级别日志（默认隐藏）
- HTTP客户端初始化完成
- 轮换代理IP
- 使用代理
- 发送请求
- 请求成功
- 已移除失败代理，开始重试
- 请求失败，已轮换代理
- 设置Cookies
- 已清空Cookies
- 已重置请求统计
- HTTP客户端会话已关闭

## 示例

### 默认情况（INFO 级别）
```python
from stock_collector.core.http_client import HttpClient

client = HttpClient()
# 只会看到 INFO 级别的日志，如：
# INFO: 从当日文件加载了 10 个代理IP
# DEBUG 日志不会显示
```

### 启用 DEBUG 日志
```python
from stock_collector.core.http_client import HttpClient
from stock_collector.utils.Logger import get_logger
import logging

# 临时启用 DEBUG
logger = get_logger('stock_collector.core.http_client')
logger.setLevel(logging.DEBUG)

client = HttpClient()
# 现在会看到所有日志，包括：
# DEBUG: HTTP客户端初始化完成: 代理数=10, ...
# DEBUG: 发送GET请求: https://...
# DEBUG: 请求成功: https://..., 状态码: 200
```

## 注意事项

1. **性能影响**：DEBUG 日志会产生大量输出，可能影响性能
2. **日志文件大小**：DEBUG 日志会显著增加日志文件大小
3. **生产环境**：建议在生产环境使用 INFO 级别
4. **调试时**：需要详细日志时，临时设置为 DEBUG 级别

