# OpenClaw 与 MySQL 股票数据集成方案

## 📋 可行性分析

**结论：完全可行！** OpenClaw 可以通过以下方式访问本地 MySQL 中的股票数据进行股票分析：

1. ✅ **API 网关方案**（推荐）：创建 REST API 服务，OpenClaw 通过 HTTP 请求访问数据
2. ✅ **自定义工具方案**：为 OpenClaw 创建数据库访问工具/函数
3. ✅ **数据导出方案**：定期导出数据为 JSON/CSV，OpenClaw 读取文件

## 🎯 推荐方案：API 网关

### 优势
- ✅ 实时访问最新数据
- ✅ 安全性好（不直接暴露数据库）
- ✅ 支持缓存和限流
- ✅ 易于扩展和维护
- ✅ OpenClaw 原生支持 HTTP 请求

### 架构设计

```
OpenClaw (AI助手)
    ↓ HTTP API
Stock Data API Server (FastAPI/Flask)
    ↓ 数据库连接
MySQL (stock_db)
    ├── market_overview (市场概览)
    ├── stock_history_data (历史数据)
    └── stock_code (股票代码)
```

## 🚀 实现方案

### 方案一：REST API 服务（推荐）

创建一个轻量级的 FastAPI 服务，提供股票数据查询接口。

#### 1. 安装依赖

```bash
pip install fastapi uvicorn pymysql pandas
```

#### 2. 创建 API 服务

参考 `scripts/api/stock_data_api.py`（已创建）

#### 3. 启动服务

```bash
python scripts/api/stock_data_api.py
```

#### 4. 配置 OpenClaw

在 OpenClaw 配置中添加 API 端点：

```yaml
tools:
  - name: stock_data_api
    type: http
    base_url: http://localhost:8000
    endpoints:
      - /api/stocks/overview
      - /api/stocks/history
      - /api/stocks/analyze
```

### 方案二：自定义 Python 工具

为 OpenClaw 创建自定义工具，直接访问数据库。

#### 1. 创建数据库访问工具

参考 `scripts/tools/openclaw_stock_tool.py`（已创建）

#### 2. 在 OpenClaw 中注册工具

```python
from openclaw_stock_tool import StockDataTool

tool = StockDataTool()
openclaw.register_tool(tool)
```

## 📊 支持的查询类型

### 1. 市场概览查询
- 查询所有股票的市场概览数据
- 按市盈率、涨跌幅等条件筛选
- 获取最新交易日数据

### 2. 历史数据查询
- 查询指定股票的历史K线数据
- 按日期范围查询
- 计算技术指标（MA、MACD等）

### 3. 股票分析
- 技术分析（趋势、支撑位、阻力位）
- 基本面分析（市盈率、市净率等）
- 资金流向分析
- 交易信号识别

## 🔧 使用示例

### 示例 1：查询低市盈率股票

```python
# OpenClaw 中调用
GET /api/stocks/overview?pe_max=20&order_by=pe&limit=10
```

### 示例 2：分析股票趋势

```python
# OpenClaw 中调用
POST /api/stocks/analyze
{
  "code": "600519",
  "analysis_type": "trend",
  "period": 30
}
```

### 示例 3：查询股票历史数据

```python
# OpenClaw 中调用
GET /api/stocks/history?code=600519&start_date=2024-01-01&end_date=2024-12-31
```

## 📝 数据表结构

### market_overview 表
- `code`: 股票代码
- `name`: 股票名称
- `pe`: 市盈率
- `pe9`: 市盈率TTM
- `pb`: 市净率
- `change_pct`: 涨跌幅
- `volume`: 成交量
- `amount`: 成交额
- `update_time`: 更新时间

### stock_history_data 表
- `code`: 股票代码
- `date`: 交易日期
- `open`: 开盘价
- `high`: 最高价
- `low`: 最低价
- `close`: 收盘价
- `volume`: 成交量
- `amount`: 成交额

## 🎨 OpenClaw 对话示例

**用户**: "帮我找出市盈率低于20且最近30天涨幅超过10%的股票"

**OpenClaw**: 
1. 调用 `/api/stocks/overview?pe_max=20` 获取低市盈率股票
2. 调用 `/api/stocks/history` 获取最近30天数据
3. 计算涨幅并筛选
4. 返回符合条件的股票列表

**用户**: "分析一下600519这只股票的趋势"

**OpenClaw**:
1. 调用 `/api/stocks/analyze?code=600519&analysis_type=trend`
2. 分析K线数据、技术指标
3. 生成趋势分析报告

## ⚠️ 注意事项

1. **数据库连接**：确保 MySQL 服务运行正常
2. **性能优化**：大数据量查询时使用分页和索引
3. **安全性**：API 服务应添加认证和限流
4. **数据更新**：确保数据及时更新，建议使用定时任务

## 🔄 后续优化

1. 添加缓存层（Redis）提升查询性能
2. 实现实时数据推送（WebSocket）
3. 添加更多技术分析指标
4. 支持多维度数据可视化
5. 集成机器学习模型进行预测

