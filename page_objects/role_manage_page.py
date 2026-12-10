"""巡检系统 (xunjian_web) 权限管理 — 角色管理列表 Page Object。

页面路由：/system/role（侧边栏 权限管理 → 角色管理）

通过逆向前端 JS 确认的实现细节（index-BuIpo8RX.js / index-DA_vlo96.js / index-WR7S8Xge.js）：
- 列表接口：POST /role/page，参数 {current, size, roleName}
  返回 data.records（列表）、data.total（总数）
- 表格列：序号（type=index） / 角色名称 roleName / 操作（修改、分配菜单、删除）
- 筛选区：仅「角色名称」一个输入框 + 查询 / 重置 / 新增 按钮
- 分页：自定义 Pagination 组件（内部仍是 el-pagination，
  layout = total, sizes, prev, pager, next, jumper）
- 新增/编辑共用同一个弹窗组件 AddAndEdit，title 依 role.id 区分
  「新增角色」/「编辑角色」，只有「角色名称」一个表单项
- 校验规则：required → 「请输入角色名称」
            min 2 max 20 → 「长度在 2 到 20 个字符」
- 保存链路：点保存 → 节流 500ms → 表单校验 → 500ms 后 emit save 并关闭弹窗 →
  父组件发请求 → ElMessage.success（toast，**不是 message-box，无需点确定**）
  校验失败时弹窗保持打开，不做任何请求
- 删除：ElMessageBox.confirm（确定按钮「确定」，取消按钮「取消」）
- 权限：新增按钮与操作列仅在 userRole === 0（超级管理员）时渲染

两个必须注意的定位陷阱：
1. 筛选区输入框与弹窗输入框的 placeholder **完全相同**（都是「请输入角色名称」），
   因此弹窗内元素一律限定在 .el-dialog 作用域内查找。
2. 该页按钮文本是 button 的直接文本节点（**没有 span 包裹**），
   因此统一用 button 自身的 normalize-space(.) 匹配，不能依赖 .//span。
"""

import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from core.base_page import BasePage
from common.config import Config

# 表格、搜索区、分页的外层容器（用于限定作用域，避免同名元素互相干扰）
_SCOPE_SEARCH = "//div[contains(@class,'common-main-search')]"
_SCOPE_TABLE = "//div[contains(@class,'common-main-table')]"
_SCOPE_PAGE = "//div[contains(@class,'common-main-pagination')]"


