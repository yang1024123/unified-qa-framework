"""巡检管理 一级菜单的页面对象（按一级菜单划分 pages）。

继承 home_page.MenuPage，只需声明 MENU = "巡检管理"。该菜单下的二级页面
（信号源管理、我的订阅、我的消息、信号源上线、空间局放）共用本类，测试步骤
集中放在 tests/xh_esolution/test_inspection_mgmt.py。

注意：信号源管理是「巡检管理」下的**叶子菜单项**（不是独立子菜单），因此与其他
二级页面走同样的 go("信号源管理", parent="巡检管理") 路径即可。
"""

from pages.xh_esolution.home_page import MenuPage


class InspectionMgmtPage(MenuPage):
    MENU = "巡检管理"
