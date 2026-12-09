"""统一 pytest 根配置：一套 driver、一套登录态、一套可选视觉快照网关。

整合约定
--------
* 全局命令行选项与 WebDriver 创建**只有本文件一个入口**（沿用 autotest_framework
  的约定：子目录 conftest 只放业务 fixture，禁止重复注册选项 / 自行 new driver）。
* 顺序由**收集钩子 + fixture 状态契约**决定，不依赖 pytest-order 插件：
  unit 自检 -> functional 功能用例 -> visual 视觉用例；每个项目分组内
  @pytest.mark.login 的登录页用例强制置顶，其余按 order 数值细分。
* 视觉快照是可选旁路：默认 off 时所有 snapshot 调用 no-op（不 import percy、
  不连 agent、不需要 token）；功能用例逻辑完全不变。
* 登录态 session 级复用：视觉用例沿用「先拍未登录态、拍完统一登录、后续页面复用」
  的门禁；功能用例用 setup_driver（独立会话）或 logged_in_driver（共享登录态）。

目录职责（按用例类型分层，每层内再按系统分子目录）
--------
    tests/api          接口自动化用例（requests，按系统分子目录：xingbo / ztyxsjsji…）
    tests/db           数据库用例（PyMySQL 查询 + Excel 报表：nx…）
    tests/ui           UI 自动化用例（Selenium，按系统分子目录：xunjian_web / xj_dz…）
    tests/visual       视觉快照用例（5 个站点，自动打 visual marker，登录门禁 + percy 上传）

框架健康检查：pytest --collect-only（导入/marker 错误即暴露）+ 任一条业务用例。
"""
from __future__ import annotations

import importlib

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import projects as registry          # noqa: E402
from config.settings import Settings             # noqa: E402
from core import no_proxy                        # noqa: E402  import 即生效
from core import percy_gateway as gwmod          # noqa: E402
from core.driver_factory import (                # noqa: E402
    create_driver, screen_size, DESKTOP_WINDOW, MOBILE_WIDTH,
)
from core.percy_gateway import SnapshotGateway, VisualRecorder  # noqa: E402


# ---------------------------------------------------------------------------
# 命令行选项
# ---------------------------------------------------------------------------
def pytest_addoption(parser):
    g = parser.getgroup("unified-qa", "统一框架选项")

    g.addoption("--browser", default=Settings.BROWSER, help="浏览器类型（默认 chrome）")
    g.addoption("--headless", action="store_true", default=False, help="强制无头")
    g.addoption("--headed", action="store_true", default=False, help="强制有界面（调试）")

    # ★ 可选视觉快照的四个开关
    g.addoption("--percy", choices=gwmod.MODES, default=None,
                help="off=不采集(默认) / on=上传Percy / local=只存本地截图")
    g.addoption("--percy-scope", choices=gwmod.SCOPES, default=None,
                help="marked=仅 visual 标记用例(默认) / all=所有用例")
    g.addoption("--percy-strict", action="store_true", default=False,
                help="Percy 环境未就绪时直接失败（CI 用；默认降级本地截图不阻断）")
    g.addoption("--percy-project", default=None,
                help="指定本次上传的 Percy 项目 key（决定注入哪个 token）")
    g.addoption("--percy-name-filter", default=None,
                help="只上传名称匹配该正则的快照，用于精确挑选某一张")
    g.addoption("--skip-visual", action="store_true", default=False,
                help="跳过整组视觉用例（只跑功能用例）")

    # 站点 / 设备 / 演示
    g.addoption("--project", default="", help="只运行指定站点的用例")
    g.addoption("--mobile", action="store_true", default=False, help="移动设备模拟")
    g.addoption("--desktop", action="store_true", default=False, help="桌面视口")
    g.addoption("--slowmo", type=float, default=None, metavar="SEC", help="每步停顿秒数")
    g.addoption("--demo", action="store_true", default=False,
                help="等价于 --headed --slowmo 1（肉眼观察，快照不上传）")


def _opt(config, name, default=None):
    """安全读取选项：插件缺失 / 未注册时回退默认值。"""
    try:
        return config.getoption(name, default=default)
    except Exception:
        return default