class RoleManagePage(BasePage):
    # 路由
    PATH = "/system/role"

    # ------------------------------------------------------------------
    # 筛选区
    # ------------------------------------------------------------------
    SEARCH_INPUT = (
        By.XPATH,
        _SCOPE_SEARCH + "//input[@placeholder='请输入角色名称']",
    )
    # 该页按钮文本是 button 的直接文本节点（形如 " 查询 "），没有 span 包裹，
    # 所以用 button 自身的 normalize-space(.) 精确匹配
    SEARCH_BTN = (By.XPATH, _SCOPE_SEARCH + "//button[normalize-space(.)='查询']")
    RESET_BTN = (By.XPATH, _SCOPE_SEARCH + "//button[contains(@class,'customize-reset')]")
    ADD_BTN = (By.XPATH, _SCOPE_SEARCH + "//button[normalize-space(.)='新增']")

    # ------------------------------------------------------------------
    # 表格
    # ------------------------------------------------------------------
    HEADERS = (
        By.XPATH,
        _SCOPE_TABLE + "//thead//th//div[contains(@class,'cell')]",
    )
    ROWS = (
        By.XPATH,
        _SCOPE_TABLE + "//tbody//tr[contains(@class,'el-table__row')]",
    )
    ROW_CELLS = (By.XPATH, ".//td[contains(@class,'el-table__cell')]")
    # 空列表用 class 定位，**不要依赖「暂无数据」文案**：
    # 文案随 Element Plus 的 locale 变化（未配置 zh-cn 时是 No Data），
    # 按文案匹配会在空结果时永远等不到，表现为 wait_table_loaded 超时
    EMPTY_BLOCK = (
        By.XPATH,
        _SCOPE_TABLE + "//div[contains(@class,'el-table__empty')]",
    )

    # 表格期望列（不含「操作」：操作列受权限控制，非超管账号不会渲染）
    EXPECTED_COLUMNS = ["序号", "角色名称"]

    # ------------------------------------------------------------------
    # 分页
    # ------------------------------------------------------------------
    TOTAL_TEXT = (
        By.XPATH,
        _SCOPE_PAGE + "//span[contains(@class,'el-pagination__total')]",
    )
    PAGE_SIZES_SELECT = (
        By.XPATH,
        # 注意：sizes 容器是 <span>（自定义分页组件），不能写死 //div，
        # 用 //* 兼容标签变化；内部 .el-select 是 div。
        _SCOPE_PAGE + "//*[contains(@class,'el-pagination__sizes')]//div[contains(@class,'el-select')]",
    )

    # ------------------------------------------------------------------
    # 行内操作按钮（相对 tr 元素）
    # ------------------------------------------------------------------
    _BTN_EDIT = ".//button[normalize-space(.)='修改']"
    _BTN_DELETE = ".//button[normalize-space(.)='删除']"

    # 页面给保存按钮加了 500ms 节流（debounce）：
    # 节流窗口内的重复点击会被 clearTimeout 吞掉，连 DOM 上的 click 都不会进 handler，
    # 导致「点了保存却毫无反应」的假象。这里的间隔须大于 500ms 才安全。
    _SAVE_THROTTLE_MS = 500

    def __init__(self, driver, timeout=10):
        super().__init__(driver, timeout)
        self._last_save_click = 0.0

    def open(self):
        """导航打开角色管理页并等待表格加载（整页加载，会重置侧边栏状态）。"""
        self.driver.get(f"{Config.XUNJIAN_WEB_BASE_URL}{self.PATH}")
        self.wait_table_loaded()

    def ensure_open(self):
        """确保处于角色管理页。

        已在目标页时不重新加载页面（避免 SPA 重载导致侧边栏收缩、需重复展开菜单），
        只通过「重置」清空上一次用例留下的筛选条件；不在目标页时才导航进入。
        """
        self.ensure_on_page(
            f"{Config.XUNJIAN_WEB_BASE_URL}{self.PATH}",
            marker=self.PATH,
            ready=self.wait_table_loaded,
            reset=self.click_reset,
        )

    def wait_table_loaded(self, timeout=15):
        """等待表格渲染完成（有数据行或处于空状态）。"""
        WebDriverWait(self.driver, timeout).until(
            lambda d: d.find_elements(*self.ROWS) or d.find_elements(*self.EMPTY_BLOCK)
        )

    def _rows_signature(self):
        """返回当前表格数据的指纹（每行单元格文本拼接），用于判断列表是否刷新。

        该页的查询函数不走 loading 遮罩（只有初次加载与切页大小才置 v-loading），
        因此**无法靠遮罩判断查询是否完成**，只能比较数据指纹是否变化。
        """
        signature = []
        for row in self.driver.find_elements(*self.ROWS):
            cells = row.find_elements(*self.ROW_CELLS)
            texts = self.driver.execute_script(
                "return Array.from(arguments[0]).map("
                "function(c){ return (c.innerText || '').trim(); });",
                cells,
            )
            signature.append("|".join(texts))
        return tuple(signature)

    def wait_empty(self, timeout=15):
        """等待列表变为空（行数归零），返回是否成功。

        查询「不存在的关键字」后不能立刻 is_empty()：请求返回前表格里仍是上一次的数据，
        立即判断会误读成"还有数据"。这里显式等待行数归零。
        """
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: not d.find_elements(*self.ROWS)
            )
            return True
        except Exception:
            return False

    def wait_rows_present(self, timeout=15):
        """等待列表至少出现一行数据，返回是否成功。"""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.find_elements(*self.ROWS)
            )
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------
    # 筛选操作
    # ------------------------------------------------------------------
    def search_by_name(self, role_name):
        """按角色名称查询（自动点击查询按钮）。"""
        self.type(self.SEARCH_INPUT, role_name)
        self.click_search()

    def get_search_value(self):
        """返回筛选区输入框的当前值。

        注意：input 元素的 .text 恒为空字符串，必须读 value 属性。
        """
        element = self.find(self.SEARCH_INPUT)
        return element.get_attribute("value") or ""

    def click_search(self):
        """点击查询，并等待列表刷新为本次查询的结果。"""
        prev = self._rows_signature()
        self.click(self.SEARCH_BTN)
        self._wait_list_refresh(prev_signature=prev)

    def click_reset(self):
        """点击重置（清空筛选条件并恢复全量列表）。"""
        prev = self._rows_signature()
        self.click(self.RESET_BTN)
        self._wait_list_refresh(prev_signature=prev)

    # ------------------------------------------------------------------
    # 数据读取
    # ------------------------------------------------------------------
    def get_headers(self):
        """返回表头文本列表（JS innerText，避免 Selenium .text 间歇返回空串）。"""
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
        """列表是否为空（0 行）。"""
        return self.get_row_count() == 0

    def get_names(self):
        """返回当前页所有角色名称。"""
        return [r.get("角色名称", "") for r in self.get_rows()]

    def _column_index(self, column):
        """返回指定表头所在的列序号（1-based），未找到时返回 None。"""
        headers = self.get_headers()
        return headers.index(column) + 1 if column in headers else None

    def _find_row_element(self, role_name):
        """按「角色名称」列精确匹配，返回对应的 tr 元素；未找到返回 None。

        角色名称列的位置从表头动态计算，避免依赖固定的 td 序号。
        """
        idx = self._column_index("角色名称") or 2
        for row in self.driver.find_elements(*self.ROWS):
            cells = row.find_elements(*self.ROW_CELLS)
            if idx <= len(cells):
                # 行内文本必须走 JS innerText（.text 间歇返回空串，见 get_total 注释）
                text = self.driver.execute_script(
                    "return (arguments[0].innerText || '').trim();",
                    cells[idx - 1],
                )
                if text == role_name:
                    return row
        return None

    def _locate_role(self, role_name):
        """确保目标角色可见后再定位。

        新增/编辑后列表回到第 1 页，当角色总数超过每页容量时，目标角色可能
        不在当前页。因此当前页查不到时，先按名称过滤再定位，避免误判「不存在」。
        """
        if self.get_row_by_name(role_name) is None:
            self.search_by_name(role_name)
        return self._find_row_element(role_name)

    def get_row_by_name(self, role_name):
        """返回角色名称精确匹配的行 dict；未找到返回 None。"""
        for row in self.get_rows():
            if row.get("角色名称") == role_name:
                return row
        return None

    def wait_row_present(self, role_name, timeout=15):
        """等待列表中出现指定角色，返回该行 dict；超时返回 None。"""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: self.get_row_by_name(role_name) is not None
            )
        except Exception:
            return None
        return self.get_row_by_name(role_name)

    def wait_row_absent(self, role_name, timeout=15):
        """等待列表中不再包含指定角色，返回是否已消失。"""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: self.get_row_by_name(role_name) is None
            )
            return True
        except Exception:
            return False

    def get_total(self):
        """解析分页中的「共 N 条」，返回整数；解析失败返回 None。

        必须走 JS innerText：该 span 元素可见、有尺寸、innerText/textContent
        均正常，但部分 chromedriver 下 Selenium .text 的 rendered-text 算法
        返回空串（与 el-table 固定列同类问题），用 .text 会稳定拿到 None。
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
            _SCOPE_PAGE + f"//li[contains(@class,'number') and normalize-space(.)='{page_no}']",
        )
        self.click(locator)
        self._wait_list_refresh()

    def get_page_count(self):
        """返回分页器中的页码数量（最后一页的页码；只有 1 页时 el-pagination 仍会渲染 1）。"""
        try:
            numbers = self.driver.find_elements(
                By.XPATH, _SCOPE_PAGE + "//li[contains(@class,'number')]"
            )
            texts = [
                t for t in self.driver.execute_script(
                    "return Array.from(arguments[0]).map("
                    "function(n){ return (n.innerText || '').trim(); });",
                    numbers,
                ) if t.isdigit()
            ]
            return max(int(t) for t in texts) if texts else 0
        except Exception:
            return 0

    def get_active_page(self):
        """返回当前激活页码文本；解析失败返回 None（JS innerText，理由同 get_total）。"""
        try:
            el = self.driver.find_element(
                By.XPATH,
                _SCOPE_PAGE + "//li[contains(@class,'number') and contains(@class,'is-active')]",
            )
            return self.driver.execute_script(
                "return (arguments[0].innerText || '').trim();", el
            )
        except Exception:
            return None

    def set_page_size(self, size, timeout=10):
        """切换每页条数（10 / 20 / 50 / 100）。

        每页条数下拉是 el-select，选中后触发 handleSizeChange 重新查询。
        """
        select = self.wait.until(
            lambda d: d.find_element(*self.PAGE_SIZES_SELECT)
        )
        self.driver.execute_script(
            "var w = arguments[0].querySelector('.el-select__wrapper');"
            "(w || arguments[0]).click();",
            select,
        )

        # 优先精确匹配「N条/页」，避免 size=10 时误命中「100条/页」
        js_click = (
            "var target = arguments[0];"
            "var wanted = target + '条/页';"
            "var items = Array.from(document.querySelectorAll('.el-select-dropdown__item'))"
            ".filter(function(e){ return e.offsetParent !== null; });"
            "var t = items.find(function(e){"
            "  return (e.innerText || '').replace(/\\s/g, '') === wanted;"
            "});"
            "t = t || items.find(function(e){"
            "  return (e.innerText || '').trim().indexOf(target) >= 0;"
            "});"
            "if (!t) return false;"
            "t.dispatchEvent(new MouseEvent('click', {bubbles: true}));"
            "return true;"
        )
        clicked = self.driver.execute_script(js_click, f"{size}")
        if not clicked:
            diag = self.driver.execute_script(
                "return JSON.stringify(Array.from(document.querySelectorAll('.el-select-dropdown__item'))"
                ".filter(function(e){return e.offsetParent !== null;})"
                ".map(function(e){return (e.innerText || '').trim();}));"
            )
            raise RuntimeError(f"每页条数下拉中未找到 {size}，当前可见选项：{diag}")
        self._wait_list_refresh(timeout)

    # ------------------------------------------------------------------
    # 新增 / 编辑弹窗
    # ------------------------------------------------------------------
    _VISIBLE_DIALOG_JS = (
        "return Array.from(document.querySelectorAll('.el-dialog'))"
        ".some(function(d){ return d.offsetParent !== null; });"
    )

    def _dialog(self, title_keyword, timeout=10):
        """返回当前可见弹窗元素（按标题关键字匹配）。"""
        js = (
            "var target = arguments[0];"
            "var dlgs = Array.from(document.querySelectorAll('.el-dialog'))"
            ".filter(function(d){ return d.offsetParent !== null; });"
            "var dlg = dlgs.filter(function(d){"
            "  return (d.innerText || '').indexOf(target) >= 0;"
            "})[0] || dlgs[0];"
            "return dlg || null;"
        )
        try:
            return WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script(js, title_keyword)
            )
        except Exception:
            raise RuntimeError(f"未找到弹窗：{title_keyword}")

    def get_dialog_title(self, timeout=10):
        """返回当前可见弹窗的标题文本。"""
        js = (
            "var dlgs = Array.from(document.querySelectorAll('.el-dialog'))"
            ".filter(function(d){ return d.offsetParent !== null; });"
            "if (!dlgs.length) return null;"
            "var h = dlgs[0].querySelector('.el-dialog__header');"
            "return (h ? h.innerText : dlgs[0].innerText || '').trim();"
        )
        return WebDriverWait(self.driver, timeout).until(lambda d: d.execute_script(js))

    def click_add(self):
        """点击「新增」打开新增角色弹窗。"""
        try:
            self.click(self.ADD_BTN)
        except Exception:
            raise RuntimeError(
                "未找到「新增」按钮：该按钮仅在 userRole===0（超级管理员）时渲染，"
                "请确认当前账号具备角色管理权限"
            )
        self._dialog("新增角色")
        title = self.get_dialog_title()
        if "新增角色" not in (title or ""):
            raise RuntimeError(f"打开的弹窗标题异常：{title!r}")

    def click_edit(self, role_name):
        """点击指定角色所在行的「修改」按钮，打开编辑弹窗。"""
        row = self._locate_role(role_name)
        if row is None:
            raise RuntimeError(f"列表中未找到角色：{role_name}")
        self._click_row_button(row, self._BTN_EDIT, role_name)

        self._dialog("编辑角色")
        title = self.get_dialog_title()
        if "编辑角色" not in (title or ""):
            raise RuntimeError(f"打开的弹窗标题异常：{title!r}")

    def _click_row_button(self, row, relative_xpath, role_name):
        """在行内点击指定文本的按钮。"""
        try:
            buttons = row.find_elements(By.XPATH, relative_xpath)
        except Exception:
            buttons = []
        if not buttons:
            diag = self.driver.execute_script(
                "return (arguments[0].innerText || '').trim();", row
            )
            raise RuntimeError(
                f"角色「{role_name}」行内未找到按钮 {relative_xpath}，该行文本：{diag!r}"
            )
        self.driver.execute_script("arguments[0].click();", buttons[0])

    def _dialog_input(self, placeholder, timeout=10):
        """在弹窗内按 placeholder 定位输入框（必须与筛选区同名输入框区分）。"""
        js = (
            "var target = arguments[0];"
            "var dlgs = Array.from(document.querySelectorAll('.el-dialog'))"
            ".filter(function(d){ return d.offsetParent !== null; });"
            "if (!dlgs.length) return null;"
            "var inputs = Array.from(dlgs[0].querySelectorAll('input'));"
            "var t = inputs.find(function(i){ return (i.placeholder || '') === target; });"
            "return t || null;"
        )
        try:
            return WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script(js, placeholder)
            )
        except Exception:
            raise RuntimeError(f"弹窗内未找到输入框：{placeholder}")

    def fill_role_name(self, role_name):
        """填写弹窗内的「角色名称」。"""
        element = self._dialog_input("请输入角色名称")
        self.clear_input(element)
        if role_name:
            element.send_keys(role_name)
        return element

    def get_dialog_input_value(self):
        """读取弹窗内「角色名称」输入框的当前值。"""
        element = self._dialog_input("请输入角色名称")
        return self.driver.execute_script("return arguments[0].value;", element)

    def click_dialog_button(self, text, timeout=10):
        """点击当前可见弹窗内的按钮（按文本精确匹配，排除 message-box）。"""
        js = (
            "var target = arguments[0];"
            "var dlgs = Array.from(document.querySelectorAll('.el-dialog'))"
            ".filter(function(d){ return d.offsetParent !== null; });"
            "if (!dlgs.length) return false;"
            "var btns = Array.from(dlgs[0].querySelectorAll('button'));"
            "var b = btns.find(function(x){ return (x.innerText || '').trim() === target; });"
            "if (!b) return false;"
            "b.click(); return true;"
        )
        if not self.driver.execute_script(js, text):
            raise RuntimeError(f"弹窗内未找到按钮：{text}")

    def get_form_errors(self):
        """返回弹窗内可见的表单校验错误文本列表。"""
        js = (
            "return Array.from(document.querySelectorAll('.el-form-item__error'))"
            ".filter(function(e){ return e.offsetParent !== null; })"
            ".map(function(e){ return (e.innerText || '').trim(); });"
        )
        return self.driver.execute_script(js) or []

    def is_dialog_open(self):
        """弹窗是否可见。"""
        return bool(self.driver.execute_script(self._VISIBLE_DIALOG_JS))

    def close_dialog(self):
        """点击弹窗内的「取消」关闭弹窗。"""
        self.click_dialog_button("取消")
        WebDriverWait(self.driver, 10).until(
            lambda d: not d.execute_script(self._VISIBLE_DIALOG_JS)
        )

    def _throttle_wait(self):
        """规避保存按钮的 500ms 节流：不足一个节流窗口时补齐等待。

        必填校验类用例会在同一个弹窗里连续点多次保存，若两次点击落在同一窗口内，
        后一次会被 debounce 静默丢弃，表现为「点了保存无任何反应」。
        """
        elapsed = (time.time() - self._last_save_click) * 1000
        if 0 < elapsed < self._SAVE_THROTTLE_MS:
            time.sleep((self._SAVE_THROTTLE_MS - elapsed) / 1000 + 0.1)

    def submit_dialog(self, timeout=20):
        """点击保存并等待弹窗关闭（保存成功的可靠信号）。

        该页保存成功后只弹 ElMessage toast（无需点确定），弹窗会同步关闭；
        若校验失败或后端报错，弹窗保持打开 —— 此时抛出带诊断信息的异常。
        """
        self._throttle_wait()
        self._last_save_click = time.time()
        self.click_dialog_button("保存")
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: not d.execute_script(self._VISIBLE_DIALOG_JS)
            )
        except Exception:
            errors = self.get_form_errors()
            raise RuntimeError(
                f"保存后弹窗未关闭，疑似校验未通过或接口报错；"
                f"表单错误：{errors}，弹窗文本：{self._dialog_text()!r}"
            )
        self._wait_list_refresh(timeout)

    def submit_dialog_expect_failure(self, timeout=10):
        """点击保存并等待表单校验错误出现（校验失败时弹窗保持打开）。

        :return: 校验错误文本列表
        """
        self._throttle_wait()
        self._last_save_click = time.time()
        self.click_dialog_button("保存")
        try:
            WebDriverWait(self.driver, timeout).until(lambda d: self.get_form_errors())
        except Exception:
            raise RuntimeError(
                f"点击保存后未出现表单校验提示（预期校验失败），"
                f"弹窗文本：{self._dialog_text()!r}"
            )
        return self.get_form_errors()

    def add_role(self, role_name):
        """走完整 UI 流程新增角色，返回列表中的行 dict。"""
        self.click_add()
        self.fill_role_name(role_name)
        self.submit_dialog()

        row = self.wait_row_present(role_name)
        if row is None:
            # 角色总数较多时新增项可能落在下一页，改为按名称过滤后复核
            self.search_by_name(role_name)
            row = self.get_row_by_name(role_name)
        if row is None:
            raise RuntimeError(
                f"新增角色 {role_name} 后列表中查不到该角色，当前列表：{self.get_names()}"
            )
        return row

    def edit_role(self, old_name, new_name):
        """把指定角色改名为 new_name，返回改后的行 dict。"""
        self.click_edit(old_name)
        self.fill_role_name(new_name)
        self.submit_dialog()

        row = self.wait_row_present(new_name)
        if row is None:
            self.search_by_name(new_name)
            row = self.get_row_by_name(new_name)
        if row is None:
            raise RuntimeError(
                f"编辑后未查到新角色名 {new_name}，当前列表：{self.get_names()}"
            )
        return row

    _CONFIRM_VISIBLE_JS = (
        "return Array.from(document.querySelectorAll('.el-message-box'))"
        ".some(function(b){ return b.offsetParent !== null; });"
    )

    def _click_delete_and_wait_prompt(self, role_name):
        """点击行内「删除」并等待二次确认框出现。

        :return: True 表示确认框已弹出；False 表示列表中不存在该角色
        """
        row = self._locate_role(role_name)
        if row is None:
            return False

        matches = [n for n in self.get_names() if n == role_name]
        if len(matches) > 1:
            raise RuntimeError(
                f"角色「{role_name}」存在 {len(matches)} 条重名记录，拒绝删除以避免误删"
            )
        self._click_row_button(row, self._BTN_DELETE, role_name)

        try:
            WebDriverWait(self.driver, 10).until(
                lambda d: d.execute_script(self._CONFIRM_VISIBLE_JS)
            )
        except Exception:
            raise RuntimeError(f"点击删除后未弹出二次确认框：{role_name}")
        return True

    def _click_message_box_button(self, texts, timeout=10):
        """点击当前确认框中的按钮（按候选文案依次尝试），并等待确认框关闭。"""
        js = (
            "var btns = arguments[0];"
            "var boxes = Array.from(document.querySelectorAll('.el-message-box'))"
            ".filter(function(b){ return b.offsetParent !== null; });"
            "if (!boxes.length) return false;"
            "var list = Array.from(boxes[0].querySelectorAll('button'));"
            "var ok = null;"
            "for (var i = 0; i < btns.length && !ok; i++) {"
            "  ok = list.find(function(x){ return (x.innerText || '').trim() === btns[i]; });"
            "}"
            "if (!ok) return false;"
            "ok.click(); return true;"
        )
        if not WebDriverWait(self.driver, timeout).until(
            lambda d: d.execute_script(js, texts)
        ):
            raise RuntimeError(f"确认框中未找到按钮：{texts}")

        WebDriverWait(self.driver, timeout).until(
            lambda d: not d.execute_script(self._CONFIRM_VISIBLE_JS)
        )

    def delete_role(self, role_name):
        """删除指定角色（含二次确认），并复核确实删除成功。

        :return: True 表示已删除；False 表示列表中不存在该角色
        """
        if not self._click_delete_and_wait_prompt(role_name):
            return False

        self._click_message_box_button(["确定", "确认", "删除"])
        self._wait_list_refresh()
        return self.wait_row_absent(role_name)

    def cancel_delete_role(self, role_name):
        """点删除后在确认框点「取消」，校验数据未被删除。

        :return: True 表示取消生效且角色仍存在
        """
        if not self._click_delete_and_wait_prompt(role_name):
            raise RuntimeError(f"列表中未找到角色：{role_name}")

        self._click_message_box_button(["取消", "Cancel"])
        self._wait_list_refresh()
        return self.get_row_by_name(role_name) is not None

    # ------------------------------------------------------------------
    # 内部辅助
    # ------------------------------------------------------------------
    def _dialog_text(self):
        """返回当前弹窗的文本摘要（用于失败诊断）。"""
        js = (
            "var dlgs = Array.from(document.querySelectorAll('.el-dialog'))"
            ".filter(function(d){ return d.offsetParent !== null; });"
            "return dlgs.length ? (dlgs[0].innerText || '').trim() : '';"
        )
        try:
            return self.driver.execute_script(js)
        except Exception:
            return ""

    def _wait_list_refresh(self, timeout=10, prev_signature=None):
        """等待列表刷新完成。

        分两步：
        1. 若出现 loading 遮罩，先等它消失（切每页条数等场景会触发遮罩）；
        2. 若给了 prev_signature，再等数据指纹发生变化 —— 查询/重置后结果必须真正落地。

        为什么需要第 2 步：该页的查询函数没有置 v-loading，遮罩根本不会出现，
        只等遮罩会立即返回，后续断言就会读到上一次查询的数据（竞态）。
        若本次结果与上次完全一致，这里会等满 settle 超时后放行（属正常情况，不算失败）。
        """
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: not d.find_elements(
                    By.XPATH,
                    "//div[contains(@class,'el-loading-mask') and not(contains(@style,'display: none'))]",
                )
            )
        except Exception:
            pass

        if prev_signature is not None:
            try:
                WebDriverWait(self.driver, 3).until(
                    lambda d: self._rows_signature() != prev_signature
                )
            except Exception:
                # 结果与上次一致（如重置后仍是全量同样数据），无需再等
                pass

        self.wait_table_loaded(timeout)
