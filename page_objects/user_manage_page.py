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

import time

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

        注意：重置必须同时回到第 1 页——前端带条件查询不会把 current 重置为 1，
        上一条分页用例把列表留在第 2 页后，按用户名搜索会带着 current=2 查询，
        唯一匹配落在空页上，表现为「新增用户查不到」（test_delete_user 间歇失败根因）。
        """
        self.ensure_on_page(
            f"{Config.XUNJIAN_WEB_BASE_URL}{self.PATH}",
            marker=self.PATH,
            ready=self.wait_table_loaded,
            reset=self._reset_filters_and_page,
        )

    def _reset_filters_and_page(self):
        """清空筛选条件，并把页码恢复到第 1 页。"""
        self.click_reset()
        active = self.get_active_page()
        if active not in (None, "", "1"):
            self.go_to_page(1)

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

        # 等 message-box 真正关闭，再静置超过前端节流窗口：
        # 确认弹窗刚点完「确定」就点「查询」，点击会落在节流窗口内被静默丢弃，
        # 表现为列表不重新请求、后续读到的都是旧数据（test_delete_user 间歇失败根因）。
        deadline = time.time() + 5
        while time.time() < deadline:
            if not self.is_dialog_open():
                break
            time.sleep(0.2)
        time.sleep(0.8)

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

    def wait_rows_by_username(self, username, timeout=8):
        """等查询结果落地：轮询直到「用户名」精确匹配行出现，超时返回最后状态。

        用户列表查询不一定置 v-loading，_wait_list_refresh 可能立即返回，
        读行前必须按数据本身等待；结果本就该为空时兜底超时放行。
        若等待过半仍未命中，重发一次查询自愈（查询被节流丢弃时列表不会
        重新请求，仅靠轮询永远读到旧数据）。
        """
        deadline = time.time() + timeout
        matched = []
        reclicked = False
        while True:
            matched = self.get_rows_by_username(username)
            if matched or time.time() > deadline:
                return matched
            if not reclicked and time.time() > deadline - timeout / 2:
                self.click_search()
                reclicked = True
            time.sleep(0.4)

    def wait_username_gone(self, username, timeout=8):
        """轮询等待该账号从查询结果中消失（删除后复核用），返回是否已消失。"""
        deadline = time.time() + timeout
        while True:
            if not self.get_rows_by_username(username):
                return True
            if time.time() > deadline:
                return False
            time.sleep(0.4)

    def dump_search_diagnostics(self, username):
        """搜索未命中时的失败现场取证（临时诊断方法）。

        关键判别是 total_after_search：
        - 等于 reset 后的全量 total → 查询请求根本没发出去（点击被丢弃）；
        - 等于 0 → 查询已生效但服务端没返回该用户（创建未落库/后端延迟）；
        - 大于 0 但无精确匹配 → 查询参数或数据错位。
        """
        info = {}
        info["input_value"] = self.driver.execute_script(
            "var i = document.querySelector(\"input[placeholder='请输入用户名']\");"
            "return i ? i.value : null;"
        )
        info["active_page"] = self.get_active_page()
        info["total_after_search"] = self.get_total()
        info["row_count_after_search"] = self.get_row_count()
        info["search_first_rows"] = [r.get("用户名") for r in self.get_rows()[:3]]

        self.click_reset()
        time.sleep(1.5)
        info["total_after_reset"] = self.get_total()
        info["reset_first_rows"] = [r.get("用户名") for r in self.get_rows()[:3]]
        info["reset_scan_hit"] = bool(self.get_rows_by_username(username))
        return info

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
        matches = self.wait_rows_by_username(username)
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

        # 复核：重新查询，等结果落地后确认该账号已不存在
        self.search_by_username(username)
        return self.wait_username_gone(username)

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
        """返回表头文本列表（JS innerText）。

        必须走 JS：Selenium .text 的 rendered-text 算法在部分 chromedriver
        上会间歇返回空串，表头一旦读空被过滤，列映射整体错位，
        「用户名」键缺失导致精确匹配全部失败（test_delete_user 间歇失败根因）。
        """
        els = self.driver.find_elements(*self.HEADERS)
        return [
            t for t in self.driver.execute_script(
                "return Array.from(arguments[0]).map("
                "function(e){ return (e.innerText || '').trim(); });",
                els,
            ) if t
        ]

    def get_rows(self):
        """返回表格数据（按表头映射为 dict 列表；单元格走 JS innerText，理由同 get_headers）。"""
        headers = self.get_headers()
        result = []
        for row in self.driver.find_elements(*self.ROWS):
            cells = row.find_elements(*self.ROW_CELLS)
            texts = self.driver.execute_script(
                "return Array.from(arguments[0]).map("
                "function(c){ return (c.innerText || '').trim(); });",
                cells,
            )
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
        """解析分页中的「共 N 条」，返回整数；解析失败返回 None。

        与角色管理页同类：读取必须走 JS innerText，避免 Selenium .text
        在该 span 上返回空串导致误判 None。
        """
        try:
            el = self.find(self.TOTAL_TEXT)
            text = self.driver.execute_script(
                "return arguments[0].innerText;", el
            ) or ""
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
        """返回当前激活页码文本；解析失败返回 None（JS innerText，理由同 get_headers）。"""
        try:
            el = self.driver.find_element(
                By.XPATH,
                "//div[contains(@class,'common-main-pagination')]"
                "//li[contains(@class,'number') and contains(@class,'is-active')]",
            )
            return self.driver.execute_script(
                "return (arguments[0].innerText || '').trim();", el
            )
        except Exception:
            return None
