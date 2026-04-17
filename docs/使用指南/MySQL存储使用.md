# MySQL存储使用指南

## 概述

项目现在支持将采集的数据存储到MySQL数据库中。MySQL存储提供了更好的性能、并发性和数据管理能力。

## 配置MySQL

### 1. 配置文件设置

在 `config/settings.yaml` 中配置MySQL连接信息：

```yaml
default:
  mysql:
    host: "localhost"
    port: 3306
    user: "root"
    password: "your_password"  # 设置您的MySQL密码
    database: "stock_db"  # 数据库名称
    charset: "utf8mb4"
    autocommit: true
    pool_size: 5
    max_overflow: 10
    pool_recycle: 3600
```

### 2. 环境变量设置（可选）

也可以通过环境变量覆盖配置：

```bash
export STOCK_COLLECTOR__MYSQL__HOST="localhost"
export STOCK_COLLECTOR__MYSQL__PORT="3306"
export STOCK_COLLECTOR__MYSQL__USER="root"
export STOCK_COLLECTOR__MYSQL__PASSWORD="your_password"
export STOCK_COLLECTOR__MYSQL__DATABASE="stock_db"
```

### 3. 创建数据库

在MySQL中创建数据库：

```sql
CREATE DATABASE IF NOT EXISTS stock_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

## 使用MySQL存储

### 方式1: 在配置中指定存储类型

在 `config/settings.yaml` 中设置：

```yaml
mairui_api:
  storage_type: "mysql"  # 使用MySQL存储
  auto_save: true
```

### 方式2: 代码中指定存储类型

```python
from stock_collector.providers.mairuiapi import MairuiApiManager

# 使用MySQL存储
with MairuiApiManager(
    licence="YOUR_LICENCE",
    storage_type="mysql",  # 指定使用MySQL
    auto_save=True,
) as manager:
    results = manager.collect_all()
```

### 方式3: 直接创建MySQL存储实例

```python
from stock_collector.core import create_storage

# 创建MySQL存储
storage = create_storage(storage_type="mysql")

# 保存数据
data = {
    "ii": "000001.SZ",
    "ei": "SZ",
    "name": "平安银行",
    "od": "1991-04-03",
    "pc": 10.5
}
storage.save("stock_instrument", data)

# 批量保存
data_list = [
    {"ii": "000001.SZ", "ei": "SZ", "name": "平安银行"},
    {"ii": "600519.SH", "ei": "SH", "name": "贵州茅台"},
]
storage.batch_save("stock_instrument", data_list)

# 查询数据
stocks = storage.query("stock_instrument", conditions={"ei": "SZ"})
print(f"查询到 {len(stocks)} 条数据")
```

## 数据表结构

MySQL存储会自动创建以下表：

### 1. stock_instrument - 股票基础信息

```sql
CREATE TABLE stock_instrument (
    ii VARCHAR(20) PRIMARY KEY,
    ei VARCHAR(10),
    name VARCHAR(200),
    od DATE,
    pc DECIMAL(20, 4),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_ei (ei),
    INDEX idx_updated_at (updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### 2. stock_list - 股票列表

```sql
CREATE TABLE stock_list (
    id INT AUTO_INCREMENT PRIMARY KEY,
    ii VARCHAR(20),
    ei VARCHAR(10),
    name VARCHAR(200),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ii (ii),
    INDEX idx_ei (ei)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### 3. trading_calendar - 交易日历

```sql
CREATE TABLE trading_calendar (
    id INT AUTO_INCREMENT PRIMARY KEY,
    trade_date DATE UNIQUE,
    is_trading_day TINYINT(1),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_trade_date (trade_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### 4. industry - 行业分类

```sql
CREATE TABLE industry (
    id INT AUTO_INCREMENT PRIMARY KEY,
    industry_code VARCHAR(20),
    industry_name VARCHAR(200),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_industry_code (industry_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### 5. concept - 概念分类

```sql
CREATE TABLE concept (
    id INT AUTO_INCREMENT PRIMARY KEY,
    concept_code VARCHAR(20),
    concept_name VARCHAR(200),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_concept_code (concept_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### 6. api_calls - API调用记录

```sql
CREATE TABLE api_calls (
    id INT AUTO_INCREMENT PRIMARY KEY,
    provider VARCHAR(50),
    endpoint VARCHAR(200),
    status_code INT,
    success TINYINT(1),
    data_count INT DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_provider (provider),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

## 特性

### 1. 自动表创建

首次使用时，MySQL存储会自动创建所有必要的表。

### 2. 数据去重

使用 `ON DUPLICATE KEY UPDATE` 实现数据的自动更新，避免重复数据。

### 3. 索引优化

所有表都创建了必要的索引，提高查询性能。

### 4. 字符集支持

使用 `utf8mb4` 字符集，支持完整的Unicode字符（包括emoji）。

### 5. 时间戳管理

自动管理 `created_at` 和 `updated_at` 时间戳。

## 切换存储类型

可以在不同存储类型之间切换：

```python
# SQLite存储
storage = create_storage(storage_type="sqlite")

# MySQL存储
storage = create_storage(storage_type="mysql")

# JSON存储
storage = create_storage(storage_type="json")
```

## 故障排查

### 1. 连接失败

**错误**: `pymysql.err.OperationalError: (2003, "Can't connect to MySQL server")`

**解决方案**:
- 检查MySQL服务是否运行
- 检查主机地址和端口是否正确
- 检查防火墙设置

### 2. 认证失败

**错误**: `pymysql.err.OperationalError: (1045, "Access denied")`

**解决方案**:
- 检查用户名和密码是否正确
- 确认用户有访问数据库的权限

### 3. 数据库不存在

**错误**: `pymysql.err.OperationalError: (1049, "Unknown database")`

**解决方案**:
- 先创建数据库：`CREATE DATABASE stock_db;`
- 或修改配置中的数据库名称

### 4. 表不存在

**错误**: `pymysql.err.ProgrammingError: (1146, "Table doesn't exist")`

**解决方案**:
- MySQL存储会自动创建表，如果失败，检查用户是否有CREATE权限
- 手动执行表创建SQL（见上面的表结构）

## 性能优化建议

1. **连接池**: 配置合适的 `pool_size` 和 `max_overflow`
2. **索引**: 已自动创建必要的索引
3. **批量操作**: 使用 `batch_save` 而不是多次 `save`
4. **事务**: 对于大量数据，考虑使用事务批量提交

## 示例代码

完整的使用示例：

```python
#!/usr/bin/env python3
"""MySQL存储示例."""

from stock_collector.providers.mairuiapi import MairuiApiManager
from stock_collector.core import create_storage
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)

def main():
    # 创建MySQL存储
    storage = create_storage(storage_type="mysql")
    
    # 使用麦蕊API管理器
    with MairuiApiManager(
        licence="YOUR_LICENCE",
        storage_type="mysql",
        auto_save=True,
    ) as manager:
        # 执行所有接口采集
        results = manager.collect_all()
        logger.info(f"采集完成: {len(results)} 个任务")
    
    # 查询数据
    stocks = storage.query("stock_instrument", conditions={"ei": "SZ"})
    logger.info(f"查询到 {len(stocks)} 条深圳股票数据")
    
    # 查看API调用记录
    api_calls = storage.query("api_calls")
    logger.info(f"API调用记录: {len(api_calls)} 条")

if __name__ == "__main__":
    main()
```

