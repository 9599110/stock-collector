# OpenClaw Docker 部署

使用 Docker Compose 快速部署 OpenClaw 和 Ollama。

## 快速开始

### 1. 启动服务

```bash
cd docker
docker-compose -f docker-compose.openclaw.yml up -d
```

### 2. 下载 AI 模型（首次使用）

```bash
# 进入 Ollama 容器
docker exec -it openclaw-ollama ollama pull llama3.2

# 或下载其他模型
docker exec -it openclaw-ollama ollama pull mistral
docker exec -it openclaw-ollama ollama pull qwen2.5:7b
```

### 3. 访问服务

- **OpenClaw Web UI**: http://localhost:3000
- **Ollama API**: http://localhost:11434

## 管理命令

### 查看日志

```bash
# 查看所有服务日志
docker-compose -f docker-compose.openclaw.yml logs -f

# 查看特定服务日志
docker-compose -f docker-compose.openclaw.yml logs -f openclaw
docker-compose -f docker-compose.openclaw.yml logs -f ollama
```

### 停止服务

```bash
docker-compose -f docker-compose.openclaw.yml stop
```

### 重启服务

```bash
docker-compose -f docker-compose.openclaw.yml restart
```

### 停止并删除容器（保留数据）

```bash
docker-compose -f docker-compose.openclaw.yml down
```

### 完全删除（包括数据卷）

```bash
docker-compose -f docker-compose.openclaw.yml down -v
```

## GPU 支持（可选）

如果需要使用 GPU 加速，需要：

1. 安装 NVIDIA Docker 运行时
2. 取消 `docker-compose.openclaw.yml` 中 GPU 相关注释

## 数据持久化

数据存储在 Docker volumes 中：
- `ollama-data`: Ollama 模型和配置
- `openclaw-data`: OpenClaw 应用数据
- `openclaw-config`: OpenClaw 配置文件

## 故障排查

### 检查服务状态

```bash
docker-compose -f docker-compose.openclaw.yml ps
```

### 进入容器调试

```bash
# 进入 OpenClaw 容器
docker exec -it openclaw sh

# 进入 Ollama 容器
docker exec -it openclaw-ollama sh
```

### 查看资源使用

```bash
docker stats openclaw openclaw-ollama
```

