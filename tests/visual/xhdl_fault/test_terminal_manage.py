"""XHDL-Fault「终端管理」一级页面视觉快照测试（桌面，全屏窗口捕获）。

一级页面 = 顶部导航「终端管理」，路由 /HomePage/terminalManage（整页切换）。
该页面为终端台账列表：终端名称 / 线路名称 / 变电站 / 数据时间 / Ia-Ic / Ua-Uc 等。

登录由 conftest 的 _session_login autouse fixture 保证（幂等，整轮只登录一次）。
"""

import pytest

from pages.xhdl_fault.home_page import HomePage


@pytest.mark.order(7)
@pytest.mark.xhdl_fault
@pytest.mark.terminal_manage
def test_xhdl_fault_terminal_manage_snapshot(page, base_url, project_config, device):
    """XHDL-Fault「终端管理」页面整页快照。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    if not project_config.needs_login:
        page.open(base_url)
        page.driver.implicitly_wait(3)

    page.navigate_to("终端管理")
    page.take_snapshot("XHDL-Fault - 终端管理", full_page=True)
    print(f"[debug] xhdl_fault: 终端管理快照已提交（device={device}）", flush=True)
