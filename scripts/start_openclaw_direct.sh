#!/bin/bash
# 直接启动 OpenClaw（前台运行，便于查看输出）

PORT=18789

echo "=========================================="
echo "启动 OpenClaw (端口: $PORT)"
echo "=========================================="

# 检查 Ollama
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "⚠️  Ollama 未运行，请先启动: ollama serve"
    exit 1
fi

echo "✓ Ollama 正在运行"

# 检查端口
if lsof -i :$PORT > /dev/null 2>&1; then
    echo "⚠️  端口 $PORT 已被占用"
    echo "占用进程:"
    lsof -i :$PORT
    exit 1
fi

echo "✓ 端口 $PORT 可用"
echo ""
echo "正在启动 OpenClaw..."
echo "访问地址: http://127.0.0.1:$PORT"
echo "按 Ctrl+C 停止服务"
echo ""

# 启动 OpenClaw
if command -v clawdbot &> /dev/null; then
    echo "使用全局安装的 clawdbot"
    clawdbot --port $PORT
elif command -v npx &> /dev/null; then
    echo "使用 npx 运行 clawdbot"
    npx --yes clawdbot@latest --port $PORT
else
    echo "❌ 未找到 Node.js/npm，请先安装"
    exit 1
fi
