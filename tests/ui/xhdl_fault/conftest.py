"""XHDL-Fault 事件列表 UI 功能测试的模块级 fixture。

XHDL-Fault 功能用例不走 visual 层的登录门禁（那是 /tests/visual/ 路径专属），
这里自建 module 级 driver：登录（复用视觉侧 HomePage.ensure_logged_in 幂等登录）
-> 进入事件列表 -> yield -> 退出。
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest

from core.driver_factory import create_driver
from config.projects import get as get_project
from pages.xhdl_fault.home_page import HomePage
from page_objects.xhdl_fault.event_list_page import EventListPage


@pytest.fixture(scope="module")
def event_page(request):
    """模块级页面对象：自建浏览器，登录 XHDL-Fault 后进入事件列表。

    注意：不从根 conftest import resolve_config（会循环导入），
    headless 直接读命令行选项（--headed 时不支持，功能用例默认无头）。
    """
    headless = request.config.getoption("--headless")
    drv = create_driver(headless=headless, window_size=(1920, 1080), timeout=60)
    try:
        proj = get_project("XHDL-Fault")
        home = HomePage(drv)
        home.ensure_logged_in(
            proj.resolve_base_url(), proj.default_user, proj.default_pass
        )
        page = EventListPage(drv)
        page.goto()
        yield page
    finally:
        drv.quit()
