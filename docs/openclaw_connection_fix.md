# OpenClaw 连接问题解决方案

## 🔴 问题

访问 `http://127.0.0.1:18789/chat?session=agent:main:main` 时出现 `ERR_CONNECTION_REFUSED`

## ✅ 解决方案

### 方法 1: 使用启动脚本（推荐）

```bash
cd /Users/cy/myProject/python/stock-collector

# 前台启动（可以看到输出和错误信息）
./scripts/start_openclaw_direct.sh
```

### 方法 2: 手动启动

#### 步骤 1: 确保 Ollama 运行

```bash
# 检查 Ollama
curl http://localhost:11434/api/tags

# 如果未运行，启动它
ollama serve
```

#### 步骤 2: 启动 OpenClaw

```bash
# 使用 npx（推荐，无需全局安装）
npx --yes clawdbot@latest --port 18789

# 或如果已全局安装
clawdbot --port 18789
```

### 方法 3: 后台启动

```bash
cd /Users/cy/myProject/python/stock-collector

# 后台启动并保存日志
nohup npx --yes clawdbot@latest --port 18789 > /tmp/openclaw.log 2>&1 &

# 查看日志
tail -f /tmp/openclaw.log

# 检查是否启动成功
lsof -i :18789
```

## 🔍 故障排查

### 1. 检查服务是否启动

```bash
# 检查端口
lsof -i :18789

# 检查进程
ps aux | grep clawdbot
```

### 2. 检查日志

```bash
# 查看启动日志
cat /tmp/openclaw.log

# 或如果在前台运行，直接查看终端输出
```

### 3. 测试连接

```bash
# 测试健康检查端点
curl http://127.0.0.1:18789/health

# 测试主页
curl http://127.0.0.1:18789
```

### 4. 常见问题

#### 问题: 端口被占用

```bash
# 查找占用进程
lsof -i :18789

# 终止进程
kill $(lsof -t -i :18789)

# 或使用其他端口
npx --yes clawdbot@latest --port 3000
```

#### 问题: Ollama 连接失败

```bash
# 检查 Ollama
curl http://localhost:11434/api/tags

# 启动 Ollama
ollama serve
```

#### 问题: 模型未找到

```bash
# 查看已安装的模型
ollama list

# 下载模型（如果需要）
ollama pull qwen2.5:7b
```

## 📝 启动后验证

服务启动成功后，应该能够访问：

- ✅ http://127.0.0.1:18789
- ✅ http://127.0.0.1:18789/chat?session=agent:main:main

## 🚀 快速启动命令

```bash
# 一键启动（确保 Ollama 已运行）
cd /Users/cy/myProject/python/stock-collector
./scripts/start_openclaw_direct.sh
```

## ⚠️ 注意事项

1. **Ollama 必须先运行**: OpenClaw 依赖 Ollama 作为 AI 后端
2. **端口不能冲突**: 确保端口 18789 未被其他程序占用
3. **首次启动较慢**: npx 首次运行需要下载包，可能需要几分钟
4. **查看输出**: 前台运行可以看到详细的启动信息和错误
