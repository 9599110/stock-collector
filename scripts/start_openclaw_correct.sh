#!/bin/bash
# 正确启动 OpenClaw（使用 gateway 命令）

set -e

PORT=18789

echo "=========================================="
echo "启动 OpenClaw Gateway (端口: $PORT)"
echo "=========================================="

# 检查 Ollama
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "⚠️  Ollama 未运行，正在启动..."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        open -a Ollama 2>/dev/null || ollama serve &
        sleep 3
    else
        ollama serve &
        sleep 2
    fi
fi

if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "✅ Ollama 正在运行"
else
    echo "❌ Ollama 启动失败，请手动启动: ollama serve"
    exit 1
fi

# 清理旧进程
echo "清理旧进程..."
pkill -f "clawdbot" 2>/dev/null || true
sleep 1

# 检查端口
if lsof -i :$PORT > /dev/null 2>&1; then
    echo "⚠️  端口 $PORT 被占用，清理中..."
    kill $(lsof -t -i :$PORT) 2>/dev/null || true
    sleep 1
fi

echo ""
echo "正在启动 OpenClaw Gateway..."
echo "端口: $PORT"
echo "访问地址: http://127.0.0.1:$PORT"
echo "按 Ctrl+C 停止服务"
echo ""

# 启动 OpenClaw Gateway（正确的命令）
clawdbot gateway --port $PORT
