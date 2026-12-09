"""DZGK 页面对象（桌面 Web，http://10.10.106.250:14020/dzgk/）。

系统：配网保护定值在线管控微应用（Element UI + ECharts 单页应用）。

接入前用 headless DOM 探测确认的实况（2026-11-13）
--------------------------------------------------
- 登录页就是**站点根路径** `http://10.10.106.250:14020/dzgk/`（无 hash 路由，
  且必须带尾斜杠；`normalize_url()` 会吃掉尾斜杠，故这里手动补回）；
- 登录表单（Element UI，输入框无 id/name，**不能靠 id/name 定位**）：
    * 账号  input.el-input__inner[type=text][placeholder='账号']
    * 密码  input[type=password][placeholder='密码']
    * 记住账号 checkbox（el-checkbox__original，不参与）
    * 提交  button.el-button.login-btn.el-button--primary，文案「登录 」
  ⚠️ 按钮 class 是 **`login-btn`（连字符）**，不是 XHDL-Fault 的 `loginBtn`。
- 登录页无 iframe；未登录态 localStorage 只有 `loginByYun=false`；
- 登录成功 -> `http://10.10.106.250:14020/dzgk/manage/homePage`（路径路由，非 hash）；
- **登录态 token 不是顶层 key**：写在 `localStorage.sxdz` 这个 JSON 串的
  `Authorization` 字段里（形如 `{"menuCollapse":true,"theme":"blue","Authorization":"eyJ..."}`）。
  另有 `sessionStorage.orderCount`。`loginByYun` 登录前后都存在，不能当判据。
- 登录后首屏文案以「定值数据概览」开头（一级导航：基础数据/定值异动/定值管控/
  定值单列表/点表维护）。

本项目 `full_window=True`：捕获窗口=屏幕分辨率，Percy 按该宽度单张渲染，
与 XH-Esolution / Web10879 / XHDL-Fault 一致，避免固定窗口下 JS 内联布局错位。
"""

import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from pages.common.base_page import BasePage

# 登录页兜底候选路径（实测入口就是根路径 `/dzgk/`，见 open_login_page）
LOGIN_CANDIDATES = ["login", "#/login", "manage/login"]

# 逐候选探测登录表单的等待上限（秒）。SPA 首屏渲染慢，禁用固定 sleep 判定。
PROBE_TIMEOUT = 12

# 登录后 URL 特征（登录成功后所有页面都在 /dzgk/manage/... 下）
HOME_URL_KEYWORD = "/manage/"

# 登录后仪表盘首屏文案（用于等待渲染完成）
DASHBOARD_TEXT = "定值数据概览"

# 提交按钮：优先命中本系统实际的 class（注意是 login-btn 带连字符），再按文案兜底
SUBMIT_XPATHS = [
    "//button[contains(@class,'login-btn')]",
    "//button[contains(@class,'loginBtn')]",
    "//button[contains(.,'登录') or contains(.,'登 录')]",
    "//button[@type='submit']",
    "//button",
]

# 按优先级匹配，第一个「存在且 enabled」的生效
USERNAME_XPATHS = [
    "//input[@placeholder='账号']",
    "//input[contains(@placeholder,'账号')]",
    "//input[contains(@placeholder,'用户') or contains(@placeholder,'手机')]",
    "//input[@name='username' or @name='userName' or @name='account']",
    "//input[contains(@class,'el-input__inner') and @type='text']",
    "//input[@type='text']",
]
PASSWORD_XPATHS = [
    "//input[@type='password']",
]

# 顶层 token key 兜底（本系统实际走 sxdz JSON，见 _peek_token）
_TOKEN_KEYS = [
    "Authorization", "authorization", "token", "access_token", "refresh_token",
    "auth", "jwt", "userToken", "TOKEN", "tokenId", "proAuthorization",
]

# ---------------------------------------------------------------------------
# 模块页面地图（2026-11-13 headless 诊断确认）
# ---------------------------------------------------------------------------
# 顶部横向 Element UI 菜单：4 个 li.el-menu-item + 2 个 div.el-submenu__title。
# 点击一级菜单会由应用自动补齐 countyId/countyName/cityId/cityName（或 lineId 等）
# 查询参数，因此这里只记录「路由关键字」用于等待，不做完整 URL 比对。
MENU_ROUTES = {
    "定值数据概览": "homePage",
    "基础数据": "dataBase",
    "定值异动": "valueChange",
    "定值管控": "valueManage",
    "定值单列表": "valueList",
    "点表维护": "pointTable",
}

