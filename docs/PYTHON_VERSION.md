# Python 版本配置说明

## 📋 项目 Python 版本

**项目使用 Python 3.10 版本**

## ✅ 当前配置

在 `pyproject.toml` 中已配置：

```toml
requires-python = ">=3.10"
```

这意味着：
- ✅ 最低支持 Python 3.10
- ✅ 支持 Python 3.10, 3.11, 3.12 等更高版本
- ❌ 不支持 Python 3.9 及以下版本

## 🔍 代码兼容性检查

### Python 3.10 特性使用情况

#### ✅ 已使用的特性（Python 3.10 支持）

1. **类型提示**
   - 使用 `from __future__ import annotations` (Python 3.7+)
   - 使用 `typing.Dict`, `typing.List` 等 (Python 3.5+)
   - 代码兼容 Python 3.10

2. **f-string**
   - 所有字符串格式化使用 f-string (Python 3.6+)
   - Python 3.10 完全支持

3. **Path 对象**
   - 使用 `pathlib.Path` (Python 3.4+)
   - Python 3.10 完全支持

4. **Enum**
   - 使用 `enum.Enum` (Python 3.4+)
   - Python 3.10 完全支持

5. **importlib.metadata**
   - 使用 `importlib.metadata` (Python 3.8+)
   - Python 3.10 完全支持

### Python 3.10 新特性（可选使用）

虽然代码未使用，但 Python 3.10 支持以下特性：

1. **结构模式匹配** (match/case)
   ```python
   match status:
       case "success":
           ...
       case "error":
           ...
   ```

2. **更精确的类型提示**
   ```python
   # Python 3.10+ 可以使用内置类型
   def func() -> dict[str, int]:  # 而不是 Dict[str, int]
       ...
   ```

3. **联合类型语法**
   ```python
   def func() -> int | str:  # 而不是 Union[int, str]
       ...
   ```

## 🚀 安装和运行

### 检查 Python 版本

```bash
python3 --version
# 应该显示: Python 3.10.x 或更高版本
```

### 创建虚拟环境

```bash
# 使用 Python 3.10 创建虚拟环境
python3.10 -m venv .venv

# 或者如果 python3 就是 3.10
python3 -m venv .venv

# 激活虚拟环境
source .venv/bin/activate  # Linux/Mac
# 或
.venv\Scripts\activate  # Windows
```

### 安装依赖

```bash
pip install -e .
```

## 📝 依赖库兼容性

所有依赖库都支持 Python 3.10：

- ✅ `httpx>=0.27` - 支持 Python 3.8+
- ✅ `pydantic>=2.7` - 支持 Python 3.8+
- ✅ `tenacity>=9.0` - 支持 Python 3.7+
- ✅ `python-dotenv>=1.0` - 支持 Python 3.5+
- ✅ `typer>=0.12` - 支持 Python 3.7+
- ✅ `pymysql>=1.1.0` - 支持 Python 3.7+
- ✅ `pydantic-settings>=2.0.0` - 支持 Python 3.8+
- ✅ `pyyaml>=6.0` - 支持 Python 3.6+
- ✅ `requests>=2.31.0` - 支持 Python 3.7+

## ⚙️ 开发工具兼容性

- ✅ `pytest>=8.0` - 支持 Python 3.8+
- ✅ `pytest-asyncio>=0.23` - 支持 Python 3.7+
- ✅ `ruff>=0.6` - 支持 Python 3.10+
- ✅ `mypy>=1.10` - 支持 Python 3.8+

## 🔧 如果遇到版本问题

### 问题：Python 版本不匹配

**错误信息**:
```
ERROR: This package requires Python >=3.10
```

**解决方案**:
1. 升级 Python 到 3.10 或更高版本
2. 使用 pyenv 管理多个 Python 版本：
   ```bash
   pyenv install 3.10.12
   pyenv local 3.10.12
   ```

### 问题：依赖库不兼容

**解决方案**:
1. 确保使用 Python 3.10
2. 更新 pip: `pip install --upgrade pip`
3. 重新安装依赖: `pip install -e .`

## 📊 Python 版本对比

| 特性 | Python 3.9 | Python 3.10 | Python 3.11 |
|------|------------|-------------|-------------|
| 项目支持 | ❌ | ✅ | ✅ |
| 性能 | 良好 | 优秀 | 更优秀 |
| 类型提示 | 基础 | 增强 | 增强 |
| 结构模式匹配 | ❌ | ✅ | ✅ |
| 错误信息 | 一般 | 更好 | 最好 |

## ✅ 总结

- ✅ 项目已配置为 Python 3.10
- ✅ 所有代码兼容 Python 3.10
- ✅ 所有依赖库支持 Python 3.10
- ✅ 开发工具支持 Python 3.10

项目完全支持 Python 3.10，可以正常使用！

