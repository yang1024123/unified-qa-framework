"""新 Web 项目页面对象（桌面浏览器形态）。

沿用 pages/common/base_page.py 的通用能力（iframe 回退定位、JS 兜底填写/点击、
长截图分段、底部 fixed 栏 pin 处理），这里只声明本项目差异：
- 桌面渲染宽度 1280 / 1440（不做移动设备模拟）
- 无 vConsole 浮层，percy_css 留空
- 登录表单定位走通用 XPath 优先级列表，若新项目 DOM 特殊，改下面的常量即可
"""

import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

from config.projects import normalize_url
from pages.common.base_page import BasePage


# TODO: 若新项目账号/密码框不是下面这些特征，按实际 DOM 调整（可用浏览器 F12 复制 XPath）
USERNAME_XPATHS = [
    "//input[@name='username']",
    "//input[@type='text'][not(@readonly)]",
    "//input[contains(@placeholder,'账号') or contains(@placeholder,'用户名') "
    "or contains(@placeholder,'手机') or contains(@placeholder,'邮箱')]",
    "//input[contains(@name,'user') or contains(@name,'account') or contains(@name,'phone')]",
]
PASSWORD_XPATHS = [
    "//input[@name='password']",
    "//input[@type='password']",
]
SUBMIT_XPATH = "//button[contains(.,'登录')] | //button[contains(.,'登 录')]"

# 登录页「渲染完成」的判据：提交按钮存在即可（Element UI 的输入框是 el-input__inner，
# 动态 id 如 el-id-2735-4 每次刷新都变，不能拿来定位，只能靠 name / type）。
LOGIN_READY_XPATHS = [SUBMIT_XPATH]