# 二级分栏（父菜单 hover 展开后的 li.el-menu-item），以及路由表里存在但顶部菜单
# 未暴露的页面。这些统一用 goto_route() 直达：诊断已验证 10/10 路由直达均成功、
# 登录态（localStorage.sxdz）保持、服务端会自动补默认区域参数。
SUB_PAGE_ROUTES = {
    "台账异动": "ledgerChange",       # 父菜单「定值异动」下
    "定值巡检": "lineCheck",          # 父菜单「定值异动」下，路由 title 为「线路巡检」
    "设备定值管理": "deviceValueManage",  # 父菜单「点表维护」下
    "定值单库": "valueDatabase",      # 仅存在于 Vue Router 路由表
}

# 页面渲染稳定等待：等完路由后再给 ECharts / Element 表格 / 单线图留的时间
PAGE_SETTLE = 3


class HomePage(BasePage):
    """登录页 + 登录后仪表盘。

    desktop_widths 仅作非 full_window 的兜底（本项目 full_window=True，
    conftest 会把渲染宽度对齐到屏幕宽度）；本系统无 vConsole 浮层，percy_css 留空。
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

        注意：`config.projects.normalize_url()` 会把 base_url 结尾的 `/` 去掉，
        但本系统入口是 `/dzgk/`（带尾斜杠），故这里手动补回，避免多一次 301。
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
            # 踩坑（XHDL-Fault 已验证）：SPA 首屏渲染可能 >1.5s，用固定 sleep 判定
            # 「无登录表单」会误判跳到次候选，故每个候选最多等 PROBE_TIMEOUT 秒。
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
        """等待密码框出现；出现返回 True，超时返回 False（不抛异常）。"""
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
        2) 否则等 URL 进入 /dzgk/manage/... （本系统登录成功的确定信号）；
        3) 再否则等密码框消失。
        最后等仪表盘首屏文案/图表渲染。超时均只告警不中断（由 conftest 复核兜底）。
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
            print("[warn] 未等到 /manage/ 路由跳转，退化为等待登录框消失。", flush=True)
            try:
                WebDriverWait(self.driver, 10).until(lambda d: not self._has_login_form())
            except Exception:
                print("[warn] 登录表单仍未消失，按兜底等待继续拍摄快照。", flush=True)

        self.wait_dashboard_ready()

    def wait_dashboard_ready(self, timeout=25):
        """等仪表盘首屏文案「定值数据概览」出现，再留时间给 ECharts/地图渲染。"""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: DASHBOARD_TEXT in (d.find_element(By.TAG_NAME, "body").text or "")
            )
            print(f"[debug] wait_dashboard_ready: 已渲染「{DASHBOARD_TEXT}」", flush=True)
        except Exception as e:
            print(f"[warn] wait_dashboard_ready: 未等到仪表盘文案（继续）: {e}", flush=True)
        time.sleep(4)  # 给 ECharts / 地图瓦片留渲染时间，保证快照稳定

    # ------------------------------------------------------------------
    # 模块页面导航
    # ------------------------------------------------------------------
    @staticmethod
    def _menu_xpath(title):
        """顶部横向菜单项：一级 li.el-menu-item 或带子项的 div.el-submenu__title。

        class 用 token 精确匹配（XHDL-Fault 踩过的坑：contains(@class,'item')
        会先命中父级容器）；文案用 normalize-space(.) 全等，避免误命中面包屑。
        """
        return (
            "//li[contains(concat(' ',normalize-space(@class),' '),' el-menu-item ') "
            "and normalize-space(.)='%s'] "
            "| //div[contains(@class,'el-submenu__title') and normalize-space(.)='%s']"
            % (title, title)
        )

    def wait_route(self, keyword, timeout=20):
        """等 URL 出现路由关键字；超时只告警不中断（由后续渲染等待兜底）。"""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: keyword.lower() in (d.current_url or "").lower()
            )
            return True
        except Exception as e:
            print(f"[warn] wait_route: 未等到路由关键字 {keyword!r}（继续）: {e}", flush=True)
            return False

    def wait_page_ready(self, keyword=None, timeout=20, settle=PAGE_SETTLE):
        """等页面稳定：可选等指定文案 -> document.readyState -> 固定 settle。

        本系统多为 Element 表格 + ECharts / 单线图，路由切换后 DOM 会二次渲染，
        固定留一点时间可避免拍到半张空表。
        """
        if keyword:
            try:
                WebDriverWait(self.driver, timeout).until(
                    lambda d: keyword in (d.find_element(By.TAG_NAME, "body").text or "")
                )
            except Exception as e:
                print(f"[warn] wait_page_ready: 未等到「{keyword}」（继续）: {e}", flush=True)
        try:
            WebDriverWait(self.driver, 10).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
        except Exception:
            pass
        time.sleep(settle)
        print(f"[debug] wait_page_ready: 页面就绪 -> {self.driver.current_url}", flush=True)

    def navigate_to(self, title, timeout=25):
        """按顶部菜单文案点击一级页面，等路由切换 + 渲染。

        菜单结构变化时自动回退到路由直达，避免用例因 DOM 微调而挂。
        """
        keyword = MENU_ROUTES.get(title)
        if not keyword:
            raise ValueError(f"未知一级菜单：{title}；已注册：{list(MENU_ROUTES)}")
        el, _frame = self.find_element_robust([self._menu_xpath(title)], timeout=10)
        if el is not None:
            self.click_el(el, f"菜单「{title}」")
            print(f"[debug] navigate_to: 点击菜单「{title}」 -> {self.driver.current_url}", flush=True)
        else:
            print(f"[warn] navigate_to: 未找到菜单「{title}」，回退路由直达", flush=True)
            self.goto_route(None, keyword)
            return
        self.wait_route(keyword, timeout)
        self.wait_page_ready()

    def goto_route(self, base_url, route):
        """路由直达（二级分栏 / 菜单未暴露的页面）。

        base_url 为站点入口 `.../dzgk/`，route 为 manage 下的纯路由名；
        应用会自动补默认区域参数，服务端有 history fallback，整页刷新不掉登录态
        （headless 诊断 10/10 路由直达均验证通过）。
        """
        route = route.lstrip("/")
        suffix = ("/" + route) if route.startswith("manage/") else ("/manage/" + route)
        base = (base_url or "").rstrip("/")
        if not base:
            cur = self.driver.current_url or ""
            idx = cur.find("/manage/")
            base = cur[:idx] if idx > 0 else ""
        url = base + suffix
        self.driver.get(url)
        print(f"[debug] goto_route: {url} -> {self.driver.current_url}", flush=True)
        self.wait_route(route.split("?")[0])
        self.wait_page_ready()

    def go_home(self, timeout=25):
        """回到「定值数据概览」首页。"""
        self.navigate_to("定值数据概览", timeout=timeout)

    # ------------------------------------------------------------------
    # 会话复用（整轮只登录一次）
    # ------------------------------------------------------------------
    def _peek_token(self):
        """扫描登录 token，返回首个非空值。

        本系统把 JWT 存在 `localStorage.sxdz` 这个 **JSON 串**的 `Authorization`
        字段里（不是顶层 key），所以先解析 sxdz，再按常规 key 兜底。
        """
        try:
            return self.driver.execute_script(
                """
                try {
                  var keys = arguments[0];
                  var stores = [window.localStorage, window.sessionStorage];
                  // 1) 本系统特有：sxdz JSON 里的 Authorization
                  for (var s = 0; s < stores.length; s++) {
                    try {
                      var raw = stores[s].getItem('sxdz');
                      if (raw) {
                        var o = JSON.parse(raw);
                        if (o && o.Authorization && o.Authorization.length > 4)
                          return o.Authorization;
                      }
                    } catch (e) {}
                  }
                  // 2) 常规顶层 key 兜底
                  for (var t = 0; t < stores.length; t++) {
                    for (var i = 0; i < keys.length; i++) {
                      try {
                        var v = stores[t].getItem(keys[i]);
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
        1) 当前 URL 已进入 `/dzgk/manage/...` -> 已登录；
        2) `sxdz.Authorization` 有 JWT 且当前页面没有密码框 -> 已登录；
        3) 否则视为未登录（停在登录页根路径、无 token）。
        """
        try:
            url = (self.driver.current_url or "").lower()
            if HOME_URL_KEYWORD in url:
                return True
            if self._peek_token() and not self._has_login_form():
                return True
            return False
        except Exception as exc:
            print(f"[warn] dzgk.is_logged_in 检测失败，按已登录处理: {exc}", flush=True)
            return True

    def ensure_logged_in(self, base_url, username, password):
        """幂等登录：已登录则直接返回（会话复用），否则打开登录页走完整登录流程。"""
        if self.is_logged_in():
            print("[debug] dzgk: 会话已登录，复用（本轮不再重复登录）", flush=True)
            return
        print("[debug] dzgk: 会话未登录，执行登录", flush=True)
        self.open_login_page(base_url)
        self.login(username, password)
