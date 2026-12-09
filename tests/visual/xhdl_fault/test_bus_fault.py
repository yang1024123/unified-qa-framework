"""XHDL-Fault「母线故障」一级页面视觉快照测试（桌面，全屏窗口捕获）。

一级页面 = 顶部导航「母线故障」，路由 /HomePage/busFault（整页切换）。
登录由 conftest 的 _session_login autouse fixture 保证（幂等，整轮只登录一次）。
"""

import pytest

from pages.xhdl_fault.home_page import HomePage


@pytest.mark.order(4)
@pytest.mark.xhdl_fault
@pytest.mark.bus_fault
def test_xhdl_fault_bus_fault_snapshot(page, base_url, project_config, device):
    """XHDL-Fault「母线故障」页面整页快照。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    if not project_config.needs_login:
        page.open(base_url)
        page.driver.implicitly_wait(3)

    page.navigate_to("母线故障")
    page.take_snapshot("XHDL-Fault - 母线故障", full_page=True)
    print(f"[debug] xhdl_fault: 母线故障快照已提交（device={device}）", flush=True)
