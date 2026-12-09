"""业务数据 一级菜单的页面对象（按一级菜单划分 pages）。

继承 home_page.MenuPage，只需声明 MENU = "业务数据"。该菜单下的二级页面
（故障列表、隐患列表）共用本类，测试步骤集中放在
tests/xh_esolution/test_business_data.py。
"""

from pages.xh_esolution.home_page import MenuPage


class BusinessDataPage(MenuPage):
    MENU = "业务数据"
