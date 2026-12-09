"""公众号新闻 一级菜单用例（按一级菜单划分 tests）。

「公众号新闻」是**一级叶子菜单**：它本身就可点击进入、没有二级子页面，因此本
文件只有一个用例，直接进入并拍快照（MENU 为 None，go 直接点击该一级叶子）。
"""

import pytest

from pages.xh_esolution.home_page import build_menu_page
from pages.xh_esolution.official_news_page import OfficialNewsPage


@pytest.fixture
def page(driver, device, request):
    """按本一级菜单构造页面对象（覆盖 conftest 的通用 page fixture）。"""
    return build_menu_page(OfficialNewsPage, driver, device, request.config)


@pytest.mark.order(10)
@pytest.mark.xh_esolution
def test_official_news(page):
    page.go("公众号新闻")
    page.snapshot_leaf("公众号新闻")
