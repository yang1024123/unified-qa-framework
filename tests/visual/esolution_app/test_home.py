"""首页视觉快照测试（一级菜单 = 一个用例，菜单页 + 下级页面都在本用例内）。

流程：会话已登录（整轮只登录一次）-> 进入首页 -> 快照首页菜单页 ->
点「现场作业」弹窗并快照 -> 点「蓝牙检测」跳子页并快照 -> 点「我的消息」跳子页并快照。
每个下级页面拍完都 return_to_menu('home') 回到首页，便于下一个入口从干净状态点击。
移动模式会在进入/返回后兜底重应用 iPhone 14 Pro 设备模拟。

后续再加首页模块：复制 click_home_module('<模块名>') + take_snapshot 两行即可。
"""

import pytest

from pages.esolution_app.login_page import LoginPage


@pytest.mark.order(2)
@pytest.mark.esolution_app
@pytest.mark.home
def test_home_snapshot(login_page, device):
    """首页：菜单页 + 三个下级页面（现场作业-弹窗 / 蓝牙检测 / 我的消息）。"""
    mobile = device == "mobile"
    page = login_page

    # 1) 一级菜单：首页
    page.go_to_menu("home")
    name = "Home - iPhone 14 Pro App Mode" if mobile else "Home"
    page.take_snapshot(name, full_page=True)

    # 2) 下级页面：现场作业（弹窗，不跳路由）
    page.click_home_module("现场作业")
    page.take_snapshot("Home - 现场作业 (Modal)" if mobile else "Home - 现场作业", full_page=True)
    page.close_modal()

    # 3) 下级页面：蓝牙检测（跳 /phoneBluetoothCheck）
    page.click_home_module("蓝牙检测")
    page.take_snapshot("Home - 蓝牙检测" if mobile else "Home - 蓝牙检测", full_page=True)
    page.return_to_menu("home")

    # 4) 下级页面：我的消息（跳 /MyMessage）
    page.click_home_module("我的消息")
    page.take_snapshot("Home - 我的消息" if mobile else "Home - 我的消息", full_page=True)
    page.return_to_menu("home")
