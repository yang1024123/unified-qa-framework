"""本地回环通信绕开 HTTP 代理（import 即生效）。

两个旧项目都踩过同一个坑：环境里设了 http_proxy（公司代理 / IDE 注入的本地代理）
却没排除 127.0.0.1 时，Selenium <-> chromedriver <-> CDP 的每一条 W3C 命令都会被
代理劫持，表现为 session 创建成功但后续每条命令 `unhandled request`，极易误判成
「Chrome / chromedriver 版本不兼容」。

必须在 driver 启动前（即本模块被 conftest import 时）补上 no_proxy，
因为 chromedriver 是之后才 subprocess 启动的，会继承本进程环境。
只补缺失项，不覆盖用户已有配置、不修改代理变量本身。
"""
from __future__ import annotations

import os

LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")
PROXY_VARS = ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY", "all_proxy", "ALL_PROXY")
NOTE = ""


def ensure() -> str:
    """补全 no_proxy，返回一行可打印的说明（无变更时返回空串）。"""
    global NOTE
    if not any(os.environ.get(v, "").strip() for v in PROXY_VARS):
        return ""
    changed = False
    for var in ("no_proxy", "NO_PROXY"):
        hosts = [h.strip() for h in os.environ.get(var, "").split(",") if h.strip()]
        missing = [h for h in LOCAL_HOSTS if h not in hosts]
        if missing:
            os.environ[var] = ",".join(hosts + missing)
            changed = True
    if changed:
        NOTE = f"检测到 HTTP 代理，已为 WebDriver 本地回环通信补充 no_proxy：{os.environ['no_proxy']}"
    return NOTE


ensure()
