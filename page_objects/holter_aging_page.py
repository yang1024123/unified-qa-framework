"""巡检系统 (xunjian_web) — holter老化 模块页面对象（功能测试用）。

页面结构（与前端实际菜单一致）
--------
一级菜单「holter老化」下有三个**二级菜单页面**（不是页内 tab）：
    待检测 / 检测中 / 已完成 —— 与「巡检老化」下的子项同名。

关键点：系统里「巡检老化」与「holter老化」下存在**同名子项**，全局 XPath
会先命中被折叠（display:none）的那个，导致 element_to_be_clickable 一直超时。
因此点击叶子时必须用「已展开且标题匹配父菜单」的 el-sub-menu 上下文限定
（与视觉侧 pages/xh_esolution/home_page.py 同源的做法）。

列表页为系统统一的 common-main-table / common-main-pagination 组件
（与用户管理 / 角色管理同构），定位器惯例保持一致。
"""

import re
import time

import pytest

from selenium.webdriver.common.by import By
from selenium.common.exceptions import TimeoutException
from selenium.common.exceptions import ElementClickInterceptedException
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from core.base_page import BasePage
from common.config import Config


class HolterAgingPage(BasePage):
    MENU = "holter老化"
    LEAVES = ("待检测", "检测中", "已完成")

    # 当前所在列表页（go() 的导航缓存；实例首次赋值后自动变为实例属性）
    _current_leaf = None

    # 表格（系统统一组件，与 user/role 管理页同构）
    TABLE = (By.XPATH, "//div[contains(@class,'common-main-table')]")
    HEADERS = (
        By.XPATH,
        "//div[contains(@class,'common-main-table')]//thead//th//div[contains(@class,'cell')]",
    )
    ROWS = (
        By.XPATH,
        "//div[contains(@class,'common-main-table')]//tbody//tr[contains(@class,'el-table__row')]",
    )
    EMPTY_BLOCK = (
        # el-table 空态用 class 定位，不匹配「暂无数据」文案（文案会随组件/语言变化）
        By.CSS_SELECTOR,
        ".common-main-table .el-table__empty-block",
    )

    # 查询区（系统同构：单个编号输入框 + 查询 / 重置）。
    # 措辞随页面不同：待检测/检测中是「请输入终端编号」，已完成是「请输入设备编号」。
    TERMINAL_INPUT = (
        By.XPATH,
        "//input[@placeholder='请输入终端编号' or @placeholder='请输入设备编号']",
    )
    # 仅「已完成」列表有：操作人员 + 开始/结束时间（el-date-picker，可键盘输入）
    OPERATOR_INPUT = (By.XPATH, "//input[@placeholder='请输入操作人员']")
    TIME_START_INPUT = (By.XPATH, "//input[@placeholder='开始时间']")
    TIME_END_INPUT = (By.XPATH, "//input[@placeholder='结束时间']")
    # 仅「已完成」列表有：检测结果状态下拉（选项：合格 / 不合格）
    RESULT_STATUS_SELECT = (
        By.XPATH,
        "//div[contains(@class,'common-main-table')]/preceding::div"
        "[contains(@class,'el-select')][contains(.,'请选择检测结果状态')][1]",
    )
    # 「检测结果」列的 td 索引（探针确认：该列表头 label 为空，无法按名定位）。
    # 取值应始终 ∈ {合格, 不合格}，用例内做样式校验防列结构变化。
    RESULT_STATUS_CELL_INDEX = 13
    SEARCH_BTN = (
        By.XPATH,
        "//div[contains(@class,'common-main-table')]/preceding::button"
        "[.//span[contains(normalize-space(.),'查询')]][1]",
    )
    RESET_BTN = (
        By.XPATH,
        "//div[contains(@class,'common-main-table')]/preceding::button"
        "[contains(@class,'el-button')][.//span[contains(normalize-space(.),'重置')]][1]",
    )

    # 分页
    TOTAL_TEXT = (
        By.XPATH,
        "//div[contains(@class,'common-main-pagination')]//span[contains(@class,'el-pagination__total')]",
    )
    PAGE_SIZE_SELECT = (
        By.CSS_SELECTOR,
        ".common-main-pagination .el-pagination__sizes .el-select",
    )
    NEXT_PAGE_BTN = (By.CSS_SELECTOR, ".common-main-pagination .btn-next")
    ACTIVE_PAGE = (By.CSS_SELECTOR, ".common-main-pagination li.number.is-active")

    # 面包屑（当前页面名，用于断言没有串到同名兄弟页面）
    BREADCRUMB = (
        By.XPATH,
        "//*[contains(@class,'breadcrumb') or contains(@class,'el-breadcrumb')]"
        f"[contains(.,{chr(39)}待检测{chr(39)}) or contains(.,{chr(39)}检测中{chr(39)}) or contains(.,{chr(39)}已完成{chr(39)})]",
    )

    # ------------------------------------------------------------------
    # 导航
    # ------------------------------------------------------------------
    @staticmethod
    def _xq(s):
        """XPath 字符串字面量转义。"""
        return "'" + s.replace("'", "\\'") + "'"

    def _expand_submenu(self, text, timeout=10):
        """展开父级菜单；已展开（is-opened）则不重复点击，避免误折叠。"""
        li_xpath = (
            "//li[contains(@class,'el-sub-menu')]"
            f"[.//*[contains(@class,'el-sub-menu__title')][contains(.,{self._xq(text)})]]"
        )
        li = WebDriverWait(self.driver, timeout).until(
            lambda d: d.find_element(By.XPATH, li_xpath)
        )
        if "is-opened" not in (li.get_attribute("class") or ""):
            title = li.find_element(By.CSS_SELECTOR, ".el-sub-menu__title")
            try:
                title.click()
            except ElementClickInterceptedException:
                # 侧边栏 el-scrollbar__wrap 遮挡时 JS 派发点击绕过
                self.driver.execute_script("arguments[0].click();", title)
            time.sleep(0.6)

    def _click_menu_item(self, text, timeout=10):
        """在已展开的「holter老化」菜单下点击叶子，父上下文限定避免误点同名项。"""
        xpath = (
            "//li[contains(@class,'el-sub-menu') and contains(@class,'is-opened')]"
            f"[.//*[contains(@class,'el-sub-menu__title')][contains(.,{self._xq(self.MENU)})]]"
            f"//li[contains(@class,'el-menu-item')][normalize-space(.)={self._xq(text)}]"
        )
        el = WebDriverWait(self.driver, timeout).until(
            EC.element_to_be_clickable((By.XPATH, xpath))
        )
        try:
            el.click()
        except ElementClickInterceptedException:
            # 「检测中/已完成」组的菜单项常被 el-scrollbar__wrap 遮挡
            # （前一组操作后侧边栏滚动位置变化），JS 派发点击绕过遮挡层
            self.driver.execute_script("arguments[0].click();", el)
        self.demo_step(f"已进入菜单 -> {self.MENU}/{text}")

    def go(self, leaf):
        """进入 holter老化 下的指定二级页面（待检测 / 检测中 / 已完成）。

        带「当前页缓存」：已在目标列表时跳过菜单导航，只确保表格已加载——
        细粒度用例（一操作一用例）连续执行时避免重复进出同一列表。
        """
        assert leaf in self.LEAVES, f"未知子页面: {leaf}"
        if self._current_leaf == leaf and self.driver.find_elements(*self.TABLE):
            self.wait_table_loaded()
            return
        self._expand_submenu(self.MENU)
        self._click_menu_item(leaf)
        time.sleep(1.5)          # 等目标页渲染稳定
        self.wait_table_loaded()
        self._current_leaf = leaf

    # ------------------------------------------------------------------
    # 数据读取
    # ------------------------------------------------------------------
    def wait_table_loaded(self, timeout=15):
        """等待表格渲染完成（有数据行 / 空态块 / 分页总数，任一即可）。

        注意分页总数常驻，重置后的 DOM 重建间隙会被误判为已加载；
        需要「确定有数据行」的场景请用 wait_rows_present()。
        """
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: (d.find_elements(*self.ROWS)
                           or d.find_elements(*self.EMPTY_BLOCK)
                           or d.find_elements(*self.TOTAL_TEXT))
            )
        except TimeoutException:
            tables = self.driver.find_elements(*self.TABLE)
            body = (self.driver.find_element(By.TAG_NAME, "body").text or "")[:300]
            raise TimeoutException(
                f"[holter老化] 表格 {timeout}s 内未加载完成 | URL={self.driver.current_url} | "
                f"common-main-table 容器数={len(tables)} | body 片段={body!r}"
            )

    def wait_rows_present(self, timeout=10):
        """等待真实数据行出现（total>0 的列表在重置/查询后用这个，不等空态分叉）。"""
        WebDriverWait(self.driver, timeout).until(
            lambda d: d.find_elements(*self.ROWS)
        )

    def read_headers(self):
        """读取表头列名列表（去空白，跳过勾选列等空表头）。"""
        cells = self.find_all(self.HEADERS)
        return [c.text.strip() for c in cells if c.text.strip()]

    def read_row_count(self):
        return len(self.driver.find_elements(*self.ROWS))

    def is_empty_state(self):
        return bool(self.driver.find_elements(*self.EMPTY_BLOCK))

    def read_total(self):
        """解析分页「共 N 条」，返回 int；组件缺失或解析失败返回 None。"""
        els = self.driver.find_elements(*self.TOTAL_TEXT)
        if not els:
            return None
        m = re.search(r"\d+", els[0].text)
        return int(m.group()) if m else None

    # ------------------------------------------------------------------
    # 查询 / 重置
    # ------------------------------------------------------------------
    def search_by_terminal(self, terminal_no):
        """按终端编号查询（输入 + 点查询 + 等表格重新加载）。"""
        self.type(self.TERMINAL_INPUT, terminal_no)
        self.click(self.SEARCH_BTN)
        time.sleep(1.2)          # 等列表接口返回
        self.wait_table_loaded()

    def click_reset(self):
        """点重置并等待列表恢复。"""
        self.click(self.RESET_BTN)
        time.sleep(1.2)
        self.wait_table_loaded()

    def read_query_value(self):
        """读取查询输入框当前值（input 元素必须读 value 属性，.text 恒为空）。"""
        return self.find(self.TERMINAL_INPUT).get_attribute("value") or ""

    def read_first_row_texts(self):
        """读取第一行各单元格文本；无数据行返回 []。

        统一用 JS innerText 读取（两个 Selenium .text 陷阱）：
        1. ROWS 定位器可能命中 el-table 的 fixed 列副本（innerText 全空）；
        2. .text 只返回视口内可见文本——21 列宽表横向溢出后，视口外的列
           （如「是否合格」）.text 恒为空，JS innerText 不受视口限制。
        """
        texts = self.driver.execute_script(
            "var t = document.querySelector('.el-table__body-wrapper tbody tr');"
            "return t ? Array.from(t.querySelectorAll('td'))"
            ".map(function(c){ return c.innerText.trim(); }) : [];"
        )
        if not texts:
            rows = self.driver.find_elements(*self.ROWS)
            if not rows:
                return []
            cells = rows[0].find_elements(By.XPATH, ".//td")
            texts = [c.text.strip() for c in cells]
        return texts

    # ---- 已完成列表专属筛选（操作人员 / 时间范围） ----
    def search_by_operator(self, name):
        """按操作人员查询。"""
        self.type(self.OPERATOR_INPUT, name)
        self.click(self.SEARCH_BTN)
        time.sleep(1.2)
        self.wait_table_loaded()

    def search_by_time_range(self, start, end):
        """按时间范围查询（el-date-picker 可编辑：输入后回车确认）。"""
        from selenium.webdriver.common.keys import Keys

        for locator, value in ((self.TIME_START_INPUT, start),
                               (self.TIME_END_INPUT, end)):
            el = self.type(locator, value)
            el.send_keys(Keys.ENTER)
            time.sleep(0.4)
        self.click(self.SEARCH_BTN)
        time.sleep(1.2)
        self.wait_table_loaded()

    def read_time_filter_values(self):
        """读取开始/结束时间输入框当前值（input 必须读 value 属性）。"""
        start = self.find(self.TIME_START_INPUT).get_attribute("value") or ""
        end = self.find(self.TIME_END_INPUT).get_attribute("value") or ""
        return start, end

    def select_result_status(self, label):
        """选择「检测结果状态」下拉（仅已完成列表）。

        展开后选项渲染在 body 级面板，遍历可见 .el-select-dropdown__item
        精确匹配后派发冒泡 click（与 user_manage_page 同源做法），
        最后校验下拉显示文本已变为所选值。
        """
        select = self.driver.find_element(*self.RESULT_STATUS_SELECT)
        self.driver.execute_script(
            "var w = arguments[0].querySelector('.el-select__wrapper');"
            "(w || arguments[0]).click();",
            select,
        )
        time.sleep(0.6)
        clicked = self.driver.execute_script(
            """
            var want = arguments[1];
            var items = Array.from(document.querySelectorAll('.el-select-dropdown__item'));
            var hit = items.find(function(el){
                var r = el.getBoundingClientRect();
                var s = getComputedStyle(el);
                return r.width > 0 && r.height > 0 && s.display !== 'none'
                    && el.textContent.trim() === want;
            });
            if(!hit){ return false; }
            hit.dispatchEvent(new MouseEvent('click', {bubbles: true}));
            return true;
            """,
            select, label,
        )
        if not clicked:
            raise RuntimeError(f"检测结果状态选项 {label!r} 不存在于下拉面板")
        # 该页下拉选择后不自动查询，需手动点「查询」触发
        self.click(self.SEARCH_BTN)
        time.sleep(1.2)
        self.wait_table_loaded()
        shown = (select.text or "").strip()
        if label not in shown:
            raise RuntimeError(f"选择检测结果状态 {label!r} 未生效，当前显示：{shown!r}")

    def read_result_status_column(self, max_rows=10):
        """读取各行「检测结果」列（按表头文本动态对齐列索引）。

        勾选框列使 DOM 列索引比视觉列序偏移 1（与标检记录同款坑），
        写死索引会命中相邻列的 "-"——按表头「检测结果」动态定位。
        """
        idx = self.driver.execute_script(
            "var headers = Array.from("
            "document.querySelectorAll('.el-table__header th'))"
            ".map(function(t){ return t.innerText.trim(); });"
            "return headers.indexOf('是否合格');"
        )
        assert idx is not None and idx >= 0, "表头中找不到「是否合格」列"

        def _read():
            # .text 对视口外列返回空（横向溢出表格）——必须 JS innerText
            return self.driver.execute_script(
                "var idx = arguments[0], max = arguments[1];"
                "return Array.from("
                "document.querySelectorAll('.el-table__body-wrapper tbody tr'))"
                ".slice(0, max).map(function(row){"
                "  var cells = row.querySelectorAll('td');"
                "  return cells.length > idx ? cells[idx].innerText.trim() : '?'; });",
                idx, max_rows,
            )

        # 空态兜底：click_reset 后偶发查询空返回（行波服务 29999 波动，
        # tbody 只剩 el-table__empty-text 占位行、td.text 全空）——先点
        # 一次「查询」重拉数据再轮询；仍空则如实返回空列表（上层按
        # 服务波动自适应处理）
        deadline = time.time() + 20
        retried = False
        values = _read()
        while time.time() < deadline and not any(values):
            if not retried:
                try:
                    btn = self.driver.execute_script(
                        "var btn = Array.from(document.querySelectorAll('button'))"
                        ".find(function(b){"
                        "  return b.getBoundingClientRect().width > 0 &&"
                        "    b.textContent.replace(/\\s/g, '') === '查询'; });"
                        "if (btn) { btn.click(); return true; } return false;"
                    )
                    retried = True
                    print(f"[debug] 空态兜底：点查询重拉（btn={btn}）", flush=True)
                except Exception:  # noqa: BLE001
                    retried = True
            time.sleep(1)
            values = _read()
        return values

    # ------------------------------------------------------------------
    # 检测生命周期（写数据流程）：开始检测 -> 检测中 -> 结束检测 -> 已完成
    # ------------------------------------------------------------------
    ROW_CHECKBOX = (By.XPATH, ".//input[@type='checkbox']")

    def find_row_by_terminal(self, terminal):
        """在当前列表找含指定设备编号的行，返回行元素；不存在返回 None。"""
        for row in self.driver.find_elements(*self.ROWS):
            if terminal in row.text:
                return row
        return None

    def check_row(self, terminal):
        """勾选含指定设备编号的行；行不存在返回 False。"""
        row = self.find_row_by_terminal(terminal)
        if not row:
            return False
        boxes = row.find_elements(*self.ROW_CHECKBOX)
        if boxes and not boxes[0].is_selected():
            self.driver.execute_script("arguments[0].click();", boxes[0])
            time.sleep(0.5)
        return True

    def _close_any_dialog(self):
        """关闭当前可能存在的遮罩弹窗（检测操作结果 / 定值整定 / message-box）。

        按钮优先级：确定 > 关闭/知悉/完成，**绝不点「取消」**——确认弹窗里
        「取消」在 DOM 中通常排在「确定」之前，误点会导致操作被取消
        （如结束检测被取消，列表记录不变）。都没有时按 Esc 关闭。
        点击后轮询等弹窗真正消失，仍可见则再点一轮 / Esc 兜底。
        """
        for attempt in range(3):
            clicked = self.driver.execute_script(
                """
                var priorities = [/^\\u786e\\u5b9a$/, /\\u786e\\u5b9a/,   // 确定
                                  /\\u5173\\u95ed|\\u77e5\\u6089|\\u5b8c\\u6210/];  // 关闭/知悉/完成
                var dialogs = document.querySelectorAll(
                    "div[role='dialog'], div.el-overlay-dialog, div.el-message-box");
                for (var d of dialogs) {
                    var r = d.getBoundingClientRect();
                    if (r.width === 0) continue;
                    var btns = d.querySelectorAll("button");
                    var hit = null;
                    for (var re of priorities) {
                        for (var b of btns) {
                            var t = (b.textContent || "").trim();
                            if (t && re.test(t)) { hit = b; break; }
                        }
                        if (hit) break;
                    }
                    if (!hit) {
                        // 结果展示类弹窗可能只有右上角关闭图标
                        hit = d.querySelector(".el-dialog__headerbtn button");
                    }
                    if (hit) { hit.click(); return "clicked"; }
                    return "esc";
                }
                return "none";
                """
            )
            if clicked == "none":
                return "none"
            if clicked == "esc":
                from selenium.webdriver.common.keys import Keys
                self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            # 等弹窗真正消失（遮罩宽度归零），最多 3s
            for _ in range(6):
                time.sleep(0.5)
                visible = self.driver.execute_script(
                    """
                    var dialogs = document.querySelectorAll(
                        "div[role='dialog'], div.el-message-box");
                    for (var d of dialogs) {
                        var r = d.getBoundingClientRect();
                        if (r.width > 0) return true;
                    }
                    return false;
                    """
                )
                if not visible:
                    return f"closed(attempt={attempt})"
        return "dialog-still-visible"

    def start_detection(self, terminal, duration="60", interval="10", period="30"):
        """待检测列表：勾选设备 -> 开始检测 -> 定值整定弹窗写入定值 -> 开始老化。

        写入确认口径（真机实测）：写入 -> 指令下发（设备执行中，状态列
        提示「请点『刷新定值』确认结果」）-> 点「刷新定值」从设备读回 ->
        表格行显示写入值即为成功；没有「写入成功」toast。开始老化后可能
        弹「检测操作结果」结果弹窗，统一关闭。
        """
        self.go("待检测")
        assert self.check_row(terminal), \
            f"[待检测] 列表中不存在设备 {terminal}，无法开始检测"
        self.click(
            (By.XPATH,
             "//div[contains(@class,'common-main-table')]/preceding::button"
             "[.//span[contains(normalize-space(.),'开始检测')]][1]")
        )
        time.sleep(2)
        dialog = self.wait.until(EC.presence_of_element_located(
            (By.XPATH, "//div[@role='dialog' and contains(@aria-label,'定值整定')]")
        ))
        for placeholder, value in (("请输入开机时长", duration),
                                   ("请输入开机时间间隔", interval),
                                   ("请输入遥测上送周期", period)):
            inp = dialog.find_element(By.XPATH, f".//input[@placeholder='{placeholder}']")
            self.driver.execute_script("arguments[0].focus();", inp)
            inp.clear()
            inp.send_keys(value)
            assert inp.get_attribute("value") == value, \
                f"定值输入 {placeholder} 未生效: {inp.get_attribute('value')!r}"
        dialog.find_element(
            By.XPATH, ".//button[.//span[contains(normalize-space(.),'写入')]]"
        ).click()
        print("[diag] 已点击「写入」", flush=True)
        # 指令下发是异步的：状态列先显示「指令已下发，设备执行中」，完成
        # 后提示点「刷新定值」——轮询等设备执行结束（最长 60s，超时仍点
        # 刷新定值试一次，设备离线时用户也是这么操作的）
        deadline = time.time() + 60
        while time.time() < deadline:
            status = self.driver.execute_script(
                "var d = Array.from(document.querySelectorAll('.el-dialog'))"
                ".find(function(e){ return e.getBoundingClientRect().width > 0; });"
                "return d ? (d.innerText.indexOf('设备执行中') >= 0) : true;"
            )
            if not status:               # 「设备执行中」提示消失 = 下发结束
                break
            time.sleep(2)
        # 点「刷新定值」从设备读回写入结果（手工操作口径）：设备执行需要
        # 时间，反复点刷新直到状态列「设备执行中」消失且行内出现写入值，
        # 最长 120s——与手工多次点刷新的行为一致
        deadline = time.time() + 120
        norm = ""
        refresh_btn = dialog.find_element(
            By.XPATH, ".//button[.//span[contains(normalize-space(.),'刷新定值')]]"
        )
        while time.time() < deadline:
            try:
                refresh_btn.click()
            except Exception:          # 重渲染后按钮引用失效则重找
                refresh_btn = dialog.find_element(
                    By.XPATH, ".//button[.//span[contains(normalize-space(.),'刷新定值')]]"
                )
                refresh_btn.click()
            time.sleep(5)
            norm = self.driver.execute_script(
                "var d = Array.from(document.querySelectorAll('.el-dialog'))"
                ".find(function(e){ return e.getBoundingClientRect().width > 0; });"
                "return d ? d.innerText.replace(/\\s+/g, '') : '';"
            )
            expected = f"{duration}{interval}{period}"
            if "写入未生效" in norm:
                # 设备离线/执行失败：指令下发但设备未应用（刷新回读仍是旧值）
                pytest.skip(
                    f"设备 {terminal} 定值写入未生效（刷新回读仍为旧值，"
                    "设备离线或执行失败）——需设备在线后执行"
                )
            if ("设备执行中" not in norm) and (expected in norm):
                break
        expected = f"{duration}{interval}{period}"
        assert ("设备执行中" not in norm) and (expected in norm), (
            f"120s 内刷新定值未确认写入生效（期望含 {expected!r}，"
            f"对话框内容: {norm[:200]!r}）"
        )
        print(f"[debug] 定值写入回读确认: {expected!r} 已生效", flush=True)
        dialog.find_element(
            By.XPATH, ".//button[.//span[contains(normalize-space(.),'开始老化')]]"
        ).click()
        time.sleep(2)
        self._close_any_dialog()      # 关闭「检测操作结果」等结果弹窗

    def end_detection(self, terminal):
        """检测中列表：勾选设备 -> 结束检测 -> 处理确认 / 结果弹窗。"""
        self.go("检测中")
        assert self.check_row(terminal), \
            f"[检测中] 列表中不存在设备 {terminal}，无法结束检测"
        self.click(
            (By.XPATH,
             "//div[contains(@class,'common-main-table')]/preceding::button"
             "[.//span[contains(normalize-space(.),'结束检测')]][1]")
        )
        time.sleep(2)
        self._close_any_dialog()      # 确认框 / 检测操作结果弹窗
        time.sleep(1)

    def count_records(self, terminal):
        """当前列表中含指定设备编号的记录数。"""
        return sum(1 for r in self.driver.find_elements(*self.ROWS)
                   if terminal in r.text)

    def wait_terminal_gone(self, terminal, timeout=25):
        """轮询等待指定设备从当前列表消失（结束检测等写操作后端有延迟）。"""
        WebDriverWait(self.driver, timeout).until(
            lambda d: self.count_records(terminal) == 0
        )

    def wait_terminal_count_at_least(self, terminal, minimum, timeout=25):
        """轮询等待指定设备在当前列表的记录数达到下限（新增记录异步落库）。"""
        WebDriverWait(self.driver, timeout).until(
            lambda d: self.count_records(terminal) >= minimum
        )

    # ------------------------------------------------------------------
    # 分页
    # ------------------------------------------------------------------
    def read_current_page(self):
        """读取当前激活页码，返回 int；无分页返回 None。"""
        els = self.driver.find_elements(*self.ACTIVE_PAGE)
        if not els:
            return None
        m = re.search(r"\d+", els[0].text)
        return int(m.group()) if m else None

    def go_page(self, number):
        """点击指定页码并等待列表刷新。"""
        self.click(
            (By.XPATH,
             "//div[contains(@class,'common-main-pagination')]"
             f"//li[contains(@class,'number')][normalize-space(.)='{number}']")
        )
        time.sleep(1.2)
        self.wait_table_loaded()

    def go_next_page(self):
        """点「下一页」并等待列表刷新。"""
        before = self.read_first_row_texts()
        self.click(self.NEXT_PAGE_BTN)
        time.sleep(1.2)
        self.wait_table_loaded()
        # 页面数据未变（只有一页却可点 next 时）不算失败，由调用方判断页码
        return before != self.read_first_row_texts()

    def change_page_size(self, size_text):
        """切换每页条数（如「10条/页」「50条/页」），校验选择生效。

        sizes 是分页内嵌的 el-select：展开后选项渲染在 body 级面板，
        遍历可见 .el-select-dropdown__item 精确匹配后派发冒泡 click
        （与 user_manage_page._click_option 同源做法）。
        """
        select = self.driver.find_element(*self.PAGE_SIZE_SELECT)
        self.driver.execute_script(
            "var w = arguments[0].querySelector('.el-select__wrapper');"
            "(w || arguments[0]).click();",
            select,
        )
        time.sleep(0.5)
        # 选项遍历可见 .el-select-dropdown__item 精确匹配后派发冒泡 click。
        # 坑：嵌套回调里 arguments[1] 指向回调自身参数，注入参数必须先存顶层变量。
        clicked = self.driver.execute_script(
            """
            var want = arguments[1];
            var items = Array.from(document.querySelectorAll('.el-select-dropdown__item'));
            var hit = items.find(function(el){
                var r = el.getBoundingClientRect();
                var s = getComputedStyle(el);
                return r.width > 0 && r.height > 0 && s.display !== 'none'
                    && el.textContent.trim() === want;
            });
            if(!hit){ return false; }
            hit.dispatchEvent(new MouseEvent('click', {bubbles: true}));
            return true;
            """,
            select, size_text,
        )
        if not clicked:
            raise RuntimeError(f"分页条数选项 {size_text!r} 不存在于下拉面板")
        time.sleep(1.2)          # 等列表按新条数重新加载
        self.wait_table_loaded()
        shown = (self.driver.find_element(*self.PAGE_SIZE_SELECT).text or "").strip()
        if size_text not in shown:
            raise RuntimeError(f"切换每页条数为 {size_text!r} 未生效，当前显示：{shown!r}")
