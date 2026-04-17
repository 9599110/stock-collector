# MySQLDB使用指南

## 概述

`MySQLDB` 是一个通用的MySQL数据库操作封装类，提供了连接管理、增删改查等基本功能，支持事务操作和表管理。

## 功能特性

- ✅ 连接管理：自动管理数据库连接
- ✅ CRUD操作：增删改查完整支持
- ✅ 事务支持：支持事务操作
- ✅ 批量操作：支持批量插入
- ✅ Upsert操作：插入或更新
- ✅ 表管理：创建、删除、检查表是否存在
- ✅ 上下文管理：支持 `with` 语句
- ✅ 错误处理：完善的异常处理机制

## 快速开始

### 1. 基本使用

```python
from stock_collector.core import MySQLDB

# 使用默认配置（从config/settings.yaml加载）
db = MySQLDB()

# 或者使用自定义配置
from stock_collector.config import MySQLConfig

custom_config = MySQLConfig(
    host="localhost",
    port=3306,
    user="root",
    password="your_password",
    database="stock_db"
)
db = MySQLDB(mysql_config=custom_config)
```

### 2. 使用上下文管理器

```python
with MySQLDB() as db:
    # 执行数据库操作
    results = db.select("stock_instrument", where={"ei": "SZ"})
```

## CRUD操作

### 插入数据

#### 单条插入

```python
db = MySQLDB()

# 插入单条数据
data = {
    "ii": "000001.SZ",
    "ei": "SZ",
    "name": "平安银行",
    "od": "1991-04-03",
    "pc": 10.5
}
rows = db.insert("stock_instrument", data)
print(f"插入了 {rows} 条数据")
```

#### 批量插入

```python
data_list = [
    {"ii": "000001.SZ", "ei": "SZ", "name": "平安银行"},
    {"ii": "600519.SH", "ei": "SH", "name": "贵州茅台"},
    {"ii": "000002.SZ", "ei": "SZ", "name": "万科A"},
]
rows = db.insert_many("stock_list", data_list)
print(f"批量插入了 {rows} 条数据")
```

#### 忽略重复键

```python
# 如果主键已存在，忽略插入
rows = db.insert("stock_instrument", data, ignore_duplicate=True)
```

### 查询数据

#### 查询多条数据

```python
# 查询所有数据
all_stocks = db.select("stock_instrument")

# 带条件查询
sz_stocks = db.select("stock_instrument", where={"ei": "SZ"})

# 指定列查询
names = db.select("stock_instrument", columns=["ii", "name"], where={"ei": "SZ"})

# 排序和分页
stocks = db.select(
    "stock_instrument",
    where={"ei": "SZ"},
    order_by="pc DESC",
    limit=10,
    offset=0
)
```

#### 查询单条数据

```python
# 查询单条数据
stock = db.select_one("stock_instrument", where={"ii": "000001.SZ"})
if stock:
    print(f"股票名称: {stock['name']}")
```

#### 统计记录数

```python
# 统计总记录数
total = db.count("stock_instrument")

# 带条件统计
sz_count = db.count("stock_instrument", where={"ei": "SZ"})
print(f"深圳股票数量: {sz_count}")
```

### 更新数据

```python
# 更新数据
updated_rows = db.update(
    "stock_instrument",
    data={"name": "平安银行股份有限公司", "pc": 12.5},
    where={"ii": "000001.SZ"}
)
print(f"更新了 {updated_rows} 条数据")
```

### 删除数据

```python
# 删除数据（必须提供WHERE条件）
deleted_rows = db.delete(
    "stock_instrument",
    where={"ii": "000001.SZ"}
)
print(f"删除了 {deleted_rows} 条数据")
```

### Upsert操作

```python
# 如果存在则更新，不存在则插入
data = {
    "ii": "000001.SZ",
    "ei": "SZ",
    "name": "平安银行",
    "od": "1991-04-03",
    "pc": 10.5
}
rows = db.upsert("stock_instrument", data, unique_keys=["ii"])
print(f"Upsert了 {rows} 条数据")
```

## 高级功能

### 执行自定义SQL

```python
# 执行自定义SQL（查询）
sql = "SELECT * FROM stock_instrument WHERE ei = %s AND pc > %s"
results = db.execute(sql, ("SZ", 10.0), fetch=True)

# 执行自定义SQL（更新）
sql = "UPDATE stock_instrument SET pc = %s WHERE ii = %s"
rows = db.execute(sql, (12.5, "000001.SZ"))
```

### 事务操作

```python
# 执行事务操作
operations = [
    ("INSERT INTO stock_instrument (ii, ei, name) VALUES (%s, %s, %s)", ("000001.SZ", "SZ", "平安银行")),
    ("UPDATE stock_instrument SET pc = %s WHERE ii = %s", (10.5, "000001.SZ")),
    ("DELETE FROM stock_list WHERE ii = %s", ("000001.SZ",)),
]

success = db.execute_transaction(operations)
if success:
    print("事务执行成功")
```

### 使用连接上下文管理器