def resolve_config(config) -> dict:
    """命令行 > 环境变量/.env > 代码默认值，只解析一次并缓存。"""
    cached = getattr(config, "_unified_qa_cfg", None)
    if cached is not None:
        return cached

    demo = bool(_opt(config, "--demo", False))
    headless_opt = bool(_opt(config, "--headless", False))
    headed_opt = bool(_opt(config, "--headed", False)) or demo
    if headed_opt:
        headless = False
    elif headless_opt:
        headless = True
    else:
        headless = Settings.HEADLESS

    mode = _opt(config, "--percy", None) or Settings.PERCY_MODE
    if demo:
        mode = "off"        # 演示模式不上传，避免污染 build
    slowmo = _opt(config, "--slowmo", None)
    slowmo = max(float(slowmo or Settings.SLOWMO), 1.0) if demo else float(slowmo or Settings.SLOWMO)

    cfg = {
        "browser": _opt(config, "--browser", Settings.BROWSER),
        "headless": headless,
        "slowmo": slowmo,
        "percy_mode": mode,
        "percy_scope": _opt(config, "--percy-scope", None) or Settings.PERCY_SCOPE,
        "percy_strict": bool(_opt(config, "--percy-strict", False)) or Settings.PERCY_STRICT,
        "percy_project": _opt(config, "--percy-project", None) or Settings.PERCY_PROJECT,
        "name_filter": _opt(config, "--percy-name-filter", None) or Settings.PERCY_NAME_FILTER,
        "skip_visual": bool(_opt(config, "--skip-visual", False)) or Settings.SKIP_VISUAL,
        "project": _opt(config, "--project", "") or "",
        "mobile": bool(_opt(config, "--mobile", False)),
        "desktop": bool(_opt(config, "--desktop", False)),
    }
    config._unified_qa_cfg = cfg
    return cfg


def pytest_configure(config):
    """把 --slowmo / --demo 同步给功能侧页面对象的演示高亮（core.base_page）。"""
    from core import base_page as ui_base

    ui_base.ACTIVE_SLOWMO = resolve_config(config)["slowmo"]


def pytest_report_header(config):
    cfg = resolve_config(config)
    lines = [
        f"[unified-qa] Percy 模式={cfg['percy_mode']} 范围={cfg['percy_scope']} "
        f"项目={cfg['percy_project'] or '(未指定)'}",
        f"[unified-qa] 浏览器={cfg['browser']} headless={cfg['headless']} "
        f"driver 入口=core.driver_factory.create_driver",
    ]
    if no_proxy.NOTE:
        lines.append(f"[unified-qa] {no_proxy.NOTE}")
    return lines


# ---------------------------------------------------------------------------
# 项目 / 设备
# ---------------------------------------------------------------------------
def _node_path(node) -> str:
    return str(getattr(node, "path", None) or getattr(node, "fspath", ""))


def _norm_path(path) -> str:
    """统一成 / 开头、正斜杠的绝对路径形态，兼容相对路径与 Windows 盘符。"""
    return "/" + str(path).replace("\\", "/").lstrip("/")


def _project_of_path(path: str):
    """兼容 tests/visual/<slug>/ 与旧结构 tests/<slug>/ 两种路径。"""
    normalized = _norm_path(path).replace("/tests/visual/", "/tests/")
    return registry.resolve_by_path(normalized)


@pytest.fixture(scope="session")
def project_config(request):
    cfg = resolve_config(request.config)
    if cfg["project"]:
        try:
            return registry.resolve(cfg["project"])
        except KeyError as exc:
            pytest.exit(str(exc), returncode=2)
    for item in getattr(request.session, "items", None) or []:
        found = _project_of_path(_node_path(item))
        if found:
            return found
    return None


