"""产品管理 一级菜单下的二级页面用例（按一级菜单划分 tests）。"""

import pytest

from pages.xh_esolution.home_page import build_menu_page
from pages.xh_esolution.product_mgmt_page import ProductMgmtPage


@pytest.fixture
def page(driver, device, request):
    """按本一级菜单构造页面对象（覆盖 conftest 的通用 page fixture）。"""
    return build_menu_page(ProductMgmtPage, driver, device, request.config)


@pytest.mark.order(7)
@pytest.mark.xh_esolution
def test_product_category(page):
    page.go("产品类别管理")
    page.snapshot_leaf("产品类别管理")


@pytest.mark.order(8)
@pytest.mark.xh_esolution
def test_product_manual(page):
    page.go("产品说明书管理")
    page.snapshot_leaf("产品说明书管理")


@pytest.mark.order(9)
@pytest.mark.xh_esolution
def test_solution(page):
    page.go("解决方案")
    page.snapshot_leaf("解决方案")
