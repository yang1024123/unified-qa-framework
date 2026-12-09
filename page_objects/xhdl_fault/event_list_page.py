"""XHDL-Fault 事件列表功能页面对象（tests/ui/xhdl_fault/ 功能测试用）。

页面：http://10.10.106.250:9095/xhdlfault/HomePage/eventList（2026-11 新增模块）

筛选区（全部为 el-select / el-date-picker / el-input，**input 原生带 placeholder**，
与巡检系统的"渲染文本 placeholder"不同，可直接按属性定位）：
    请选择市级区域（下拉，联动根） / 请先选择市级区域（区县） /
    请先选择县级区域（变电站区域） / 线路名称（文本） / 厂家名称（文本） /
    请选择事件类型（下拉） / 选择开始时间 / 选择结束时间（日期，可键盘输入）
按钮文案带空格：「查 询」「重 置」「导 出」——用 normalize-space 匹配。

表格：el-table 带 fixed 列副本（6 个 table 元素），行/表头一律限定在
第一个 el-table__body-wrapper / el-table__header-wrapper 内，避免副本翻倍。
空态判定用 el-table__empty class（不匹配「暂无数据」文案）。

登录与导航复用视觉侧 HomePage（同 driver）：ensure_logged_in 幂等登录 +
navigate_to 顶部导航（事件列表路由 eventList）。
"""

import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from pages.xhdl_fault.home_page import HomePage

CONTENT = "//div[contains(@class,'HomePage-content')]"


