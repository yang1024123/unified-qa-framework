"""XHDL-Fault 登录后仪表盘视觉快照测试（桌面，全屏窗口捕获）。

流程：会话已登录（整轮只登录一次）-> 等仪表盘渲染 -> 拍摄整页快照。
登录由 conftest 的 _session_login autouse fixture 保证：本用例 setup 阶段
会调用 ensure_logged_in（幂等），order=1 的登录页用例已完成登录则直接复用会话。
"""

import pytest

from pages.xhdl_fault.home_page import HomePage


@pytest.mark.order(2)
@pytest.mark.xhdl_fault
@pytest.mark.home
def test_xhdl_fault_home_snapshot(page, base_url, project_config, device):
    """XHDL-Fault 登录后仪表盘整页快照（桌面，全屏窗口捕获）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    if not project_config.needs_login:
        page.open(base_url)
        page.driver.implicitly_wait(3)

    # 等 ECharts / 地图渲染完成，避免拍到空白图表
    page.wait_dashboard_ready()

    page.take_snapshot("XHDL-Fault - 登录后首页", full_page=True)
    print(f"[debug] xhdl_fault: 登录后首页快照已提交（base_url={base_url}）", flush=True)
