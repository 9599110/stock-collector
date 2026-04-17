# 项目结构说明

## 目录结构

```
stock-collector/
├── config/                 # 配置文件目录
│   └── settings.yaml      # 项目配置文件
│
├── data/                  # 数据目录
│   └── proxies/           # 代理IP数据目录
│       ├── .gitkeep       # Git占位文件
│       └── *.txt          # 代理IP文件（按日期命名）
│
├── docs/                   # 文档目录
│   ├── analysis/          # 分析文档
│   ├── optimization/      # 优化文档
│   ├── usage/             # 使用指南
│   ├── PROJECT_STRUCTURE.md  # 项目结构说明（本文件）
│   ├── PYTHON_VERSION.md  # Python版本说明
│   └── README.md          # 文档说明
│
├── docker/                 # Docker相关文件
│
├── logs/                   # 日志文件目录（.gitignore）
│   └── *.log              # 日志文件
│
├── scripts/                # 脚本目录
│   ├── collect_proxies.py      # 代理IP采集脚本
│   └── collect_stock_data.py   # 股票数据采集脚本
│
├── src/                    # 源代码目录
│   └── stock_collector/    # 主包
│       ├── __init__.py    # 包初始化文件
│       ├── config.py      # 配置管理
│       ├── constants.py   # 全局常量
│       ├── core/          # 核心模块
│       │   ├── __init__.py
│       │   └── http_client.py  # HTTP客户端
│       ├── providers/     # 采集Provider模块
│       │   ├── __init__.py     # Provider注册表
│       │   ├── base.py         # Provider基类
│       │   ├── mairuiapi.py    # 麦蕊API Provider
│       │   └── eastmoney.py    # 东方财富Provider
│       └── utils/         # 工具模块
│           ├── Logger.py       # 日志工具
│           └── proxies_list.py # 代理IP工具
│
├── tests/                  # 测试目录
│   ├── __init__.py
│   ├── test_providers.py  # Provider测试
│   └── test_http_client.py # HTTP客户端测试
│
├── .gitignore             # Git忽略文件
├── pyproject.toml         # 项目配置文件
└── README.md              # 项目说明文档
```

## 目录说明

### config/
存放项目配置文件，使用YAML格式，支持环境变量覆盖。

### data/
存放项目运行时产生的数据文件，如代理IP列表等。

### docs/
存放项目文档，包括：
- `analysis/`: 代码分析文档
- `optimization/`: 优化相关文档
- `usage/`: 使用指南文档

### scripts/
存放可执行的脚本文件，用于快速执行常见任务。

### src/stock_collector/
主源代码包，包含：
- `core/`: 核心功能模块（HTTP客户端等）
- `providers/`: 数据采集Provider模块
- `utils/`: 工具模块（日志、代理管理等）

### tests/
存放测试用例，使用pytest框架。

## 文件命名规范

- Python文件使用小写字母和下划线：`http_client.py`
- 类名使用大驼峰：`HttpClient`
- 函数和变量使用小写字母和下划线：`get_provider`
- 常量使用大写字母和下划线：`DEFAULT_USER_AGENTS`

## Git忽略规则

以下文件和目录会被Git忽略：
- `__pycache__/` - Python缓存目录
- `*.pyc`, `*.pyo` - Python编译文件
- `.venv/`, `venv/` - 虚拟环境
- `build/`, `dist/` - 构建目录
- `*.egg-info/` - 包信息目录
- `.pytest_cache/` - 测试缓存
- `logs/` - 日志文件目录
- `data/proxies/*.txt` - 代理IP数据文件（但保留目录）

## 依赖管理

项目使用 `pyproject.toml` 管理依赖，主要依赖包括：
- `requests` - HTTP请求库
- `httpx` - 异步HTTP客户端
- `pydantic` - 数据验证
- `pydantic-settings` - 配置管理
- `pyyaml` - YAML文件解析

## 运行环境

- Python 3.10+
- 推荐使用conda或venv创建虚拟环境
- 安装依赖：`pip install -e .`

## 使用示例

### 运行代理IP采集
```bash
python scripts/collect_proxies.py
```

### 运行股票数据采集
```bash
python scripts/collect_stock_data.py
```

### 运行测试
```bash
pytest tests/
```

