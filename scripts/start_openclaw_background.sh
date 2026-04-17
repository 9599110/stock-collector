#!/bin/bash
# 后台启动 OpenClaw Gateway

set -e

PORT=18789
LOG_FILE="/tmp/openclaw_gateway.log"

echo "=========================================="
echo "后台启动 OpenClaw Gateway"
echo "=========================================="

# 停止现有 Gateway
echo "1. 停止现有 Gateway..."
clawdbot gateway stop 2>&1 || true
pkill -f "clawdbot-gateway" 2>/dev/null || true
sleep 2

# 释放端口
if lsof -i :$PORT > /dev/null 2>&1; then
    echo "2. 释放端口 $PORT..."
    kill $(lsof -t -i :$PORT) 2>/dev/null || true
    sleep 2
fi

# 检查 Ollama
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "⚠️  Ollama 未运行，请先启动: ollama serve"
    exit 1
fi

echo "✅ Ollama 正在运行"
echo ""
echo "正在后台启动 Gateway..."
echo "端口: $PORT"
echo "日志文件: $LOG_FILE"
echo ""

# 后台启动
nohup clawdbot gateway --port $PORT > "$LOG_FILE" 2>&1 &
GATEWAY_PID=$!

sleep 3

# 检查是否启动成功
if ps -p $GATEWAY_PID > /dev/null 2>&1; then
    echo "✅ Gateway 已启动 (PID: $GATEWAY_PID)"
    echo ""
    echo "访问地址:"
    echo "  - WebSocket: ws://127.0.0.1:$PORT"
    echo "  - Canvas: http://127.0.0.1:$PORT/__clawdbot__/canvas/"
    echo "  - Dashboard: 运行 'clawdbot dashboard'"
    echo ""
    echo "查看日志: tail -f $LOG_FILE"
    echo "停止服务: kill $GATEWAY_PID 或 clawdbot gateway stop"
else
    echo "❌ Gateway 启动失败"
    echo "查看日志: cat $LOG_FILE"
    exit 1
fi
