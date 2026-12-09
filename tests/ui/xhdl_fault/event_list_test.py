"""XHDL-Fault 事件列表 UI 功能测试（2026-11 新增模块）。

页面：http://10.10.106.250:9095/xhdlfault/HomePage/eventList

**默认日期为本周（最近 7 天）**：页面加载时开始/结束时间自动填入当前时刻
往前 7 天，默认态通常无数据（本周无事件）。

执行流（一切查询都在有数据的基础上做，方便取样本与断言）：
    page_load（验证默认本周日期态）-> 清空日期进入全量数据态（实测 180 条）
    -> 市级区域/事件类型/线路名称/厂家名称 逐个正向命中（样本取自首行真实数据）
    -> 负向查询（不存在值 -> 共 0 条）-> 多条件组合命中
    -> 重置收尾（恢复默认本周日期态 + 输入框清空）

每条查询用例结尾重置；有数据态由辅助方法 _ensure_no_date_state 幂等恢复
（日期框为空则直接用，有默认值则重新清日期 + 查询）。
"""

import re
import time

import allure
import pytest
from selenium.common.exceptions import TimeoutException

from page_objects.xhdl_fault.event_list_page import EventListPage

NO_MATCH_TEXT = "ZZZNOMATCH999"
# 数据列索引（探针确认，两轮一致）
COL_CITY = 1        # 市公司（KT 等，与市级区域下拉选项同源）
COL_LINE_NAME = 5   # 线路名称
COL_FACTORY = 7     # 厂家名称
COL_EVENT_TYPE = 12  # 事件类型（瞬时接地等，与事件类型下拉选项同源）

# 执行顺序 = 数据流：默认态验证 -> 清日期进数据态 -> 各筛选正向命中 -> 负向 ->
# 组合 -> 重置收尾
CASES = [
    "page_load",
    "clear_date_filter",
    "query_by_city_hit",
    "query_by_event_type_hit",
    "query_line_name_hit",
    "query_factory_hit",
    "query_line_name_no_match",
    "query_factory_no_match",
    "query_time_no_match",
    "query_combined_hit",
    "query_reset",
]

# 跨用例共享：{"default_total": 默认日期态 total, "no_date_total": 清日期后 total}
_state = {}


@pytest.fixture(scope="module")
def page(event_page):
    """模块级页面对象（来自本目录 conftest：登录 XHDL-Fault 并进入事件列表）。

    必须显式定义：若缺失会落到根 conftest 的 visual 层通用 page fixture，
    对非视觉站点直接 skip。
    """
    return event_page


def _ensure_no_date_state(page):
    """确保处于「无日期筛选」的全量数据态；已在数据态则直接返回。

    每条查询用例结尾都会重置（回到默认本周日期态），本方法幂等恢复数据态。
    """
    if page.read_query_value("选择开始时间") == "" \
            and page.read_query_value("选择结束时间") == "":
        return _state["no_date_total"]
    page.clear_time_range()
    page.click_query()
    return page.read_total()


def _first_row_value(page, index, col_name):
    """取首行指定列的值并做非空校验。"""
    cells = page.read_first_row_texts()
    assert len(cells) > index, f"首行单元格不足（要取 {col_name}）: {cells!r}"
    value = cells[index]
    assert value, f"{col_name} 列取值为空: {cells!r}"
    return value