class HomePage(BasePage):
    """新项目首页/登录后首页。

    desktop_widths / percy_css 覆盖基类默认值，实现「同一套框架、不同项目不同渲染参数」。
    """

    desktop_widths = [1280, 1440]
    percy_css = ""

    def open(self, url):
        """打开目标地址。page_load_strategy='eager' 下仍可能因慢资源触发超时，
        只要 DOM 已可用就继续，不无限重试。

        注意：url 必须带协议头（`http://` / `https://`）。传 `10.10.106.250:10666`
        这种裸地址，Chrome 会抛 InvalidArgumentException: invalid argument，
        报错信息里完全看不出是 URL 缺协议。这里做一次归一化和前置校验，
        并在失败时给出可直接照做的修复提示。
        """
        url = normalize_url(url)
        if not url:
            raise ValueError(
                "xh_esolution：base_url 为空。请在 .env 设置 "
                "PERCY_XH_ESOLUTION_BASE_URL=http://<host>:<port>"
            )
        if not url.startswith(("http://", "https://")):
            raise ValueError(
                f"xh_esolution：base_url 必须以 http:// 或 https:// 开头，当前为 {url!r}"
            )
        print(f"[debug] xh_esolution.open: navigating to {url}", flush=True)
        try:
            self.driver.get(url)
        except TimeoutException as e:
            print(f"[warn] xh_esolution.open: driver.get 超时，继续检查页面可用性: {e}", flush=True)
        except WebDriverException as e:
            raise RuntimeError(
                f"xh_esolution：打开 {url} 失败。\n"
                f"原始错误：{e}\n"
                "排查方向：① 地址是否带 http://；② 本机能否 ping 通该内网地址；"
                "③ Chrome/chromedriver 版本是否匹配。"
            ) from e
        print(f"[debug] xh_esolution.open: current_url = {self.driver.current_url}", flush=True)
        try:
            print(
                "[debug] xh_esolution.open: readyState =",
                self.driver.execute_script("return document.readyState;"),
                flush=True,
            )
        except Exception as e:
            print(f"[warn] xh_esolution.open: 读取 readyState 失败（继续）: {e}", flush=True)
        # 演示模式下停一下，肉眼确认打开的是预期页面
        self.demo_step(f"已打开页面 -> {url}")

    def _has_login_form(self):
        """当前页面是否存在「账号 + 密码 + 提交」三件套（用于探测登录页）。"""
        groups = {
            "user": USERNAME_XPATHS,
            "password": PASSWORD_XPATHS,
            "submit": [SUBMIT_XPATH],
        }
        elements, frame = self.locate_elements(groups)
        return elements is not None

    def ensure_login_page(self, base_url, candidates=None):
        """打开登录页。

        很多后台系统根路径不会直接落到登录表单（例如 10666 的登录页在 /login），
        直接 driver.get(base_url) 会拿到 404 / 首页壳，下一步 login() 必然失败。
        这里依次尝试常见登录路径，命中「账号+密码+提交」三件套就停下。
        返回最终可用的 URL。
        """
        base_url = normalize_url(base_url)
        tried = [base_url] if candidates is None else list(candidates)
        if candidates is None:
            tried += [f"{base_url}/login", f"{base_url}/#/login", f"{base_url}/login.html"]

        for url in tried:
            self.open(url)
            if self._has_login_form():
                print(f"[debug] xh_esolution.ensure_login_page: 命中登录页 {url}", flush=True)
                return url
            print(f"[warn] xh_esolution.ensure_login_page: {url} 未找到登录表单，尝试下一个", flush=True)

        raise RuntimeError(
            f"xh_esolution：在 {tried} 均未找到登录表单。\n"
            "请在 config/projects.py 里把 base_url 直接写成登录页完整地址，"
            "或按实际 DOM 修改 pages/xh_esolution/home_page.py 里的 USERNAME_XPATHS / "
            "PASSWORD_XPATHS / SUBMIT_XPATH。\n当前页面诊断:\n" + self.diagnose()
        )

    def wait_login_form_ready(self, timeout=20):
        """等登录页渲染稳定后再拍快照，避免截到「输入框还没撑开」的中间态。

        后台系统（Element UI）首屏常有入场动画 / 字体异步加载，driver.get 返回时
        DOM 已存在但布局还在动，直接拍会得到和基线不一致的假 diff。这里等三件事：
        ① 提交按钮出现；② document.readyState == complete；③ 连续两次量到的
        登录按钮位置不再变化（布局收敛）。任一环节超时只告警不中断。
        """
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.XPATH, SUBMIT_XPATH))
            )
        except Exception as e:
            print(f"[warn] xh_esolution: 等待登录按钮超时（继续）: {e}", flush=True)

        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script("return document.readyState;") == "complete"
            )
        except Exception as e:
            print(f"[warn] xh_esolution: 等待 readyState 超时（继续）: {e}", flush=True)

        # 布局收敛检测：登录按钮的 boundingBox 连续两次一致即认为稳定
        last_box = None
        for _ in range(10):
            try:
                el, frame = self.find_element_robust(LOGIN_READY_XPATHS, timeout=3)
                box = None if el is None else el.rect
            except Exception:
                box = None
            if box is not None and box == last_box:
                break
            last_box = box
            time.sleep(0.3)

    def open_login_page(self, base_url, candidates=None):
        """打开登录页并等待渲染稳定（专用于「登录页快照」）。

        与 ensure_login_page 的区别：后者定位到登录页就立刻返回，是给 login() 用的；
        这里还要多等一步布局收敛，否则拍出来的快照可能处在入场动画中间。
        返回最终命中的登录页 URL。
        """
        url = self.ensure_login_page(base_url, candidates)
        self.wait_login_form_ready()
        self.demo_step(f"登录页已就绪 -> {url}")
        return url

    def login(self, username, password, indicator_xpath=None, timeout=20):
        """通用登录流程：定位表单 -> 填写 -> 提交 -> 等待登录后信号。

        表单可能位于 iframe 内，locate_elements 会自动逐层回退查找。
        """
        groups = {
            "user": USERNAME_XPATHS,
            "password": PASSWORD_XPATHS,
            "submit": [SUBMIT_XPATH],
        }
        elements, frame = self.locate_elements(groups)
        if elements is None:
            raise Exception("新项目：未找到登录表单元素。诊断信息:\n" + self.diagnose())

        if frame is not None:
            self.driver.switch_to.frame(frame)

        self.fill_input(elements["user"], username, "账号")
        self.fill_input(elements["password"], password, "密码")
        self.click_el(elements["submit"], "登录按钮")
        self._wait_after_login(elements["user"], indicator_xpath, timeout)

        # 切回顶层文档再拍快照，确保截到完整页面
        self.driver.switch_to.default_content()

    def _wait_after_login(self, user_el, indicator_xpath=None, timeout=20):
        """best-effort 等待登录后页面：优先等指标元素，其次等账号框失效，最后等 URL 变化。
        全部超时仅告警不中断（避免偶发慢加载直接判失败）。"""
        try:
            if indicator_xpath:
                WebDriverWait(self.driver, timeout).until(
                    EC.presence_of_element_located((By.XPATH, indicator_xpath))
                )
            else:
                try:
                    WebDriverWait(self.driver, timeout).until(EC.staleness_of(user_el))
                except Exception:
                    print("[warn] xh_esolution: 未检测到账号框失效，改为等待页面稳定", flush=True)
        except Exception as e:
            print(f"[warn] xh_esolution: 未检测到明确的登录后信号，按兜底等待继续: {e}", flush=True)
        time.sleep(2)  # 给登录后页面一点渲染时间

    # ---------- 会话复用（整轮只登录一次）----------
    def is_logged_in(self):
        """是否已登录（供 ensure_logged_in 幂等判断）。

        实测（10666 / Element UI）：登录态存 localStorage.token + sessionStorage.userInfo，
        cookie 为空；已登录时重新访问根路径会自动回落到 /signal，访问 /login 则被
        重定向回已登录页。故判据取「URL 不在 /login 且 localStorage 有 token」——
        两条都是本地读取，不做元素查找，开销可忽略。
        """
        try:
            url = (self.driver.current_url or "").lower()
            if "/login" in url:
                return False
            token = self.driver.execute_script(
                "try { return localStorage.getItem('token') || ''; } catch (e) { return ''; }"
            )
            return bool(token)
        except Exception as exc:
            print(f"[warn] xh_esolution.is_logged_in 检测失败，按未登录处理: {exc}", flush=True)
            return False

    def ensure_logged_in(self, base_url, username, password):
        """幂等登录：已登录则直接返回（会话复用），否则走完整登录流程。

        供 conftest 的 _session_login autouse fixture 调用，保证「先登录、后抓
        其他页面」——无论用例是全量跑还是被 -k 过滤过。
        """
        if self.is_logged_in():
            print("[debug] xh_esolution: 会话已登录，复用（本轮不再重复登录）", flush=True)
            return
        print("[debug] xh_esolution: 会话未登录，执行登录", flush=True)
        self.ensure_login_page(base_url)
        self.login(username, password)

    # ---------- 业务页面导航（点击侧边栏菜单进入）----------
    @staticmethod
    def _xq(s):
        """XPath 字符串字面量转义（单引号转义为 &apos; 形式）。"""
        return "'" + s.replace("'", "\\'") + "'"

    def _expand_submenu(self, text, timeout=10):
        """展开名为 text 的父级菜单（Element Plus 的 el-sub-menu）。
        已展开（含 is-opened）则不重复点击，避免误折叠。"""
        li_xpath = (
            f"//li[contains(@class,'el-sub-menu')]"
            f"[.//*[contains(@class,'el-sub-menu__title')][contains(.,{self._xq(text)})]]"
        )
        li = self.driver.find_element(By.XPATH, li_xpath)
        if "is-opened" not in (li.get_attribute("class") or ""):
            li.find_element(By.CSS_SELECTOR, ".el-sub-menu__title").click()
            time.sleep(0.6)

    def _click_menu_item(self, text, timeout=10, parent=None):
        """点击文本精确匹配的叶子菜单项，兼容 el-menu-item 与自定义 menu-item。

        parent 非空时，查找范围限定在「已展开且标题匹配 parent」的 el-sub-menu 内。
        这是必须的：系统里「巡检老化」与「holter老化」下有**同名子项**
        （待检测 / 检测中 / 已完成），全局 XPath 会先命中被折叠（display:none）
        的那一个，element_to_be_clickable 会一直等到超时。
        """
        if parent:
            xpath = (
                "//li[contains(@class,'el-sub-menu') and contains(@class,'is-opened')]"
                f"[.//*[contains(@class,'el-sub-menu__title')][contains(.,{self._xq(parent)})]]"
                f"//li[contains(@class,'el-menu-item')][normalize-space(.)={self._xq(text)}]"
            )
        else:
            xpath = (
                f"//li[contains(@class,'el-menu-item')][normalize-space(.)={self._xq(text)}]"
                f" | //*[contains(@class,'menu-item') and not(contains(@class,'sub'))]"
                f"[normalize-space(.)={self._xq(text)}]"
            )
        el = WebDriverWait(self.driver, timeout).until(
            EC.element_to_be_clickable((By.XPATH, xpath))
        )
        el.click()
        self.demo_step(f"已进入菜单 -> {text}")

    def navigate_to(self, text, parent=None, timeout=10):
        """点击侧边栏菜单进入业务页面。

        text  : 叶子菜单文本（如「用户管理」）
        parent: 父级菜单文本（二级页面才传，如「权限管理」）；一级叶子传 None
        """
        if parent:
            self._expand_submenu(parent, timeout)
            self._click_menu_item(text, timeout, parent=parent)
        else:
            self._click_menu_item(text, timeout)
        time.sleep(1.5)  # 等目标页渲染稳定


