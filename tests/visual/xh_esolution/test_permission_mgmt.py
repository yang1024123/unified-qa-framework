"""权限管理 一级菜单下的二级页面用例（按一级菜单划分 tests）。

一个一级菜单对应一个 test_<menu>.py，集中放该菜单下所有二级页面的「进入 -> 拍
快照」步骤。通过本地 page fixture 构造对应的菜单页面对象（MenuPage 子类），
其余沿用框架的会话级登录复用、登录门禁与视口对齐机制。

执行顺序由 conftest::_enforce_login_first 统一控制（带 login marker 的登录页
永远最先跑）；本文件各用例的 order 仅用于「登录页之后」的同级细分。
"""

import pytest

from pages.xh_esolution.home_page import build_menu_page
from pages.xh_esolution.permission_mgmt_page import PermissionMgmtPage


@pytest.fixture
def page(driver, device, request):
    """按本一级菜单构造页面对象（覆盖 conftest 的通用 page fixture）。"""
    return build_menu_page(PermissionMgmtPage, driver, device, request.config)


@pytest.mark.order(3)
@pytest.mark.xh_esolution
def test_user_mgmt(page):
    page.go("用户管理")
    page.snapshot_leaf("用户管理")


@pytest.mark.order(4)
@pytest.mark.xh_esolution
def test_role_mgmt(page):
    page.go("角色管理")
    page.snapshot_leaf("角色管理")


@pytest.mark.order(5)
@pytest.mark.xh_esolution
def test_menu_mgmt(page):
    page.go("菜单管理")
    page.snapshot_leaf("菜单管理")


@pytest.mark.order(6)
@pytest.mark.xh_esolution
def test_pending_user_mgmt(page):
    page.go("待激活用户管理")
    page.snapshot_leaf("待激活用户管理")
