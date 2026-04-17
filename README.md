# Stock Collector

Stock Collector is a modular Python project for gathering stock information from multiple websites while supporting rotation through proxy IPs. The scaffolding ships with:

- An asynchronous HTTP stack built on `httpx` with retry & timeout policies.
- Pluggable provider interfaces so you can add new stock websites quickly.
- Proxy management hooks for static lists, HTTP APIs, or on-the-fly generation.
- Configuration-first design using Pydantic models + `.env` overrides.
- Ready-to-use CLI entry points and pytest harness.

## 环境要求

- **Python 版本**: Python 3.10 或更高版本
- 检查 Python 版本: `python3 --version`

## 快速开始

```bash
# 获取代码
git clone git@github.com:9599110/stock-collector.git
cd stock-collector

# 创建虚拟环境（推荐）
python3.10 -m venv .venv
# 或
python3 -m venv .venv

# 激活虚拟环境
source .venv/bin/activate  # Linux/Mac
# 或（Windows PowerShell）
.venv\\Scripts\\Activate.ps1

# 安装项目（可编辑模式）
pip install -e .
```

## Quick Usage

```bash
python -m stock_collector.cli run --provider example --symbol 600519
```

The default example provider returns mocked data to demonstrate the flow. Replace it with real implementations incrementally.

## Adding New Providers

1. Create a class in `src/stock_collector/providers` that extends `BaseProvider`.
2. Implement `build_request` and `parse_response`.
3. Register it in `ProviderRegistry` inside `src/stock_collector/providers/__init__.py`.

## Proxy Support

- Configure default proxy pool inside `config/settings.yaml`.
- Inject dynamic proxy fetchers by implementing `ProxySource` classes in `src/stock_collector/core/proxy.py`.
- Use CLI flags (`--proxy-source rotating`) to pick one at runtime.

## Testing

```bash
pytest
```

Pytest uses `tests/test_collector.py` to assert that the collector wires providers and proxy rotation correctly.

## 文档

详细文档请查看 [docs/](docs/) 目录：

- **使用指南**: [docs/usage/](docs/usage/) - 包含HTTP客户端、Provider、日志系统等使用指南
- **分析文档**: [docs/analysis/](docs/analysis/) - 包含各模块的功能分析
- **优化文档**: [docs/optimization/](docs/optimization/) - 包含代码优化和重构相关文档

## 示例脚本

项目提供了示例脚本，位于 `scripts/` 目录：

- `collect_proxies.py` - 代理IP采集脚本
- `collect_stock_data.py` - 股票数据采集脚本

使用示例：

```bash
# 采集代理IP
python scripts/collect_proxies.py

# 采集股票数据
python scripts/collect_stock_data.py
```

## Next Steps

- Replace the placeholder providers with real site integrations.
- Wire persistent storage (e.g., Postgres, ClickHouse, or CSV exports).
- Hook up scheduling (Airflow/Celery/cron) depending on your workload.
