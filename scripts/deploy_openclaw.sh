#!/bin/bash
# OpenClaw 本地部署脚本
# 支持 macOS 和 Linux

set -e

echo "=========================================="
echo "OpenClaw 本地部署脚本"
echo "=========================================="

# 检测操作系统
OS="$(uname -s)"
case "${OS}" in
    Linux*)     MACHINE=Linux;;
    Darwin*)    MACHINE=Mac;;
    *)          MACHINE="UNKNOWN:${OS}"
esac

echo "检测到操作系统: ${MACHINE}"

# 检查 Node.js 是否安装
if ! command -v node &> /dev/null; then
    echo "❌ 未检测到 Node.js，请先安装 Node.js"
    echo "访问 https://nodejs.org/ 下载安装"
    exit 1
fi

echo "✓ Node.js 版本: $(node --version)"
echo "✓ npm 版本: $(npm --version)"

# 检查是否已安装 OpenClaw
if command -v clawdbot &> /dev/null; then
    echo "检测到已安装的 OpenClaw，版本: $(clawdbot --version 2>/dev/null || echo 'unknown')"
    read -p "是否要更新到最新版本? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "正在更新 OpenClaw..."
        npm update -g clawdbot@latest
    else
        echo "跳过更新"
    fi
else
    echo "正在安装 OpenClaw..."
    npm install -g clawdbot@latest
fi

# 检查 Ollama 是否安装
if ! command -v ollama &> /dev/null; then
    echo ""
    echo "⚠️  未检测到 Ollama（本地 AI 后端）"
    echo "是否要安装 Ollama? (y/n)"
    read -p "> " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "正在安装 Ollama..."
        if [[ "${MACHINE}" == "Mac" ]]; then
            if command -v brew &> /dev/null; then
                brew install ollama
            else
                curl -fsSL https://ollama.com/install.sh | sh
            fi
        else
            curl -fsSL https://ollama.com/install.sh | sh
        fi
        echo "✓ Ollama 安装完成"
    else
        echo "跳过 Ollama 安装（你可以稍后手动安装）"
    fi
else
    echo "✓ 检测到 Ollama: $(ollama --version 2>/dev/null || echo 'installed')"
fi

# 创建配置目录
CONFIG_DIR="${HOME}/.openclaw"
mkdir -p "${CONFIG_DIR}"

# 创建配置文件示例
CONFIG_FILE="${CONFIG_DIR}/config.yaml"
if [ ! -f "${CONFIG_FILE}" ]; then
    echo "创建配置文件: ${CONFIG_FILE}"
    cat > "${CONFIG_FILE}" << EOF
# OpenClaw 配置文件

# AI 后端配置
ai_backend:
  # 选项 1: 使用 Ollama（本地，推荐）
  type: ollama
  base_url: http://localhost:11434
  model: llama3.2  # 可选: mistral, qwen2.5:7b
  
  # 选项 2: 使用 Anthropic Claude API（云端，需要 API Key）
  # type: anthropic
  # api_key: your_api_key_here
  # model: claude-3-sonnet-20240229
  
  # 选项 3: 使用 OpenAI GPT API（云端，需要 API Key）
  # type: openai
  # api_key: your_api_key_here
  # model: gpt-4

# 服务器配置
server:
  host: localhost
  port: 3000

# 数据目录
data_dir: ${CONFIG_DIR}/data
EOF
    echo "✓ 配置文件已创建"
else
    echo "✓ 配置文件已存在: ${CONFIG_FILE}"
fi

echo ""
echo "=========================================="
echo "部署完成！"
echo "=========================================="
echo ""
echo "下一步："
echo ""
echo "1. 如果使用 Ollama（本地 AI 后端）："
echo "   # 启动 Ollama 服务"
echo "   ollama serve"
echo ""
echo "   # 在另一个终端下载模型（首次使用）"
echo "   ollama pull llama3.2"
echo ""
echo "2. 启动 OpenClaw："
echo "   clawdbot"
echo ""
echo "3. 访问 Web UI："
echo "   http://localhost:3000"
echo ""
echo "配置文件位置: ${CONFIG_FILE}"
echo "更多信息请查看: docs/openclaw_deployment.md"
echo ""

