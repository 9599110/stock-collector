#!/bin/bash
# 启动 OpenClaw 服务脚本

set -e

echo "=========================================="
echo "启动 OpenClaw 服务"
echo "=========================================="

# 检查 Node.js
if ! command -v node &> /dev/null; then
    echo "❌ 未检测到 Node.js，请先安装 Node.js"
    exit 1
fi

# 检查 OpenClaw 是否安装
if ! command -v clawdbot &> /dev/null; then
    echo "❌ OpenClaw (clawdbot) 未安装"
    echo "正在安装 OpenClaw..."
    npm install -g clawdbot@latest
fi

echo "✓ OpenClaw 已安装: $(clawdbot --version 2>/dev/null || echo 'unknown')"

# 检查 Ollama 是否运行
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "⚠️  Ollama 服务未运行，正在启动..."
    # 尝试启动 Ollama（macOS）
    if [[ "$OSTYPE" == "darwin"* ]]; then
        open -a Ollama 2>/dev/null || echo "请手动启动 Ollama: ollama serve"
    else
        ollama serve &
        sleep 2
    fi
else
    echo "✓ Ollama 服务正在运行"
fi

# 创建配置目录
CONFIG_DIR="${HOME}/.openclaw"
mkdir -p "${CONFIG_DIR}"

# 检查配置文件
CONFIG_FILE="${CONFIG_DIR}/config.yaml"
if [ ! -f "${CONFIG_FILE}" ]; then
    echo "创建配置文件: ${CONFIG_FILE}"
    cat > "${CONFIG_FILE}" << EOF
# OpenClaw 配置文件

# AI 后端配置
ai_backend:
  type: ollama
  base_url: http://localhost:11434
  model: qwen2.5:7b  # 使用已安装的模型

# 服务器配置
server:
  host: 0.0.0.0
  port: 18789  # 使用指定的端口

# 数据目录
data_dir: ${CONFIG_DIR}/data

# 工具配置（股票数据 API）
tools:
  - name: stock_data_api
    type: http
    base_url: http://localhost:8000
    description: "股票数据查询和分析 API"
    endpoints:
      overview: "/api/stocks/overview"
      history: "/api/stocks/history"
      analyze: "/api/stocks/analyze"
EOF
    echo "✓ 配置文件已创建"
else
    echo "✓ 配置文件已存在: ${CONFIG_FILE}"
    # 检查端口配置
    if ! grep -q "port: 18789" "${CONFIG_FILE}" 2>/dev/null; then
        echo "⚠️  配置文件中的端口不是 18789，请检查配置"
    fi
fi

# 检查端口是否被占用
if lsof -i :18789 > /dev/null 2>&1; then
    echo "⚠️  端口 18789 已被占用"
    echo "正在查找占用进程..."
    lsof -i :18789
    read -p "是否要终止占用进程并启动新服务? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        kill $(lsof -t -i :18789) 2>/dev/null || true
        sleep 1
    else
        echo "取消启动"
        exit 1
    fi
fi

echo ""
echo "=========================================="
echo "启动 OpenClaw 服务..."
echo "=========================================="
echo ""
echo "服务将在以下地址启动:"
echo "  - Web UI: http://127.0.0.1:18789"
echo "  - Chat: http://127.0.0.1:18789/chat?session=agent:main:main"
echo ""
echo "按 Ctrl+C 停止服务"
echo ""

# 启动 OpenClaw
# 注意：clawdbot 可能需要配置文件路径参数
# 根据实际安装情况调整启动命令
if [ -f "${CONFIG_FILE}" ]; then
    # 尝试使用配置文件启动
    clawdbot --config "${CONFIG_FILE}" || clawdbot --port 18789 || clawdbot
else
    # 直接启动，使用默认配置
    clawdbot --port 18789 || clawdbot
fi
