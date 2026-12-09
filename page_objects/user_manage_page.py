"""巡检系统 (xunjian_web) 权限管理 — 用户管理列表 Page Object。

页面路由：/system/user（侧边栏 权限管理 → 用户管理）

通过逆向前端 JS（index-Cw2Z6k5R.js）确认：
- 列表接口：POST /user/list，参数 {current, size, username, userRole, status}
- 返回结构：code===200，data.records（列表）、data.total（总数）
- 表格列：用户名 username / 昵称 realName / 角色 userRoleName /
          是否脱敏 isSensitiveUser（1=是） / 状态 status / 手机号 userPhone /
          创建时间 createTime / 操作
- 状态值：0=正常（success 标签）、1=停用（danger）、3=冻结（warning）
- 筛选：用户名输入框、角色下拉、状态下拉，查询 / 重置按钮
- 分页：current（当前页，从 1 开始）、size（每页条数，默认 20）
"""

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from core.base_page import BasePage
from common.config import Config


class UserManagePage(BasePage):
    # 路由
    PATH = "/system/user"

    # 筛选区
    # 注意：用户名是原生 el-input（可用 placeholder 属性定位）；
    # 角色/状态是 el-select，placeholder 为渲染文本，需用 JS 按文本定位（见 _find_select）
    USERNAME_INPUT = (By.XPATH, "//input[@placeholder='请输入用户名']")
    SEARCH_BTN = (By.XPATH, "//button[.//span[contains(normalize-space(.),'查询')]]")
    RESET_BTN = (By.XPATH, "//button[contains(@class,'customize-reset')]")

    # 表格
    TABLE = (By.XPATH, "//div[contains(@class,'common-main-table')]")
    HEADERS = (
        By.XPATH,
        "//div[contains(@class,'common-main-table')]//thead//th//div[contains(@class,'cell')]",
    )
    ROWS = (
        By.XPATH,
        "//div[contains(@class,'common-main-table')]//tbody//tr[contains(@class,'el-table__row')]",
    )
    ROW_CELLS = (By.XPATH, ".//td[contains(@class,'el-table__cell')]")
    EMPTY_TEXT = (
        By.XPATH,
        "//div[contains(@class,'common-main-table')]//*[contains(text(),'暂无数据')]",
    )

    # 分页
    PAGINATION = (By.XPATH, "//div[contains(@class,'common-main-pagination')]")
    TOTAL_TEXT = (
        By.XPATH,
        "//div[contains(@class,'common-main-pagination')]//span[contains(@class,'el-pagination__total')]",
    )

    # 表格期望列（顺序与页面一致，不含「操作」）
    EXPECTED_COLUMNS = ["用户名", "昵称", "角色", "是否脱敏", "状态", "手机号", "创建时间"]

    def open(self):
        """导航打开用户管理页并等待表格加载（整页加载，会重置侧边栏状态）。"""
        self.driver.get(f"{Config.XUNJIAN_WEB_BASE_URL}{self.PATH}")
        self.wait_table_loaded()

    def ensure_open(self):
        """确保处于用户管理页。

        已在目标页时不重新加载页面（避免 SPA 重载导致侧边栏收缩、需重复展开菜单），
        只通过「重置」清空上一次用例留下的筛选条件；不在目标页时才导航进入。
        统一走 BasePage.ensure_on_page 实现。
        """
        self.ensure_on_page(
            f"{Config.XUNJIAN_WEB_BASE_URL}{self.PATH}",
            marker=self.PATH,
            ready=self.wait_table_loaded,
            reset=self.click_reset,
        )

    def wait_table_loaded(self, timeout=15):
        """等待表格渲染完成（有数据行或显示暂无数据）。"""
        WebDriverWait(self.driver, timeout).until(
            lambda d: d.find_elements(*self.ROWS) or d.find_elements(*self.EMPTY_TEXT)
        )

    # ------------------------------------------------------------------
    # 筛选操作
    # ------------------------------------------------------------------
    def search_by_username(self, username):
        """按用户名查询（自动点击查询按钮）。"""
        self.type(self.USERNAME_INPUT, username)
        self.click_search()

    def select_status(self, label):
        """选择状态：正常 / 停用 / 冻结。"""
        self._select_by_placeholder("请选择状态", label)

    def select_role(self, label):
        """选择角色（角色选项来自后端枚举，需传页面显示文本）。"""
        self._select_by_placeholder("请选择角色", label)

    def get_visible_options(self, timeout=10):
        """读取当前展开的下拉面板中所有可见选项文本。"""
        js = (
            "var items = Array.from(document.querySelectorAll('.el-select-dropdown__item'))"
            ".filter(function(e){ return e.offsetParent !== null; });"
            "return items.map(function(e){ return (e.innerText || '').trim(); });"
        )
        WebDriverWait(self.driver, timeout).until(lambda d: d.execute_script(js))
        return self.driver.execute_script(js)

    def select_role_first_option(self):
        """展开角色下拉，选择第一个选项，返回所选角色文本。

        角色选项来自后端枚举（生产人员 / 运维人员 / 管理员 等），
        用动态取首个选项的方式避免写死角色名。
        """
        select = self._find_select("请选择角色")
        self.driver.execute_script(
            "var w = arguments[0].querySelector('.el-select__wrapper');"
            "(w || arguments[0]).click();",
            select,
        )
        options = self.get_visible_options()
        if not options:
            raise RuntimeError("角色下拉未取到任何选项")
        label = options[0]
        self._click_option(label)

        shown = self.driver.execute_script(
            "return (arguments[0].innerText || '').trim();", select
        )
        if label not in (shown or ""):
            raise RuntimeError(f"角色「{label}」选择未生效，当前显示：{shown!r}")
        return label

    # ------------------------------------------------------------------
    # 新增用户弹窗
    # ------------------------------------------------------------------
    ADD_BTN = (By.XPATH, "//button[.//span[contains(normalize-space(.),'新增')]]")

    _DIALOG_SCOPE_JS = (
        "var target = arguments[0];"
        "var dlgs = Array.from(document.querySelectorAll('.el-dialog'))"
        ".filter(function(d){ return d.offsetParent !== null; });"
        "var dlg = dlgs.filter(function(d){"
        "  return (d.innerText || '').indexOf(target) >= 0;"
        "})[0] || dlgs[0];"
        "return dlg || null;"
    )

    def _dialog(self, title_keyword="新增用户", timeout=10):
        """返回当前可见弹窗元素（按标题关键字匹配）。"""
        try:
            return WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script(self._DIALOG_SCOPE_JS, title_keyword)
            )
        except Exception:
            raise RuntimeError(f"未找到弹窗：{title_keyword}")

    def click_add(self):
        """点击「新增」打开新增用户弹窗。"""
        self.click(self.ADD_BTN)
        self._dialog("新增用户")

    def _dialog_input(self, placeholder, timeout=10):
        """在弹窗内按 placeholder 定位输入框（避免与筛选区同名输入框冲突）。"""
        js = (
            "var target = arguments[0];"
            "var dlgs = Array.from(document.querySelectorAll('.el-dialog'))"
            ".filter(function(d){ return d.offsetParent !== null; });"
            "var dlg = dlgs.filter(function(d){"
            "  return (d.innerText || '').indexOf('新增用户') >= 0;"
            "})[0] || dlgs[0];"
            "if (!dlg) return null;"
            "var inputs = Array.from(dlg.querySelectorAll('input'));"
            "var t = inputs.find(function(i){ return (i.placeholder || '') === target; });"
            "return t || null;"
        )
        try:
            return WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script(js, placeholder)
            )
        except Exception:
            raise RuntimeError(f"弹窗内未找到输入框：{placeholder}")

    def _dialog_select(self, placeholder, timeout=10):
        """在弹窗内按 placeholder 文本定位下拉框。"""
        js = (
            "var target = arguments[0];"
            "var dlgs = Array.from(document.querySelectorAll('.el-dialog'))"
            ".filter(function(d){ return d.offsetParent !== null; });"
            "var dlg = dlgs.filter(function(d){"
            "  return (d.innerText || '').indexOf('新增用户') >= 0;"
            "})[0] || dlgs[0];"
            "if (!dlg) return null;"
            "var els = Array.from(dlg.querySelectorAll('.el-select'))"
            ".filter(function(e){ return e.offsetParent !== null; });"
            "var t = els.find(function(e){"
            "  return (e.innerText || '').indexOf(target) >= 0;"
            "});"
            "return t || null;"
        )
        try:
            return WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script(js, placeholder)
            )
        except Exception:
            raise RuntimeError(f"弹窗内未找到下拉框：{placeholder}")

    def fill_add_form(self, phone, username, real_name):
        """填写新增用户表单（密码为自动生成只读字段，无需填写）。"""
        for placeholder, value in (
            ("请输入手机号", phone),
            ("请输入用户名", username),
            ("请输入昵称", real_name),
        ):
            element = self._dialog_input(placeholder)
            self.clear_input(element)
            element.send_keys(value)

    def select_dialog_role_first_option(self):
        """在弹窗内选择角色的第一个选项，返回所选角色文本。"""
        return self._select_dialog_role(None)

    def _select_dialog_role(self, label=None):
        """在弹窗内选择角色。

        :param label: 目标角色文本；为 None 时选第一个选项；
                      指定但不存在时回退为第一个选项
        :return: 实际选中的角色文本
        """
        select = self._dialog_select("请选择角色")
        self.driver.execute_script(
            "var w = arguments[0].querySelector('.el-select__wrapper');"
            "(w || arguments[0]).click();",
            select,
        )
        options = self.get_visible_options()
        if not options:
            raise RuntimeError("弹窗内角色下拉未取到任何选项")

        target = label if (label and label in options) else options[0]
        self._click_option(target)
        return target

    def submit_add(self, fallback_role="管理员"):
        """直接点击保存提交新增表单。

        前端新增弹窗的「角色」默认已选中「管理员」，「密码」自动生成、
        「区域选择」因管理员角色而禁用，因此正常无需任何额外操作。
        仅当表单校验意外提示必须选择角色时，才自动补选 fallback_role 后重试保存。

        :return: 是否触发了补选角色后重试
        """
        self.click_dialog_button("保存")

        # 等待表单校验结果（若无校验则会直接发起请求）
        try:
            errors = self.get_form_errors()
        except Exception:
            errors = []

        if any("角色" in e for e in errors):
            self._select_dialog_role(fallback_role)
            self.click_dialog_button("保存")
            return True
        return False

    def click_dialog_button(self, text, timeout=10):
        """点击弹窗内的按钮（按文本精确匹配）。"""
        js = (
            "var target = arguments[0];"
            "var dlgs = Array.from(document.querySelectorAll('.el-dialog'))"
            ".filter(function(d){ return d.offsetParent !== null; });"
            "var dlg = dlgs.filter(function(d){"
            "  return (d.innerText || '').indexOf('新增用户') >= 0;"
            "})[0] || dlgs[0];"
            "if (!dlg) return false;"
            "var btns = Array.from(dlg.querySelectorAll('button'));"
            "var b = btns.find(function(x){ return (x.innerText || '').trim() === target; });"
            "if (!b) return false;"
            "b.click(); return true;"
        )
        clicked = self.driver.execute_script(js, text)
        if not clicked:
            raise RuntimeError(f"弹窗内未找到按钮：{text}")

    def confirm_success_dialog(self, keyword="操作成功", timeout=15):
        """点击保存成功后的提示框「确定」按钮。"""
        js = (
            "var target = arguments[0];"
            "var boxes = Array.from(document.querySelectorAll('.el-message-box'))"
            ".filter(function(b){ return b.offsetParent !== null; });"
            "var box = boxes.find(function(b){"
            "  return (b.innerText || '').indexOf(target) >= 0;"
            "});"
            "if (!box) return false;"
            "var btns = Array.from(box.querySelectorAll('button'));"
            "var ok = btns.find(function(x){"
            "  var t = (x.innerText || '').trim();"
            "  return t === '确定' || t === '确认' || t === 'OK';"
            "});"
            "if (!ok) return false;"
            "ok.click(); return true;"
        )

        def _click(d):
            return d.execute_script(js, keyword)

        WebDriverWait(self.driver, timeout).until(_click)
        self._wait_list_refresh()

    def get_form_errors(self):
        """返回弹窗内表单校验错误文本列表。"""
        js = (
            "return Array.from(document.querySelectorAll('.el-form-item__error'))"
            ".filter(function(e){ return e.offsetParent !== null; })"
            ".map(function(e){ return (e.innerText || '').trim(); });"
        )
        return self.driver.execute_script(js) or []

    def is_dialog_open(self):
        """弹窗是否可见。"""
        js = (
            "return Array.from(document.querySelectorAll('.el-dialog'))"
            ".some(function(d){ return d.offsetParent !== null; });"
        )
        return bool(self.driver.execute_script(js))

    def get_rows_by_username(self, username):
        """返回「用户名」列精确等于指定账号的行（过滤模糊查询带来的其他记录）。"""
        return [r for r in self.get_rows() if r.get("用户名") == username]

    def delete_user(self, username):
        """按用户名删除用户（含确认框），并校验确实删除成功。

        防误删措施：
        1. 先按账号查询，再用「用户名列精确等于该账号」过滤，避免模糊结果误删
        2. 精确匹配到多条时拒绝执行并报错，不做猜测
        3. XPath 锚定第一列（用户名列），不使用"任意单元格"匹配
        4. 删除后重新按账号查询，确认已查不到才返回 True

        :return: True 表示该账号已被删除；False 表示未找到该账号
        """
        self.search_by_username(username)
        matches = self.get_rows_by_username(username)
        if not matches:
            return False
        if len(matches) > 1:
            raise RuntimeError(
                f"账号「{username}」精确匹配到 {len(matches)} 条记录，拒绝删除以避免误删"
            )

        # 用户名列（第 1 列）精确匹配，锁定唯一目标行
        row_delete = (
            By.XPATH,
            "//div[contains(@class,'common-main-table')]//tbody"
            f"//tr[contains(@class,'el-table__row')][td[1][normalize-space(.)='{username}']]"
            "//button[.//span[contains(normalize-space(.),'删除')]]",
        )
        self.click(row_delete)

        js = (
            "var boxes = Array.from(document.querySelectorAll('.el-message-box'))"
            ".filter(function(b){ return b.offsetParent !== null; });"
            "if (!boxes.length) return false;"
            "var btns = Array.from(boxes[0].querySelectorAll('button'));"
            "var ok = btns.find(function(x){"
            "  var t = (x.innerText || '').trim();"
            "  return t === '确定' || t === '确认';"
            "});"
            "if (!ok) return false;"
            "ok.click(); return true;"
        )
        WebDriverWait(self.driver, 10).until(lambda d: d.execute_script(js))
        self._wait_list_refresh()

        # 复核：重新查询，确认该账号已不存在
        self.search_by_username(username)
        return not self.get_rows_by_username(username)

    def click_search(self):
        """点击查询，并等待列表刷新。"""
        self.click(self.SEARCH_BTN)
        self._wait_list_refresh()

    def click_reset(self):
        """点击重置（清空筛选条件并恢复全量列表）。"""
        self.click(self.RESET_BTN)
        self._wait_list_refresh()

    def _find_select(self, placeholder, timeout=10):
        """按 placeholder 文本定位 Element Plus 的 el-select 容器（JS 实现）。

        el-select 的 placeholder 是渲染出的文本节点（不是 input 的 placeholder 属性），
        且不同版本 class 结构有差异，XPath 容易失效。
        这里统一用 JS 遍历可见的 .el-select，按其 innerText 匹配 placeholder，
        直接把 DOM 元素返回给 Selenium。
        """
        js_find = (
            "var target = arguments[0];"  # 必须先取出来：回调内 arguments 指向回调自身
            "var els = Array.from(document.querySelectorAll('.el-select'))"
            ".filter(function(e){ return e.offsetParent !== null; });"
            "var t = els.find(function(e){"
            "  return (e.innerText || '').indexOf(target) >= 0;"
            "});"
            "return t || null;"
        )
        try:
            element = WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script(js_find, placeholder)
            )
            return element
        except Exception:
            diag = self.driver.execute_script(
                "return JSON.stringify(Array.from(document.querySelectorAll('.el-select'))"
                ".filter(function(e){return e.offsetParent !== null;})"
                ".map(function(e){return (e.innerText || '').trim();}));"
            )
            raise RuntimeError(
                f"未找到下拉框（placeholder={placeholder}），当前可见 el-select 文本：{diag}"
            )

    def _select_by_placeholder(self, placeholder, label):
        """按 placeholder 定位下拉并选择指定文本的选项，最后校验是否生效。"""
        select = self._find_select(placeholder)
        # 展开下拉：优先点 el-select__wrapper（EP 2.x 的点击监听在此），否则点容器本身
        self.driver.execute_script(
            "var w = arguments[0].querySelector('.el-select__wrapper');"
            "(w || arguments[0]).click();",
            select,
        )
        self._click_option(label)

        # 校验：选中后下拉框的显示文本应包含目标选项
        shown = self.driver.execute_script(
            "return (arguments[0].innerText || '').trim();", select
        )
        if label not in (shown or ""):
            raise RuntimeError(f"选择「{label}」未生效，下拉当前显示：{shown!r}")

    def _click_option(self, label, timeout=10):
        """点击当前可见下拉面板中指定文本的选项（JS 实现）。

        Element Plus 的下拉面板渲染在 body 级，多版本 class 结构不一，
        统一遍历可见的 .el-select-dropdown__item，按文本精确匹配后派发冒泡 click。
        """
        js_wait = (
            "var items = Array.from(document.querySelectorAll('.el-select-dropdown__item'))"
            ".filter(function(e){ return e.offsetParent !== null; });"
            "return items.length > 0;"
        )
        WebDriverWait(self.driver, timeout).until(lambda d: d.execute_script(js_wait))

        js_click = (
            "var target = arguments[0];"  # 同上：回调内不能直接用 arguments[0]
            "var items = Array.from(document.querySelectorAll('.el-select-dropdown__item'))"
            ".filter(function(e){ return e.offsetParent !== null; });"
            "var t = items.find(function(e){"
            "  return (e.innerText || '').trim() === target;"
            "});"
            "if (!t) return false;"
            "t.dispatchEvent(new MouseEvent('click', {bubbles: true}));"
            "return true;"
        )
        clicked = self.driver.execute_script(js_click, label)
        if not clicked:
            diag = self.driver.execute_script(
                "return JSON.stringify(Array.from(document.querySelectorAll('.el-select-dropdown__item'))"
                ".filter(function(e){return e.offsetParent !== null;})"
                ".map(function(e){return (e.innerText || '').trim();}));"
            )
            raise RuntimeError(f"下拉中未找到选项「{label}」，当前可见选项：{diag}")

    def _wait_list_refresh(self, timeout=10):
        """等待列表刷新完成（等待 loading 遮罩消失）。"""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: not d.find_elements(
                    By.XPATH,
                    "//div[contains(@class,'el-loading-mask') and not(contains(@style,'display: none'))]",
                )
            )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 数据读取
    # ------------------------------------------------------------------
    def get_headers(self):
        """返回表头文本列表。"""
        return [h.text.strip() for h in self.driver.find_elements(*self.HEADERS) if h.text.strip()]

    def get_rows(self):
        """返回表格数据（按表头映射为 dict 列表）。"""
        headers = self.get_headers()
        result = []
        for row in self.driver.find_elements(*self.ROWS):
            cells = row.find_elements(*self.ROW_CELLS)
            texts = [c.text.strip() for c in cells]
            item = {}
            for idx, text in enumerate(texts):
                key = headers[idx] if idx < len(headers) else f"col{idx}"
                item[key] = text
            result.append(item)
        return result

    def get_row_count(self):
        return len(self.driver.find_elements(*self.ROWS))

    def is_empty(self):
        """列表是否为空（显示暂无数据或 0 行）。"""
        return self.get_row_count() == 0

    def get_total(self):
        """解析分页中的「共 N 条」，返回整数；解析失败返回 None。"""
        try:
            text = self.get_text(self.TOTAL_TEXT)
        except Exception:
            return None
        digits = "".join(ch for ch in text if ch.isdigit())
        return int(digits) if digits else None

    # ------------------------------------------------------------------
    # 分页操作
    # ------------------------------------------------------------------
    def go_to_page(self, page_no):
        """点击分页中的指定页码（页码从 1 开始）。"""
        locator = (
            By.XPATH,
            "//div[contains(@class,'common-main-pagination')]"
            f"//li[contains(@class,'number') and normalize-space(.)='{page_no}']",
        )
        self.click(locator)
        self._wait_list_refresh()

    def get_active_page(self):
        """返回当前激活页码文本；解析失败返回 None。"""
        try:
            el = self.driver.find_element(
                By.XPATH,
                "//div[contains(@class,'common-main-pagination')]"
                "//li[contains(@class,'number') and contains(@class,'is-active')]",
            )
            return el.text.strip()
        except Exception:
            return None
