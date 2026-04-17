#!/bin/bash
# 修复 OpenClaw 依赖问题

set -e

echo "=========================================="
echo "修复 OpenClaw 依赖问题"
echo "=========================================="

# 1. 清理 npx 缓存
echo "1. 清理 npx 缓存..."
rm -rf ~/.npm/_npx/* 2>/dev/null || true
echo "   ✅ npx 缓存已清理"

# 2. 清理 npm 缓存
echo "2. 清理 npm 缓存..."
npm cache clean --force
echo "   ✅ npm 缓存已清理"

# 3. 尝试全局安装（更稳定）
echo ""
echo "3. 尝试全局安装 OpenClaw..."
if npm install -g clawdbot@latest; then
    echo "   ✅ 全局安装成功"
    INSTALLED_GLOBALLY=true
else
    echo "   ⚠️  全局安装失败，将使用 npx"
    INSTALLED_GLOBALLY=false
fi

# 4. 验证安装
echo ""
echo "4. 验证安装..."
if [ "$INSTALLED_GLOBALLY" = true ]; then
    if command -v clawdbot &> /dev/null; then
        echo "   ✅ clawdbot 命令可用"
        clawdbot --version 2>&1 | head -1 || echo "   版本信息获取失败"
    else
        echo "   ❌ clawdbot 命令不可用"
    fi
else
    echo "   使用 npx 方式，跳过验证"
fi

echo ""
echo "=========================================="
echo "修复完成！"
echo "=========================================="
echo ""
echo "现在可以尝试启动 OpenClaw:"
if [ "$INSTALLED_GLOBALLY" = true ]; then
    echo "  clawdbot"
else
    echo "  npx --yes clawdbot@latest"
fi
echo ""
