"""holter老化 一级菜单下的二级页面用例（系统新增模块）。

与「巡检老化」下的子项同名（待检测 / 检测中 / 已完成），但属于不同一级菜单。
MenuPage.go 会通过父菜单上下文限定 XPath 精确点击，避免误点被折叠的同名项。
"""

import pytest

from pages.xh_esolution.home_page import build_menu_page
from pages.xh_esolution.holter_aging_page import HolterAgingPage


@pytest.fixture
def page(driver, device, request):
    """按本一级菜单构造页面对象（覆盖 conftest 的通用 page fixture）。"""
    return build_menu_page(HolterAgingPage, driver, device, request.config)


@pytest.mark.order(27)
@pytest.mark.xh_esolution
def test_holter_pending(page):
    page.go("待检测")
    page.snapshot_leaf("待检测")


@pytest.mark.order(28)
@pytest.mark.xh_esolution
def test_holter_running(page):
    page.go("检测中")
    page.snapshot_leaf("检测中")


@pytest.mark.order(29)
@pytest.mark.xh_esolution
def test_holter_done(page):
    page.go("已完成")
    page.snapshot_leaf("已完成")
