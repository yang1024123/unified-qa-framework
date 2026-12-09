"""多项目注册表：一个工程同时承载多个 Web/H5 项目的视觉快照。

设计要点
--------
Percy 的 token 绑定在 `percy exec` 这个 CLI 进程上（启动时读一次 PERCY_TOKEN，
拉起本地 agent；percy_snapshot() 只是往本地 agent 发请求，本身不带 token）。
因此 **一次 percy exec 只能上传到一个 Percy 云端项目**，多项目必须分次运行、
每次注入不同的 token。本模块负责提供每个项目的差异配置，供三层使用：

    CLI 层   run.ps1           -> 按项目注入 PERCY_TOKEN_<SLUG> 后 percy exec
    pytest 层 tests/conftest.py -> --project 选项过滤用例集
    配置层   本文件             -> base_url / 凭证 / 设备模式 / 页面对象

项目命名
--------
`key` 是用户可见的项目名，**允许带连字符/大写**（如 `XH-Esolution`、`Esolution_APP`）。
但 Python 模块名、pytest marker 名、目录名都不能出现连字符，因此内部一律使用
由 key 推导出的 slug：

    XH-Esolution  -> slug = xh_esolution  目录 tests/xh_esolution、marker @pytest.mark.xh_esolution
    Esolution_APP -> slug = esolution_app 目录 tests/esolution_app、marker @pytest.mark.esolution_app

对应环境变量：
    PERCY_TOKEN_XH_ESOLUTION        / PERCY_TOKEN_ESOLUTION_APP
    PERCY_XH_ESOLUTION_BASE_URL     / PERCY_ESOLUTION_APP_BASE_URL

`--project` 与 `run.ps1 -Project` 接受 key（大小写不敏感）、slug、marker 任一形式。

新增一个项目只需：
    1) 在 PROJECTS 里加一条 ProjectConfig；
    2) 建 pages/<slug>/ 与 tests/<slug>/ 两个目录；
    3) 在 .env 里加 PERCY_TOKEN_<SLUG 大写>；
    4) 在 pytest.ini 的 markers 里注册 slug（开了 --strict-markers，未注册会报错）。
"""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Sequence

# 地址里没有协议头时默认补的 scheme。
# 踩过的坑：.env 里写 `10.10.106.250:10666`（漏了 http://），
# driver.get() 会直接抛 InvalidArgumentException: invalid argument，
# 报错信息完全看不出是 URL 缺协议，排查成本高。故在配置层统一归一化。
DEFAULT_SCHEME = "http"
_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")
_NON_IDENT_RE = re.compile(r"[^0-9a-zA-Z]+")


def slugify(value: str) -> str:
    """把项目名转成可用于「目录名 / Python 模块名 / pytest marker」的安全标识符。

    XH-Esolution  -> xh_esolution
    Esolution_APP -> esolution_app
    """
    s = _NON_IDENT_RE.sub("_", (value or "").strip()).strip("_").lower()
    return s


def normalize_url(url: str) -> str:
    """把用户填的地址归一化成浏览器能直接 get 的形式。

    - 去首尾空白；
    - 没有 `scheme://` 前缀时自动补 `http://`；
    - 去掉结尾多余的 `/`（保留根路径 `/`）。
    """
    url = (url or "").strip()
    if not url:
        return ""
    if not _SCHEME_RE.match(url):
        url = f"{DEFAULT_SCHEME}://{url}"
    if len(url) > 1 and url.endswith("/"):
        url = url.rstrip("/")
    return url


