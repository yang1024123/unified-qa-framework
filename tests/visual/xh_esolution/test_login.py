"""XH-Esolution 登录页视觉快照测试（桌面）。

流程：打开 base_url -> 自动落到登录页（根路径会 302 到 /login）-> 等布局收敛 -> 拍快照
-> 完成登录，为后续页面用例铺路。

注意：快照必须在登录**之前**拍，所以 conftest 的 _session_login 会跳过本用例、
让它保持未登录态。登录后的首页快照见 test_home.py（order=2，本文件 order=1）。
"""

import pytest

from pages.xh_esolution.home_page import HomePage


@pytest.mark.order(1)
@pytest.mark.xh_esolution
@pytest.mark.login
def test_xh_esolution_login_page_snapshot(page, base_url, project_config, device, credentials):
    """XH-Esolution 登录页快照（桌面 1280 / 1440 两个宽度）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    if project_config.needs_login:
        # 根路径会 302 到 /login；ensure_login_page 会依次探测常见登录路径兜底
        page.open_login_page(base_url)
    else:
        # 免登录项目没有登录页，退化成直接拍 base_url
        page.open(base_url)
        page.driver.implicitly_wait(3)

    # 桌面模式下 widths 由 HomePage.desktop_widths 决定（1280/1440）；
    # 登录页是一屏高度（docH≈749 < 视口 900），无需分段长截图。
    page.take_snapshot("XH-Esolution - 登录页")

    # 拍完未登录态快照后完成登录：本用例 order=1 最先跑，登录一次即可让后续
    # 页面用例（首页等）复用同一个浏览器会话，不必各起一次 Chrome、各登录一遍。
    if project_config.needs_login:
        username, password = credentials
        page.login(username, password)

    print(f"[debug] xh_esolution: 登录页快照已提交（device={device}）", flush=True)
