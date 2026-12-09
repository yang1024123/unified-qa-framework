"""公众号新闻 一级菜单的页面对象（按一级菜单划分 pages）。

「公众号新闻」是**一级叶子菜单**：它本身就可点击进入、没有二级子菜单。
因此这里把 MENU 设为 None，go(leaf) 会直接点击该一级叶子本身。测试步骤
放在 tests/xh_esolution/test_official_news.py。
"""

from pages.xh_esolution.home_page import MenuPage


class OfficialNewsPage(MenuPage):
    MENU = None  # 一级叶子菜单，直接点击自身
