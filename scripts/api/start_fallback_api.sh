#!/bin/bash
# 启动多数据源备用 API 服务

PORT=8000
LOG_FILE="/tmp/stock_api_fallback.log"

echo "=========================================="
echo "启动股票数据 API（多数据源备用版本）"
echo "=========================================="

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

echo ""
echo "正在启动 API 服务..."
echo "端口: $PORT"
echo "日志文件: $LOG_FILE"
echo ""
echo "访问地址:"
echo "  - API 文档: http://localhost:$PORT/docs"
echo "  - 健康检查: http://localhost:$PORT/api/health"
echo ""

# 后台启动
nohup python scripts/api/stock_data_api_fallback.py > "$LOG_FILE" 2>&1 &
API_PID=$!

sleep 3

# 检查是否启动成功
if ps -p $API_PID > /dev/null 2>&1; then
    echo "✅ API 服务已启动 (PID: $API_PID)"
    echo ""
    echo "查看日志: tail -f $LOG_FILE"
    echo "停止服务: kill $API_PID"
else
    echo "❌ API 服务启动失败"
    echo "查看日志: cat $LOG_FILE"
    exit 1
fi
