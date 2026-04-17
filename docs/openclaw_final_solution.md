# OpenClaw 最终解决方案

## ✅ 问题已解决

### 1. 依赖问题 ✅
- **问题**: `Cannot find module 'diff/libesm/index.js'`
- **解决**: 清理 npx 缓存，全局安装 OpenClaw
- **状态**: ✅ 已修复

### 2. 启动命令 ✅
- **错误**: `clawdbot --port 18789` (不支持)
- **正确**: `clawdbot gateway --port 18789`
- **状态**: ✅ 已找到正确命令

## 🚀 正确的启动方式

### 方式 1: 直接启动 Gateway（推荐）

```bash
# 确保 Ollama 运行
ollama serve

# 启动 OpenClaw Gateway（端口 18789）
clawdbot gateway --port 18789
```

### 方式 2: 使用启动脚本

```bash
cd /Users/cy/myProject/python/stock-collector
./scripts/start_openclaw_correct.sh
```

### 方式 3: 首次使用需要初始化

如果首次使用，可能需要先运行：

```bash
# 初始化配置
clawdbot setup

# 或运行健康检查
clawdbot doctor

# 然后启动 Gateway
clawdbot gateway --port 18789
```

## 📝 重要命令说明

根据帮助信息，OpenClaw 的主要命令：

1. **`clawdbot setup`** - 初始化配置
2. **`clawdbot gateway --port 18789`** - 启动 Gateway（WebSocket 服务）
3. **`clawdbot doctor`** - 健康检查和快速修复
4. **`clawdbot dashboard`** - 打开控制 UI

## 🔍 检查服务状态

```bash
# 检查端口
lsof -i :18789

# 检查进程
ps aux | grep "clawdbot gateway"

# 测试连接
curl http://127.0.0.1:18789
```

## ⚠️ 注意事项

1. **Gateway 是 WebSocket 服务**，不是 HTTP 服务器
2. **可能需要先运行 `clawdbot setup`** 进行初始化
3. **访问方式**: Gateway 主要用于 WebSocket 连接，可能需要通过 dashboard 访问

## 🎯 访问 OpenClaw

启动 Gateway 后：

1. **使用 Dashboard**:
   ```bash
   clawdbot dashboard
   ```

2. **或访问 Web UI**（如果 Gateway 提供 HTTP 接口）:
   - http://127.0.0.1:18789
   - http://localhost:18789

## 📚 相关文档

- OpenClaw 官方文档: https://docs.clawd.bot/cli
- 项目启动脚本: `scripts/start_openclaw_correct.sh`
- 端口配置指南: `docs/openclaw_port_config.md`
