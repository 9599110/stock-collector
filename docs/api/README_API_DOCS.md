# 东方财富 API 接口文档生成工具

本工具用于分析东方财富股票详情页面，自动捕获数据 API 请求并生成详细的接口说明文档。

## 功能特点

- 🔍 **自动分析页面**：使用 Playwright 自动访问股票详情页面，捕获所有网络请求
- 📊 **智能识别 API**：自动识别数据 API 请求，过滤静态资源
- 📝 **生成详细文档**：自动生成 Markdown 格式的接口说明文档，包含：
  - 接口描述和基本信息
  - 请求参数详细说明
  - 字段映射和说明
  - 请求示例

## 使用方法

### 方法1: 一键生成（推荐）

分析页面并自动生成文档：

```bash
# 使用默认股票代码（002905）
python scripts/generate_api_documentation.py

# 指定股票代码
python scripts/generate_api_documentation.py --code 600519

# 指定输出文件
python scripts/generate_api_documentation.py --code 600519 --output docs/api/eastmoney_api.md

# 使用无头模式（不显示浏览器）
python scripts/generate_api_documentation.py --code 600519 --headless
```

### 方法2: 分步执行

#### 步骤1: 分析页面

```bash
# 分析页面并保存结果
python scripts/analyze_stock_detail_page.py \
    --url https://quote.eastmoney.com/sz002905.html \
    --output logs/analysis_result.json
```

#### 步骤2: 生成文档

```bash
# 从分析结果生成文档
python scripts/generate_api_documentation.py \
    --from-file logs/analysis_result.json \
    --output docs/api/eastmoney_api.md
```

## 参数说明

### generate_api_documentation.py

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--code` | 股票代码 | `002905` |
| `--url` | 要分析的页面 URL | 根据股票代码自动生成 |
| `--output` | 输出文档文件路径 | `docs/api/eastmoney_api_docs_*.md` |
| `--analysis-output` | 分析结果 JSON 文件路径 | `logs/api_analysis_*.json` |
| `--from-file` | 从已有的分析结果文件生成文档 | `None` |
| `--headless` | 使用无头模式 | `False` |
| `--wait-time` | 等待时间（毫秒） | `10000` |
| `--timeout` | 页面加载超时时间（毫秒） | `60000` |

### analyze_stock_detail_page.py

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--url` | 要分析的页面 URL | `https://quote.eastmoney.com/sz002905.html` |
| `--output` | 输出 JSON 文件路径 | `None`（打印到控制台） |
| `--headless` | 使用无头模式 | `False` |
| `--wait-time` | 等待时间（毫秒） | `10000` |
| `--timeout` | 页面加载超时时间（毫秒） | `60000` |

## 输出文件说明

### 分析结果 JSON 文件

包含以下信息：
- `source_url`: 分析的页面 URL
- `analysis_time`: 分析时间
- `summary`: 统计摘要
  - `total_requests`: 总请求数
  - `data_api_count`: 数据 API 数量
  - `js_file_count`: JS 文件数量
  - `domains`: 域名分布
  - `api_paths`: API 路径统计
- `data_apis`: 数据 API 请求详情列表
- `js_files`: JS 文件列表

### 接口文档 Markdown 文件

包含以下内容：
- 接口基本信息（名称、描述、URL）
- 请求参数详细说明（参数名、类型、说明、示例）
- 字段说明（字段映射和描述）
- 请求示例

## 示例

### 示例1: 分析指定股票

```bash
python scripts/generate_api_documentation.py \
    --code 600519 \
    --output docs/api/stock_600519_api.md \
    --headless
```

### 示例2: 从已有分析结果生成文档

```bash
# 假设已有分析结果文件
python scripts/generate_api_documentation.py \
    --from-file logs/api_analysis_20240101_120000.json \
    --output docs/api/eastmoney_api.md
```

## 已知的 API 接口类型

工具可以识别以下类型的 API：

- **行情列表** (`/qt/clist/get`): 获取股票列表数据
- **实时行情** (`/qt/stock/get`): 获取单个股票的实时行情
- **资金流向** (`/qt/ulist.np/get`): 获取资金流向数据
- **K线数据** (`/qt/stock/kline/get`): 获取K线数据
- **分时数据** (`/qt/stock/trend`): 获取分时数据
- **数据中心** (`/datacenter`): 数据中心接口
- **数据接口** (`/api/data`): 通用数据接口

## 字段映射

工具内置了常见的字段映射，例如：

- `f2`: 最新价
- `f3`: 涨跌幅
- `f12`: 代码
- `f14`: 名称
- `f22`: 涨速
- 等等...

更多字段映射请参考生成的文档。

## 注意事项

1. **需要安装 Playwright**：
   ```bash
   pip install playwright
   playwright install chromium
   ```

2. **首次运行建议使用有头模式**（不加 `--headless`），便于观察页面加载过程

3. **分析过程可能需要一些时间**，因为需要等待页面完全加载和网络请求完成

4. **建议使用代理**：如果遇到访问限制，可以在配置文件中设置代理

5. **生成的文档仅供参考**：API 接口可能会变化，建议定期更新文档

## 故障排除

### 问题1: Playwright 未安装

**错误信息**: `ImportError: Playwright 未安装`

**解决方法**:
```bash
pip install playwright
playwright install chromium
```

### 问题2: 页面加载超时

**错误信息**: `TimeoutError`

**解决方法**:
- 增加超时时间：`--timeout 120000`
- 检查网络连接
- 使用代理

### 问题3: 未捕获到 API 请求

**可能原因**:
- 页面加载不完整
- 等待时间太短

**解决方法**:
- 增加等待时间：`--wait-time 20000`
- 使用有头模式观察页面加载过程

## 相关文件

- `src/stock_collector/providers/eastmoney/analyze_stock_detail_page.py`: 页面分析模块
- `src/stock_collector/providers/eastmoney/generate_api_docs.py`: 文档生成模块
- `scripts/analyze_stock_detail_page.py`: 页面分析脚本
- `scripts/generate_api_documentation.py`: 文档生成脚本

## 更新日志

- 2024-01-XX: 初始版本
  - 支持页面分析和 API 捕获
  - 支持自动生成接口文档
  - 支持字段映射和参数说明

