#!/bin/bash
# 初始化并启动 OpenClaw

set -e

PORT=18789

echo "=========================================="
echo "初始化并启动 OpenClaw"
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

# 检查配置
echo ""
echo "检查配置..."
if ! clawdbot config get gateway.mode 2>/dev/null | grep -q "local\|remote"; then
    echo "⚠️  配置未初始化，设置 Gateway 模式为 local..."
    clawdbot config set gateway.mode local 2>&1 || {
        echo "设置失败，尝试运行 setup..."
        echo "请手动运行: clawdbot setup"
        echo "或: clawdbot configure"
        exit 1
    }
    echo "✅ Gateway 模式已设置为 local"
else
    echo "✅ Gateway 配置已存在"
fi

# 清理旧进程
echo ""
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
echo "=========================================="
echo "启动 OpenClaw Gateway"
echo "=========================================="
echo "端口: $PORT"
echo "访问地址: http://127.0.0.1:$PORT"
echo ""
echo "按 Ctrl+C 停止服务"
echo ""

# 启动 Gateway
clawdbot gateway --port $PORT
