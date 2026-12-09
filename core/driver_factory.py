"""统一 WebDriver 工厂（融合两个旧项目的全部环境适配经验）。

来源与取用
----------
* autotest_framework/common/webdriver_factory.py
  - Chrome 用户级安装路径探测（%LOCALAPPDATA%...，chromedriver 靠注册表会漏）
  - 由 Application/<版本号>/ 反推 Chrome 主版本，无需启动浏览器/读注册表
  - chromedriver 主版本校验：错配时报错却是 `cannot find Chrome binary`，必须主动比对
  - 统一入口 create_driver，禁止各业务模块自行 new driver
* percy-selenium-demo/conftest.py
  - 显式 binary_location、本地驱动优先（绕开 Selenium Manager 联网挂起）
  - --headless=new、page_load_strategy=eager 避免慢资源/长轮询卡死
  - 内网友好的一批 --disable-background-networking 参数
  - 窗口尺寸必须与 Percy 云端渲染 widths 对齐（禁止 --start-maximized）
  - mobileEmulation（iPhone 14 Pro 430x932 DPR3）
  - webdriver.Chrome() 超时看门狗

两处冲突的取舍：autotest 的 --headless 是「默认有界面、加开关才无头」，
percy 项目是「默认无头、--no-headless 才有界面」。本框架统一为
--headless / --headed 两个显式开关，默认由 settings.HEADLESS（默认 true）决定，
并在 README 给出旧命令映射表。
"""
from __future__ import annotations

import concurrent.futures
import os
import re
import shutil
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

from core import no_proxy  # noqa: F401  import 即生效

ROOT = Path(__file__).resolve().parent.parent

IPHONE_14_PRO_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
    "Mobile/15E148 Safari/604.1"
)
MOBILE_WIDTH, MOBILE_HEIGHT, MOBILE_DPR = 430, 932, 3.0
DESKTOP_WINDOW = (1440, 900)


def _driver_candidates() -> list[str]:
    return [
        os.getenv("CHROMEDRIVER_PATH", "").strip().strip('"'),
        str(ROOT / "drivers" / "chromedriver.exe"),
        str(ROOT / ".drivers" / "chromedriver-win64" / "chromedriver.exe"),
        str(ROOT / ".drivers" / "chromedriver.exe"),
        r"D:\python\chromedriver.exe",
        r"D:\python\chromedriver-win64\chromedriver.exe",
        shutil.which("chromedriver") or "",
    ]


def _chrome_candidates() -> list[str]:
    return [
        os.getenv("CHROME_BINARY", "").strip().strip('"'),
        str(ROOT / ".drivers" / "chrome-win64" / "chrome.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Chromium\Application\chrome.exe"),
    ]


def find_chrome_binary() -> str | None:
    for path in _chrome_candidates():
        if path and os.path.isfile(path):
            return path
    return None


def chrome_major_version(binary: str | None) -> str | None:
    """Chrome 安装布局固定为 Application/<版本号>/chrome.exe，直接读目录名。"""
    if not binary:
        return None
    try:
        versions = [
            n for n in os.listdir(os.path.dirname(binary))
            if re.fullmatch(r"\d+(\.\d+){2,}", n)
        ]
    except OSError:
        return None
    if not versions:
        return None
    return max(versions, key=lambda v: tuple(int(x) for x in v.split("."))).split(".")[0]


def driver_major_version(path: str) -> str | None:
    import subprocess
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=15)
        m = re.search(r"ChromeDriver\s+([\d.]+)", (out.stdout or "") + (out.stderr or ""))
        return m.group(1).split(".")[0] if m else None
    except Exception:
        return None


