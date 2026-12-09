"""登录页 Page Object：打开登录页、填写账号密码、点击登录、等待进入登录后页面。

目标登录页: http://10.10.106.250:10888/pageLogin#/pageLogin
实际 HTML 为 Vant 组件：账号 input name=username，密码 input name=password，
登录按钮含「登录」文字。
"""

import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from pages.common.base_page import BasePage

TARGET_URL = "http://10.10.106.250:10888/pageLogin#/pageLogin"

# 按优先级匹配，第一个「存在且 enabled」的生效
USERNAME_XPATHS = [
    "//input[@name='username']",
    "//input[contains(@placeholder,'请输入账号或手机号')]",
    "//input[contains(@placeholder,'账号') or contains(@placeholder,'手机') or contains(@placeholder,'用户名')]",
    "//input[contains(@name,'user') or contains(@name,'account') or contains(@name,'phone')]",
    "//input[@type='text']",
]
PASSWORD_XPATHS = [
    "//input[@name='password']",
    "//input[@type='password']",
]
SUBMIT_XPATH = "//button[contains(.,'登录')]"

# 登录后底部「个人中心」tab（底部导航栏，含 span 文字「个人中心」）
PERSONAL_CENTER_TAB_XPATH = (
    "//div[contains(@class,'tab-item')]"
    "[.//span[normalize-space()='个人中心']]"
)
# 进入个人中心后的标志元素；留空则 best-effort 等待（等 tab 变 active 或兜底 sleep）
PERSONAL_CENTER_INDICATOR_XPATH = (
    ""  # 例: "//div[contains(@class,'profile')] | //*[contains(text(),'退出登录')]"
)

# 登录后底部「在线监测」tab（底部导航栏，含 span 文字「在线监测」）
MONITORING_TAB_XPATH = (
    "//div[contains(@class,'tab-item')]"
    "[.//span[normalize-space()='在线监测']]"
)
# 进入在线监测后的标志元素；留空则 best-effort 等待（等 tab 变 active 或兜底 sleep）
MONITORING_INDICATOR_XPATH = (
    ""  # 例: "//*[contains(text(),'监测')] | //div[contains(@class,'monitor')]"
)


