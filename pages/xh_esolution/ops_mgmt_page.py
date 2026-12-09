"""运维管理 一级菜单的页面对象（按一级菜单划分 pages）。

继承 home_page.MenuPage，只需声明 MENU = "运维管理"。该菜单下的二级页面
（日志管理、问题反馈）共用本类，测试步骤集中放在 tests/xh_esolution/test_ops_mgmt.py。
"""

from pages.xh_esolution.home_page import MenuPage


class OpsMgmtPage(MenuPage):
    MENU = "运维管理"