@dataclass(frozen=True)
class ProjectConfig:
    """单个被测项目的配置。"""

    # 项目标识（用户可见，允许 XH-Esolution 这种带连字符/大写的形式）。
    # 内部目录名、模块名、marker 名一律用由此推导的 slug（见 slugify）。
    key: str
    # 中文/展示名，仅用于日志与报告；留空则直接用 key
    name: str = ""
    # 被测站点地址（可用环境变量覆盖，便于 CI 换环境）
    base_url: str = ""
    # Percy token 的环境变量名；留空则按 key 推导 PERCY_TOKEN_<SLUG 大写>
    token_env: str = ""
    # 登录凭证的环境变量名与默认值
    user_env: str = "PERCY_TEST_USER"
    pass_env: str = "PERCY_TEST_PASS"
    default_user: str = ""
    default_pass: str = ""
    # 该项目要跑的设备模式（决定用例参数化）
    device_modes: Sequence[str] = field(default_factory=lambda: ("desktop",))
    # 页面对象：conftest 用它动态构造 fixture，避免根 conftest 硬编码某个项目。
    # 留空时按 pages/<slug>/<slug 去掉前缀>_page 猜一个（显式填更稳）。
    page_module: str = ""
    page_class: str = ""
    # 是否需要登录后才能进入目标页面
    needs_login: bool = True
    # 是否以「全屏窗口」捕获（仅桌面端有意义）。开启后捕获窗口 = 屏幕分辨率，
    # 且 Percy 渲染宽度对齐到该分辨率（见 resolve_render_widths），避免固定
    # 1440×900 窗口下 JS 固化的内联布局与云端按 1280 重渲染不一致导致的按钮错位。
    # 移动端(H5)不受影响。
    full_window: bool = False

    # ---- 由 key 推导的只读属性 ----

    @property
    def slug(self) -> str:
        """目录名 / 模块名 / marker 名（key 的安全标识符形式）。"""
        return slugify(self.key)

    @property
    def display_name(self) -> str:
        return self.name or self.key

    @property
    def tests_dir(self) -> str:
        return f"tests/{self.slug}"

    @property
    def pages_dir(self) -> str:
        return f"pages/{self.slug}"

    @property
    def marker_name(self) -> str:
        return self.slug

    @property
    def token_env_name(self) -> str:
        return self.token_env or f"PERCY_TOKEN_{self.slug.upper()}"

    @property
    def base_url_env_name(self) -> str:
        return f"PERCY_{self.slug.upper()}_BASE_URL"

    def resolve_base_url(self) -> str:
        """允许用环境变量临时覆盖地址（CI 切换测试环境时用）。
        返回值统一过 normalize_url()，缺协议头时自动补 http://。"""
        raw = os.environ.get(self.base_url_env_name, "") or self.base_url
        return normalize_url(raw)

    def resolve_credentials(self) -> tuple[str, str]:
        return (
            os.environ.get(self.user_env, self.default_user),
            os.environ.get(self.pass_env, self.default_pass),
        )

    def resolve_token(self) -> str:
        """取该项目的 Percy token（先读项目专属变量，再回退通用 PERCY_TOKEN）。"""
        return os.environ.get(self.token_env_name, "") or os.environ.get("PERCY_TOKEN", "")

    def validate(self) -> list[str]:
        """返回配置问题列表；空列表表示通过。不抛异常，交给调用方决定阻断还是告警。"""
        problems: list[str] = []
        if not self.resolve_base_url():
            problems.append(
                f"[{self.key}] 缺少 base_url（环境变量 {self.base_url_env_name}）"
            )
        if not self.resolve_token():
            problems.append(
                f"[{self.key}] 缺少 Percy token：请设置环境变量 {self.token_env_name}"
            )
        if self.needs_login and not all(self.resolve_credentials()):
            problems.append(
                f"[{self.key}] 缺少登录凭证：请设置 {self.user_env} / {self.pass_env}"
            )
        return problems

    def as_dict(self) -> dict:
        """给 run.ps1 / 调试输出用的可序列化视图。"""
        return {
            "key": self.key,
            "name": self.display_name,
            "slug": self.slug,
            "marker": self.marker_name,
            "token_env": self.token_env_name,
            "base_url_env": self.base_url_env_name,
            "base_url": self.resolve_base_url(),
            "device_modes": list(self.device_modes),
            "needs_login": self.needs_login,
            "has_token": bool(self.resolve_token()),
            "problems": self.validate(),
        }


# ---------------------------------------------------------------------------
# 项目注册表
# ---------------------------------------------------------------------------

