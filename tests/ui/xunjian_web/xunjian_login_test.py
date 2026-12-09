"""巡检系统 (xunjian_web) 登录功能测试。"""

import allure
import pytest

from common.config import Config
from page_objects.login_page import LoginPage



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
