"""XHDL-Fault「事件列表」视觉快照测试（桌面，全屏窗口捕获）。

2026-11 系统升级后新增的一级导航模块，路由 /HomePage/eventList。
流程：会话已登录（整轮只登录一次）-> 顶部导航点击进入 -> 等页面渲染 ->
拍摄整页快照。
"""

import pytest

from pages.xhdl_fault.home_page import HomePage


@pytest.mark.order(30)
@pytest.mark.xhdl_fault
def test_xhdl_fault_event_list_snapshot(page, project_config, device):
    """XHDL-Fault 事件列表整页快照（桌面，全屏窗口捕获）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    page.navigate_to("事件列表")
    page.take_snapshot("XHDL-Fault - 事件列表", full_page=True)
    print("[debug] xhdl_fault: 事件列表快照已提交", flush=True)
