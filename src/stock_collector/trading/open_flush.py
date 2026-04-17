"""打开同花顺应用并点击交易.

支持Mac系统，使用AppleScript和pyautogui实现。
"""

from __future__ import annotations

import platform
import subprocess
import time
from typing import Optional

try:
    import pyautogui
except ImportError:
    pyautogui = None

from ..utils.interval import sleep_interval


def open_flush_app() -> bool:
    """打开同花顺应用.

    Returns:
        是否成功打开
    """
    system = platform.system()

    if system == "Darwin":  # macOS
        try:
            # 使用AppleScript打开同花顺
            script = '''
            tell application "System Events"
                set flushApp to "同花顺"
                try
                    tell application flushApp to activate
                    return true
                on error
                    -- 尝试其他可能的名称
                    try
                        tell application "Flush" to activate
                        return true
                    on error
                        try
                            tell application "iFind" to activate
                            return true
                        on error
                            return false
                        end try
                    end try
                end try
            end tell
            '''
            result = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return result.returncode == 0
        except Exception as e:
            print(f"打开同花顺应用失败: {e}")
            return False
    elif system == "Windows":
        try:
            # Windows系统使用start命令
            subprocess.Popen(["start", "同花顺"], shell=True)
            return True
        except Exception as e:
            print(f"打开同花顺应用失败: {e}")
            return False
    else:
        print(f"不支持的操作系统: {system}")
        return False


def click_trade_button(
    wait_time: float = 3.0, retry_times: int = 3, button_position: Optional[tuple[int, int]] = None
) -> bool:
    """点击交易按钮.

    Args:
        wait_time: 等待应用打开的时间（秒）
        retry_times: 重试次数
        button_position: 交易按钮的坐标 (x, y)，如果提供则直接使用

    Returns:
        是否成功点击
    """
    # 等待应用打开
    sleep_interval(wait_time, variance=0.0)

    system = platform.system()

    # 如果提供了坐标，直接点击
    if button_position and pyautogui:
        try:
            x, y = button_position
            pyautogui.click(x, y)
            sleep_interval(0.5, variance=0.0)
            print(f"✅ 已点击坐标 ({x}, {y})")
            return True
        except Exception as e:
            print(f"点击坐标失败: {e}")

    # Mac系统使用AppleScript
    if system == "Darwin":
        for attempt in range(retry_times):
            try:
                # 尝试多种方式点击交易按钮
                script = '''
                tell application "System Events"
                    tell process "同花顺"
                        try
                            -- 方法1: 通过菜单栏
                            tell menu bar 1
                                tell menu bar item "功能"
                                    click
                                    delay 0.5
                                    click menu item "交易" of menu "功能"
                                end tell
                            end tell
                            return true
                        on error err1
                            try
                                -- 方法2: 通过工具栏按钮
                                click button "交易" of toolbar 1 of window 1
                                return true
                            on error err2
                                try
                                    -- 方法3: 通过窗口中的按钮
                                    click button "交易" of window 1
                                    return true
                                on error err3
                                    try
                                        -- 方法4: 使用快捷键 Command+T 或 F9
                                        key code 101 -- F9键
                                        return true
                                    on error err4
                                        -- 方法5: 尝试查找所有按钮
                                        set buttonList to buttons of window 1
                                        repeat with btn in buttonList
                                            try
                                                if name of btn contains "交易" then
                                                    click btn
                                                    return true
                                                end if
                                            end try
                                        end repeat
                                        return false
                                    end try
                                end try
                            end try
                        end try
                    end tell
                end tell
                '''
                result = subprocess.run(
                    ["osascript", "-e", script],
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                if result.returncode == 0:
                    print("✅ 已点击交易按钮（通过AppleScript）")
                    return True
                else:
                    print(f"尝试 {attempt + 1}/{retry_times} 失败")
                    sleep_interval(1.0, variance=0.0)
            except Exception as e:
                print(f"点击交易按钮失败（第{attempt + 1}次）: {e}")
                sleep_interval(1.0, variance=0.0)

    # Windows系统
    elif system == "Windows" and pyautogui:
        try:
            # 尝试使用快捷键
            pyautogui.press('f9')  # 同花顺常用快捷键
            sleep_interval(0.5, variance=0.0)
            print("✅ 已按下F9键（交易快捷键）")
            return True
        except Exception as e:
            print(f"使用快捷键失败: {e}")

    print("⚠️  无法自动点击交易按钮，请手动点击")
    print("提示: 可以使用 --position 参数提供交易按钮的坐标")
    return False


def open_flush_and_trade(
    wait_time: float = 3.0,
    click_trade: bool = True,
    button_position: Optional[tuple[int, int]] = None,
) -> bool:
    """打开同花顺应用并点击交易.

    Args:
        wait_time: 等待应用打开的时间（秒）
        click_trade: 是否点击交易按钮
        button_position: 交易按钮的坐标 (x, y)，如果提供则直接使用

    Returns:
        是否成功
    """
    print("正在打开同花顺应用...")
    if not open_flush_app():
        print("❌ 打开同花顺应用失败")
        return False

    print("✅ 同花顺应用已打开")

    if click_trade:
        print("正在点击交易按钮...")
        if click_trade_button(
            wait_time=wait_time, button_position=button_position
        ):
            print("✅ 已点击交易按钮")
            return True
        else:
            print("⚠️  无法自动点击交易按钮，请手动操作")
            return False

    return True


def get_flush_window_info() -> Optional[dict]:
    """获取同花顺窗口信息（Mac系统）.

    Returns:
        窗口信息字典，包含窗口位置、大小等
    """
    if platform.system() != "Darwin":
        return None

    try:
        script = '''
        tell application "System Events"
            tell process "同花顺"
                try
                    set windowList to windows
                    if (count of windowList) > 0 then
                        set win to item 1 of windowList
                        set winPos to position of win
                        set winSize to size of win
                        return (winPos as string) & "," & (winSize as string)
                    end if
                on error
                    return ""
                end try
            end tell
        end tell
        '''
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0 and result.stdout.strip():
            parts = result.stdout.strip().split(",")
            if len(parts) == 4:
                return {
                    "x": int(parts[0]),
                    "y": int(parts[1]),
                    "width": int(parts[2]),
                    "height": int(parts[3]),
                }
    except Exception as e:
        print(f"获取窗口信息失败: {e}")

    return None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="打开同花顺应用并点击交易")
    parser.add_argument(
        "--wait",
        type=float,
        default=3.0,
        help="等待应用打开的时间（秒）",
    )
    parser.add_argument(
        "--no-click",
        action="store_true",
        help="不自动点击交易按钮",
    )
    parser.add_argument(
        "--position",
        type=str,
        help="交易按钮坐标，格式: x,y (例如: 100,200)",
    )

    args = parser.parse_args()

    button_position = None
    if args.position:
        try:
            x, y = map(int, args.position.split(","))
            button_position = (x, y)
        except ValueError:
            print("错误: 坐标格式不正确，应为 x,y (例如: 100,200)")
            exit(1)

    success = open_flush_and_trade(
        wait_time=args.wait,
        click_trade=not args.no_click,
        button_position=button_position,
    )

    if success:
        print("\n✅ 操作完成")
    else:
        print("\n❌ 操作失败")