PROJECTS: dict[str, ProjectConfig] = {
    # 桌面端 Web 项目：10666 后台系统，只跑桌面视口
    "XH-Esolution": ProjectConfig(
        key="XH-Esolution",
        name="XH-Esolution（桌面 Web）",
        base_url="",  # 由 .env 的 PERCY_XH_ESOLUTION_BASE_URL 提供
        token_env="PERCY_TOKEN_XH_ESOLUTION",
        user_env="PERCY_XH_ESOLUTION_USER",
        pass_env="PERCY_XH_ESOLUTION_PASS",
        default_user="",
        default_pass="",
        device_modes=("desktop",),
        page_module="pages.xh_esolution.home_page",
        page_class="HomePage",
        needs_login=True,
        full_window=True,  # 全屏窗口捕获：修复固定窗口下按钮错位
    ),
    # H5 移动端项目：Vant SPA，底部 tab 导航。
    # device_modes 只保留 mobile：桌面视口下的 H5 快照没有基线价值，
    # 却会白白翻倍用例数与 Percy 快照配额（Percy 按 snapshot 数计费）。
    # 需要 Web 视口时临时用 run.ps1 -Project Esolution_APP -Desktop 或改回 ("desktop","mobile")。
    "Esolution_APP": ProjectConfig(
        key="Esolution_APP",
        name="Esolution APP（H5 移动端 10888）",
        base_url="http://10.10.106.250:10888/pageLogin#/pageLogin",
        token_env="PERCY_TOKEN_ESOLUTION_APP",
        user_env="PERCY_TEST_USER",
        pass_env="PERCY_TEST_PASS",
        default_user="15029638837",
        default_pass="123456",
        device_modes=("mobile",),
        page_module="pages.esolution_app.login_page",
        page_class="LoginPage",
        needs_login=True,
    ),
    # 另一个桌面 Web 系统：10.10.106.250:10879，登录页在 #/loginPage
    # 设备形态按桌面 Web 处理（同 XH-Esolution）；full_window 开启全屏窗口捕获，
    # 避免固定窗口下 JS 内联布局错位。仅需登录页 + 登录后界面两张快照。
    "Web10879": ProjectConfig(
        key="Web10879",
        name="Web10879（桌面 Web，10.10.106.250:10879）",
        base_url="http://10.10.106.250:10879",  # 登录页在 #/loginPage，由页面对象拼接候选路径
        token_env="PERCY_TOKEN_WEB10879",
        user_env="PERCY_WEB10879_USER",
        pass_env="PERCY_WEB10879_PASS",
        default_user="root",
        default_pass="123456",
        device_modes=("desktop",),
        page_module="pages.web10879.home_page",
        page_class="HomePage",
        needs_login=True,
        full_window=True,  # 全屏窗口捕获，避免固定窗口下按钮错位
    ),
    # 新疆配电自动化接地预警辅助微应用：10.10.106.250:9095/xhdlfault/
    # Element UI 桌面 Web（无 hash 路由），登录页就是站点根路径 /xhdlfault/，
    # 登录成功跳转 /xhdlfault/HomePage/homePageView（localStorage 写 proAuthorization）。
    # 与 XH-Esolution / Web10879 同为桌面形态，开全屏窗口捕获。仅需两张快照
    # （登录页 + 登录后仪表盘）。
    "XHDL-Fault": ProjectConfig(
        key="XHDL-Fault",
        name="XHDL-Fault（新疆配电接地预警，10.10.106.250:9095）",
        base_url="http://10.10.106.250:9095/xhdlfault/",
        token_env="PERCY_TOKEN_XHDL_FAULT",
        user_env="PERCY_XHDL_FAULT_USER",
        pass_env="PERCY_XHDL_FAULT_PASS",
        # 注意：本账号密码结尾有一个英文句点，不可省略
        default_user="17868811839",
        default_pass="Hmdz1234.",
        device_modes=("desktop",),
        page_module="pages.xhdl_fault.home_page",
        page_class="HomePage",
        needs_login=True,
        full_window=True,  # 全屏窗口捕获，避免固定窗口下按钮错位
    ),
    # 配网保护定值在线管控微应用：10.10.106.250:14020/dzgk/
    # Element UI 桌面 Web（路径路由，非 hash）。登录页就是根路径 /dzgk/（必须带尾斜杠，
    # 由页面对象补回）；登录成功跳 /dzgk/manage/homePage。
    # 登录态 token 藏在 localStorage.sxdz 这个 JSON 串的 Authorization 字段里
    # （不是顶层 key），页面对象 _peek_token() 已专门适配。
    # 仅需两张快照：登录页 + 登录后仪表盘。
    "DZGK": ProjectConfig(
        key="DZGK",
        name="DZGK（配网保护定值在线管控，10.10.106.250:14020）",
        base_url="http://10.10.106.250:14020/dzgk/",
        token_env="PERCY_TOKEN_DZGK",
        user_env="PERCY_DZGK_USER",
        pass_env="PERCY_DZGK_PASS",
        default_user="15829944925",
        default_pass="123456",
        device_modes=("desktop",),
        page_module="pages.dzgk.home_page",
        page_class="HomePage",
        needs_login=True,
        full_window=True,  # 全屏窗口捕获，避免固定窗口下按钮错位
    ),
}