```python
# 直接使用连接对象进行复杂操作
with db.get_connection() as conn:
    cursor = conn.cursor()
    
    # 执行多个操作
    cursor.execute("SELECT * FROM stock_instrument WHERE ei = %s", ("SZ",))
    results = cursor.fetchall()
    
    cursor.execute("UPDATE stock_instrument SET pc = %s WHERE ii = %s", (12.5, "000001.SZ"))
    
    # 自动提交或回滚
```

## 表管理

### 创建表

```python
# 创建表
columns = {
    "id": "INT AUTO_INCREMENT",
    "name": "VARCHAR(100) NOT NULL",
    "email": "VARCHAR(100) UNIQUE",
    "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
}

db.create_table(
    "users",
    columns,
    primary_key="id",
    indexes=["name", "email"],
    engine="InnoDB",
    charset="utf8mb4"
)
```

### 检查表是否存在

```python
if db.table_exists("stock_instrument"):
    print("表存在")
else:
    print("表不存在")
```

### 删除表

```python
# 删除表（如果存在）
db.drop_table("old_table", if_exists=True)
```

## 完整示例

```python
#!/usr/bin/env python3
"""MySQLDB使用示例."""

from stock_collector.core import MySQLDB
from stock_collector.utils.Logger import get_logger

logger = get_logger(__name__)

def main():
    # 创建数据库连接
    with MySQLDB() as db:
        # 1. 创建表
        columns = {
            "id": "INT AUTO_INCREMENT",
            "stock_code": "VARCHAR(20) NOT NULL",
            "stock_name": "VARCHAR(100)",
            "price": "DECIMAL(10, 2)",
            "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
        }
        
        if not db.table_exists("test_stocks"):
            db.create_table("test_stocks", columns, primary_key="id")
            logger.info("表创建成功")
        
        # 2. 插入数据
        data = {
            "stock_code": "000001.SZ",
            "stock_name": "平安银行",
            "price": 10.5
        }
        db.insert("test_stocks", data)
        logger.info("数据插入成功")
        
        # 3. 批量插入
        data_list = [
            {"stock_code": "600519.SH", "stock_name": "贵州茅台", "price": 1800.0},
            {"stock_code": "000002.SZ", "stock_name": "万科A", "price": 20.5},
        ]
        db.insert_many("test_stocks", data_list)
        logger.info("批量插入成功")
        
        # 4. 查询数据
        stocks = db.select("test_stocks", where={"price": 10.5})
        logger.info(f"查询到 {len(stocks)} 条数据")
        
        # 5. 更新数据
        db.update("test_stocks", {"price": 11.0}, {"stock_code": "000001.SZ"})
        logger.info("数据更新成功")
        
        # 6. 统计
        count = db.count("test_stocks")
        logger.info(f"总记录数: {count}")
        
        # 7. Upsert
        db.upsert("test_stocks", {
            "stock_code": "000001.SZ",
            "stock_name": "平安银行股份有限公司",
            "price": 12.0
        }, unique_keys=["stock_code"])
        logger.info("Upsert成功")

if __name__ == "__main__":
    main()
```

## 配置说明

MySQLDB使用项目配置文件 `config/settings.yaml` 中的MySQL配置：

```yaml
mysql:
  host: "localhost"
  port: 3306
  user: "root"
  password: "your_password"
  database: "stock_db"
  charset: "utf8mb4"
  autocommit: true
  pool_size: 5
  max_overflow: 10
  pool_recycle: 3600
```

也可以通过环境变量覆盖：

```bash
export STOCK_COLLECTOR__MYSQL__HOST="localhost"
export STOCK_COLLECTOR__MYSQL__PORT="3306"
export STOCK_COLLECTOR__MYSQL__USER="root"
export STOCK_COLLECTOR__MYSQL__PASSWORD="your_password"
export STOCK_COLLECTOR__MYSQL__DATABASE="stock_db"
```

## 错误处理

所有数据库操作都会抛出 `pymysql.err.Error` 异常，建议使用try-except处理：

```python
from pymysql.err import Error as PyMySQLError

try:
    db = MySQLDB()
    db.insert("stock_instrument", data)
except PyMySQLError as e:
    logger.error(f"数据库操作失败: {e}")
```

## 注意事项

1. **连接管理**: 每次操作都会自动创建和关闭连接，适合轻量级应用
2. **事务**: 使用 `execute_transaction` 或 `get_connection` 上下文管理器来执行事务
3. **SQL注入**: 所有参数都使用参数化查询，防止SQL注入
4. **性能**: 对于高频操作，建议使用批量操作（`insert_many`）
5. **字符集**: 默认使用 `utf8mb4` 字符集，支持完整的Unicode字符

## 与MySQLStorage的区别

- **MySQLDB**: 通用的数据库操作类，提供基础的CRUD功能，适合通用数据库操作
- **MySQLStorage**: 专门为数据采集设计的存储类，自动管理表结构，适合数据采集场景

选择建议：
- 需要通用数据库操作 → 使用 `MySQLDB`
- 需要数据采集存储 → 使用 `MySQLStorage` 或 `create_storage("mysql")`

