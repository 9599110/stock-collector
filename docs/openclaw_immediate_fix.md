# OpenClaw 立即修复方案

## 🔴 当前状态

- ✅ Ollama 正在运行
- ✅ Node.js/npm 已安装
- ❌ OpenClaw 服务未成功启动（端口 18789 未监听）

## ✅ 立即解决方案

### 方案 1: 前台启动（推荐，可以看到输出）

```bash
cd /Users/cy/myProject/python/stock-collector

# 清理旧进程
pkill -f "clawdbot" 2>/dev/null

# 启动 OpenClaw（前台运行）
npx --yes clawdbot@latest
```

**注意**: 
- 首次运行需要下载包，可能需要几分钟
- 前台运行可以看到启动日志和错误信息
- 默认端口可能是 3000，不是 18789

### 方案 2: 检查默认端口

OpenClaw 可能使用默认端口 3000，尝试访问：

- http://127.0.0.1:3000
- http://localhost:3000

### 方案 3: 查看实际启动参数

```bash
# 查看 clawdbot 的帮助信息
npx --yes clawdbot@latest --help

# 或查看版本信息
npx --yes clawdbot@latest --version
```

## 🔍 诊断步骤

### 1. 检查进程

```bash
ps aux | grep clawdbot
```

### 2. 检查所有监听端口

```bash
# 查看 Node.js 相关端口
lsof -i -P | grep node | grep LISTEN
```

### 3. 查看启动日志

如果使用后台启动，查看日志：

```bash
tail -f /tmp/openclaw.log
```

## 📝 重要提示

1. **端口配置**: OpenClaw 可能不支持 `--port` 参数，需要查看实际文档
2. **配置文件**: 端口可能在配置文件中设置，而不是命令行参数
3. **默认端口**: 可能是 3000 而不是 18789

## 🚀 推荐操作

1. **先尝试默认端口**:
   ```bash
   # 启动服务
   npx --yes clawdbot@latest
   
   # 然后访问
   open http://localhost:3000
   ```

2. **如果必须使用 18789**:
   - 查看 OpenClaw 官方文档
   - 检查配置文件位置
   - 或使用反向代理（nginx）转发端口

3. **查看官方文档**:
   - https://docs.clawdbot.com
   - https://github.com/clawdbot/clawdbot

## ⚠️ 如果仍然无法连接

1. 检查防火墙设置
2. 尝试使用 `0.0.0.0` 而不是 `127.0.0.1`
3. 检查是否有错误日志
4. 尝试使用 Docker 方式部署（参考 `docker/docker-compose.openclaw.yml`）
