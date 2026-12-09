"""巡检系统 (xunjian_web) 登录页 Page Object。

登录页为 Vue3 + Element Plus SPA，字段通过逆向前端 JS 确认：
- 表单字段：username / password / captcha（验证码首次登录不启用，登录失败后才要求）
- 登录接口：POST /login（前端自动完成加密与签名，UI 层无需处理）
- 成功标识：localStorage 写入 token，页面跳转首页

验证码机制（逆向前端 JS + 探针验证）：
- 验证码由前端 r() 函数随机生成 4 位，存于 Vue 组件 f.value
- 通过 identifyCode prop 传给 Canvas 组件 SIdentify，绘制到 <canvas id='s-canvas'>
- 前端本地校验 o.captcha === f.value，不经过后端
- 生产环境 DOM 元素不暴露 __vueParentComponent，但可通过 #app.__vue_app__ 遍历组件树读取

读取路径（探针已验证）：
    #app.__vue_app__._container._vnode.component.subTree
        → 递归遍历 vnode 树 → vnode.component.props.identifyCode（验证码明文）
"""

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from core.base_page import BasePage
from common.config import Config


class LoginPage(BasePage):
    # 输入框：按前端 JS 确认的真实 placeholder 定位
    USERNAME_LOCATOR = (By.XPATH, "//input[@placeholder='请输入用户名']")
    PASSWORD_LOCATOR = (By.XPATH, "//input[@placeholder='请输入登录密码']")
    CAPTCHA_LOCATOR = (By.XPATH, "//input[@placeholder='请输入验证码']")
    # 登录按钮：前端 JS 确认 class 为 login-button
    LOGIN_BUTTON = (By.XPATH, "//button[contains(@class,'login-button')]")
    # 错误提示（Element Plus message 组件）
    ERROR_MSG = (By.XPATH, "//div[contains(@class,'el-message--error')]")

    def navigate(self):
        self.demo_step(f"打开巡检系统登录页 {Config.XUNJIAN_WEB_BASE_URL}/login")
        self.driver.get(f"{Config.XUNJIAN_WEB_BASE_URL}/login")

    def login(self, username, password):
        self.type(self.USERNAME_LOCATOR, username)
        self.type(self.PASSWORD_LOCATOR, password)
        self.click(self.LOGIN_BUTTON)

    def get_captcha_text(self, timeout=10):
        """通过 Vue 组件树读取前端生成的验证码明文。

        验证码区块是 v-if 条件渲染，登录失败后异步挂载，
        因此先等待 Canvas 出现，再遍历组件树读取（带重试）。

        :param timeout: 等待验证码 Canvas 出现的超时时间
        :return: 验证码字符串；读取失败返回 None
        """
        import time
        from selenium.webdriver.support.ui import WebDriverWait

        # 先等待验证码 Canvas 渲染出来
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script(
                    "return !!document.getElementById('s-canvas')"
                )
            )
        except Exception:
            return None

        # 注意：Selenium execute_script 会把脚本包裹成 function(){...} 执行，
        # 必须用顶层 return 才能取到返回值（IIFE 形式返回 undefined）
        script = """
        function walk(vnode, depth) {
            if (!vnode || depth > 50) return null;
            if (vnode.component) {
                var props = vnode.component.props;
                if (props && props.identifyCode != null) {
                    return props.identifyCode;
                }
                if (vnode.component.subTree) {
                    var r = walk(vnode.component.subTree, depth + 1);
                    if (r != null) return r;
                }
            }
            var children = vnode.children;
            if (children) {
                if (Array.isArray(children)) {
                    for (var i = 0; i < children.length; i++) {
                        var r2 = walk(children[i], depth + 1);
                        if (r2 != null) return r2;
                    }
                } else if (typeof children === 'object') {
                    var r3 = walk(children, depth + 1);
                    if (r3 != null) return r3;
                }
            }
            return null;
        }
        try {
            var app = document.getElementById('app');
            var rootComp = app.__vue_app__._container._vnode.component;
            return walk(rootComp.subTree, 0);
        } catch (e) {
            return null;
        }
        """

        # Canvas 出现后，组件 props 可能稍后才就绪，做几次重试
        for _ in range(5):
            try:
                result = self.driver.execute_script(script)
                if result:
                    return result
            except Exception:
                pass
            time.sleep(0.5)
        return None

    def login_with_captcha(self, username, password):
        """错误密码登录失败后，读取验证码并重新登录（完整验证码流程）。"""
        captcha = self.get_captcha_text()
        if not captcha:
            # 诊断：dump Vue 组件树访问链路的每一步状态
            diag = self.driver.execute_script(
                """
                var d = {};
                var app = document.getElementById('app');
                d.hasApp = !!app;
                d.hasVueApp = !!(app && app.__vue_app__);
                if (app && app.__vue_app__) {
                    var ctx = app.__vue_app__;
                    d.hasContainer = !!ctx._container;
                    if (ctx._container) {
                        d.hasVnode = !!ctx._container._vnode;
                        if (ctx._container._vnode) {
                            d.hasComp = !!ctx._container._vnode.component;
                            if (ctx._container._vnode.component) {
                                d.hasSubTree = !!ctx._container._vnode.component.subTree;
                            }
                        }
                    }
                    d.instanceIsNull = ctx._instance === null;
                }
                d.canvas = !!document.getElementById('s-canvas');
                return JSON.stringify(d);
                """
            )
            raise RuntimeError(f"未能读取到验证码，诊断信息: {diag}")
        self.type(self.USERNAME_LOCATOR, username)
        self.type(self.PASSWORD_LOCATOR, password)
        self.type(self.CAPTCHA_LOCATOR, captcha)
        self.click(self.LOGIN_BUTTON)

    def _get_local_token(self):
        """读取 localStorage 中的 token。"""
        return self.driver.execute_script("return localStorage.getItem('token')")

    def is_logged_in(self, timeout=3):
        """登录成功：localStorage 出现 token。

        注意：用短超时快速判断，避免错误密码登录后无谓等待 10 秒。
        """
        try:
            from selenium.webdriver.support.ui import WebDriverWait
            WebDriverWait(self.driver, timeout).until(
                lambda d: bool(d.execute_script("return localStorage.getItem('token')"))
            )
            return True
        except Exception:
            return False

    def wait_login_success(self, timeout=10):
        """等待登录成功（token 出现），返回是否成功。"""
        from selenium.webdriver.support.ui import WebDriverWait
        WebDriverWait(self.driver, timeout).until(
            lambda d: bool(d.execute_script("return localStorage.getItem('token')"))
        )
        return True

    def get_error_message(self):
        try:
            return self.get_text(self.ERROR_MSG)
        except Exception:
            return ""
