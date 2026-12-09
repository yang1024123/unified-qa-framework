"""巡检系统 (xunjian_web) 登录功能测试。"""

import allure
import pytest

from common.config import Config
from page_objects.login_page import LoginPage


@pytest.fixture(autouse=True, scope="module")
def restore_session_token(session_driver):
    """登录模块跑完后，在主浏览器（session_driver）重新登录恢复 token。

    本模块的登录用例使用 setup_driver（function 级独立浏览器）执行，
    同一账号的第二次登录会触发服务端单点登录互踢——把 session 级
    logged_in_driver 的 token 刷掉，导致后续 role/user 模块全部弹
    「您的账号在另一台设备登录」。module 结束后在主浏览器重新登录，
    把 token 抢回来，后续模块恢复正常（yields 前不做事，teardown 执行）。
    """
    yield
    login_page = LoginPage(session_driver)
    login_page.navigate()
    login_page.login(Config.XUNJIAN_WEB_USERNAME, Config.XUNJIAN_WEB_PASSWORD)
    assert login_page.wait_login_success(timeout=15), \
        "恢复主会话登录失败，后续模块将因 token 被踢而失败"
    print("[unified-qa] 登录模块结束：主会话 token 已恢复", flush=True)


@allure.feature("巡检系统登录")
def test_valid_login(setup_driver):
    """正向：正确账号密码登录成功。"""
    login_page = LoginPage(setup_driver)
    login_page.navigate()
    login_page.login(Config.XUNJIAN_WEB_USERNAME, Config.XUNJIAN_WEB_PASSWORD)
    assert login_page.wait_login_success(), "登录未成功，未检测到 token"


@allure.feature("巡检系统登录")
def test_invalid_login(setup_driver):
    """反向：错误密码登录失败，出现错误提示。"""
    login_page = LoginPage(setup_driver)
    login_page.navigate()
    login_page.login(Config.XUNJIAN_WEB_USERNAME, "wrong_password")
    # 登录失败后页面会要求验证码，且出现错误提示
    assert login_page.is_logged_in() is False, "错误密码不应登录成功"


@allure.feature("巡检系统登录")
def test_login_with_captcha(setup_driver):
    """错误密码登录失败后，触发验证码，第二次带验证码登录成功。

    流程：错误密码登录触发验证码 -> 通过 Vue 组件树读取验证码明文
          -> 正确密码 + 验证码登录成功
    """
    login_page = LoginPage(setup_driver)
    login_page.navigate()

    # 第一步：错误密码登录，触发验证码
    login_page.login(Config.XUNJIAN_WEB_USERNAME, "wrong_password")
    assert login_page.is_logged_in() is False, "错误密码不应登录成功"

    # 第二步：读取验证码，用正确密码 + 验证码重新登录
    login_page.login_with_captcha(Config.XUNJIAN_WEB_USERNAME, Config.XUNJIAN_WEB_PASSWORD)
    assert login_page.wait_login_success(), "带验证码登录未成功"
