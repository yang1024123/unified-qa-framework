"""XHDL-Fault 页面对象（桌面 Web，http://10.10.106.250:9095/xhdlfault/）。

系统：新疆配电自动化接地预警辅助微应用（Element UI + ECharts 单页应用）。

接入前已用 headless DOM 探测确认的实况（2026-09-22）
----------------------------------------------------
- 登录页就是**站点根路径** `http://10.10.106.250:9095/xhdlfault/`（无 hash 路由）；
- 登录表单（Element UI，输入框 id/name 均为空，**不能靠 id/name 定位**）：
    * 账号  input.el-input__inner[type=text][placeholder='账号']
    * 密码  input[type=password][placeholder='密码']
    * 提交  button.el-button.loginBtn，文案「登录」
    * 另有「记住密码」复选框（el-checkbox__original，不可见，不参与）
- 登录页无 iframe；
- 未登录态 localStorage 仅有 `isYunLogin=false`；
- 登录成功 -> 跳转 `/xhdlfault/HomePage/homePageView`，
  localStorage 写入 `proAuthorization`（JWT）/ `proUserInfo`（orgId 等）；
- 登录后首屏文案以「业务数据概览」开头（用于判断仪表盘已渲染）。

凭证注意：本账号密码**结尾带一个英文句点**——`Hmdz1234.`。
（实测 `Hmdz1234` 不带点会登录失败，务必不要漏掉末尾的 `.`）

本项目 `full_window=True`：捕获窗口=屏幕分辨率，Percy 按该宽度单张渲染，
与 XH-Esolution / Web10879 一致，避免固定窗口下 JS 内联布局错位。
"""

import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from pages.common.base_page import BasePage

# 登录页所在的兜底候选路径（本项目实测登录页就是根路径 `/xhdlfault/`，见 open_login_page）
LOGIN_CANDIDATES = ["login", "#/login", "#/loginPage"]

# 逐候选探测登录表单时的等待上限（秒）。SPA 首屏渲染慢，给足时间避免误判跳候选。
PROBE_TIMEOUT = 10

# 登录后 URL 特征（SPA 跳转到 /HomePage/homePageView）
HOME_URL_KEYWORD = "homepage"

# 登录后仪表盘首屏文案（用于等待渲染完成）
DASHBOARD_TEXT = "业务数据概览"

# 提交按钮：优先命中本系统实际的 class，再按文案兜底
SUBMIT_XPATHS = [
    "//button[contains(@class,'loginBtn')]",
    "//button[contains(.,'登录') or contains(.,'登 录')]",
    "//button[@type='submit']",
]

# 按优先级匹配，第一个「存在且 enabled」的生效
USERNAME_XPATHS = [
    "//input[@placeholder='账号']",
    "//input[contains(@placeholder,'账号')]",
    "//input[contains(@placeholder,'用户') or contains(@placeholder,'手机')]",
    "//input[contains(@class,'el-input__inner') and @type='text']",
    "//input[@name='username']",
    "//input[@type='text']",
]
PASSWORD_XPATHS = [
    "//input[@type='password']",
]

# 登录态 token 键名：本系统用 proAuthorization；其余为通用兜底
_TOKEN_KEYS = [
    "proAuthorization",
    "token", "access_token", "refresh_token", "auth", "authorization",
    "jwt", "userToken", "TOKEN", "Authorization", "tokenId",
]

# ---------------------------------------------------------------------------
# 顶部一级导航（登录后 HomePage-Header > .router > .router-item > .item）
# ---------------------------------------------------------------------------
# 2026-09-23 headless DOM 探测确认：顶部共 5 个一级导航，点击 = 切换路由（整页替换）。
# 值是该页面路由里可用于等待的片段。
FIRST_LEVEL_PAGES = {
    "业务数据概览": "homePageView",
    "接地故障分析": "PermanentFault",
    "母线故障": "busFault",
    "终端核查": "terminalVerification",
    "故障波形分析": "analysis",
    "终端管理": "terminalManage",   # 2026-10 系统升级后新增
    "事件列表": "eventList",        # 2026-11 系统升级后新增
}