# ---------------------------------------------------------------------------
# 按「一级菜单」划分的页面对象基类
# ---------------------------------------------------------------------------
# 一个一级菜单对应一个 pages/xh_esolution/<menu>_page.py，里面只声明一个子类，
# 把 MENU 设为该一级菜单文本即可。二级页面共用同一个页面对象类（它们只是菜单
# 叶子的不同文本，进入方式完全一样），测试步骤则按一级菜单集中放在对应的
# tests/xh_esolution/test_<menu>.py 里。
class MenuPage(HomePage):
    """按一级菜单划分的页面对象基类。

    子类只需声明 ``MENU``（一级菜单文本）。``go(leaf)`` 会在该一级菜单下点击
    对应的二级叶子菜单进入页面；``snapshot_leaf(leaf)`` 拍出统一命名的 Percy
    快照。一级叶子菜单（无二级页面，如「公众号新闻」）把 ``MENU`` 设为 ``None``，
    此时 ``go`` 直接点击该一级叶子本身。

    登录 / 会话复用 / 视口对齐等通用能力全部继承自 ``HomePage``，无需重复实现。
    """

    # 一级菜单文本；一级叶子菜单（本身就可点击、没有子菜单）设为 None
    MENU = None

    def go(self, leaf):
        """进入本一级菜单下的二级页面；MENU 为 None 时直接点击该一级叶子。"""
        if self.MENU:
            self.navigate_to(leaf, parent=self.MENU)
        else:
            self.navigate_to(leaf)

    def snapshot_leaf(self, leaf, full_page=False):
        """拍本一级菜单下某二级页面（或一级叶子）的快照，名字统一为
        ``XH-Esolution - <一级菜单>/<页面>``；一级叶子则为 ``XH-Esolution - <页面>``。"""
        scope = leaf if self.MENU is None else f"{self.MENU}/{leaf}"
        self.take_snapshot(f"XH-Esolution - {scope}", full_page=full_page)


