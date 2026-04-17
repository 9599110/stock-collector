#!/bin/bash
# OpenClaw 快速启动脚本（端口 18789）

set -e

PORT=18789
OLLAMA_URL="http://localhost:11434"

echo "=========================================="
echo "OpenClaw 快速启动 (端口: $PORT)"
echo "=========================================="

# 检查 Ollama
echo "检查 Ollama 服务..."
if curl -s "$OLLAMA_URL/api/tags" > /dev/null 2>&1; then
    echo "✓ Ollama 正在运行"
else
    echo "⚠️  Ollama 未运行，正在启动..."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        open -a Ollama 2>/dev/null || {
            echo "请手动启动 Ollama: ollama serve"
            exit 1
        }
        sleep 3
    else
        ollama serve &
        sleep 2
    fi
fi

# 检查端口
if lsof -i :$PORT > /dev/null 2>&1; then
    echo "⚠️  端口 $PORT 已被占用"
    PID=$(lsof -t -i :$PORT)
    echo "占用进程 PID: $PID"
    read -p "是否终止该进程并启动新服务? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        kill $PID 2>/dev/null || true
        sleep 1
    else
        echo "取消启动"
        exit 1
    fi
fi

# 启动 OpenClaw
echo ""
echo "启动 OpenClaw..."
echo "访问地址: http://127.0.0.1:$PORT"
echo "按 Ctrl+C 停止服务"
echo ""

# 尝试不同的启动方式
if command -v clawdbot &> /dev/null; then
    echo "使用全局安装的 clawdbot"
    clawdbot --port $PORT 2>&1 || clawdbot 2>&1
elif command -v npx &> /dev/null; then
    echo "使用 npx 运行 clawdbot"
    npx --yes clawdbot@latest --port $PORT 2>&1 || npx --yes clawdbot@latest 2>&1
else
    echo "❌ 未找到 clawdbot，请先安装:"
    echo "   npm install -g clawdbot@latest"
    exit 1
fi
