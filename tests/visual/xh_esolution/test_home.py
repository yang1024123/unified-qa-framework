"""XH-Esolution 项目首页视觉快照测试（桌面）。

流程：会话已登录（登录整轮只做一次）-> 拍摄整页快照。
快照会上传到 PERCY_TOKEN_XH_ESOLUTION 对应的 Percy 云端项目，与 Esolution_APP 互不影响。

后续要加更多页面，照此文件复制即可：
    page.点击进入目标页 -> page.take_snapshot(名称)
（短页面用 take_snapshot；超长页用 page.take_long_snapshot(名称, 滚动容器xpath)）
新页面记得：order = 当前最大值 + 1，并在 pytest.ini 注册 marker。
"""

import pytest

from pages.xh_esolution.home_page import HomePage


@pytest.mark.order(2)
@pytest.mark.xh_esolution
@pytest.mark.home
def test_xh_esolution_home_snapshot(page, base_url, project_config, device):
    """XH-Esolution 首页整页快照（桌面 1280 / 1440 两个宽度）。

    登录由 conftest 的 _session_login autouse fixture 保证：本用例跑到这里时，
    order=1 的登录页用例已完成登录，浏览器停在登录后的落地页（/signal），
    直接拍即可。
    """
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    if not project_config.needs_login:
        page.open(base_url)
        page.driver.implicitly_wait(3)

    # 桌面模式下 widths 由 HomePage.desktop_widths 决定（1280/1440）
    page.take_snapshot("XH-Esolution - 首页", full_page=True)
    print(f"[debug] xh_esolution: 首页快照已提交（base_url={base_url}）", flush=True)
