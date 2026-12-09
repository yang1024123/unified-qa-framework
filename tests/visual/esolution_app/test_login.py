"""登录页视觉快照测试。

device fixture 由 conftest.py 自动参数化（桌面 / 移动），
因此本文件的两个用例各自会以两种设备各跑一遍。
"""

import pytest

from pages.esolution_app.login_page import LoginPage


@pytest.mark.order(1)
@pytest.mark.esolution_app
@pytest.mark.login
def test_login_page_snapshot(login_page, device, credentials):
    """打开登录页拍摄「未登录态」快照，然后完成登录，为后续页面铺路。

    会话复用：本用例带 @pytest.mark.login 且 order=1，是整个会话里唯一走完整
    登录流程的地方。快照必须在登录**之前**拍——所以 conftest 的 _session_login
    会特意跳过本用例，让它保持未登录态。拍完再登录，后面的首页 / 个人中心 /
    在线监测直接复用这个会话，不再各起一次浏览器、各登录一遍。
    """
    print(f"[debug] test_login_page_snapshot: start (device={device})", flush=True)
    login_page.open()
    mobile = device == "mobile"
    name = "Login Page - iPhone 14 Pro App Mode" if mobile else "Login Page"
    login_page.take_snapshot(name, full_page=True)

    # 拍完未登录态快照，顺手完成登录，供后续用例复用
    username, password = credentials
    login_page.login(username, password)