def build_menu_page(cls, driver, device, config):
    """构造一个一级菜单页面对象（供各 test_<menu>.py 的本地 page fixture 复用）。

    与 conftest 的 page fixture 行为一致：会话级 driver + 设备模式 + 演示模式
    停顿秒数；区别只是这里构造的是某个 MenuPage 子类（而非 project_config 里
    登记的 HomePage）。这样「按一级菜单拆分 pages / tests」时，每个测试文件
    只需覆盖 page fixture、指向自己的菜单页面类，其余框架机制（登录门禁、
    会话复用、视口对齐）完全不变。

    若项目开启 full_window（XH-Esolution），会把 page.render_widths 设为
    [屏幕宽度]，使 take_snapshot 提交给 Percy 的渲染宽度 == 捕获窗口宽度，
    避免固定窗口下的按钮错位。
    """
    slowmo = float(config.getoption("--slowmo", default=0.0) or 0.0)
    if config.getoption("--demo", default=False):
        slowmo = max(slowmo, 1.0)
    from config.projects import resolve_render_widths, get as _resolve_project

    proj = _resolve_project(config.getoption("--project")) if config.getoption("--project") else None
    page = cls(driver, mobile=(device == "mobile"), slowmo=slowmo)
    page.render_widths = resolve_render_widths(proj, device)
    return page