def resolve_driver(chrome_major: str | None) -> str | None:
    """挑与 Chrome 主版本匹配的 chromedriver；读不到版本时沿用第一个可用驱动。"""
    fallback = None
    for path in _driver_candidates():
        if not path or not os.path.isfile(path):
            continue
        fallback = fallback or path
        major = driver_major_version(path)
        if chrome_major is None or major is None or major == chrome_major:
            return path
        print(f"[webdriver] 跳过 {path}（驱动主版本 {major} != Chrome {chrome_major}）", flush=True)
    if fallback and chrome_major:
        print(
            "[webdriver] 未找到与 Chrome 主版本匹配的 chromedriver，交给 Selenium Manager；\n"
            "           内网不可达时可下载 https://storage.googleapis.com/chrome-for-testing-public/"
            "<完整版本>/win64/chromedriver-win64.zip 放到 drivers/ 或设 CHROMEDRIVER_PATH",
            flush=True,
        )
        return None
    return fallback


def screen_size() -> tuple[int, int]:
    """屏幕分辨率（full_window 项目用）；失败时回退 1920x1080。"""
    try:
        import ctypes
        user32 = ctypes.windll.user32
        return int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))
    except Exception:
        return 1920, 1080


def build_options(
    headless: bool = True,
    mobile: bool = False,
    window_size: tuple[int, int] | None = None,
    maximize: bool = False,
) -> Options:
    options = Options()
    options.page_load_strategy = "eager"
    binary = find_chrome_binary()
    if binary:
        options.binary_location = binary
        print(f"[webdriver] Chrome: {binary}（主版本 {chrome_major_version(binary)}）", flush=True)
    if headless:
        options.add_argument("--headless=new")
    else:
        options.add_argument("--window-position=0,0")
    for arg in (
        "--ignore-certificate-errors", "--allow-insecure-localhost",
        "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
        "--no-first-run", "--no-default-browser-check", "--disable-component-update",
        "--disable-domain-reliability", "--disable-client-side-phishing-detection",
        "--safebrowsing-disable-auto-update", "--metrics-recording-only",
        "--disable-background-networking", "--disable-background-timer-throttling",
        "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
        "--disable-extensions", "--disable-features=TranslateUI",
    ):
        options.add_argument(arg)

    if mobile:
        options.add_experimental_option(
            "mobileEmulation",
            {
                "deviceMetrics": {
                    "width": MOBILE_WIDTH, "height": MOBILE_HEIGHT,
                    "pixelRatio": MOBILE_DPR,
                },
                "userAgent": IPHONE_14_PRO_UA,
                "touch": True,
            },
        )
    else:
        if maximize:
            # 功能用例窗口最大化（headed/headless=new 均生效，保证两端
            # 布局一致）；visual 轮保持固定宽度对齐 Percy 云端渲染
            options.add_argument("--start-maximized")
        else:
            w, h = window_size or DESKTOP_WINDOW
            options.add_argument(f"--window-size={w},{h}")
    return options


def create_driver(
    browser: str = "chrome",
    headless: bool = True,
    mobile: bool = False,
    window_size: tuple[int, int] | None = None,
    timeout: int = 60,
    maximize: bool = False,
):
    """全项目唯一的 WebDriver 创建入口。"""
    if browser != "chrome":
        raise ValueError(f"暂只支持 chrome，收到 {browser!r}（firefox 支持可在此扩展）")

    options = build_options(headless=headless, mobile=mobile,
                            window_size=window_size, maximize=maximize)
    binary = find_chrome_binary()
    driver_path = resolve_driver(chrome_major_version(binary))
    if driver_path:
        print(f"[webdriver] ChromeDriver: {driver_path}", flush=True)

    def _create():
        if driver_path:
            return webdriver.Chrome(service=Service(executable_path=driver_path), options=options)
        return webdriver.Chrome(options=options)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        fut = pool.submit(_create)
        try:
            drv = fut.result(timeout=timeout)
        except concurrent.futures.TimeoutError as exc:
            raise RuntimeError(
                f"Chrome 启动超时({timeout}s)。排查顺序：\n"
                "  ① chromedriver 与 Chrome 主版本是否一致（看上方 [webdriver] 日志）\n"
                "  ② 是否残留大量 chrome.exe / chromedriver.exe 进程\n"
                "  ③ 是否在代理环境下被 Selenium Manager 联网解析卡住（设 CHROMEDRIVER_PATH）"
            ) from exc
    drv.set_page_load_timeout(20)
    return drv
