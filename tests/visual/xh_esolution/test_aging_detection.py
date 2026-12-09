"""巡检老化 一级菜单下的二级页面用例（按一级菜单划分 tests）。

系统升级后「老化检测」改名为「巡检老化」；另新增「holter老化」菜单，
其下也有同名的 待检测/检测中/已完成，见 test_holter_aging.py。
"""

import pytest

from pages.xh_esolution.home_page import build_menu_page
from pages.xh_esolution.aging_detection_page import AgingDetectionPage


@pytest.fixture
def page(driver, device, request):
    """按本一级菜单构造页面对象（覆盖 conftest 的通用 page fixture）。"""
    return build_menu_page(AgingDetectionPage, driver, device, request.config)


@pytest.mark.order(13)
@pytest.mark.xh_esolution
def test_aging_pending(page):
    page.go("待检测")
    page.snapshot_leaf("待检测")


@pytest.mark.order(14)
@pytest.mark.xh_esolution
def test_aging_running(page):
    page.go("检测中")
    page.snapshot_leaf("检测中")


@pytest.mark.order(15)
@pytest.mark.xh_esolution
def test_aging_done(page):
    page.go("已完成")
    page.snapshot_leaf("已完成")
