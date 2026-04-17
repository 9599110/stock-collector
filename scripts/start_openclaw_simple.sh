#!/bin/bash
# 简单启动 OpenClaw 脚本

PORT=18789

echo "=========================================="
echo "启动 OpenClaw (端口: $PORT)"
echo "=========================================="

# 检查 Ollama
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "❌ Ollama 未运行"
    echo "请先启动 Ollama: ollama serve"
    exit 1
fi
echo "✅ Ollama 正在运行"

# 清理旧进程
echo "清理旧进程..."
pkill -f "clawdbot" 2>/dev/null || true
sleep 2

# 检查端口
if lsof -i :$PORT > /dev/null 2>&1; then
    echo "⚠️  端口 $PORT 仍被占用，强制清理..."
    kill $(lsof -t -i :$PORT) 2>/dev/null || true
    sleep 2
fi

echo ""
echo "正在启动 OpenClaw..."
echo "这可能需要几分钟（首次运行需要下载）"
echo ""
echo "访问地址: http://127.0.0.1:$PORT"
echo "按 Ctrl+C 停止服务"
echo ""

# 启动 OpenClaw
# 注意：clawdbot 可能不支持 --port 参数，需要查看实际用法
npx --yes clawdbot@latest
