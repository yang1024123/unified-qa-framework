"""在线监测视觉快照测试（一级菜单 = 一个用例，菜单页 + 下级页面都在本用例内）。

流程：会话已登录 -> 进入在线监测 -> 快照默认「故障列表」视图 ->
切「隐患列表」页内 tab 并快照 -> 点首条「查看故障」进详情页并快照。
子页面（详情）没有底部 tab 栏，返回统一用 return_to_menu('monitor')（hash 导航）。
移动模式进入/返回后兜底重应用 iPhone 14 Pro 设备模拟。

后续再加子页面：复制 switch_monitor_tab / click_first_fault_detail + take_snapshot 即可。
"""

import pytest

from pages.esolution_app.login_page import LoginPage


@pytest.mark.order(3)
@pytest.mark.esolution_app
@pytest.mark.monitoring
def test_monitoring_snapshot(login_page, device):
    """在线监测：默认故障列表视图 + 隐患列表页内 tab + 故障详情页。"""
    mobile = device == "mobile"
    page = login_page

    # 1) 一级菜单：在线监测（默认 故障列表 视图）
    page.go_to_menu("monitor")
    name = "Online Monitoring - iPhone 14 Pro App Mode" if mobile else "Online Monitoring"
    page.take_snapshot(name, full_page=True)

    # 2) 下级页面：隐患列表（页内 tab 切换，路由不变）
    page.switch_monitor_tab("隐患列表")
    page.take_snapshot(
        "Online Monitoring - 隐患列表" if mobile else "Online Monitoring - 隐患列表",
        full_page=True,
    )
    # 切回默认 tab，保证后续「查看故障」入口在 故障列表 下
    page.switch_monitor_tab("故障列表")

    # 3) 下级页面：故障详情（跳 /monitor/faultDetail?id=...）
    page.click_first_fault_detail()
    page.take_snapshot(
        "Online Monitoring - 故障详情" if mobile else "Online Monitoring - 故障详情",
        full_page=True,
    )
    page.return_to_menu("monitor")
