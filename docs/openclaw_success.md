# ✅ OpenClaw 启动成功！

## 🎉 状态

**OpenClaw Gateway 已成功启动！**

- ✅ Gateway 监听: `ws://127.0.0.1:18789`
- ✅ Canvas 访问: `http://127.0.0.1:18789/__clawdbot__/canvas/`
- ✅ Browser Control: `http://127.0.0.1:18791/`

## 🚀 访问方式

### 方式 1: 使用 Dashboard（推荐）

```bash
clawdbot dashboard
```

这会打开 OpenClaw 的控制界面。

### 方式 2: 访问 Canvas

在浏览器中打开：
```
http://127.0.0.1:18789/__clawdbot__/canvas/
```

### 方式 3: WebSocket 连接

连接到 WebSocket：
```
ws://127.0.0.1:18789
```

## 📝 常用命令

### 启动 Gateway

```bash
# 前台启动（推荐，可以看到日志）
clawdbot gateway --port 18789

# 后台启动
./scripts/start_openclaw_background.sh

# 重启 Gateway
./scripts/restart_openclaw.sh
```

### 停止 Gateway

```bash
# 优雅停止
clawdbot gateway stop

# 强制停止
pkill -f "clawdbot-gateway"
```

### 查看日志

```bash
# 实时日志
tail -f /tmp/openclaw_gateway.log

# 或查看系统日志
tail -f /tmp/clawdbot/clawdbot-*.log
```

### 检查状态

```bash
# 检查端口
lsof -i :18789

# 检查进程
ps aux | grep clawdbot-gateway

# 健康检查
clawdbot doctor
```

## 🔧 管理脚本

项目提供了以下管理脚本：

1. **`scripts/start_openclaw_background.sh`** - 后台启动
2. **`scripts/restart_openclaw.sh`** - 重启 Gateway
3. **`scripts/init_and_start_openclaw.sh`** - 初始化并启动
4. **`scripts/check_openclaw_status.sh`** - 检查状态

## 📊 服务信息

- **Gateway 端口**: 18789
- **Browser Control 端口**: 18791
- **日志目录**: `/tmp/clawdbot/`
- **配置目录**: `~/.clawdbot/`

## 🎯 下一步：集成股票分析

现在 OpenClaw 已启动，可以配置股票分析工具：

1. **启动股票数据 API**:
   ```bash
   python scripts/api/stock_data_api.py
   ```

2. **在 OpenClaw 中配置工具**:
   - 参考 `docs/openclaw_mysql_integration.md`
   - 添加股票数据 API 端点

3. **开始使用**:
   - 在 Dashboard 中提问股票相关问题
   - OpenClaw 会自动调用股票分析 API

## ⚠️ 注意事项

1. **保持 Gateway 运行**: 不要关闭终端（如果前台运行）
2. **Ollama 必须运行**: Gateway 依赖 Ollama 作为 AI 后端
3. **端口冲突**: 如果端口被占用，使用 `restart_openclaw.sh` 脚本

## 🐛 故障排查

如果遇到问题：

1. **查看日志**: `tail -f /tmp/openclaw_gateway.log`
2. **检查端口**: `lsof -i :18789`
3. **重启服务**: `./scripts/restart_openclaw.sh`
4. **运行诊断**: `clawdbot doctor`

## 📚 相关文档

- [完整启动指南](./openclaw_complete_guide.md)
- [股票数据集成](./openclaw_mysql_integration.md)
- [故障排查指南](./openclaw_troubleshooting.md)
