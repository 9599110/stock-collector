#!/bin/bash
# 重启 OpenClaw Gateway

set -e

PORT=18789

echo "=========================================="
echo "重启 OpenClaw Gateway"
echo "=========================================="

# 1. 停止现有 Gateway
echo "1. 停止现有 Gateway..."
clawdbot gateway stop 2>&1 || true
sleep 2

# 2. 强制清理进程
echo "2. 清理进程..."
pkill -f "clawdbot-gateway" 2>/dev/null || true
pkill -f "clawdbot gateway" 2>/dev/null || true
sleep 2

# 3. 检查并释放端口
echo "3. 检查端口 $PORT..."
if lsof -i :$PORT > /dev/null 2>&1; then
    echo "   端口被占用，强制释放..."
    kill $(lsof -t -i :$PORT) 2>/dev/null || true
    sleep 2
fi

# 4. 验证清理
if lsof -i :$PORT > /dev/null 2>&1; then
    echo "   ⚠️  端口仍被占用"
    lsof -i :$PORT
    exit 1
else
    echo "   ✅ 端口已释放"
fi

# 5. 检查 Ollama
echo ""
echo "4. 检查 Ollama..."
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "   ✅ Ollama 正在运行"
else
    echo "   ⚠️  Ollama 未运行，正在启动..."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        open -a Ollama 2>/dev/null || ollama serve &
        sleep 3
    else
        ollama serve &
        sleep 2
    fi
fi

# 6. 启动 Gateway
echo ""
echo "=========================================="
echo "启动 OpenClaw Gateway"
echo "=========================================="
echo "端口: $PORT"
echo "访问地址: http://127.0.0.1:$PORT"
echo ""
echo "按 Ctrl+C 停止服务"
echo ""

clawdbot gateway --port $PORT
