"""巡检老化 一级菜单的页面对象（按一级菜单划分 pages）。

系统升级后一级菜单由「老化检测」改名为「巡检老化」，并新增了同结构的
「holter老化」菜单（见 holter_aging_page.py）——两者下都有 待检测/检测中/已完成，
所以 MenuPage.go 会先在父菜单上下文内定位子项，避免误点隐藏项。
二级页面共用本类，测试步骤集中放在 tests/xh_esolution/test_aging_detection.py。
"""

from pages.xh_esolution.home_page import MenuPage


class AgingDetectionPage(MenuPage):
    MENU = "巡检老化"
