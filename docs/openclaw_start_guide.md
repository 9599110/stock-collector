# OpenClaw 启动指南

## 🔴 当前问题

访问 `http://127.0.0.1:18789/chat?session=agent:main:main` 时出现 `ERR_CONNECTION_REFUSED`

**原因**: OpenClaw 服务未启动

## ✅ 解决步骤

### 步骤 1: 等待安装完成

OpenClaw 正在安装中，请等待安装完成。检查安装状态：

```bash
# 检查安装进程
ps aux | grep "npm install"

# 检查是否安装完成
which clawdbot
```

### 步骤 2: 安装完成后启动服务

#### 方式一：使用启动脚本（推荐）

```bash
cd /Users/cy/myProject/python/stock-collector
./scripts/start_openclaw.sh
```

#### 方式二：手动启动

```bash
# 1. 确保 Ollama 运行
ollama serve

# 2. 启动 OpenClaw（使用端口 18789）
clawdbot --port 18789

# 或使用配置文件
clawdbot --config ~/.openclaw/config.yaml
```

### 步骤 3: 验证服务

启动后，访问以下地址：

- **Web UI**: http://127.0.0.1:18789
- **Chat**: http://127.0.0.1:18789/chat?session=agent:main:main

## 🔧 如果安装失败

### 手动安装 OpenClaw

```bash
# 全局安装
npm install -g clawdbot@latest

# 或使用 npx（无需全局安装）
npx clawdbot@latest
```

### 检查 Node.js 版本

```bash
node --version  # 需要 >= 16
npm --version
```

## 📝 配置文件位置

OpenClaw 配置文件通常在：
- `~/.openclaw/config.yaml`
- 或项目目录下的配置文件

### 创建配置文件（端口 18789）

```bash
mkdir -p ~/.openclaw
cat > ~/.openclaw/config.yaml << EOF
# OpenClaw 配置文件

# AI 后端配置
ai_backend:
  type: ollama
  base_url: http://localhost:11434
  model: qwen2.5:7b  # 使用你已安装的模型

# 服务器配置
server:
  host: 0.0.0.0
  port: 18789

# 工具配置（股票数据 API）
tools:
  - name: stock_data_api
    type: http
    base_url: http://localhost:8000
    endpoints:
      overview: "/api/stocks/overview"
      history: "/api/stocks/history"
      analyze: "/api/stocks/analyze"
EOF
```

## 🚀 快速启动命令

```bash
# 一键启动（安装完成后）
cd /Users/cy/myProject/python/stock-collector
./scripts/start_openclaw.sh
```

## ⚠️ 注意事项

1. **端口冲突**: 如果端口 18789 被占用，可以：
   - 终止占用进程: `kill $(lsof -t -i :18789)`
   - 或使用其他端口: `clawdbot --port 3000`

2. **Ollama 必须运行**: OpenClaw 需要 Ollama 作为 AI 后端
   ```bash
   # 检查 Ollama
   curl http://localhost:11434/api/tags
   
   # 如果未运行，启动它
   ollama serve
   ```

3. **模型必须存在**: 确保配置文件中的模型已下载
   ```bash
   # 查看已安装的模型
   ollama list
   
   # 如果没有，下载一个
   ollama pull qwen2.5:7b
   ```

## 📊 检查清单

启动前确认：

- [ ] OpenClaw 已安装 (`which clawdbot`)
- [ ] Ollama 正在运行 (`curl http://localhost:11434/api/tags`)
- [ ] 至少一个模型已下载 (`ollama list`)
- [ ] 端口 18789 未被占用 (`lsof -i :18789`)
- [ ] 配置文件存在（如果需要）

## 🔍 故障排查

如果仍然无法连接，查看 [故障排查指南](./openclaw_troubleshooting.md)
