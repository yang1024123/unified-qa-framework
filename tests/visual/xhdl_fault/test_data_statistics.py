"""XHDL-Fault「数据统计」两个分栏的视觉快照测试（桌面，全屏窗口捕获）。

顶部「数据统计」是**带子路由的父级菜单**，点它不会跳转；两个分栏分别为：
    - 数据中断统计   /HomePage/dataStatistics/dataInterrupt
    - 无图模线路统计 /HomePage/dataStatistics/noDiagramLine
故用 page.goto_route() 按路由直达（直达后登录态仍在，无需重新登录）。

一个分栏 = 一个用例：order=8 / order=9。
登录由 conftest 的 _session_login autouse fixture 保证（幂等，整轮只登录一次）。
"""

import pytest

from pages.xhdl_fault.home_page import DATA_STATISTICS_PAGES, HomePage


@pytest.mark.order(8)
@pytest.mark.xhdl_fault
@pytest.mark.data_interrupt
def test_xhdl_fault_data_interrupt_snapshot(page, base_url, project_config, device):
    """「数据统计 > 数据中断统计」页面整页快照。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    if not project_config.needs_login:
        page.open(base_url)
        page.driver.implicitly_wait(3)

    page.goto_route(base_url, DATA_STATISTICS_PAGES["数据中断统计"])
    page.take_snapshot("XHDL-Fault - 数据统计 - 数据中断统计", full_page=True)
    print(f"[debug] xhdl_fault: 数据中断统计快照已提交（device={device}）", flush=True)


@pytest.mark.order(9)
@pytest.mark.xhdl_fault
@pytest.mark.no_diagram_line
def test_xhdl_fault_no_diagram_line_snapshot(page, base_url, project_config, device):
    """「数据统计 > 无图模线路统计」页面整页快照。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    if not project_config.needs_login:
        page.open(base_url)
        page.driver.implicitly_wait(3)

    page.goto_route(base_url, DATA_STATISTICS_PAGES["无图模线路统计"])
    page.take_snapshot("XHDL-Fault - 数据统计 - 无图模线路统计", full_page=True)
    print(f"[debug] xhdl_fault: 无图模线路统计快照已提交（device={device}）", flush=True)
