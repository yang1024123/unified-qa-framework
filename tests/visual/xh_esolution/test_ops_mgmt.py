"""运维管理 一级菜单下的二级页面用例（按一级菜单划分 tests）。"""

import pytest

from pages.xh_esolution.home_page import build_menu_page
from pages.xh_esolution.ops_mgmt_page import OpsMgmtPage


@pytest.fixture
def page(driver, device, request):
    """按本一级菜单构造页面对象（覆盖 conftest 的通用 page fixture）。"""
    return build_menu_page(OpsMgmtPage, driver, device, request.config)


@pytest.mark.order(11)
@pytest.mark.xh_esolution
def test_log_mgmt(page):
    page.go("日志管理")
    page.snapshot_leaf("日志管理")


@pytest.mark.order(12)
@pytest.mark.xh_esolution
def test_feedback(page):
    page.go("问题反馈")
    page.snapshot_leaf("问题反馈")