@pytest.fixture(scope="session")
def device(project_config, request):
    """设备模式：--mobile / --desktop 显式指定，否则取该项目的第一个模式。

    与旧 percy 工程不同，这里不做隐式参数化（会连带把功能用例也参数化）。
    要跑两种视口就分两次运行，正好契合「一次 percy exec 只上传一个项目」。
    """
    cfg = resolve_config(request.config)
    if cfg["mobile"]:
        return "mobile"
    if cfg["desktop"]:
        return "desktop"
    modes = list(getattr(project_config, "device_modes", ()) or ("desktop",))
    return modes[0] if modes else "desktop"


@pytest.fixture
def base_url(project_config):
    return project_config.resolve_base_url() if project_config else ""


@pytest.fixture
def credentials(project_config):
    return project_config.resolve_credentials() if project_config else ("", "")


# ---------------------------------------------------------------------------
# ★ 可选视觉快照：会话级网关 + function 级 recorder
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session", autouse=True)
def _percy_runtime(request):
    """autouse：保证老页面对象的兼容入口在整个会话里都能拿到同一个网关。"""
    cfg = resolve_config(request.config)
    gateway = SnapshotGateway(
        mode=cfg["percy_mode"],
        scope=cfg["percy_scope"],
        report_dir=Settings.REPORT_DIR,
        project=cfg["percy_project"],
        strict=cfg["percy_strict"],
        name_filter=cfg["name_filter"],
    )
    gwmod.set_active(gateway)
    request.config._unified_qa_gateway = gateway
    yield gateway
    report = gateway.write_report({"headless": cfg["headless"], "device": "session"})
    counts = gateway.summary()
    print(
        f"\n[unified-qa] 快照台账：上传 {counts['uploaded']} / 本地 {counts['local']} / "
        f"跳过 {counts['skipped']} / 失败 {counts['failed']} -> {report}",
        flush=True,
    )
    gwmod.set_active(None)


@pytest.fixture
def percy_gateway(request):
    return request.config._unified_qa_gateway


@pytest.fixture
def visual(request):
    """用例里显式调用 visual.snapshot("页面名")；关闭时是零成本 no-op。

    driver 按需获取：纯 API 用例请求本 fixture 不会启动浏览器；已有会话 driver
    时自动复用，也可以用 visual.snapshot(..., driver=setup_driver) 显式指定。
    """
    return VisualRecorder(
        request.config._unified_qa_gateway,
        request.node,
        driver_provider=lambda: getattr(request.config, "_unified_qa_driver", None),
    )


def pytest_runtest_setup(item):
    """把当前用例的 marker 放进网关上下文，供老页面对象的兼容入口判定 scope。"""
    gwmod.set_context(
        marks=tuple(m.name for m in item.iter_markers()),
        test=item.nodeid,
    )


def pytest_runtest_teardown(item, nextitem):
    gwmod.clear_context()


