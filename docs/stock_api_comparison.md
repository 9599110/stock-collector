# 股票数据 API 对比

## 📊 两个版本的对比

### 版本 1: stock_data_api.py（原版）

**特点**:
- ✅ 单一数据源（MySQL）
- ✅ 简单直接
- ✅ 性能好（直接查询数据库）

**适用场景**:
- 数据已完整采集到数据库
- 需要高性能查询
- 不需要实时数据

### 版本 2: stock_data_api_fallback.py（多数据源版）

**特点**:
- ✅ 多数据源支持（MySQL + 东方财富）
- ✅ 自动切换机制
- ✅ 高可用性
- ✅ 数据源标识

**适用场景**:
- 需要容灾备份
- 数据库可能不可用
- 需要实时数据作为补充
- 提高服务可用性

## 🔄 切换建议

### 何时使用原版

- MySQL 数据库稳定可靠
- 数据已完整采集
- 追求最佳性能

### 何时使用多数据源版

- 需要高可用性
- MySQL 可能不稳定
- 需要实时数据补充
- 生产环境容灾需求

## 🚀 迁移指南

### 从原版迁移到多数据源版

1. **停止原版服务**:
   ```bash
   pkill -f "stock_data_api.py"
   ```

2. **启动多数据源版**:
   ```bash
   ./scripts/api/start_fallback_api.sh
   ```

3. **验证服务**:
   ```bash
   curl http://localhost:8000/api/health
   ```

4. **更新 OpenClaw 配置**（如果需要）:
   - API 接口完全兼容，无需修改配置

### 回退到原版

如果多数据源版有问题，可以随时回退：

```bash
# 停止多数据源版
pkill -f "stock_data_api_fallback.py"

# 启动原版
python scripts/api/stock_data_api.py
```

## 📝 API 兼容性

两个版本的 API 接口**完全兼容**：

- ✅ 相同的端点路径
- ✅ 相同的请求参数
- ✅ 相同的响应格式（多数据源版增加了 `source` 字段）

**唯一区别**: 多数据源版在响应中增加了 `source` 字段，标识数据来源。

## 🎯 推荐配置

### 开发环境

使用**多数据源版**，便于测试和调试：
```bash
python scripts/api/stock_data_api_fallback.py
```

### 生产环境

根据实际情况选择：

**如果 MySQL 稳定**: 使用**原版**（性能更好）
```bash
python scripts/api/stock_data_api.py
```

**如果需要高可用**: 使用**多数据源版**（容灾能力）
```bash
python scripts/api/stock_data_api_fallback.py
```

## 📚 相关文档

- [多数据源备用方案指南](./stock_api_fallback_guide.md)
- [原始 API 集成方案](./openclaw_mysql_integration.md)
- [API 使用文档](../scripts/api/README.md)
