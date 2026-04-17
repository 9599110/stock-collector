# OpenClaw 完整启动指南

## ✅ 已完成的步骤

1. ✅ **修复依赖问题** - 清理缓存，全局安装 OpenClaw
2. ✅ **找到正确命令** - `clawdbot gateway --port 18789`
3. ✅ **设置配置** - `gateway.mode = local`

## 🚀 启动 OpenClaw

### 快速启动（推荐）

```bash
cd /Users/cy/myProject/python/stock-collector
./scripts/init_and_start_openclaw.sh
```

### 手动启动步骤

```bash
# 1. 确保 Ollama 运行
ollama serve

# 2. 设置 Gateway 模式（如果未设置）
clawdbot config set gateway.mode local

# 3. 启动 Gateway
clawdbot gateway --port 18789
```

## 📝 重要说明

### Gateway 模式

OpenClaw Gateway 有两种模式：

1. **local** - 本地模式（推荐用于开发）
   ```bash
   clawdbot config set gateway.mode local
   ```

2. **remote** - 远程模式（需要配置远程服务器）
   ```bash
   clawdbot config set gateway.mode remote
   ```

### 访问方式

Gateway 启动后，可以通过以下方式访问：

1. **Dashboard**（推荐）:
   ```bash
   clawdbot dashboard
   ```

2. **WebSocket 连接**: `ws://127.0.0.1:18789`

3. **HTTP 接口**（如果 Gateway 提供）: `http://127.0.0.1:18789`

## 🔍 检查服务状态

```bash
# 检查端口
lsof -i :18789

# 检查进程
ps aux | grep "clawdbot gateway"

# 健康检查
clawdbot doctor
```

## ⚠️ 常见问题

### 问题 1: Missing config

**错误**: `Missing config. Run 'clawdbot setup'`

**解决**:
```bash
clawdbot config set gateway.mode local
```

### 问题 2: Gateway 启动失败

**解决**:
```bash
# 运行健康检查
clawdbot doctor

# 查看详细日志
tail -f /tmp/openclaw_final.log
```

### 问题 3: 端口被占用

**解决**:
```bash
# 查找占用进程
lsof -i :18789

# 终止进程
kill $(lsof -t -i :18789)

# 或使用其他端口
clawdbot gateway --port 3000
```

## 📚 相关命令

```bash
# 初始化配置
clawdbot setup

# 交互式配置
clawdbot configure

# 健康检查
clawdbot doctor

# 启动 Gateway
clawdbot gateway --port 18789

# 打开 Dashboard
clawdbot dashboard

# 查看配置
clawdbot config get gateway.mode

# 设置配置
clawdbot config set gateway.mode local
```

## 🎯 下一步

1. **启动 Gateway**: `clawdbot gateway --port 18789`
2. **打开 Dashboard**: `clawdbot dashboard`
3. **配置股票分析工具**: 参考 `docs/openclaw_mysql_integration.md`

## 📖 相关文档

- [完整集成方案](./openclaw_mysql_integration.md)
- [端口配置指南](./openclaw_port_config.md)
- [故障排查指南](./openclaw_troubleshooting.md)
