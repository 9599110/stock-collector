# OpenClaw 股票分析快速开始指南

## ✅ 可行性确认

**完全可行！** OpenClaw 可以通过 API 访问本地 MySQL 中的股票数据进行股票分析。

## 🚀 快速部署步骤

### 步骤 1: 启动股票数据 API 服务

```bash
# 安装依赖
pip install fastapi uvicorn

# 启动 API 服务
python scripts/api/stock_data_api.py
```

服务将在 `http://localhost:8000` 启动。

### 步骤 2: 测试 API 服务

```bash
# 运行测试脚本
python scripts/api/test_api.py
```

或手动测试：

```bash
# 健康检查
curl http://localhost:8000/api/health

# 查询低市盈率股票
curl "http://localhost:8000/api/stocks/overview?pe_max=20&limit=5"

# 查询股票历史数据
curl "http://localhost:8000/api/stocks/history?code=600519&limit=10"

# 分析股票趋势
curl -X POST "http://localhost:8000/api/stocks/analyze" \
  -H "Content-Type: application/json" \
  -d '{"code": "600519", "analysis_type": "trend", "period": 30}'
```

### 步骤 3: 配置 OpenClaw

在 OpenClaw 配置文件中添加股票数据 API 工具：

```yaml
tools:
  - name: stock_data_api
    type: http
    base_url: http://localhost:8000
    description: "股票数据查询和分析 API"
    endpoints:
      overview: "/api/stocks/overview"
      history: "/api/stocks/history"
      analyze: "/api/stocks/analyze"
```

### 步骤 4: 开始使用

在 OpenClaw 中，你可以这样提问：

**示例 1: 查询低市盈率股票**
```
用户: "帮我找出市盈率低于20的股票，按市盈率从低到高排序"
OpenClaw: 调用 /api/stocks/overview?pe_max=20&order_by=pe&limit=10
```

**示例 2: 分析股票趋势**
```
用户: "分析一下600519这只股票最近30天的趋势"
OpenClaw: 调用 /api/stocks/analyze，返回趋势分析结果
```

**示例 3: 查询股票历史数据**
```
用户: "查询600519最近一个月的K线数据"
OpenClaw: 调用 /api/stocks/history?code=600519&limit=30
```

## 📊 支持的查询类型

### 1. 市场概览查询
- ✅ 按股票代码查询
- ✅ 按市盈率范围筛选
- ✅ 按涨跌幅范围筛选
- ✅ 支持排序（市盈率、涨跌幅等）
- ✅ 支持分页

### 2. 历史数据查询
- ✅ 按股票代码查询
- ✅ 按日期范围查询
- ✅ 获取K线数据（开高低收）
- ✅ 获取成交量和成交额

### 3. 股票分析
- ✅ 趋势分析（涨跌趋势、移动平均线）
- ✅ 技术分析（价格区间、成交量）
- ✅ 基本面分析（市盈率、市净率）

## 🔧 配置说明

### MySQL 数据库配置

确保 `config/settings.yaml` 中的 MySQL 配置正确：

```yaml
mysql:
  host: "localhost"
  port: 3306
  user: "root"
  password: "your_password"
  database: "stock_db"
  charset: "utf8mb4"
```

### API 服务配置

默认配置：
- 主机: `0.0.0.0`（监听所有网络接口）
- 端口: `8000`
- CORS: 允许所有来源（生产环境应限制）

## 📝 使用示例

### Python 调用示例

```python
import requests

# 查询低市盈率股票
response = requests.get(
    "http://localhost:8000/api/stocks/overview",
    params={"pe_max": 20, "order_by": "pe", "limit": 10}
)
stocks = response.json()

# 分析股票趋势
response = requests.post(
    "http://localhost:8000/api/stocks/analyze",
    json={"code": "600519", "analysis_type": "trend", "period": 30}
)
analysis = response.json()
```

### OpenClaw 对话示例

**用户**: "找出市盈率在10-20之间，且最近涨幅超过5%的股票"

**OpenClaw 处理流程**:
1. 调用 `/api/stocks/overview?pe_min=10&pe_max=20&change_pct_min=5`
2. 分析返回结果
3. 生成自然语言回复

**用户**: "分析600519的30天趋势，并给出投资建议"

**OpenClaw 处理流程**:
1. 调用 `/api/stocks/analyze?code=600519&analysis_type=trend&period=30`
2. 分析趋势数据
3. 结合AI知识生成投资建议

## ⚠️ 注意事项

1. **数据库连接**: 确保 MySQL 服务正在运行
2. **数据更新**: 确保股票数据及时更新（使用定时任务）
3. **性能优化**: 大数据量查询时使用分页
4. **安全性**: 生产环境建议添加认证和限流
5. **API 文档**: 访问 http://localhost:8000/docs 查看完整 API 文档

## 🔄 后续优化建议

1. ✅ 添加 Redis 缓存提升查询性能
2. ✅ 实现 WebSocket 实时数据推送
3. ✅ 添加更多技术分析指标（MACD、RSI等）
4. ✅ 支持批量查询和分析
5. ✅ 添加数据可视化接口
6. ✅ 集成机器学习模型进行预测

## 📚 相关文档

- [完整集成方案](./openclaw_mysql_integration.md)
- [API 使用文档](../scripts/api/README.md)
- [OpenClaw 部署指南](./openclaw_deployment.md)

