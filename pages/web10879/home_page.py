"""Web10879 页面对象（桌面 Web，10.10.106.250:10879，hash 路由登录页 #/loginPage）。

本系统是「未知 DOM」的新接入项目，故页面对象采用**最大化兼容**的定位策略：
- 登录表单用一组宽泛的 XPath 兜底（账号/密码/提交按钮按常见形态逐一尝试），
  第一个「存在且 enabled」的即生效；
- 登录态判据走本地存储 token 探测（lenient），避免把已登录误判成未登录；
- 登录页地址是 hash 路由 `#/loginPage`，`open_login_page` 会依次探测候选路径。

首次接入后若发现真实 DOM 与这些宽泛 XPath 不一致，只需微调下面的 *_XPATHS
常量即可，无需改动框架或 conftest。

说明：本项目 `full_window=True`，捕获窗口=屏幕分辨率、Percy 仅按该宽度单张渲染，
故按钮错位问题在框架层已规避；这里 desktop_widths 仅作兜底默认值。
"""

import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from pages.common.base_page import BasePage

# 目标站点（base_url 由 config/projects.py 提供，登录页是 hash 路由）
LOGIN_ROUTE = "#/loginPage"

# 按优先级匹配，第一个「存在且 enabled」的生效（DOM 未知，故尽量宽泛）
USERNAME_XPATHS = [
    "//input[@name='username']",
    "//input[contains(@placeholder,'账号') or contains(@placeholder,'用户') or contains(@placeholder,'手机')]",
    "//input[contains(@name,'user') or contains(@name,'account') or contains(@name,'phone')]",
    "//input[@type='text']",
]
PASSWORD_XPATHS = [
    "//input[@name='password']",
    "//input[@type='password']",
]
# 提交按钮：实测本系统是 Element UI，按钮 class 为 `login__submit`、文案为「登 录」（中间有空格）。
# 优先按具体 class 匹配；再用「同时含 登 与 录」（兼容中间空格/全角空格）兜底。
SUBMIT_XPATH = (
    "//button["
    "contains(@class,'login__submit') "
    "or (contains(.,'登') and contains(.,'录')) "
    "or contains(.,'Login') or contains(.,'Sign in') or contains(.,'Sign In') "
    "or contains(.,'提交') or contains(.,'进入')"
    "]"
)

# 常见登录态 token 键名（localStorage / sessionStorage 都扫一遍）
_TOKEN_KEYS = [
    "token", "access_token", "refresh_token", "auth", "authorization",
    "jwt", "session", "userToken", "TOKEN", "ACCESS_TOKEN", "Authorization",
    "tokenId", "sid", "ticket",
]


class HomePage(BasePage):
    # 桌面模式渲染宽度（full_window 时由 conftest 设为 [屏幕宽度]）；
    # 这里仅作为非 full_window 的兜底默认值。
    desktop_widths = [1440]
    # 本项目登录页可能自带调试浮层，先不注入额外隐藏 CSS（保持中性，避免误伤布局）
    percy_css = ""

    # ------------------------------------------------------------------
    # 打开页面 / 登录页
    # ------------------------------------------------------------------
    def open(self, base_url=None):
        """打开系统入口（统一落到登录页 hash 路由）。"""
        self.open_login_page(base_url)

    def open_login_page(self, base_url=None):
        """导航到登录页。

        base_url 来自 fixture（已归一化，形如 http://10.10.106.250:10879）。
        依次尝试候选路径，命中「有登录表单」的即停；都不命中则退回首候选。
        """
        base = (base_url or "").rstrip("/")
        candidates = [f"{base}/{LOGIN_ROUTE}", base] if base else [LOGIN_ROUTE, ""]
        last = candidates[-1]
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
            # 给 SPA 一点渲染时间
            time.sleep(1.5)
            if self._has_login_form():
                print(f"[debug] open_login_page: 命中登录表单 -> {url}", flush=True)
                return
        # 兜底：直接取首候选
        if last:
            try:
                self.driver.get(last)
            except Exception:
                pass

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
        """在「当前已处于登录页」的前提下完成登录：填账号密码 -> 点提交 -> 等待进入登录后。

        调用方（用例 / ensure_logged_in）需先 open_login_page 落到登录页。
        """
        self.wait_login_form_ready()
        groups = {
            "user": USERNAME_XPATHS,
            "password": PASSWORD_XPATHS,
            "submit": [SUBMIT_XPATH],
        }
        elements, frame = self.locate_elements(groups)
        if elements is None:
            raise Exception("未找到登录表单元素。诊断信息:\n" + self.diagnose())

        if frame is not None:
            self.driver.switch_to.frame(frame)

        self.fill_input(elements["user"], username, "账号")
        self.fill_input(elements["password"], password, "密码")
        self.click_el(elements["submit"], "登录按钮")

        self._wait_after_login(elements["user"], indicator_xpath)

        # 切回顶层文档再拍快照，确保截到完整页面
        self.driver.switch_to.default_content()

    def _wait_after_login(self, user_el, indicator_xpath=None, timeout=20):
        """best-effort 等待登录后页面：
        1) 给定登录后标志元素 XPath -> 等它出现；
        2) 否则等账号框失效(staleness)——SPA 登录成功常卸载原登录组件；
        3) 再否则等「密码框消失」（不卡在登录页）。全超时仅打印告警，不中断。
        """
        try:
            if indicator_xpath:
                WebDriverWait(self.driver, timeout).until(
                    EC.presence_of_element_located((By.XPATH, indicator_xpath))
                )
            else:
                try:
                    WebDriverWait(self.driver, timeout).until(EC.staleness_of(user_el))
                except Exception:
                    WebDriverWait(self.driver, 10).until(
                        lambda d: not self._has_login_form()
                    )
        except Exception:
            print("[warn] 未检测到明确的登录后信号，按兜底等待继续拍摄快照。", flush=True)
        time.sleep(2)  # 给登录后页面一点渲染时间

    # ------------------------------------------------------------------
    # 会话复用（整轮只登录一次）
    # ------------------------------------------------------------------
    def _peek_token(self):
        """扫描 localStorage / sessionStorage 里的常见 token 键，返回首个非空值。"""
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
        """是否已登录（供 ensure_logged_in 幂等判断，lenient 策略）。

        - 在登录路由页（hash 路由 `#/loginPage`）且探测不到任何 token -> 未登录；
        - 其它情况一律视为已登录（避免把已登录误判成未登录导致重复登录）。
        这一宽松判据适合「未知 DOM 首接」：不会因判据不准而把登录后页面当登录页重拍。
        若后续发现会把「登录失败」也当成已登录，可收紧判据（例如要求特定 token 键非空）。
        """
        try:
            url = self.driver.current_url or ""
            route = url.split("#", 1)[1] if "#" in url else url
            on_login_route = "loginpage" in route.lower()
            token = self._peek_token()
            if on_login_route and not token:
                return False
            return True
        except Exception as exc:
            print(f"[warn] web10879.is_logged_in 检测失败，按已登录处理: {exc}", flush=True)
            return True

    def ensure_logged_in(self, base_url, username, password):
        """幂等登录：已登录则直接返回（会话复用），否则打开登录页走完整登录流程。

        供 conftest 的 _session_login autouse fixture 调用，保证「先登录、后抓其他页面」。
        """
        if self.is_logged_in():
            print("[debug] web10879: 会话已登录，复用（本轮不再重复登录）", flush=True)
            return
        print("[debug] web10879: 会话未登录，执行登录", flush=True)
        self.open_login_page(base_url)
        self.login(username, password)
