# OpenClaw 本地部署指南

OpenClaw（也称为 Clawbot）是一个开源的 AI 助手项目，可以在本地部署运行。

## 📋 系统要求

### 最低配置
- **RAM**: 16GB（7B 参数模型）
- **存储**: 10-50GB 用于存储模型
- **CPU**: 现代多核处理器（M1+ Mac 或最新 Intel/AMD）

### 推荐配置
- **RAM**: 32GB+
- **GPU**: NVIDIA 8GB+ VRAM（可选，加速推理）
- **存储**: SSD，100GB+ 空间

### 操作系统支持
- macOS（Intel 或 Apple Silicon）
- Linux（Ubuntu、Debian 等）
- Windows（需要 WSL2）

## 🚀 安装方式

### 方式一：使用官方安装脚本（推荐）

```bash
curl -fsSL https://openclaw.ai/install.sh | bash
```

### 方式二：使用 npm 安装

```bash
# 全局安装
npm install -g clawdbot@latest

# 或使用 npx（无需全局安装）
npx clawdbot@latest
```

### 方式三：使用 Docker（推荐用于隔离环境）

```bash
# 拉取镜像
docker pull clawdbot/clawdbot:latest

# 运行容器
docker run -d \
  --name openclaw \
  -p 3000:3000 \
  -v $(pwd)/openclaw-data:/app/data \
  clawdbot/clawdbot:latest
```

## 🔧 配置本地 AI 后端

OpenClaw 需要配置 AI 后端才能工作。有两种选择：

### 选项 1：使用 Ollama + 本地模型（推荐，完全离线）

#### 1. 安装 Ollama

**macOS:**
```bash
brew install ollama
# 或
curl -fsSL https://ollama.com/install.sh | sh
```

**Linux:**
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

#### 2. 启动 Ollama 服务

```bash
ollama serve
```

#### 3. 下载模型

```bash
# 下载 Llama 3.2（3B 参数，适合 16GB RAM）
ollama pull llama3.2

# 或下载 Mistral（7B 参数，需要更多内存）
ollama pull mistral

# 或下载 Qwen（中文支持好）
ollama pull qwen2.5:7b
```

#### 4. 配置 OpenClaw 使用 Ollama

在 OpenClaw 配置文件中设置：
```yaml
ai_backend:
  type: ollama
  base_url: http://localhost:11434
  model: llama3.2  # 或你下载的其他模型
```

### 选项 2：使用云端 API（需要 API Key）

#### Anthropic Claude API
```yaml
ai_backend:
  type: anthropic
  api_key: your_api_key_here
  model: claude-3-sonnet-20240229
```

#### OpenAI GPT API
```yaml
ai_backend:
  type: openai
  api_key: your_api_key_here
  model: gpt-4
```

## 📝 本地部署的优势

1. **数据隐私**: 所有数据保留在本地设备上，不上传到第三方服务器
2. **离线运行**: 使用 Ollama 和本地模型可完全离线工作
3. **无 API 成本**: 相比云 API，硬件成本是主要开支
4. **完全定制**: 可自由修改源代码和配置

## 🔍 验证安装

```bash
# 检查 OpenClaw 是否运行
curl http://localhost:3000/health

# 或访问 Web UI
open http://localhost:3000
```

## 📚 更多资源

- 官方文档: https://docs.clawdbot.com
- GitHub: https://github.com/clawdbot/clawdbot
- FAQ: https://docs.clawdbot.com/faq

## 🐛 常见问题

### Q: 模型下载很慢怎么办？
A: 可以使用镜像源或代理加速下载。

### Q: 内存不足怎么办？
A: 使用更小的模型（如 llama3.2:1b）或增加系统内存。

### Q: 如何更新 OpenClaw？
A: 
```bash
npm update -g clawdbot@latest
# 或重新运行安装脚本
```

