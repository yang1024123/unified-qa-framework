"""业务数据 一级菜单下的二级页面用例（按一级菜单划分 tests）。"""

import pytest

from pages.xh_esolution.home_page import build_menu_page
from pages.xh_esolution.business_data_page import BusinessDataPage


@pytest.fixture
def page(driver, device, request):
    """按本一级菜单构造页面对象（覆盖 conftest 的通用 page fixture）。"""
    return build_menu_page(BusinessDataPage, driver, device, request.config)


@pytest.mark.order(18)
@pytest.mark.xh_esolution
def test_fault_list(page):
    page.go("故障列表")
    page.snapshot_leaf("故障列表")


@pytest.mark.order(19)
@pytest.mark.xh_esolution
def test_warning_list(page):
    """系统升级后「隐患列表」改名为「预警列表」。"""
    page.go("预警列表")
    page.snapshot_leaf("预警列表")
