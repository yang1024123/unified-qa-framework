"""巡检管理 一级菜单下的二级页面用例（按一级菜单划分 tests）。

注意：信号源管理是「巡检管理」下的**叶子菜单项**（不是独立子菜单），与其余二级
页面走同样的 go("信号源管理", parent="巡检管理") 路径即可。
"""

import pytest

from pages.xh_esolution.home_page import build_menu_page
from pages.xh_esolution.inspection_mgmt_page import InspectionMgmtPage


@pytest.fixture
def page(driver, device, request):
    """按本一级菜单构造页面对象（覆盖 conftest 的通用 page fixture）。"""
    return build_menu_page(InspectionMgmtPage, driver, device, request.config)


@pytest.mark.order(20)
@pytest.mark.xh_esolution
def test_signal_source_mgmt(page):
    page.go("信号源管理")
    page.snapshot_leaf("信号源管理")


@pytest.mark.order(21)
@pytest.mark.xh_esolution
def test_my_subscription(page):
    page.go("我的订阅")
    page.snapshot_leaf("我的订阅")


@pytest.mark.order(22)
@pytest.mark.xh_esolution
def test_my_message(page):
    page.go("我的消息")
    page.snapshot_leaf("我的消息")


@pytest.mark.order(23)
@pytest.mark.xh_esolution
def test_signal_source_online(page):
    page.go("信号源上线")
    page.snapshot_leaf("信号源上线")


@pytest.mark.order(24)
@pytest.mark.xh_esolution
def test_spatial_partial_discharge(page):
    page.go("空间局放")
    page.snapshot_leaf("空间局放")