@allure.feature("XHDL-Fault-事件列表")
@pytest.mark.parametrize("op", CASES)
def test_event_list_operation(page, op):
    if op == "page_load":
        _state.setdefault("default_total", page.read_total())
        print(f"\n[事件列表] 默认日期态基准: 共 {_state['default_total']} 条, "
              f"日期框={page.read_time_values()}", flush=True)

    if op == "page_load":
        """页面加载（默认本周日期态）：日期框有默认值、表格渲染、分页组件。"""
        start_v, end_v = page.read_time_values()
        assert re.match(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", start_v or ""), \
            f"开始时间默认值异常: {start_v!r}"
        assert re.match(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", end_v or ""), \
            f"结束时间默认值异常: {end_v!r}"
        assert page.driver.find_elements(*EventListPage.TABLE), "表格容器未渲染"
        headers = page.read_headers()
        assert len(headers) >= 8, f"表头列数异常: {headers!r}"
        rows = page.read_row_count()
        assert rows > 0 or page.is_empty_state(), "列表既无数据行也无空态提示"
        total = page.read_total()
        assert total is not None and total >= rows, \
            f"分页总数 {total} 小于当前行数 {rows}"

    elif op == "clear_date_filter":
        """清空日期筛选：去除本周默认条件后进入全量数据态（total > 0）。"""
        page.clear_time_range()
        page.click_query()
        no_date_total = page.read_total()
        assert no_date_total is not None and no_date_total > 0, \
            f"清空日期后列表无数据（total={no_date_total}），后续正向查询无样本"
        _state["no_date_total"] = no_date_total
        print(f"[事件列表] 清日期后: 共 {no_date_total} 条（默认态 "
              f"{_state['default_total']} 条）", flush=True)

    elif op == "query_by_city_hit":
        """市级区域正向查询：选首行市公司对应的选项，结果非空。"""
        no_date_total = _ensure_no_date_state(page)
        city = _first_row_value(page, COL_CITY, "市公司")
        options = page.read_dropdown_options("请选择市级区域")
        assert city in options, \
            f"市公司值 {city!r} 不在市级区域下拉选项中，列结构可能变化: {options!r}"

        page.select_option("请选择市级区域", city)
        page.click_query()
        hit_total = page.read_total()
        assert hit_total is not None and 1 <= hit_total <= no_date_total, \
            f"市级区域 {city} 查询后 total={hit_total}，期望 1 <= total <= {no_date_total}"
        assert any(city in t for t in page.read_first_row_texts()), \
            f"查询结果首行不含市公司 {city}"
        print(f"    市级区域命中 {city}: {hit_total} 条", flush=True)
        page.click_reset()

    elif op == "query_by_event_type_hit":
        """事件类型正向查询：选首行事件类型对应的选项，结果非空。"""
        no_date_total = _ensure_no_date_state(page)
        event_type = _first_row_value(page, COL_EVENT_TYPE, "事件类型")
        options = page.read_dropdown_options("请选择事件类型")
        assert event_type in options, \
            f"事件类型值 {event_type!r} 不在事件类型下拉选项中，列结构可能变化: {options!r}"

        page.select_option("请选择事件类型", event_type)
        page.click_query()
        hit_total = page.read_total()
        assert hit_total is not None and 1 <= hit_total <= no_date_total, \
            f"事件类型 {event_type} 查询后 total={hit_total}，期望 1 <= total <= {no_date_total}"
        assert any(event_type in t for t in page.read_first_row_texts()), \
            f"查询结果首行不含事件类型 {event_type}"
        print(f"    事件类型命中 {event_type}: {hit_total} 条", flush=True)
        page.click_reset()

    elif op == "query_line_name_hit":
        """线路名称正向查询：填首行真实线路名称，结果非空且首行含该名称。"""
        no_date_total = _ensure_no_date_state(page)
        line_name = _first_row_value(page, COL_LINE_NAME, "线路名称")
        assert not line_name.isdigit(), f"线路名称列取值异常: {line_name!r}"

        page.set_input("线路名称", line_name)
        page.click_query()
        hit_total = page.read_total()
        assert hit_total is not None and hit_total >= 1, \
            f"用已存在线路 {line_name!r} 查询后结果为空"
        assert any(line_name in t for t in page.read_first_row_texts()), \
            f"查询结果首行不含线路名称 {line_name!r}"
        print(f"    线路名称命中 {line_name!r}: {hit_total} 条", flush=True)
        page.click_reset()

    elif op == "query_factory_hit":
        """厂家名称正向查询：填首行真实厂家，结果非空且首行含该厂家。"""
        no_date_total = _ensure_no_date_state(page)
        factory = _first_row_value(page, COL_FACTORY, "厂家名称")

        page.set_input("厂家名称", factory)
        page.click_query()
        hit_total = page.read_total()
        assert hit_total is not None and hit_total >= 1, \
            f"用已存在厂家 {factory!r} 查询后结果为空"
        assert any(factory in t for t in page.read_first_row_texts()), \
            f"查询结果首行不含厂家 {factory!r}"
        print(f"    厂家名称命中 {factory!r}: {hit_total} 条", flush=True)
        page.click_reset()

    elif op == "query_line_name_no_match":
        """线路名称负向查询：不存在的名称 -> 共 0 条 / 空态。"""
        _ensure_no_date_state(page)
        page.set_input("线路名称", NO_MATCH_TEXT)
        page.click_query()
        assert page.read_total() == 0, \
            f"不存在线路查询后 total 应为 0，实际 {page.read_total()}"
        assert page.is_empty_state() or page.read_row_count() == 0, \
            "无结果查询后仍显示数据行"
        page.click_reset()

    elif op == "query_factory_no_match":
        """厂家名称负向查询：不存在的厂家 -> 共 0 条 / 空态。"""
        _ensure_no_date_state(page)
        page.set_input("厂家名称", NO_MATCH_TEXT)
        page.click_query()
        assert page.read_total() == 0, \
            f"不存在厂家查询后 total 应为 0，实际 {page.read_total()}"
        page.click_reset()

    elif op == "query_time_no_match":
        """时间范围负向查询：2020 年历史时段（早于全部数据）-> 共 0 条。"""
        _ensure_no_date_state(page)
        page.set_time_range("2020-01-01 00:00:00", "2020-01-02 23:59:59")
        page.click_query()
        assert page.read_total() == 0, \
            f"历史时段查询后 total 应为 0，实际 {page.read_total()}"
        page.click_reset()

    elif op == "query_combined_hit":
        """多条件组合正向查询：线路名称 + 厂家名称同时筛选，结果非空且收敛。"""
        no_date_total = _ensure_no_date_state(page)
        cells = page.read_first_row_texts()
        assert len(cells) > max(COL_LINE_NAME, COL_FACTORY), \
            f"首行单元格不足: {cells!r}"
        line_name, factory = cells[COL_LINE_NAME], cells[COL_FACTORY]
        assert line_name and factory, f"线路/厂家取值异常: {cells!r}"

        page.set_input("线路名称", line_name)
        page.set_input("厂家名称", factory)
        page.click_query()
        hit_total = page.read_total()
        assert hit_total is not None and 1 <= hit_total <= no_date_total, \
            f"组合查询 total={hit_total}，期望 1 <= total <= {no_date_total}"
        assert any(line_name in t for t in page.read_first_row_texts()), \
            f"组合查询结果首行不含 {line_name!r}"
        print(f"    组合命中 线路={line_name!r} + 厂家={factory!r}: {hit_total} 条",
              flush=True)
        page.click_reset()

    elif op == "query_reset":
        """重置收尾：脏筛选后重置 -> 输入框清空、日期框恢复默认本周值、
        total 恢复默认日期态基准。"""
        default_total = _state["default_total"]
        page.set_input("线路名称", NO_MATCH_TEXT)
        page.set_input("厂家名称", NO_MATCH_TEXT)
        page.click_query()
        assert page.read_total() == 0
        page.click_reset()
        assert page.read_query_value("线路名称") == "", "重置后线路名称未清空"
        assert page.read_query_value("厂家名称") == "", "重置后厂家名称未清空"
        start_v, end_v = page.read_time_values()
        assert start_v and end_v, f"重置后日期未恢复默认本周值: {start_v!r}~{end_v!r}"
        assert page.read_total() == default_total, \
            f"重置后 total 未恢复默认态: {page.read_total()} != {default_total}"
