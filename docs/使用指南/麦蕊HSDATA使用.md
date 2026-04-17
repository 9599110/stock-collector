# 麦蕊API HSData使用指南

## 概述

麦蕊API HSData模块实现了麦蕊智数沪深基础数据API的调用和数据存储功能。
API文档: https://www.mairuiapi.com/hsdata

## 功能特性

- ✅ 支持多个HSData API接口调用
- ✅ 自动数据存储（SQLite/JSON）
- ✅ 批量数据采集
- ✅ API调用记录
- ✅ 错误处理和重试机制

## 快速开始

### 1. 获取Licence

首先需要在麦蕊智数官网注册并获取您的 `licence`。

### 2. 配置Licence

**方式1: 环境变量（推荐）**

```bash
export MAIRUI_LICENCE="LICENCE-66D8-9F96-0C7F0FBCD073"
```

**方式2: 配置文件**

编辑 `config/settings.yaml`:

```yaml
mairui_api:
  licence: "LICENCE-66D8-9F96-0C7F0FBCD073"
  storage_type: "sqlite"
  auto_save: true
```

### 3. 运行采集脚本

```bash
python scripts/collect_hsdata.py
```

## API接口说明

### 1. 股票基础信息

**接口**: `/hsstock/instrument/{股票代码}/{licence}`

**示例**:
```python
from stock_collector.providers import get_provider

provider = get_provider("mairui_hsdata", licence="YOUR_LICENCE")
stock_info = provider.get_stock_instrument("000001.SZ")
print(stock_info)
```

**返回字段**:
- `ei`: 市场代码
- `ii`: 股票代码
- `name`: 股票名称
- `od`: 上市日期
- `pc`: 前收盘价格

### 2. 股票列表

获取所有股票列表。

### 3. 交易日历

获取交易日历信息。

### 4. 行业分类

获取行业分类信息。

### 5. 概念分类

获取概念分类信息。

## 使用示例

### 基本使用

```python
from stock_collector.providers import get_provider
from stock_collector.core import HttpClient

# 创建Provider
provider = get_provider(
    "mairui_hsdata",
    licence="YOUR_LICENCE",
    storage_type="sqlite",
    auto_save=True,
)

# 执行所有任务
results = provider.collect_all()

# 获取指定股票信息
stock_info = provider.get_stock_instrument("000001.SZ")

# 批量获取股票信息
stock_codes = ["000001.SZ", "600519.SH", "000002.SZ"]
batch_results = provider.batch_get_stock_instruments(stock_codes)
```

### 使用存储功能

```python
from stock_collector.core import create_storage

# 创建存储实例
storage = create_storage(storage_type="sqlite")

# 查询股票数据
stocks = storage.query("stock_instrument", conditions={"ei": "SZ"})
print(f"查询到 {len(stocks)} 条深圳股票")

# 查询API调用记录
api_calls = storage.query("api_calls", conditions={"provider": "mairui_hsdata"})
for call in api_calls:
    print(f"{call['endpoint']}: {call['status_code']}")
```

### 自定义存储

```python
from stock_collector.core import JSONStorage

# 使用JSON存储
storage = JSONStorage(data_dir="./data/json")

# 保存数据
data = {"ii": "000001.SZ", "name": "平安银行", "ei": "SZ"}
storage.save("stock_instrument", data)

# 批量保存
data_list = [{"ii": "000001.SZ", ...}, {"ii": "600519.SH", ...}]
storage.batch_save("stock_instrument", data_list)
```

## 数据存储

### SQLite存储

数据存储在 `data/database/stock_data.db`，包含以下表：

- `stock_instrument`: 股票基础信息
- `stock_list`: 股票列表
- `trading_calendar`: 交易日历
- `industry`: 行业分类
- `concept`: 概念分类
- `api_calls`: API调用记录

### JSON存储

数据存储在 `data/json/` 目录，每个表对应一个JSON文件。

## 配置说明

### Provider配置

```python
provider = get_provider(
    "mairui_hsdata",
    licence="YOUR_LICENCE",        # 必需：API许可证
    storage_type="sqlite",         # 存储类型：sqlite/json
    auto_save=True,                # 是否自动保存
    http_client=http_client,       # 可选：HTTP客户端
)
```

### HTTP客户端配置

```python
from stock_collector.core import HttpClient

http_client = HttpClient(
    load_proxies_from_file=True,  # 使用代理
    delay_range=(1.0, 2.0),       # 请求延迟
    max_retries=3,                 # 重试次数
)
```

## 注意事项

1. **Licence必需**: 调用API前必须配置有效的licence
2. **请求频率限制**: 
   - 免费版：1分钟300次
   - 包年版：1分钟3000次
   - 钻石版：1分钟6000次
3. **数据更新频率**: 每日1点更新
4. **股票代码格式**: 使用标准格式，如 `000001.SZ`（深圳）或 `600519.SH`（上海）

## 故障排查

### Licence错误

如果遇到licence相关错误：
1. 检查licence是否正确配置
2. 确认licence是否有效
3. 检查环境变量是否正确设置

### 请求失败

1. 检查网络连接
2. 检查代理配置（如果使用）
3. 查看日志了解详细错误信息
4. 确认请求频率是否超限

### 数据存储失败

1. 检查存储目录权限
2. 确认磁盘空间充足
3. 查看日志了解详细错误信息

## 完整示例

```python
#!/usr/bin/env python3
"""完整的HSData采集示例."""

import os
from stock_collector.providers import get_provider
from stock_collector.core import HttpClient, create_storage

# 配置licence
licence = os.getenv("MAIRUI_LICENCE", "YOUR_LICENCE")

# 创建HTTP客户端
http_client = HttpClient(
    load_proxies_from_file=True,
    delay_range=(1.0, 2.0),
)

# 创建Provider
provider = get_provider(
    "mairui_hsdata",
    http_client=http_client,
    licence=licence,
    storage_type="sqlite",
    auto_save=True,
)

try:
    # 执行所有任务
    results = provider.collect_all()
    
    # 获取指定股票
    stock_info = provider.get_stock_instrument("000001.SZ")
    
    # 查询存储的数据
    storage = create_storage(storage_type="sqlite")
    stocks = storage.query("stock_instrument")
    print(f"已存储 {len(stocks)} 条股票数据")
    
finally:
    provider.close()
    http_client.close()
```

