# 打开同花顺应用使用说明

## 功能说明

`open_flush.py` 模块提供打开同花顺应用并自动点击交易按钮的功能。

## 支持的系统

- ✅ **macOS** (Darwin) - 使用AppleScript实现
- ✅ **Windows** - 使用subprocess和pyautogui实现

## 安装依赖

### 必需依赖
- 无需额外依赖（Mac系统使用系统自带的AppleScript）

### 可选依赖
- `pyautogui` - 用于坐标点击（可选）
  ```bash
  pip install pyautogui
  ```

## 使用方法

### 1. 作为模块使用

```python
from stock_collector.trading import open_flush_and_trade

# 打开同花顺并点击交易
success = open_flush_and_trade(wait_time=3.0, click_trade=True)
```

### 2. 作为脚本使用

```bash
# 打开同花顺并点击交易
python -m stock_collector.trading.open_flush

# 只打开应用，不点击交易
python -m stock_collector.trading.open_flush --no-click

# 指定等待时间
python -m stock_collector.trading.open_flush --wait 5.0

# 使用指定坐标点击（如果自动定位失败）
python -m stock_collector.trading.open_flush --position 100,200
```

### 3. 单独使用各个函数

```python
from stock_collector.trading import (
    open_flush_app,
    click_trade_button,
    get_flush_window_info,
)

# 只打开应用
open_flush_app()

# 获取窗口信息（Mac系统）
window_info = get_flush_window_info()
if window_info:
    print(f"窗口位置: {window_info}")

# 点击交易按钮
click_trade_button(wait_time=3.0)
```

## 功能说明

### `open_flush_app()`
打开同花顺应用。

**支持的应用程序名称**：
- "同花顺"
- "Flush"
- "iFind"

### `click_trade_button()`
点击交易按钮，支持多种方式：

1. **AppleScript（Mac系统）**：
   - 通过菜单栏点击
   - 通过工具栏按钮点击
   - 通过窗口按钮点击
   - 使用快捷键（F9）

2. **坐标点击**：
   - 如果提供了 `button_position` 参数，直接点击指定坐标

3. **快捷键**：
   - Windows系统：F9键

### `open_flush_and_trade()`
组合函数，打开应用并点击交易。

## 参数说明

### `wait_time`
- 类型：`float`
- 默认值：`3.0`
- 说明：等待应用打开的时间（秒）

### `click_trade`
- 类型：`bool`
- 默认值：`True`
- 说明：是否点击交易按钮

### `button_position`
- 类型：`Optional[tuple[int, int]]`
- 默认值：`None`
- 说明：交易按钮的坐标 (x, y)，如果提供则直接使用该坐标点击

## 注意事项

1. **应用名称**：如果同花顺应用的名称不是"同花顺"，可能需要修改代码中的应用名称
2. **权限**：Mac系统可能需要授予终端"辅助功能"权限
3. **坐标点击**：如果自动定位失败，可以使用 `--position` 参数手动指定坐标
4. **等待时间**：根据电脑性能调整 `wait_time`，确保应用完全打开后再点击

## 获取交易按钮坐标

如果需要手动指定坐标，可以使用以下方法：

### Mac系统
1. 打开同花顺应用
2. 使用截图工具或系统工具查看按钮位置
3. 记录按钮中心点的坐标

### 使用pyautogui获取鼠标位置
```python
import pyautogui
import time

print("5秒后将获取鼠标位置...")
time.sleep(5)
x, y = pyautogui.position()
print(f"当前鼠标位置: ({x}, {y})")
```

## 故障排除

### 问题1: 无法打开应用
- 检查应用是否已安装
- 检查应用名称是否正确
- Mac系统：检查是否在"应用程序"文件夹中

### 问题2: 无法点击交易按钮
- 尝试增加等待时间（`--wait 5.0`）
- 使用 `--position` 参数手动指定坐标
- 检查应用界面是否已完全加载

### 问题3: 权限错误（Mac系统）
- 打开"系统设置" > "隐私与安全性" > "辅助功能"
- 添加终端或Python到允许列表

## 示例

```python
from stock_collector.trading import open_flush_and_trade

# 基本使用
open_flush_and_trade()

# 自定义等待时间
open_flush_and_trade(wait_time=5.0)

# 只打开应用，不点击交易
open_flush_and_trade(click_trade=False)

# 使用指定坐标
open_flush_and_trade(button_position=(100, 200))
```

