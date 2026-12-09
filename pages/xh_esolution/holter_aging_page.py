"""holter老化 一级菜单的页面对象（系统新增模块）。

与「巡检老化」结构相同（待检测 / 检测中 / 已完成），但属于不同一级菜单、
对应不同业务页面。因为子项同名，MenuPage.go 依赖 home_page._click_menu_item
的 parent 上下文限定来精确点击，不能省略 MENU。
"""

from pages.xh_esolution.home_page import MenuPage


class HolterAgingPage(MenuPage):
    MENU = "holter老化"