# 「数据统计」是**带子路由的父级菜单**：点它不会跳转（无 click 处理器），
# 两个分栏只能按路由直达（已实测，直达后登录态仍在）。
DATA_STATISTICS_PAGES = {
    "数据中断统计": "HomePage/dataStatistics/dataInterrupt",
    "无图模线路统计": "HomePage/dataStatistics/noDiagramLine",
}


def _nav_item_xpath(title: str) -> str:
    """一级导航项的 XPath。

    坑：父级 `div.router-item` 也含 "item" 子串，直接用 `contains(@class,'item')`
    会先命中父级；这里用「空格包裹的 class token」精确匹配 `item`，排除 router-item。
    """
    return (
        "//div[contains(@class,'HomePage-Header')]"
        "//div[contains(concat(' ', normalize-space(@class), ' '), ' item ') "
        f"and normalize-space(.)='{title}']"
    )


class HomePage(BasePage):
    """登录页 + 登录后仪表盘。

    覆盖基类的 desktop_widths / percy_css：
    - desktop_widths 仅作非 full_window 的兜底（本项目 full_window=True，
      conftest 会把渲染宽度对齐到屏幕宽度）；
    - percy_css 留空：本系统无 vConsole 浮层，保持页面中性。
    """

    desktop_widths = [1440]
    percy_css = ""

    # ------------------------------------------------------------------
    # 打开页面 / 登录页
    # ------------------------------------------------------------------
    def open(self, base_url=None):
        """打开站点入口（本项目根路径即登录页）。"""
        self.open_login_page(base_url)

    def open_login_page(self, base_url=None):
        """导航到登录页：依次尝试候选路径，命中「有密码框」的即停。

        注意：`normalize_url()` 会把 base_url 结尾的 `/` 去掉，但本系统的入口是
        `/xhdlfault/`（带尾斜杠），故这里手动补回，避免多一次「无斜杠 -> 301 跳转」。
        """
        base = (base_url or "").rstrip("/")
        if base:
            candidates = [base + "/"] + [f"{base}/{p}" for p in LOGIN_CANDIDATES if p]
        else:
            candidates = [""]
        last = candidates[0]
        for url in candidates:
            if not url:
                continue
            try:
                self.driver.get(url)
            except TimeoutException as e:
                print(f"[warn] open_login_page: driver.get({url!r}) 超时，继续尝试下个候选: {e}",
                      flush=True)
            except Exception as e:
                print(f"[warn] open_login_page: driver.get({url!r}) 异常: {e}", flush=True)
            # 踩坑记录：SPA 首屏渲染慢，用固定 time.sleep(1.5) 判定「无登录表单」会误判，
            # 导致跳到次候选（曾落到 /xhdlfault/login 而不是真正的入口根路径）。
            # 故改为「每个候选最多等 PROBE_TIMEOUT 秒让密码框出现」。
            if self._wait_login_form(PROBE_TIMEOUT):
                print(f"[debug] open_login_page: 命中登录表单 -> {url}", flush=True)
                return
            print(f"[debug] open_login_page: {url} 未出现登录表单，尝试下个候选", flush=True)
        if last:
            try:
                self.driver.get(last)
            except Exception:
                pass

    def _wait_login_form(self, timeout=8):
        """等待密码框出现；出现返回 True，超时返回 False（不抛异常、不打印告警）。"""
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.XPATH, "//input[@type='password']"))
            )
            return True
        except Exception:
            return False

    def _has_login_form(self):
        """当前页面是否存在密码输入框（作为「这是登录页」的判据）。"""
        try:
            return bool(self.driver.find_elements(By.XPATH, "//input[@type='password']"))
        except Exception:
            return False

    def wait_login_form_ready(self, timeout=15):
        """等登录表单（密码框）出现；超时仅告警，不中断。"""
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.XPATH, "//input[@type='password']"))
            )
        except Exception as e:
            print(f"[warn] wait_login_form_ready: 登录表单未就绪（继续）: {e}", flush=True)

    # ------------------------------------------------------------------
    # 登录
    # ------------------------------------------------------------------
    def login(self, username, password, indicator_xpath=None):
        """在「当前已处于登录页」的前提下完成登录：填账号密码 -> 点登录 -> 等进入仪表盘。"""
        self.wait_login_form_ready()
        elements, frame = self.locate_elements({
            "user": USERNAME_XPATHS,
            "password": PASSWORD_XPATHS,
            "submit": SUBMIT_XPATHS,
        })
        if elements is None:
            raise Exception("未找到登录表单元素。诊断信息:\n" + self.diagnose())

        if frame is not None:
            self.driver.switch_to.frame(frame)
        try:
            self.fill_input(elements["user"], username, "账号")
            self.fill_input(elements["password"], password, "密码")
            self.click_el(elements["submit"], "登录按钮")
        finally:
            # 无论成功与否都切回顶层文档，确保后续快照截的是完整页面
            try:
                self.driver.switch_to.default_content()
            except Exception:
                pass

        self._wait_after_login(elements.get("user"), indicator_xpath)

    def _wait_after_login(self, user_el=None, indicator_xpath=None, timeout=25):
        """best-effort 等登录后仪表盘：
        1) 给定标志元素 XPath -> 等它出现；
        2) 否则等 URL 变为 /HomePage/... （本系统登录成功的确定信号）；
        3) 再否则等密码框消失。
        最后再等仪表盘首屏文案/图表渲染，超时均只告警不中断（由 conftest 复核兜底）。
        """

        def url_arrived(d):
            try:
                return HOME_URL_KEYWORD in (d.current_url or "").lower()
            except Exception:
                return False

        try:
            if indicator_xpath:
                WebDriverWait(self.driver, timeout).until(
                    EC.presence_of_element_located((By.XPATH, indicator_xpath))
                )
            else:
                WebDriverWait(self.driver, timeout).until(url_arrived)
        except Exception:
            print("[warn] 未等到 /HomePage 路由跳转，退化为等待登录框消失。", flush=True)
            try:
                WebDriverWait(self.driver, 10).until(lambda d: not self._has_login_form())
            except Exception:
                print("[warn] 登录表单仍未消失，按兜底等待继续拍摄快照。", flush=True)

        self.wait_dashboard_ready()

    def wait_dashboard_ready(self, timeout=25):
        """等仪表盘首屏文案出现（说明框架已渲染），再留一点时间给 ECharts/地图。
        超时仅告警，不中断。"""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: DASHBOARD_TEXT in (d.find_element(By.TAG_NAME, "body").text or "")
            )
            print(f"[debug] wait_dashboard_ready: 已渲染「{DASHBOARD_TEXT}」", flush=True)
        except Exception as e:
            print(f"[warn] wait_dashboard_ready: 未等到仪表盘文案（继续）: {e}", flush=True)
        time.sleep(4)  # 给 ECharts / 地图瓦片留渲染时间，保证快照稳定

    # ------------------------------------------------------------------
    # 一级页面导航（顶部 nav）
    # ------------------------------------------------------------------
    def wait_route(self, keyword, timeout=25):
        """等当前 URL 含指定路由片段；超时仅告警，不中断（由快照内容兜底）。"""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: keyword.lower() in (d.current_url or "").lower()
            )
            return True
        except Exception:
            print(f"[warn] wait_route: 未等到路由含 {keyword!r}，当前 {self.driver.current_url}",
                  flush=True)
            return False

    def wait_page_ready(self, settle=3.0):
        """等页面主内容容器出现，并留一点时间给表格/图表异步加载。"""
        try:
            WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".HomePage-content"))
            )
        except Exception as e:
            print(f"[warn] wait_page_ready: 未等到 .HomePage-content（继续）: {e}", flush=True)
        time.sleep(settle)

    def navigate_to(self, title, expect_route=None, timeout=25, settle=3.0):
        """点击顶部一级导航进入指定页面，等路由切换 + 内容渲染后返回。

        title: 导航文案，须是 FIRST_LEVEL_PAGES 的 key（如「母线故障」）。
        expect_route: 期望 URL 含有的路由片段，默认按 FIRST_LEVEL_PAGES 查表。
        """
        route = expect_route or FIRST_LEVEL_PAGES.get(title, "")
        el, _ = self.find_element_robust([_nav_item_xpath(title)], timeout)
        if el is None:
            raise Exception(
                f"未找到一级导航「{title}」（XPath={_nav_item_xpath(title)!r}）。"
                f"诊断信息:\n{self.diagnose()}"
            )
        self.click_el(el, f"一级导航「{title}」")
        if route:
            self.wait_route(route, timeout)
        self.wait_page_ready(settle)
        print(f"[debug] navigate_to: 已进入「{title}」-> {self.driver.current_url}", flush=True)

    def go_home(self, timeout=25):
        """回到「业务数据概览」首页。"""
        self.navigate_to("业务数据概览", timeout=timeout)

    def goto_route(self, base_url, route, settle=4.0, timeout=25):
        """按 SPA 路由直达页面（用于父级菜单下没有可点入口的分栏页）。

        背景：顶部「数据统计」是带子路由的父级菜单，点它不会跳转，
        其两个分栏 `数据中断统计` / `无图模线路统计` 只能路由直达。
        直达会整页重载，但 localStorage 里的 proAuthorization 仍在，无需重新登录。
        """
        base = (base_url or "").rstrip("/")
        url = f"{base}/{route.lstrip('/')}"
        self.driver.get(url)
        # 用路由最后一段做校验（如 dataInterrupt / noDiagramLine）
        self.wait_route(route.rstrip("/").split("/")[-1], timeout)
        self.wait_page_ready(settle)
        print(f"[debug] goto_route: 已打开「{route}」-> {self.driver.current_url}", flush=True)

    # ------------------------------------------------------------------
    # 会话复用（整轮只登录一次）
    # ------------------------------------------------------------------
    def _peek_token(self):
        """扫描 localStorage / sessionStorage 里的登录 token，返回首个非空值。"""
        try:
            return self.driver.execute_script(
                """
                try {
                  var keys = arguments[0];
                  var stores = [window.localStorage, window.sessionStorage];
                  for (var s = 0; s < stores.length; s++) {
                    var store = stores[s];
                    for (var i = 0; i < keys.length; i++) {
                      try {
                        var v = store.getItem(keys[i]);
                        if (v && v.length > 4) return v;
                      } catch (e) {}
                    }
                  }
                  return '';
                } catch (e) { return ''; }
                """,
                _TOKEN_KEYS,
            ) or ""
        except Exception:
            return ""

    def is_logged_in(self):
        """是否已登录（供 ensure_logged_in 幂等判断）。

        判据（按优先级）：
        1) 当前 URL 已是 /HomePage/... -> 已登录；
        2) localStorage 有 proAuthorization(JWT) 且当前页面没有密码框 -> 已登录；
        3) 否则视为未登录（例如停在根路径的登录页、且无 token）。
        """
        try:
            url = (self.driver.current_url or "").lower()
            if HOME_URL_KEYWORD in url:
                return True
            token = self._peek_token()
            if token and not self._has_login_form():
                return True
            return False
        except Exception as exc:
            print(f"[warn] xhdl_fault.is_logged_in 检测失败，按已登录处理: {exc}", flush=True)
            return True

    def ensure_logged_in(self, base_url, username, password):
        """幂等登录：已登录则直接返回（会话复用），否则打开登录页走完整登录流程。"""
        if self.is_logged_in():
            print("[debug] xhdl_fault: 会话已登录，复用（本轮不再重复登录）", flush=True)
            return
        print("[debug] xhdl_fault: 会话未登录，执行登录", flush=True)
        self.open_login_page(base_url)
        self.login(username, password)
