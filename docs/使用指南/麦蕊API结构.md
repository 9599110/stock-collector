# 麦蕊API接口文件结构说明

## 目录结构

```
src/stock_collector/providers/mairuiapi/
├── __init__.py              # 模块导出
├── base.py                  # 基础Provider类
├── instrument.py            # 股票基础信息接口
├── stock_list.py            # 股票列表接口
├── trading_calendar.py      # 交易日历接口
├── industry.py              # 行业分类接口
├── concept.py               # 概念分类接口
└── manager.py               # 统一管理器
```

## 接口文件说明

### 1. base.py - 基础Provider类

提供通用的API调用和数据存储功能，所有接口Provider都继承此类。

**主要功能：**
- 统一的HTTP请求构建
- 统一的响应解析
- 统一的数据存储逻辑
- API调用记录

### 2. instrument.py - 股票基础信息接口

**接口**: `/hsstock/instrument/{股票代码}/{licence}`

**功能：**
- 获取指定股票的基础信息
- 批量获取多个股票的基础信息
- 自动保存到 `stock_instrument` 表

**使用示例：**
```python
from stock_collector.providers.mairuiapi import InstrumentProvider

provider = InstrumentProvider(licence="YOUR_LICENCE")

# 获取单个股票信息
stock_info = provider.get_stock_instrument("000001.SZ")

# 批量获取
stock_codes = ["000001.SZ", "600519.SH"]
results = provider.batch_get_stock_instruments(stock_codes)

# 执行所有任务
results = provider.collect_all()
```

### 3. stock_list.py - 股票列表接口

**接口**: `/hsstock/list/{licence}`

**功能：**
- 获取所有股票列表
- 自动保存到 `stock_list` 表

**使用示例：**
```python
from stock_collector.providers.mairuiapi import StockListProvider

provider = StockListProvider(licence="YOUR_LICENCE")
results = provider.collect_all()
```

### 4. trading_calendar.py - 交易日历接口

**接口**: `/hsstock/trading_calendar/{licence}`

**功能：**
- 获取交易日历信息
- 自动保存到 `trading_calendar` 表

**使用示例：**
```python
from stock_collector.providers.mairuiapi import TradingCalendarProvider

provider = TradingCalendarProvider(licence="YOUR_LICENCE")
results = provider.collect_all()
```

### 5. industry.py - 行业分类接口

**接口**: `/hsstock/industry/{licence}`

**功能：**
- 获取行业分类信息
- 自动保存到 `industry` 表

**使用示例：**
```python
from stock_collector.providers.mairuiapi import IndustryProvider

provider = IndustryProvider(licence="YOUR_LICENCE")
results = provider.collect_all()
```

### 6. concept.py - 概念分类接口

**接口**: `/hsstock/concept/{licence}`

**功能：**
- 获取概念分类信息
- 自动保存到 `concept` 表

**使用示例：**
```python
from stock_collector.providers.mairuiapi import ConceptProvider

provider = ConceptProvider(licence="YOUR_LICENCE")
results = provider.collect_all()
```

### 7. manager.py - 统一管理器

**功能：**
- 统一管理所有接口Provider
- 一键执行所有接口的采集任务
- 简化资源管理

**使用示例：**
```python
from stock_collector.providers.mairuiapi import MairuiApiManager

# 使用上下文管理器
with MairuiApiManager(licence="YOUR_LICENCE") as manager:
    # 执行所有接口的采集任务
    results = manager.collect_all()
    
    # 访问单个Provider
    stock_info = manager.instrument.get_stock_instrument("000001.SZ")
```

## 使用方式

### 方式1: 使用统一管理器（推荐）

```python
from stock_collector.providers.mairuiapi import MairuiApiManager

with MairuiApiManager(
    licence="YOUR_LICENCE",
    storage_type="sqlite",
    auto_save=True,
) as manager:
    # 执行所有接口采集
    results = manager.collect_all()
```

### 方式2: 使用单个接口Provider

```python
from stock_collector.providers.mairuiapi import InstrumentProvider

provider = InstrumentProvider(
    licence="YOUR_LICENCE",
    storage_type="sqlite",
    auto_save=True,
)

# 获取股票信息
stock_info = provider.get_stock_instrument("000001.SZ")

# 执行所有任务
results = provider.collect_all()

provider.close()
```

### 方式3: 使用多个接口Provider

```python
from stock_collector.providers.mairuiapi import (
    InstrumentProvider,
    StockListProvider,
    TradingCalendarProvider,
)

providers = [
    InstrumentProvider(licence="YOUR_LICENCE"),
    StockListProvider(licence="YOUR_LICENCE"),
    TradingCalendarProvider(licence="YOUR_LICENCE"),
]

for provider in providers:
    results = provider.collect_all()
    provider.close()
```

## 数据存储

所有接口采集的数据都会自动保存到配置的存储中：

- **SQLite**: `data/database/stock_data.db`
- **JSON**: `data/json/`

### 存储表结构

- `stock_instrument` - 股票基础信息
- `stock_list` - 股票列表
- `trading_calendar` - 交易日历
- `industry` - 行业分类
- `concept` - 概念分类
- `api_calls` - API调用记录

## 优势

1. **模块化设计**: 每个接口独立文件，易于维护和扩展
2. **统一接口**: 所有接口Provider继承自同一个基类
3. **灵活使用**: 可以单独使用某个接口，也可以统一管理
4. **自动存储**: 支持自动保存数据，无需手动处理
5. **易于扩展**: 添加新接口只需创建新文件并继承基类

## 添加新接口

要添加新的API接口，只需：

1. 在 `mairuiapi/` 目录下创建新文件
2. 继承 `MairuiBaseProvider`
3. 实现 `get_tasks()` 和 `_save_data()` 方法
4. 在 `__init__.py` 中导出

示例：

```python
# mairuiapi/new_interface.py
from .base import MairuiBaseProvider

class NewInterfaceProvider(MairuiBaseProvider):
    def __init__(self, **kwargs):
        super().__init__(
            name="mairui_new_interface",
            endpoint="/hsstock/new_interface",
            **kwargs
        )
    
    def get_tasks(self):
        return [{"name": "新接口任务", ...}]
    
    def _save_data(self, task, data, status_code):
        # 自定义保存逻辑
        pass
```

