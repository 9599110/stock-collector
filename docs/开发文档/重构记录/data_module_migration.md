# 数据解析模块迁移说明

## 概述

将日志文件解析相关的工具函数从 `stock_collector.trading.utils` 迁移到新的 `stock_collector.data` 模块，以更好地组织代码结构。

## 迁移内容

### 新增模块

创建了新的 `src/stock_collector/data/` 模块，包含：

- `log_parser.py`: 日志文件解析工具
  - `parse_log_file()`: 解析股票交易日志文件
  - `split_auction_and_trading_data()`: 拆分集合竞价和交易数据

### 模块结构

```
src/stock_collector/data/
├── __init__.py          # 模块导出
└── log_parser.py        # 日志解析工具
```

## 使用方式

### 旧方式（已废弃）

```python
from stock_collector.trading.utils import (
    parse_log_file,
    split_auction_and_trading_data,
)
```

### 新方式（推荐）

```python
from stock_collector.data import (
    parse_log_file,
    split_auction_and_trading_data,
)
```

## 已更新的文件

以下文件已更新为使用新的导入路径：

1. `scripts/identify_stock_pattern.py`
2. `scripts/analyze_buy_signal.py`
3. `scripts/test_trading_utils.py`
4. `docs/usage/trading_utils.md`

## 模块职责划分

### `stock_collector.data`
- **职责**: 数据解析和格式转换
- **包含**: 日志文件解析、数据拆分、格式转换等
- **特点**: 通用数据解析功能，不依赖特定业务逻辑

### `stock_collector.trading.utils`
- **职责**: 交易分析相关的工具函数
- **包含**: 集合竞价数据提取、交易数据提取、DataFrame准备等
- **特点**: 专注于交易分析场景的工具函数

## 优势

1. **更好的代码组织**: 数据解析功能独立成模块，职责更清晰
2. **更易维护**: 相关功能集中管理，便于后续扩展
3. **更通用**: 数据解析功能可以被其他模块复用，不局限于交易分析
4. **符合单一职责原则**: 每个模块专注于自己的领域

## 兼容性

- ✅ 所有现有脚本已更新
- ✅ 功能完全兼容，API 保持不变
- ✅ 测试通过，功能正常

## 后续计划

`stock_collector.data` 模块可以继续扩展，添加更多数据解析相关的功能，例如：
- 其他格式的日志文件解析
- 数据格式转换工具
- 数据验证工具
- 等等