class LoginPage(BasePage):
    # 个人中心的内容滚动容器（实测为内部滚动，非整窗滚动）：
    # 内容锁在 .user-content 固定高度容器里，需先滚容器触发懒加载、再撑开容器才能截全长屏
    PERSONAL_CENTER_SCROLL_CONTAINER = (
        "//*[contains(concat(' ', normalize-space(@class), ' '), ' user-content ')]"
    )
    def open(self):
        print(f"[debug] open: navigating to {TARGET_URL}", flush=True)
        try:
            self.driver.get(TARGET_URL)
        except TimeoutException as e:
            # 内网页面有时会在 DOM 已就绪后仍被某个 xhr/脚本拖住，导致 page_load_timeout 触发。
            # 只要 URL 或 body 已有内容，就继续拍快照，而不是无限重试。
            print(f"[warn] open: driver.get 触发 20s 超时，但继续检查页面是否已可用: {e}", flush=True)
        print(f"[debug] open: current_url after get = {self.driver.current_url}", flush=True)
        print(f"[debug] open: document.readyState = {self.driver.execute_script('return document.readyState;')}", flush=True)
        try:
            WebDriverWait(self.driver, 15).until(lambda d: "pageLogin" in d.current_url)
            print("[debug] open: pageLogin confirmed in url", flush=True)
        except Exception as e:
            print(f"[debug] open: wait for pageLogin timeout/exception: {e}", flush=True)
            print(f"[debug] open: current_url = {self.driver.current_url}", flush=True)
            raise
        # 演示模式下停一下，肉眼确认打开的是预期页面
        self.demo_step(f"已打开页面 -> {TARGET_URL}")

    def login(self, username, password, indicator_xpath=None):
        """完整登录流程：打开页面 -> 定位表单 -> 填账号密码 -> 点击登录 ->
        等待进入登录后页面 -> 移动模式兜底重应用设备模拟 -> 切回顶层。"""
        self.open()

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

        self.wait_after_login(elements["user"], indicator_xpath)

        # 移动模式：登录后整页跳转可能重置设备模拟，兜底恢复 App 模式
        if self.mobile:
            self.apply_mobile_emulation()

        # 切回顶层文档再拍快照，确保截到完整页面
        self.driver.switch_to.default_content()

    def wait_after_login(self, user_el, indicator_xpath=None, timeout=20):
        """best-effort 等待登录后页面：
        1) 若给定登录后标志元素 XPath，等它出现；
        2) 否则等账号框失效(staleness)——SPA 登录成功后原登录组件被卸载；
        3) 再否则等 URL 不再含 pageLogin。全超时仅打印告警，不中断。"""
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
                        lambda d: "pageLogin" not in d.current_url
                    )
        except Exception:
            print("[warn] 未检测到明确的登录后信号，按兜底等待继续拍摄快照。")
        time.sleep(2)  # 给登录后页面一点渲染时间

    def click_personal_center(self, indicator_xpath=None):
        """在登录后页面点击底部「个人中心」tab，进入个人中心页并等待渲染。

        tab 元素（Vant 底部导航栏）：
          <div class="tab-item active">
            <div class="icon-wrapper"><img alt="个人中心" .../></div>
            <span class="tab-text">个人中心</span>
          </div>
        """
        el, frame = self.find_element_robust([PERSONAL_CENTER_TAB_XPATH])
        if el is None:
            raise Exception("未找到「个人中心」tab。诊断信息:\n" + self.diagnose())
        if frame is not None:
            self.driver.switch_to.frame(frame)
        self.click_el(el, "「个人中心」tab")
        self.driver.switch_to.default_content()
        self.wait_personal_center(indicator_xpath or PERSONAL_CENTER_INDICATOR_XPATH)

    def wait_personal_center(self, indicator_xpath=None, timeout=30):
        """best-effort 等待个人中心页渲染：
        1) 若给定标志元素 XPath，等它出现；
        2) 否则等「个人中心」tab 获得 active 类（导航成功信号）；
        3) 再等待 .user-content 容器出现且内部有可见内容（scrollHeight>500 或 子元素>0）。
        兜底 sleep 2 秒渲染。全超时仅打印告警，不中断。"""
        try:
            if indicator_xpath:
                WebDriverWait(self.driver, timeout).until(
                    EC.presence_of_element_located((By.XPATH, indicator_xpath))
                )
            else:
                try:
                    WebDriverWait(self.driver, timeout).until(
                        lambda d: "active"
                        in (d.find_element(By.XPATH, PERSONAL_CENTER_TAB_XPATH).get_attribute("class") or "")
                    )
                    print("[debug] wait_personal_center: 个人中心 tab 已 active", flush=True)
                except Exception:
                    print("[warn] 未检测到个人中心 tab active 信号", flush=True)
        except Exception:
            print("[warn] 未检测到明确的个人中心信号，按兜底等待继续拍摄快照。", flush=True)

        # 关键：等 .user-content 内有真实内容（有些页面通过接口异步加载）
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script(
                    """
                    var el = document.evaluate(
                        arguments[0], document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null
                    ).singleNodeValue;
                    if(!el) return false;
                    var sh = el.scrollHeight;
                    var cc = el.childElementCount;
                    var txt = el.textContent.trim().length;
                    console.log('[percy-debug] .user-content sh='+sh+' cc='+cc+' txt='+txt);
                    return sh > 500 || cc > 0 && txt > 0;
                    """,
                    self.PERSONAL_CENTER_SCROLL_CONTAINER,
                )
            )
            print("[debug] wait_personal_center: .user-content 已有内容", flush=True)
        except Exception as e:
            print(f"[warn] wait_personal_center: .user-content 内容未就绪，继续拍快照: {e}", flush=True)
        time.sleep(2)  # 给个人中心页一点渲染时间

    def click_online_monitoring(self, indicator_xpath=None):
        """在登录后页面点击底部「在线监测」tab，进入在线监测页并等待渲染。

        tab 元素（Vant 底部导航栏）：
          <div class="tab-item active">
            <div class="icon-wrapper"><img alt="在线监测" .../></div>
            <span class="tab-text">在线监测</span>
          </div>
        """
        el, frame = self.find_element_robust([MONITORING_TAB_XPATH])
        if el is None:
            raise Exception("未找到「在线监测」tab。诊断信息:\n" + self.diagnose())
        if frame is not None:
            self.driver.switch_to.frame(frame)
        self.click_el(el, "「在线监测」tab")
        self.driver.switch_to.default_content()
        self.wait_online_monitoring(indicator_xpath or MONITORING_INDICATOR_XPATH)

    def wait_online_monitoring(self, indicator_xpath=None, timeout=30):
        """best-effort 等待在线监测页渲染：
        1) 若给定标志元素 XPath，等它出现；
        2) 否则等「在线监测」tab 获得 active 类（导航成功信号）；
        3) 兜底 sleep 2 秒渲染。全超时仅打印告警，不中断。"""
        try:
            if indicator_xpath:
                WebDriverWait(self.driver, timeout).until(
                    EC.presence_of_element_located((By.XPATH, indicator_xpath))
                )
            else:
                try:
                    WebDriverWait(self.driver, timeout).until(
                        lambda d: "active"
                        in (d.find_element(By.XPATH, MONITORING_TAB_XPATH).get_attribute("class") or "")
                    )
                    print("[debug] wait_online_monitoring: 在线监测 tab 已 active", flush=True)
                except Exception:
                    print("[warn] 未检测到在线监测 tab active 信号", flush=True)
        except Exception:
            print("[warn] 未检测到明确的在线监测信号，按兜底等待继续拍摄快照。", flush=True)
        time.sleep(2)  # 给在线监测页一点渲染时间

    # ------------------------------------------------------------------
    # 一级菜单 / 下级页面导航（Vant H5 SPA，hash 路由）
    # ------------------------------------------------------------------
    # 重要：APP 的子页面（如蓝牙检测 /phoneBluetoothCheck、故障详情
    # /monitor/faultDetail、线路详情 /feeder/detail）都是「没有底部 tab 栏」
    # 的全屏页面，点不了底部 tab 返回。因此菜单进出一律用 location.hash 导航，
    # 跨页面也最稳（hash 变化只在 SPA 内部路由切换，不刷新、不丢登录态/设备模拟）。
    # 页内 tab（在线监测的 隐患列表、线路管理的 终端列表）路由不变，只换内容。

    def go_to_menu(self, route):
        """通过 location.hash 直达某个一级菜单页（route 不含 #，如 'monitor'）。

        用于「进入/返回一级菜单」——子页面没有底部 tab 栏，只能靠 hash 回菜单。
        """
        self.demo_step(f"进入一级菜单 -> {route}")
        r = route.lstrip("/")
        self.driver.execute_script(f"location.hash = '#/{r}';")
        time.sleep(2.0)
        if self.mobile:
            self.apply_mobile_emulation()

    def return_to_menu(self, route):
        """从子页面返回某一级菜单（与 go_to_menu 同实现）。"""
        self.go_to_menu(route)

    def close_modal(self):
        """关闭可能弹出的遮罩层（现场作业等模块点击后以 van-overlay 弹窗呈现）。"""
        self.driver.execute_script(
            "document.querySelectorAll('.van-overlay,.van-popup,.van-dialog,"
            ".van-mask,.van-action-sheet,.van-calendar').forEach("
            "function(e){ e.style.display='none'; });"
        )
        time.sleep(0.5)

    # ----- 首页（/home）模块入口 -----
    def click_home_module(self, name):
        """点击首页模块网格里的某个模块（现场作业 / 蓝牙检测 / 我的消息 等）。

        name 按 .left-module-title 的可见文本模糊匹配（contains）。
        现场作业 -> 弹窗（不跳路由）；蓝牙检测 -> /phoneBluetoothCheck；
        我的消息 -> /MyMessage。
        """
        xpath = (
            "//div[contains(@class,'module-item')]"
            "[.//div[contains(@class,'left-module-title') and contains(.,'"
            + name
            + "')]]"
        )
        el, frame = self.find_element_robust([xpath])
        if el is None:
            raise Exception(f"未找到首页模块「{name}」。诊断信息:\n" + self.diagnose())
        if frame is not None:
            self.driver.switch_to.frame(frame)
        self.click_el(el, f"首页模块「{name}」")
        self.driver.switch_to.default_content()
        time.sleep(1.8)
        if self.mobile:
            self.apply_mobile_emulation()

    # ----- 在线监测（/monitor）-----
    def switch_monitor_tab(self, name):
        """切换在线监测页内的列表 tab（故障列表 / 隐患列表）。
        路由不变，只换列表内容。"""
        xpath = (
            "//div[contains(@class,'tabs-wrapper')]"
            "//div[contains(@class,'tab-item')]"
            "[.//span[normalize-space()='" + name + "']]"
        )
        el, frame = self.find_element_robust([xpath])
        if el is None:
            raise Exception(f"未找到在线监测页内 tab「{name}」。诊断信息:\n" + self.diagnose())
        if frame is not None:
            self.driver.switch_to.frame(frame)
        self.click_el(el, f"在线监测 tab「{name}」")
        self.driver.switch_to.default_content()
        time.sleep(1.8)
        if self.mobile:
            self.apply_mobile_emulation()

    def click_first_fault_detail(self):
        """点击故障列表里第一条的「查看故障」，进入故障详情页
        （/monitor/faultDetail?id=...）。"""
        xpath = "(//div[contains(@class,'list-item')]//span[contains(@class,'view-btn')])[1]"
        el, frame = self.find_element_robust([xpath])
        if el is None:
            raise Exception("未找到「查看故障」入口。诊断信息:\n" + self.diagnose())
        if frame is not None:
            self.driver.switch_to.frame(frame)
        self.click_el(el, "「查看故障」")
        self.driver.switch_to.default_content()
        time.sleep(2.0)
        if self.mobile:
            self.apply_mobile_emulation()

    # ----- 线路管理（/feeder）-----
    def switch_line_tab(self, name):
        """切换线路管理页内的列表 tab（线路列表 / 终端列表）。"""
        xpath = (
            "//div[contains(@class,'tabs-wrapper')]"
            "//div[contains(@class,'tab-item')]"
            "[.//span[normalize-space()='" + name + "']]"
        )
        el, frame = self.find_element_robust([xpath])
        if el is None:
            raise Exception(f"未找到线路管理页内 tab「{name}」。诊断信息:\n" + self.diagnose())
        if frame is not None:
            self.driver.switch_to.frame(frame)
        self.click_el(el, f"线路管理 tab「{name}」")
        self.driver.switch_to.default_content()
        time.sleep(1.8)
        if self.mobile:
            self.apply_mobile_emulation()

    def click_first_line_detail(self):
        """点击线路卡片里的「查看线路」，进入线路详情页
        （/feeder/detail?id=...）。"""
        xpath = "(//div[contains(@class,'footer-btn')][.//span[contains(.,'查看线路')]])[1]"
        el, frame = self.find_element_robust([xpath])
        if el is None:
            raise Exception("未找到「查看线路」入口。诊断信息:\n" + self.diagnose())
        if frame is not None:
            self.driver.switch_to.frame(frame)
        self.click_el(el, "「查看线路」")
        self.driver.switch_to.default_content()
        time.sleep(2.0)
        if self.mobile:
            self.apply_mobile_emulation()

    # ----- 个人中心（/personal）-----
    def click_product_more(self):
        """点击产品说明书卡片里的「查看更多」，进入产品列表页
        （/personal/productMove）。"""
        xpath = "//div[contains(@class,'product-card')]//div[contains(@class,'more')]"
        el, frame = self.find_element_robust([xpath])
        if el is None:
            raise Exception("未找到「查看更多」入口。诊断信息:\n" + self.diagnose())
        if frame is not None:
            self.driver.switch_to.frame(frame)
        self.click_el(el, "「查看更多」")
        self.driver.switch_to.default_content()
        time.sleep(1.8)
        if self.mobile:
            self.apply_mobile_emulation()

    # ---------- 会话复用（整轮只登录一次）----------
    def is_logged_in(self):
        """是否已登录（供 ensure_logged_in 幂等判断）。

        实测（10888 / Vant + hash 路由）：登录态存 localStorage.access_token、
        refresh_token、loginState='true'，cookie 为空；重新导航后保持在 #/home。

        坑：这是 **hash 路由**，登录后 URL 仍是 `.../pageLogin#/home`，路径段里
        照样有 "pageLogin"。所以不能用 `'pagelogin' in url` 判断，必须解析 `#`
        后面的路由部分，否则会把已登录误判成未登录。
        """
        try:
            url = self.driver.current_url or ""
            route = url.split("#", 1)[1] if "#" in url else ""
            if "login" in route.lower():
                return False
            token = self.driver.execute_script(
                "try { return localStorage.getItem('access_token') || ''; } catch (e) { return ''; }"
            )
            return bool(token)
        except Exception as exc:
            print(f"[warn] esolution_app.is_logged_in 检测失败，按未登录处理: {exc}", flush=True)
            return False

    def ensure_logged_in(self, base_url, username, password):
        """幂等登录：已登录则直接返回（会话复用），否则走完整登录流程。

        供 conftest 的 _session_login autouse fixture 调用，保证「先登录、后抓
        其他页面」。base_url 未用到——本项目登录页地址是模块常量 TARGET_URL，
        login() 内部会自己 open()。
        """
        if self.is_logged_in():
            print("[debug] esolution_app: 会话已登录，复用（本轮不再重复登录）", flush=True)
            return
        print("[debug] esolution_app: 会话未登录，执行登录", flush=True)
        self.login(username, password)