# 串行执行顺序（run.ps1 默认按此顺序逐项目跑）
PROJECT_ORDER: list[str] = [
    "XH-Esolution", "Esolution_APP", "Web10879", "XHDL-Fault", "DZGK",
]


def all_keys() -> list[str]:
    return [cfg.key for cfg in PROJECTS.values()]


def all_slugs() -> list[str]:
    return [cfg.slug for cfg in PROJECTS.values()]


def get(key: str) -> ProjectConfig:
    """按 key 取配置，支持别名：key（大小写不敏感）/ slug / marker。"""
    return resolve(key)


def resolve(name: str) -> ProjectConfig:
    """把任意写法（key / slug / marker / 大小写变体）解析成 ProjectConfig。"""
    if isinstance(name, ProjectConfig):
        return name
    target = slugify(name)
    for cfg in PROJECTS.values():
        if slugify(cfg.key) == target:
            return cfg
    raise KeyError(
        f"未注册的项目 {name!r}。已注册：{', '.join(all_keys())}"
        f"（新增项目请在 config/projects.py 的 PROJECTS 里登记）"
    )


def resolve_by_path(path_str: str) -> ProjectConfig | None:
    """根据测试文件路径反查所属项目（用于未显式指定 --project 时自动推断）。"""
    normalized = str(path_str).replace("\\", "/")
    for cfg in PROJECTS.values():
        if f"/tests/{cfg.slug}/" in normalized:
            return cfg
    return None


def resolve_render_widths(project_config, device) -> list[int] | None:
    """返回传给 percy_snapshot 的 widths；返回 None 表示沿用页面对象的 desktop_widths。

    - 移动端：返回 None（take_snapshot 在 mobile 下本就不传 widths，由 .percy.yml 控制）。
    - 桌面 + full_window：返回 [屏幕宽度]，使云端渲染宽度 == 捕获窗口宽度，
      杜绝「本地捕获 1440、云端按 1280 重渲染」带来的 JS 内联布局错位（按钮错位）。
    - 桌面 + 普通：返回 None，沿用 desktop_widths（如 [1280, 1440]）。
    """
    if device == "mobile":
        return None
    if getattr(project_config, "full_window", False):
        from config.runtime import detect_screen_size

        w, _ = detect_screen_size()
        return [w]
    return None


# ---------------------------------------------------------------------------
# CLI：供 run.ps1 读取单一数据源，避免 PowerShell 里重复解析规则
#   python -m config.projects            -> 打印全部项目元信息 JSON
#   python -m config.projects --resolve XH-Esolution  -> 打印规范化后的 key
# ---------------------------------------------------------------------------

def _main(argv: list[str]) -> int:
    if "--resolve" in argv:
        name = argv[argv.index("--resolve") + 1]
        try:
            print(resolve(name).key)
            return 0
        except KeyError as e:
            print(str(e), file=sys.stderr)
            return 1
    payload = {
        "order": PROJECT_ORDER,
        "projects": {cfg.key: cfg.as_dict() for cfg in PROJECTS.values()},
    }
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
