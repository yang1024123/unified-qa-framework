"""统一配置入口：所有运行参数集中在 .env / 环境变量，代码里不硬编码。

优先级：命令行选项 > 环境变量 > .env > 代码默认值（见 conftest.py 的 resolve 逻辑）。
敏感信息（token、账号密码）只放 .env，且 .env 已被 .gitignore 排除。
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False)


def _get(key: str, default: str = "") -> str:
    return (os.getenv(key) or default).strip()


def _flag(key: str, default: bool = False) -> bool:
    raw = _get(key, "1" if default else "0").lower()
    return raw in ("1", "true", "yes", "on")


class Settings:
    ROOT = ROOT
    REPORT_DIR = ROOT / "reports"

    # 浏览器
    BROWSER = _get("BROWSER", "chrome")
    HEADLESS = _flag("HEADLESS", True)
    CHROME_TIMEOUT = int(_get("CHROME_TIMEOUT", "60") or 60)
    DESKTOP_WIDTH = int(_get("DESKTOP_WIDTH", "1440") or 1440)
    DESKTOP_HEIGHT = int(_get("DESKTOP_HEIGHT", "900") or 900)

    # 可选视觉快照（默认关闭）
    PERCY_MODE = _get("PERCY_MODE", "off").lower()
    PERCY_SCOPE = _get("PERCY_SCOPE", "marked").lower()
    PERCY_PROJECT = _get("PERCY_PROJECT", "")
    PERCY_STRICT = _flag("PERCY_STRICT", False)
    PERCY_TOKEN = _get("PERCY_TOKEN", "")
    PERCY_NAME_FILTER = _get("PERCY_NAME_FILTER", "")
    SKIP_VISUAL = _flag("SKIP_VISUAL", False)

    # 慢速演示
    SLOWMO = float(_get("SLOWMO", "0") or 0)

    @classmethod
    def as_dict(cls) -> dict:
        return {
            "browser": cls.BROWSER, "headless": cls.HEADLESS,
            "percy_mode": cls.PERCY_MODE, "percy_scope": cls.PERCY_SCOPE,
            "percy_project": cls.PERCY_PROJECT, "percy_strict": cls.PERCY_STRICT,
            "percy_token_set": bool(cls.PERCY_TOKEN), "skip_visual": cls.SKIP_VISUAL,
        }
