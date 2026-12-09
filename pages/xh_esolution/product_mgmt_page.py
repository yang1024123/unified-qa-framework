"""产品管理 一级菜单的页面对象（按一级菜单划分 pages）。

继承 home_page.MenuPage，只需声明 MENU = "产品管理"。该菜单下的二级页面
（产品类别管理、产品说明书管理、解决方案）共用本类，测试步骤集中放在
tests/xh_esolution/test_product_mgmt.py。
"""

from pages.xh_esolution.home_page import MenuPage


class ProductMgmtPage(MenuPage):
    MENU = "产品管理"
