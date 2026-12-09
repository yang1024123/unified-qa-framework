"""线路管理视觉快照测试（一级菜单 = 一个用例，菜单页 + 下级页面都在本用例内）。

流程：会话已登录 -> 进入线路管理 -> 快照默认「线路列表」视图 ->
切「终端列表」页内 tab 并快照 -> 点首条「查看线路」进详情页并快照。
子页面（详情）没有底部 tab 栏，返回统一用 return_to_menu('feeder')（hash 导航）。
移动模式进入/返回后兜底重应用 iPhone 14 Pro 设备模拟。

后续再加子页面：复制 switch_line_tab / click_first_line_detail + take_snapshot 即可。
"""

import pytest

from pages.esolution_app.login_page import LoginPage


@pytest.mark.order(4)
@pytest.mark.esolution_app
@pytest.mark.line_management
def test_line_management_snapshot(login_page, device):
    """线路管理：默认线路列表视图 + 终端列表页内 tab + 线路详情页。"""
    mobile = device == "mobile"
    page = login_page

    # 1) 一级菜单：线路管理（默认 线路列表 视图）
    page.go_to_menu("feeder")
    name = "Line Management - iPhone 14 Pro App Mode" if mobile else "Line Management"
    page.take_snapshot(name, full_page=True)

    # 2) 下级页面：终端列表（页内 tab 切换，路由不变）
    page.switch_line_tab("终端列表")
    page.take_snapshot(
        "Line Management - 终端列表" if mobile else "Line Management - 终端列表",
        full_page=True,
    )
    # 切回默认 tab，保证后续「查看线路」入口在 线路列表 下
    page.switch_line_tab("线路列表")

    # 3) 下级页面：线路详情（跳 /feeder/detail?id=...）
    page.click_first_line_detail()
    page.take_snapshot(
        "Line Management - 线路详情" if mobile else "Line Management - 线路详情",
        full_page=True,
    )
    page.return_to_menu("feeder")
