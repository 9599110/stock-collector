# 股票数据 API 服务

为 OpenClaw 提供股票数据查询和分析接口。

## 快速开始

### 1. 安装依赖

```bash
pip install fastapi uvicorn
```

### 2. 启动服务

```bash
python scripts/api/stock_data_api.py
```

服务将在 `http://localhost:8000` 启动。

### 3. 访问 API 文档

打开浏览器访问：http://localhost:8000/docs

## API 端点

### 健康检查
```
GET /api/health
```

### 股票概览
```
GET /api/stocks/overview?pe_max=20&order_by=pe&limit=10
```

参数：
- `code`: 股票代码（可选）
- `pe_min`: 最小市盈率（可选）
- `pe_max`: 最大市盈率（可选）
- `change_pct_min`: 最小涨跌幅（可选）
- `change_pct_max`: 最大涨跌幅（可选）
- `order_by`: 排序字段（可选）
- `order_desc`: 是否降序（可选，默认 false）
- `limit`: 返回记录数（可选，默认 100，最大 1000）

### 股票历史数据
```
GET /api/stocks/history?code=600519&start_date=2024-01-01&end_date=2024-12-31&limit=100
```

参数：
- `code`: 股票代码（必需）
- `start_date`: 开始日期 YYYY-MM-DD（可选）
- `end_date`: 结束日期 YYYY-MM-DD（可选）
- `limit`: 返回记录数（可选，默认 100，最大 1000）

### 股票分析
```
POST /api/stocks/analyze
Content-Type: application/json

{
  "code": "600519",
  "analysis_type": "trend",
  "period": 30
}
```

请求体：
- `code`: 股票代码（必需）
- `analysis_type`: 分析类型，可选值：`trend`（趋势）、`technical`（技术）、`fundamental`（基本面）
- `period`: 分析周期（天数，可选，默认 30）

## 使用示例

### 查询低市盈率股票

```bash
curl "http://localhost:8000/api/stocks/overview?pe_max=20&order_by=pe&limit=10"
```

### 查询股票历史数据

```bash
curl "http://localhost:8000/api/stocks/history?code=600519&limit=30"
```

### 分析股票趋势

```bash
curl -X POST "http://localhost:8000/api/stocks/analyze" \
  -H "Content-Type: application/json" \
  -d '{
    "code": "600519",
    "analysis_type": "trend",
    "period": 30
  }'
```

## OpenClaw 集成

在 OpenClaw 配置中添加：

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

## 注意事项

1. 确保 MySQL 数据库服务正在运行
2. 确保数据库配置正确（`config/settings.yaml`）
3. 生产环境建议添加认证和限流
4. 建议使用反向代理（如 Nginx）处理 HTTPS

