"""权限管理 一级菜单的页面对象（按一级菜单划分 pages）。

继承 home_page.MenuPage，只需声明 MENU = "权限管理"，即可复用导航 / 登录 /
快照等通用能力。该菜单下的二级页面（用户管理、角色管理、菜单管理、待激活用户
管理）共用本类，测试步骤集中放在 tests/xh_esolution/test_permission_mgmt.py。
"""

from pages.xh_esolution.home_page import MenuPage


class PermissionMgmtPage(MenuPage):
    MENU = "权限管理"
