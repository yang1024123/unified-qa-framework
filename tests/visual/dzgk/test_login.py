"""DZGK 登录页视觉快照测试（桌面，全屏窗口捕获）。

流程：打开站点根路径（即登录页）-> 等布局收敛 -> 拍「未登录态」快照 -> 完成登录，
为后续页面用例（登录后仪表盘）铺路。

注意：快照必须在登录**之前**拍，所以 conftest 的 _session_login 会跳过本用例、
让它保持未登录态；登录在用例体里显式做一次（幂等，teardown 复核时不会重复登录）。
"""

import pytest

from pages.dzgk.home_page import HomePage


@pytest.mark.order(1)
@pytest.mark.dzgk
@pytest.mark.login
def test_dzgk_login_page_snapshot(page, base_url, project_config, device, credentials):
    """DZGK 登录页快照（桌面，全屏窗口捕获）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    if project_config.needs_login:
        # 登录页就是站点根路径 /dzgk/，open_login_page 会补回尾斜杠并探测候选路径
        page.open_login_page(base_url)
    else:
        page.open(base_url)
        page.driver.implicitly_wait(3)

    # 桌面 + full_window：捕获窗口=屏幕分辨率，Percy 仅按该宽度单张渲染
    page.take_snapshot("DZGK - 登录页")

    # 拍完未登录态快照后完成登录：本用例 order=1 最先跑，登录一次即可让后续
    # 页面用例复用同一个浏览器会话。
    if project_config.needs_login:
        username, password = credentials
        page.login(username, password)

    print(f"[debug] dzgk: 登录页快照已提交（device={device}）", flush=True)
