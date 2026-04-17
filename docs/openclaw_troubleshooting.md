# OpenClaw 故障排查指南

## 🔍 常见问题

### 问题 1: ERR_CONNECTION_REFUSED

**症状**: 访问 `http://127.0.0.1:18789` 时出现连接被拒绝错误

**原因**:
- OpenClaw 服务未启动
- 端口配置不正确
- 服务启动失败

**解决方案**:

#### 1. 检查服务是否运行
```bash
# 检查端口是否被占用
lsof -i :18789

# 检查进程
ps aux | grep clawdbot
```

#### 2. 启动 OpenClaw
```bash
# 使用启动脚本
./scripts/start_openclaw.sh

# 或手动启动
clawdbot --port 18789
```

#### 3. 检查配置文件
```bash
# 查看配置文件
cat ~/.openclaw/config.yaml

# 确认端口配置
grep -i port ~/.openclaw/config.yaml
```

### 问题 2: 端口被占用

**症状**: 启动时提示端口已被占用

**解决方案**:
```bash
# 查找占用进程
lsof -i :18789

# 终止进程
kill $(lsof -t -i :18789)

# 或使用其他端口
clawdbot --port 3000
```

### 问题 3: Ollama 连接失败

**症状**: OpenClaw 无法连接到 Ollama

**解决方案**:
```bash
# 检查 Ollama 是否运行
curl http://localhost:11434/api/tags

# 启动 Ollama
ollama serve

# 或 macOS 上
open -a Ollama
```

### 问题 4: 模型未找到

**症状**: 提示模型不存在

**解决方案**:
```bash
# 查看已安装的模型
ollama list

# 下载模型
ollama pull qwen2.5:7b

# 或使用其他已安装的模型
# 修改配置文件中的 model 字段
```

### 问题 5: npm 安装失败

**症状**: `npm install -g clawdbot@latest` 失败

**解决方案**:
```bash
# 检查 Node.js 版本
node --version  # 需要 >= 16

# 清理 npm 缓存
npm cache clean --force

# 使用 sudo（如果需要）
sudo npm install -g clawdbot@latest

# 或使用 npx（无需全局安装）
npx clawdbot@latest
```

## 🔧 快速诊断命令

```bash
# 1. 检查环境
which node npm clawdbot ollama

# 2. 检查服务状态
lsof -i :18789
lsof -i :11434
lsof -i :3000

# 3. 检查进程
ps aux | grep -E "clawdbot|ollama"

# 4. 测试连接
curl http://localhost:11434/api/tags
curl http://localhost:18789/health

# 5. 查看日志
# OpenClaw 日志通常在控制台输出
# Ollama 日志: ~/.ollama/logs/
```

## 📝 启动步骤检查清单

- [ ] Node.js 已安装 (`node --version`)
- [ ] npm 已安装 (`npm --version`)
- [ ] OpenClaw 已安装 (`clawdbot --version`)
- [ ] Ollama 已安装 (`ollama --version`)
- [ ] Ollama 服务正在运行 (`curl http://localhost:11434/api/tags`)
- [ ] 至少一个模型已下载 (`ollama list`)
- [ ] 端口 18789 未被占用 (`lsof -i :18789`)
- [ ] 配置文件存在 (`~/.openclaw/config.yaml`)

## 🚀 标准启动流程

```bash
# 1. 确保 Ollama 运行
ollama serve

# 2. 在另一个终端启动 OpenClaw
clawdbot --port 18789

# 3. 访问 Web UI
open http://127.0.0.1:18789
```

## 📞 获取帮助

如果问题仍未解决：

1. 查看 OpenClaw 官方文档: https://docs.clawdbot.com
2. 检查 GitHub Issues: https://github.com/clawdbot/clawdbot/issues
3. 查看日志文件获取详细错误信息
