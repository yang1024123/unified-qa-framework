"""Web10879 登录页视觉快照测试（桌面，全屏窗口捕获）。

流程：打开登录页（hash 路由 #/loginPage）-> 等布局收敛 -> 拍「未登录态」快照
-> 完成登录，为后续页面用例（登录后界面）铺路。

注意：快照必须在登录**之前**拍，所以 conftest 的 _session_login 会跳过本用例、
让它保持未登录态。登录在用例体里显式调一次 login()，teardown 再经 _session_login
兜底（已登录则跳过），确保后续页面用例拿到的是已登录会话。
"""

import pytest

from pages.web10879.home_page import HomePage


@pytest.mark.order(1)
@pytest.mark.web10879
@pytest.mark.login
def test_web10879_login_page_snapshot(page, base_url, project_config, device, credentials):
    """Web10879 登录页快照（桌面，全屏窗口捕获）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    if project_config.needs_login:
        # 登录页是 hash 路由 #/loginPage，open_login_page 会依次探测候选路径
        page.open_login_page(base_url)
    else:
        page.open(base_url)
        page.driver.implicitly_wait(3)

    # 桌面 + full_window：捕获窗口=屏幕分辨率，Percy 仅按该宽度单张渲染，
    # 消除固定窗口下 JS 内联布局错位（按钮错位）。
    page.take_snapshot("Web10879 - 登录页")

    # 拍完未登录态快照后完成登录：本用例 order=1 最先跑，登录一次即可让后续
    # 页面用例（登录后界面）复用同一个浏览器会话。
    if project_config.needs_login:
        username, password = credentials
        page.login(username, password)

    print(f"[debug] web10879: 登录页快照已提交（device={device}）", flush=True)