class EventListPage(HomePage):
    """事件列表功能页面对象：继承视觉侧 HomePage（登录/导航/demo_step 全复用）。"""

    # 表格（限定第一个 body/header wrapper，规避 fixed 列 DOM 副本）
    TABLE = (By.XPATH, f"{CONTENT}//div[contains(@class,'el-table')][1]")
    HEADERS = (
        By.XPATH,
        f"({CONTENT}//div[contains(@class,'el-table__header-wrapper')])[1]//th",
    )
    ROWS = (
        By.XPATH,
        f"({CONTENT}//div[contains(@class,'el-table__body-wrapper')])[1]"
        "//tbody//tr[contains(@class,'el-table__row')]",
    )
    EMPTY_BLOCK = (By.CSS_SELECTOR, ".HomePage-content .el-table__empty-block")
    TOTAL_TEXT = (
        By.XPATH,
        f"({CONTENT}//div[contains(@class,'el-pagination')])[1]"
        "//span[contains(@class,'el-pagination__total')]",
    )

    # 按钮文案是「查 询」「重 置」（中间带空格）：normalize-space 保留单个空格，
    # 必须 translate 去掉全部空格后再匹配。
    QUERY_BTN = (
        By.XPATH,
        f"{CONTENT}//button[contains(translate(normalize-space(.),' ',''),'查询')][1]"
    )
    RESET_BTN = (
        By.XPATH,
        f"{CONTENT}//button[contains(translate(normalize-space(.),' ',''),'重置')][1]"
    )

    def goto(self):
        """进入事件列表页（需已完成登录）。"""
        self.navigate_to("事件列表")
        self.wait_table_loaded()

    # ------------------------------------------------------------------
    # 加载 / 数据读取
    # ------------------------------------------------------------------
    def wait_table_loaded(self, timeout=20):
        """等待表格渲染完成（有数据行 / 空态块 / 分页总数，任一即可）。"""
        WebDriverWait(self.driver, timeout).until(
            lambda d: (d.find_elements(*self.ROWS)
                       or d.find_elements(*self.EMPTY_BLOCK)
                       or d.find_elements(*self.TOTAL_TEXT))
        )

    def read_headers(self):
        return [t.text.strip() for t in self.driver.find_elements(*self.HEADERS)
                if t.text.strip()]

    def read_row_count(self):
        return len(self.driver.find_elements(*self.ROWS))

    def is_empty_state(self):
        return bool(self.driver.find_elements(*self.EMPTY_BLOCK))

    def read_total(self):
        import re
        els = self.driver.find_elements(*self.TOTAL_TEXT)
        if not els:
            return None
        m = re.search(r"\d+", els[0].text)
        return int(m.group()) if m else None

    # ------------------------------------------------------------------
    # 筛选操作
    # ------------------------------------------------------------------
    def _clear_dropdowns(self):
        """连续 ESC 直到没有任何可见下拉面板（页面有 5 个常驻面板 DOM）。"""
        from selenium.webdriver.common.keys import Keys

        for _ in range(5):
            visible = self.driver.execute_script(
                """
                var dialogs = document.querySelectorAll('.el-select-dropdown');
                for (var d of dialogs) {
                    var r = d.getBoundingClientRect();
                    if (r.width > 0 && r.height > 0) return true;
                }
                return false;
                """
            )
            if not visible:
                return
            self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            time.sleep(0.4)

    def _click_and_read_panel(self, select_div):
        """点击展开下拉并轮询可见面板，返回 (面板可见?, 选项列表)。

        展开偶发失效（点击后面板未弹出），最多重试 3 次点击。
        """
        for attempt in range(3):
            self.driver.execute_script(
                "var w = arguments[0].querySelector('.el-select__wrapper');"
                "(w || arguments[0]).click();",
                select_div,
            )
            for _ in range(5):
                time.sleep(0.35)
                options = self.driver.execute_script(
                    """
                    var out = [];
                    var panels = document.querySelectorAll('.el-select-dropdown');
                    var vis = null;
                    for (var p of panels) {
                        var r = p.getBoundingClientRect();
                        if (r.width > 0 && r.height > 0) { vis = p; break; }
                    }
                    if (!vis) return out;
                    var items = vis.querySelectorAll('.el-select-dropdown__item');
                    for (var it of items) out.push(it.textContent.trim());
                    return out;
                    """
                )
                if options:
                    return True, options
        return False, []

    def _open_dropdown(self, placeholder):
        """展开指定下拉，返回唯一可见面板中的选项文本列表。"""
        self._clear_dropdowns()
        select_div = self.driver.find_element(
            By.XPATH,
            f"{CONTENT}//div[contains(@class,'el-select')]"
            f"[.//input[@placeholder='{placeholder}']]",
        )
        ok, options = self._click_and_read_panel(select_div)
        if not ok:
            raise RuntimeError(f"下拉 [{placeholder}] 展开失败（重试 3 次无可见面板）")
        return options

    def read_dropdown_options(self, placeholder):
        """展开指定下拉并返回可见面板中的选项文本列表。"""
        return self._open_dropdown(placeholder)

    def select_option(self, placeholder, label):
        """下拉选择（市级区域 / 事件类型等）：展开 -> 可见面板内精确匹配点击 -> 校验。"""
        self._clear_dropdowns()
        select_div = self.driver.find_element(
            By.XPATH,
            f"{CONTENT}//div[contains(@class,'el-select')]"
            f"[.//input[@placeholder='{placeholder}']]",
        )
        ok, options = self._click_and_read_panel(select_div)
        if not ok:
            raise RuntimeError(
                f"下拉 [{placeholder}] 展开失败（重试 3 次无可见面板）"
            )
        if label not in options:
            raise RuntimeError(
                f"下拉 [{placeholder}] 可见面板中不存在选项 {label!r}，"
                f"当前可见面板选项: {options!r}"
            )
        self.driver.execute_script(
            """
            var want = arguments[1];
            var panels = document.querySelectorAll('.el-select-dropdown');
            var vis = null;
            for (var p of panels) {
                var r = p.getBoundingClientRect();
                if (r.width > 0 && r.height > 0) { vis = p; break; }
            }
            if (!vis) return false;
            var items = vis.querySelectorAll('.el-select-dropdown__item');
            for (var it of items) {
                if (it.textContent.trim() === want) {
                    it.dispatchEvent(new MouseEvent('click', {bubbles: true}));
                    return true;
                }
            }
            return false;
            """,
            select_div, label,
        )
        time.sleep(0.8)
        shown = self.read_select_value(placeholder)
        if label not in shown:
            raise RuntimeError(f"下拉 [{placeholder}] 选择 {label!r} 未生效，当前：{shown!r}")

    def read_select_value(self, placeholder):
        el = self.driver.find_element(
            By.XPATH, f"{CONTENT}//input[@placeholder='{placeholder}']"
        )
        return (el.get_attribute("value") or "").strip()

    def read_query_value(self, placeholder):
        """读文本筛选框当前值（input 必须读 value 属性，.text 恒为空）。"""
        el = self.driver.find_element(
            By.XPATH, f"{CONTENT}//input[@placeholder='{placeholder}']"
        )
        return el.get_attribute("value") or ""

    def read_first_row_texts(self):
        """读取第一行各单元格文本；无数据行返回 []。"""
        rows = self.driver.find_elements(*self.ROWS)
        if not rows:
            return []
        cells = rows[0].find_elements(By.XPATH, ".//td")
        return [c.text.strip() for c in cells]

    def set_input(self, placeholder, value):
        """文本输入框（线路名称 / 厂家名称）：原生 placeholder 属性定位。"""
        el = self.driver.find_element(
            By.XPATH, f"{CONTENT}//input[@placeholder='{placeholder}']"
        )
        self.fill_input(el, value, placeholder)
        assert el.get_attribute("value") == value, \
            f"输入框 [{placeholder}] 填写未生效: {el.get_attribute('value')!r}"

    def set_time_range(self, start, end):
        """日期范围（可键盘输入）：输入后回车确认。"""
        from selenium.webdriver.common.keys import Keys

        for placeholder, value in (("选择开始时间", start), ("选择结束时间", end)):
            el = self.driver.find_element(
                By.XPATH, f"{CONTENT}//input[@placeholder='{placeholder}']"
            )
            self.fill_input(el, value, placeholder)
            el.send_keys(Keys.ENTER)
            time.sleep(0.4)

    def read_time_values(self):
        """读取开始/结束日期筛选框当前值（默认为本周 7 天）。"""
        return [self.read_query_value(p) for p in ("选择开始时间", "选择结束时间")]

    def clear_time_range(self):
        """清空开始/结束日期筛选（页面默认带本周 7 天，清掉后可见全量数据）。

        el-date-picker 清空：点击聚焦 -> Ctrl+A + Delete -> 派发 change/input
        事件 -> ESC 关日期面板。清空后由调用方点查询。
        """
        from selenium.webdriver.common.keys import Keys

        for placeholder in ("选择开始时间", "选择结束时间"):
            el = self.driver.find_element(
                By.XPATH, f"{CONTENT}//input[@placeholder='{placeholder}']"
            )
            el.click()
            time.sleep(0.3)
            el.send_keys(Keys.CONTROL, "a")
            el.send_keys(Keys.DELETE)
            self.driver.execute_script(
                "arguments[0].dispatchEvent(new Event('change',{bubbles:true}));"
                "arguments[0].dispatchEvent(new Event('input',{bubbles:true}));",
                el,
            )
            el.send_keys(Keys.ESCAPE)
            time.sleep(0.3)
            assert el.get_attribute("value") == "", \
                f"日期 [{placeholder}] 清空未生效: {el.get_attribute('value')!r}"

    def click_query(self):
        self.click_el(self.driver.find_element(*self.QUERY_BTN), "查询按钮")
        time.sleep(1.2)
        self.wait_table_loaded()

    def click_reset(self):
        self.click_el(self.driver.find_element(*self.RESET_BTN), "重置按钮")
        time.sleep(1.2)
        self.wait_table_loaded()
