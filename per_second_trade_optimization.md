# per_second_trade.py 优化说明

## 优化概述

根据 `600977.log` 文件的实际数据格式，对 `per_second_trade.py` 进行了全面优化，使其能够正确处理完整的API响应结构。

## 主要优化内容

### 1. 完整的API响应结构处理

**优化前**：
- 只处理 `data.details` 字段
- 忽略返回码和其他元数据

**优化后**：
- 完整处理API响应的所有字段：
  - `rc`: 返回码（0表示成功）
  - `rt`: 响应时间（毫秒）
  - `svr`: 服务器ID
  - `data`: 数据主体
    - `code`: 股票代码
    - `market`: 市场代码
    - `decimal`: 价格小数位数
    - `prePrice`: 前收盘价
    - `details`: 交易明细数组

### 2. 返回数据结构优化

**优化前**：
- 返回类型：`pd.DataFrame`
- 只包含交易明细数据

**优化后**：
- 返回类型：`dict[str, Any]`
- 包含完整的响应信息：
  ```python
  {
      "success": bool,           # 是否成功
      "code": str,               # 股票代码
      "market": int,             # 市场代码
      "decimal": int,            # 价格小数位数
      "pre_price": float,        # 前收盘价
      "data": pd.DataFrame,      # 交易明细数据
      "total_records": int,      # 总记录数
      "rc": int,                # API返回码
      "rt": int,                # API响应时间（毫秒）
      "error": Optional[str],    # 错误信息
  }
  ```

### 3. 字段命名优化

**优化前**：
- 列名使用中文：`时间`, `价格`, `成交`, `未知`, `成交类型`

**优化后**：
- 列名使用英文，更规范：
  - `datetime`: 成交时间
  - `price`: 成交价格
  - `volume`: 成交数量（手）
  - `field3`: 字段3（可能为累计成交量或状态）
  - `trade_type`: 交易类型（1=买入, 2=卖出, 4=其他）

### 4. 错误处理增强

**优化前**：
- 简单的异常捕获
- 返回空DataFrame

**优化后**：
- 返回码检查（rc != 0时返回错误）
- 分层的错误处理：
  - API请求错误
  - 数据解析错误
  - 数据验证错误
- 详细的错误信息记录

### 5. 数据验证和清理

**优化前**：
- 基本的数据类型转换
- 简单的空值处理

**优化后**：
- 完整的数据验证：
  - 检查 `data` 字段是否存在
  - 检查 `details` 数组是否为空
  - 验证每条记录的字段数量（至少5个字段）
- 更严格的数据类型转换
- 删除无效的日期时间行

### 6. 向后兼容性

添加了 `fetch_per_second_trade_dataframe()` 函数，保持与旧代码的兼容性：

```python
def fetch_per_second_trade_dataframe(...) -> pd.DataFrame:
    """向后兼容版本，直接返回DataFrame"""
    result = fetch_per_second_trade(...)
    if result.get("success") and not result.get("data").empty:
        return result["data"]
    return pd.DataFrame()
```

## 使用示例

### 新版本（推荐）

```python
from stock_collector.providers.eastmoney.per_second_trade import fetch_per_second_trade
from stock_collector.core.http_client import HttpClient

client = HttpClient()
result = fetch_per_second_trade(client, "1.600977")

if result["success"]:
    print(f"股票代码: {result['code']}")
    print(f"前收盘价: {result['pre_price']}")
    print(f"总记录数: {result['total_records']}")
    print(f"响应时间: {result['rt']}ms")
    
    df = result["data"]
    print(df.head())
else:
    print(f"错误: {result['error']}")
```

### 旧版本（向后兼容）

```python
from stock_collector.providers.eastmoney.per_second_trade import fetch_per_second_trade_dataframe
from stock_collector.core.http_client import HttpClient

client = HttpClient()
df = fetch_per_second_trade_dataframe(client, "1.600977")
print(df.head())
```

## 数据字段说明

### 交易明细字段

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `datetime` | datetime | 成交时间（包含日期和时间） |
| `price` | float | 成交价格（保留2位小数） |
| `volume` | int | 成交数量（手） |
| `field3` | int | 字段3，范围0-919，可能表示累计成交量或状态标识 |
| `trade_type` | int | 交易类型：1=买入, 2=卖出, 4=其他（集合竞价、收盘等） |

### 响应元数据字段

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `success` | bool | 是否成功 |
| `code` | str | 股票代码（如 "600977"） |
| `market` | int | 市场代码（1=沪市, 0=深市） |
| `decimal` | int | 价格小数位数（通常为2） |
| `pre_price` | float | 前收盘价 |
| `total_records` | int | 总记录数 |
| `rc` | int | API返回码（0表示成功） |
| `rt` | int | API响应时间（毫秒） |
| `error` | Optional[str] | 错误信息（如果有） |

## 改进效果

1. ✅ **数据完整性**：完整提取API返回的所有信息
2. ✅ **错误处理**：更详细的错误信息和状态码检查
3. ✅ **代码规范**：使用英文列名，符合Python命名规范
4. ✅ **向后兼容**：保持与旧代码的兼容性
5. ✅ **可扩展性**：返回结构化的字典，便于后续扩展
6. ✅ **日志记录**：更详细的日志信息，便于调试

## 注意事项

1. **字段3和字段4的含义**：目前字段3和字段4的具体含义尚未完全确认，建议根据实际使用情况进一步分析
2. **时间范围**：数据从集合竞价（09:15）开始到收盘（15:00）结束
3. **数据量**：单只股票一天可能有数千条记录（如600977有4760条）
4. **性能**：大量数据解析可能需要一定时间，建议异步处理

