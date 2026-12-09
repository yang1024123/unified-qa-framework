"""DZGK「定值管控」页面视觉快照（顶部一级菜单）。

路由：/manage/valueManage?lineId=...&stationId=...（应用自动补当前线路）
页面含单线图 / 详图 / 简图，渲染较慢，navigate_to 内已留 PAGE_SETTLE 等待。
"""
import pytest

from pages.dzgk.home_page import HomePage


@pytest.mark.order(7)
@pytest.mark.dzgk
@pytest.mark.value_manage
def test_dzgk_value_manage_snapshot(page, base_url, project_config, device):
    """定值管控：线路单线图 + 定值区管理。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    page.navigate_to("定值管控")
    page.take_snapshot("DZGK - 定值管控", full_page=True)
    print("[debug] dzgk: 定值管控快照已提交", flush=True)