# ---------------------------------------------------------------------------
# WebDriver：唯一创建入口
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def driver(request, device, project_config):
    """session 级共享浏览器；整轮只启动一次，功能/视觉用例共用登录态。"""
    cfg = resolve_config(request.config)
    full_window = bool(getattr(project_config, "full_window", False))
    if device == "desktop" and full_window:
        window = screen_size()
    else:
        window = (Settings.DESKTOP_WIDTH, Settings.DESKTOP_HEIGHT)
    print(f"[unified-qa] 启动浏览器 device={device} window={window}", flush=True)
    # 窗口策略：功能轮（api/db/ui）最大化——功能页列多，固定 1440x900 会
    # 横向滚动导致部分列（写入次数等）读不到；visual 轮保持固定宽度
    # （与 Percy 云端渲染 widths 对齐，full_window 项目的例外在前面已处理）。
    # --start-maximized 对 headed/headless=new 一致生效，保证两种模式
    # 布局相同、执行结果一致。
    session_items = getattr(request.session, "items", []) or []
    has_visual = any(it.get_closest_marker("visual") for it in session_items)
    want_max = device == "desktop" and not has_visual
    print(f"[unified-qa] 窗口策略: maximize={want_max} "
          f"(visual 本轮={'有' if has_visual else '无'})", flush=True)
    drv = create_driver(
        browser=cfg["browser"], headless=cfg["headless"],
        mobile=(device == "mobile"), window_size=window,
        timeout=Settings.CHROME_TIMEOUT, maximize=want_max,
    )
    if want_max and not cfg["headless"]:
        # headed 下再显式最大化一次（--start-maximized 的双保险）
        try:
            drv.maximize_window()
            print("[unified-qa] 浏览器窗口已最大化", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 窗口最大化失败（忽略）: {exc}", flush=True)
    request.config._unified_qa_driver = drv
    yield drv
    try:
        drv.quit()
        print("[unified-qa] 浏览器已关闭", flush=True)
    except Exception as exc:
        print(f"[warn] 关闭浏览器失败（忽略）: {exc}", flush=True)


@pytest.fixture(scope="session")
def session_driver(driver):
    """autotest_framework 习惯的 fixture 名，别名到统一 session driver。"""
    return driver


@pytest.fixture(scope="function")
def setup_driver(request):
    """function 级独立 driver：登录/退出等需要干净会话的功能用例使用。"""
    cfg = resolve_config(request.config)
    drv = create_driver(
        browser=cfg["browser"], headless=cfg["headless"],
        mobile=False, window_size=(Settings.DESKTOP_WIDTH, Settings.DESKTOP_HEIGHT),
        timeout=Settings.CHROME_TIMEOUT,
    )
    yield drv
    try:
        drv.quit()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 视觉页面对象 / 登录门禁（只对 tests/visual 生效，不拖累功能用例）
# ---------------------------------------------------------------------------
@pytest.fixture
def page(driver, device, project_config, request):
    if not project_config or not project_config.page_module or not project_config.page_class:
        pytest.skip("未判定所属站点 / 站点未配置页面对象，跳过该视觉用例")
    module = importlib.import_module(project_config.page_module)
    obj = getattr(module, project_config.page_class)(
        driver, mobile=(device == "mobile"), slowmo=resolve_config(request.config)["slowmo"]
    )
    if device == "desktop" and getattr(project_config, "full_window", False):
        obj.render_widths = [screen_size()[0]]
    return obj


@pytest.fixture
def login_page(page):
    return page


@pytest.fixture(scope="session")
def login_state(request):
    state = getattr(request.session, "_unified_login_state", None)
    if state is None:
        state = {"done": False, "error": None, "reported": False}
        request.session._unified_login_state = state
    return state


@pytest.fixture(autouse=True)
def _session_login(request, project_config, credentials, base_url, login_state):
    """视觉用例的「先拍未登录态、再统一登录」门禁。

    用 getfixturevalue 按需取 page，避免 autouse 把 unit/functional 用例也拖进
    页面对象与浏览器初始化。
    """
    path = _norm_path(_node_path(request.node))
    if "/tests/visual/" not in path or not project_config or not project_config.needs_login:
        yield
        return

    page_obj = request.getfixturevalue("page")
    is_login_case = bool(request.node.get_closest_marker("login"))

    if is_login_case:
        yield
        followups = [
            it for it in (getattr(request.session, "items", None) or [])
            if "/tests/visual/" in _norm_path(_node_path(it))
            and not it.get_closest_marker("login")
        ]
        if not followups:
            return
        try:
            page_obj.ensure_logged_in(base_url, *credentials)
            login_state["done"] = True
            print("[unified-qa] 登录页用例结束，会话已完成登录", flush=True)
        except Exception as exc:
            login_state["error"] = str(exc)
            print(f"[error] 登录失败，后续视觉用例将被跳过：{exc}", flush=True)
        return

    if login_state["error"]:
        if login_state["reported"]:
            pytest.skip(f"登录阶段已失败：{login_state['error']}")
        login_state["reported"] = True
        pytest.fail(f"登录阶段失败，后续页面不再拍摄：{login_state['error']}")

    try:
        page_obj.ensure_logged_in(base_url, *credentials)
        login_state["done"] = True
    except Exception as exc:
        login_state["error"] = str(exc)
        login_state["reported"] = True
        pytest.fail(f"登录失败：{exc}")
    yield


# ---------------------------------------------------------------------------
# 收集钩子：分层、标记、排序、跨项目约束
# ---------------------------------------------------------------------------
def _suite_of(item) -> str:
    """按目录判定用例类型：api / db / ui / visual。"""
    p = _norm_path(_node_path(item))
    if "/tests/visual/" in p:
        return "visual"
    if "/tests/api/" in p:
        return "api"
    if "/tests/db/" in p:
        return "db"
    if "/tests/ui/" in p:
        return "ui"
    return "ui"


def _order_of(item):
    for mark in item.iter_markers(name="order"):
        if mark.args:
            try:
                return float(mark.args[0])
            except (TypeError, ValueError):
                return float("inf")
    return None


def pytest_collection_modifyitems(session, config, items):
    cfg = resolve_config(config)
    # 分层优先：api / db（不启浏览器，先出结果）-> ui -> visual
    suite_order = ("api", "db", "ui", "visual")

    selected_slug = None
    if cfg["project"]:
        try:
            selected_slug = registry.resolve(cfg["project"]).slug
        except KeyError:
            selected_slug = registry.slugify(cfg["project"])

    kept = []
    for item in items:
        suite = _suite_of(item)
        # 自动分层标记：老视觉用例一行不改也能被 scope=marked 识别
        item.add_marker(getattr(pytest.mark, suite))
        project = _project_of_path(_node_path(item))
        if selected_slug and project and project.slug != selected_slug:
            continue
        if suite == "visual" and cfg["skip_visual"]:
            item.add_marker(pytest.mark.skip(reason="--skip-visual：本轮只跑功能用例"))
        kept.append(item)

    # xunjian_web 按业务顺序执行：登录 -> 用户 -> 角色 -> holter
    # （pytest 默认文件名字母序 h<l<r<u 会把 holter 排最前，业务上不合理；
    #   登录用例的独立浏览器登录会触发单点互踢，所以它必须在前且跑完后由
    #   restore_session_token 恢复主会话，再执行 user/role/holter）
    xj_order = {"xunjian_login_test": 0, "xunjian_user_manage_test": 1,
                "xunjian_role_manage_test": 2, "holter_aging_test": 3}

    def _xj_rank(item):
        import os as _os
        name = _os.path.basename(_node_path(item)).replace(".py", "")
        return xj_order.get(name, 99)

    xj_items = [it for it in kept if "xunjian_web" in str(_node_path(it)).replace("\\", "/")]
    if len(xj_items) >= 2:
        xj_sorted = sorted(xj_items, key=_xj_rank)
        it = iter(xj_sorted)
        kept = [next(it) if "xunjian_web" in str(_node_path(o)).replace("\\", "/") else o
                for o in kept]
    items[:] = kept

    # 层内按站点/系统分组，组内登录页置顶、其余按 order
    project_keys = set()
    ordered = []
    for suite in suite_order:
        suite_items = [it for it in items if _suite_of(it) == suite]
        groups: dict[str, list] = {}
        keys: list[str] = []
        for item in suite_items:
            project = _project_of_path(_node_path(item))
            key = project.key if project else "(功能/自检)"
            project_keys.add(key)
            groups.setdefault(key, []).append(item)
            if key not in keys:
                keys.append(key)
        for key in keys:
            group = groups[key]
            login = [it for it in group if it.get_closest_marker("login")]
            others = [it for it in group if not it.get_closest_marker("login")]
            others.sort(key=lambda it: (1, float("inf")) if _order_of(it) is None
                        else (0, _order_of(it)))
            ordered.extend(login + others)
    items[:] = ordered

    if cfg["percy_mode"] == "on" and len(project_keys) > 1:
        print(
            "[warn] 本次收集到多个站点的用例，而一次 percy exec 只能绑定一个 token；"
            "建议用 --project 分次运行（或 python run.py --project <KEY> --percy on）",
            flush=True,
        )


def pytest_sessionfinish(session, exitstatus):
    state = getattr(session, "_unified_login_state", None)
    if state and state["error"]:
        print(f"\n[error] 登录门禁：本轮登录失败，后续视觉快照未采集：{state['error']}", flush=True)
