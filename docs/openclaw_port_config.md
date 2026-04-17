# OpenClaw 端口配置指南

## 🔍 发现的问题

OpenClaw (clawdbot) **不支持 `--port` 命令行参数**

错误信息：
```
error: unknown option '--port'
```

## ✅ 解决方案

### 方案 1: 使用默认端口（推荐）

OpenClaw 默认使用端口 **3000**，直接启动：

```bash
clawdbot
```

然后访问：
- http://localhost:3000
- http://127.0.0.1:3000

### 方案 2: 使用环境变量

某些版本可能支持环境变量配置：

```bash
# 设置端口环境变量
export PORT=18789
clawdbot
```

### 方案 3: 使用配置文件

创建配置文件 `~/.openclaw/config.yaml`：

```yaml
server:
  port: 18789
  host: 0.0.0.0
```

然后启动：
```bash
clawdbot
```

### 方案 4: 使用反向代理（如果需要特定端口）

如果必须使用端口 18789，可以使用 nginx 或类似工具进行端口转发。

## 🚀 快速启动（使用默认端口）

```bash
# 确保 Ollama 运行
ollama serve

# 启动 OpenClaw（默认端口 3000）
clawdbot
```

## 📝 检查实际端口

启动后，检查实际监听的端口：

```bash
# 查看所有 Node.js 监听端口
lsof -i -P | grep node | grep LISTEN

# 或查看特定进程
ps aux | grep clawdbot
lsof -p $(pgrep -f clawdbot | head -1) | grep LISTEN
```

## ⚠️ 重要提示

1. **默认端口是 3000**，不是 18789
2. **不支持 `--port` 参数**，需要通过配置文件或环境变量设置
3. **首次启动可能需要时间**，等待服务完全启动

## 🔧 如果必须使用 18789 端口

### 使用 nginx 反向代理

创建 nginx 配置：

```nginx
server {
    listen 18789;
    location / {
        proxy_pass http://localhost:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### 使用 socat 端口转发

```bash
socat TCP-LISTEN:18789,fork TCP:localhost:3000
```
