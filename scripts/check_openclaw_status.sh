#!/bin/bash
# 检查 OpenClaw 服务状态

PORT=18789

echo "=========================================="
echo "OpenClaw 服务状态检查"
echo "=========================================="

# 检查端口
echo "1. 检查端口 $PORT..."
if lsof -i :$PORT > /dev/null 2>&1; then
    echo "   ✅ 端口 $PORT 正在监听"
    lsof -i :$PORT
else
    echo "   ❌ 端口 $PORT 未监听"
fi

# 检查进程
echo ""
echo "2. 检查进程..."
PROCESSES=$(ps aux | grep -E "clawdbot|npx.*clawdbot" | grep -v grep)
if [ -n "$PROCESSES" ]; then
    echo "   ✅ 找到相关进程:"
    echo "$PROCESSES" | head -3
else
    echo "   ❌ 未找到运行中的进程"
fi

# 检查 HTTP 连接
echo ""
echo "3. 检查 HTTP 连接..."
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:$PORT 2>&1)
if [ "$HTTP_CODE" = "200" ] || [ "$HTTP_CODE" = "000" ]; then
    if [ "$HTTP_CODE" = "200" ]; then
        echo "   ✅ HTTP 连接正常 (状态码: $HTTP_CODE)"
    else
        echo "   ⚠️  HTTP 连接失败 (状态码: $HTTP_CODE) - 服务可能还在启动中"
    fi
else
    echo "   ✅ HTTP 连接正常 (状态码: $HTTP_CODE)"
fi

# 检查 Ollama
echo ""
echo "4. 检查 Ollama..."
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "   ✅ Ollama 正在运行"
else
    echo "   ❌ Ollama 未运行"
fi

echo ""
echo "=========================================="
echo "访问地址: http://127.0.0.1:$PORT"
echo "=========================================="
