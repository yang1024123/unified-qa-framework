"""巡检系统 (xunjian_web) 模块专属 fixture。

- `session_driver` / `setup_driver` 由根 conftest.py 统一提供（唯一创建入口
  core.driver_factory.create_driver），本文件不再自行创建 driver。
- `logged_in_driver`：在 session driver 上只登录一次，后台页面用例复用。
  验证登录/退出流程本身的用例请用 setup_driver，不要用本 fixture。
"""
import pytest

from common.config import Config
from page_objects.login_page import LoginPage


@pytest.fixture(scope="session")
def logged_in_driver(session_driver):
    login_page = LoginPage(session_driver)
    login_page.navigate()
    login_page.login(Config.XUNJIAN_WEB_USERNAME, Config.XUNJIAN_WEB_PASSWORD)
    assert login_page.wait_login_success(timeout=15), "登录失败，无法进入后台"
    yield session_driver
