"""Web10879 登录后界面视觉快照测试（桌面，全屏窗口捕获）。

流程：会话已登录（登录整轮只做一次）-> 拍摄整页快照。
登录由 conftest 的 _session_login autouse fixture 保证：本用例跑到这里时，
order=1 的登录页用例已完成登录，浏览器停在登录后的界面，直接拍即可。
"""

import pytest

from pages.web10879.home_page import HomePage


@pytest.mark.order(2)
@pytest.mark.web10879
@pytest.mark.home
def test_web10879_home_snapshot(page, base_url, project_config, device):
    """Web10879 登录后界面整页快照（桌面，全屏窗口捕获）。

    登录由 conftest 的 _session_login autouse fixture 保证：本用例 setup 阶段
    已确保会话已登录（整轮只登录一次），直接拍当前页面即可。
    """
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    if not project_config.needs_login:
        page.open(base_url)
        page.driver.implicitly_wait(3)

    # 桌面 + full_window：捕获窗口=屏幕分辨率，Percy 仅按该宽度单张渲染。
    # full_page=True 走 Percy 默认整页截图（take_snapshot 内部不向 percy 透传该参数）。
    page.take_snapshot("Web10879 - 登录后界面", full_page=True)
    print(f"[debug] web10879: 登录后界面快照已提交（base_url={base_url}）", flush=True)
