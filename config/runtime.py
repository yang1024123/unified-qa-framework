"""运行时环境探测：全屏窗口捕获需要知道「屏幕分辨率」。

仅用于开启 full_window 的桌面项目（XH-Esolution 后台系统）。移动端(H5)走
mobileEmulation，完全不依赖这里。
"""

import os
import platform


def detect_screen_size():
    """返回主显示器分辨率 (width, height)。

    优先级：
    1) 环境变量 PERCY_CAPTURE_WIDTH（形如 "1920x1080" 或纯数字宽度 "1920"）——
       用于 CI / 多机一致性：把捕获宽度钉死，避免不同机器屏幕分辨率不同导致
       Percy 基线无法复现。
    2) Windows 用 user32.GetSystemMetrics 取真实分辨率；
    3) 其它平台或探测失败时回退 1920x1080。
    """
    override = os.environ.get("PERCY_CAPTURE_WIDTH", "").strip()
    if override:
        parts = override.lower().replace("x", ",").split(",")
        try:
            nums = [int(p) for p in parts if p.strip()]
            if len(nums) >= 2:
                return (nums[0], nums[1])
            if len(nums) == 1:
                # 只给了宽度：高度按 16:9 推导，保证 --window-size 是合法 (w,h)
                return (nums[0], max(600, int(round(nums[0] * 9 / 16))))
        except ValueError:
            pass  # 解析失败就走下面的自动探测

    try:
        if platform.system() == "Windows":
            import ctypes

            user32 = ctypes.windll.user32
            return (
                int(user32.GetSystemMetrics(0)),  # SM_CXSCREEN
                int(user32.GetSystemMetrics(1)),  # SM_CYSCREEN
            )
    except Exception:
        pass
    return (1920, 1080)
