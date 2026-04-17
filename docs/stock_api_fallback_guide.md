# 股票数据 API 多数据源备用方案

## 📋 概述

`stock_data_api_fallback.py` 是一个支持多数据源和自动切换的股票数据 API 服务。

### 特性

- ✅ **多数据源支持**: MySQL（主）、东方财富（备用1）、可扩展更多
- ✅ **自动切换**: 主数据源失败时自动切换到备用数据源
- ✅ **数据源标识**: 响应中包含数据来源信息
- ✅ **完全兼容**: API 接口与原有版本完全兼容

## 🏗️ 架构设计

```
OpenClaw / 客户端
    ↓
Stock Data API (Multi-Source)
    ├── MySQLDataSource (主数据源)
    │   └── 本地数据库，速度快，数据完整
    ├── EastMoneyDataSource (备用数据源1)
    │   └── 东方财富 API，实时数据
    └── [可扩展更多数据源]
```

## 🚀 使用方法

### 启动服务

```bash
# 方式1: 直接运行
python scripts/api/stock_data_api_fallback.py

# 方式2: 后台运行
nohup python scripts/api/stock_data_api_fallback.py > /tmp/stock_api_fallback.log 2>&1 &
```

### API 端点

与原有 API 完全兼容：

- `GET /api/stocks/overview` - 获取股票概览
- `GET /api/stocks/history` - 获取历史数据
- `POST /api/stocks/analyze` - 股票分析
- `GET /api/health` - 健康检查（显示各数据源状态）

### 响应格式

响应中包含 `source` 字段，标识数据来源：

```json
{
  "code": "600519",
  "name": "贵州茅台",
  "pe": 25.5,
  "source": "mysql"  // 或 "eastmoney"
}
```

## 🔄 自动切换机制

### 切换逻辑

1. **优先使用 MySQL**: 如果 MySQL 有数据，直接返回
2. **MySQL 失败时**: 自动切换到东方财富 API
3. **所有数据源失败**: 返回 503 错误，包含最后错误信息

### 切换示例

```python
# 请求股票概览
GET /api/stocks/overview?code=600519

# 如果 MySQL 失败，自动尝试东方财富
# 日志会显示：
# [INFO] 尝试从 mysql 获取数据...
# [WARNING] ✗ mysql 获取失败: Connection timeout，尝试下一个数据源
# [INFO] 尝试从 eastmoney 获取数据...
# [INFO] ✓ 从 eastmoney 成功获取 1 条数据
```

## 📊 数据源对比

| 数据源 | 优势 | 劣势 | 适用场景 |
|--------|------|------|----------|
| MySQL | 速度快、数据完整、支持复杂查询 | 需要预先采集数据 | 历史数据查询、批量分析 |
| 东方财富 | 实时数据、无需预先采集 | 可能有频率限制、需要网络 | 实时查询、最新数据 |

## 🔧 配置

### 数据源优先级

在 `DataSourceManager` 中配置数据源顺序：

```python
self.sources: List[DataSource] = [
    MySQLDataSource(),      # 主数据源（优先级最高）
    EastMoneyDataSource(),   # 备用数据源1
    # 可以添加更多备用数据源
]
```

### 启用/禁用数据源

修改 `DataSourceManager.__init__`:

```python
def __init__(self, enable_mysql=True, enable_eastmoney=True):
    self.sources = []
    
    if enable_mysql:
        self.sources.append(MySQLDataSource())
    
    if enable_eastmoney:
        self.sources.append(EastMoneyDataSource())
```

## 📝 扩展新数据源

### 步骤 1: 创建数据源类

```python
class NewDataSource(DataSource):
    """新数据源."""
    
    def __init__(self):
        self.source_name = "newsource"
    
    def get_stock_overview(self, code: Optional[str] = None, **kwargs):
        # 实现获取逻辑
        pass
    
    def get_stock_history(self, code: str, **kwargs):
        # 实现获取逻辑
        pass
```

### 步骤 2: 注册到管理器

```python
# 在 DataSourceManager.__init__ 中添加
self.sources.append(NewDataSource())
```

## 🧪 测试

### 测试自动切换

```bash
# 1. 停止 MySQL 服务（模拟主数据源失败）
sudo service mysql stop

# 2. 请求 API
curl "http://localhost:8000/api/stocks/overview?code=600519"

# 3. 应该自动切换到东方财富并返回数据
```

### 测试健康检查

```bash
curl http://localhost:8000/api/health

# 响应示例：
{
  "status": "healthy",
  "sources": {
    "mysql": "available",
    "eastmoney": "available"
  }
}
```

## ⚠️ 注意事项

1. **数据格式统一**: 所有数据源必须返回统一的数据格式
2. **错误处理**: 数据源失败时应该抛出异常，让管理器切换到下一个
3. **性能考虑**: 备用数据源可能较慢，建议设置超时
4. **频率限制**: 外部 API 可能有频率限制，注意控制请求频率

## 🔍 故障排查

### 问题: 所有数据源都失败

**检查**:
1. MySQL 服务是否运行
2. 网络连接是否正常
3. 查看日志: `tail -f /tmp/stock_api_fallback.log`

### 问题: 东方财富数据源不可用

**原因**: 可能缺少依赖或模块导入失败

**解决**:
```bash
# 检查依赖
pip install pandas

# 检查模块
python -c "from stock_collector.providers.eastmoney.api.today_market_overview import get_market_overview_page"
```

### 问题: 数据格式不一致

**解决**: 确保所有数据源返回的数据格式符合 `StockOverviewResponse` 模型

## 📚 相关文档

- [原始 API 文档](./openclaw_mysql_integration.md)
- [东方财富 API 文档](../src/stock_collector/providers/eastmoney/)
- [API 使用文档](../scripts/api/README.md)

## 🎯 使用建议

1. **生产环境**: 优先使用 MySQL，确保数据完整性和性能
2. **开发测试**: 可以使用东方财富作为快速测试数据源
3. **容灾方案**: 配置多个备用数据源，提高可用性
4. **监控告警**: 监控各数据源的成功率，及时发现问题
