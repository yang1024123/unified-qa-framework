"""DZGK「定值单列表」+「定值单库」两个页面，共 2 个用例。

定值单列表：顶部一级菜单 /manage/valueList
定值单库：仅存在于 Vue Router 路由表（顶部菜单未暴露），用路由直达
          /manage/valueDatabase；headless 诊断确认可达且不掉登录态。
"""
import pytest

from pages.dzgk.home_page import HomePage


@pytest.mark.order(8)
@pytest.mark.dzgk
@pytest.mark.value_list
def test_dzgk_value_list_snapshot(page, base_url, project_config, device):
    """定值单列表（工单编号 / 状态 / 创建时间）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    page.navigate_to("定值单列表")
    page.take_snapshot("DZGK - 定值单列表", full_page=True)
    print("[debug] dzgk: 定值单列表快照已提交", flush=True)


@pytest.mark.order(9)
@pytest.mark.dzgk
@pytest.mark.value_database
def test_dzgk_value_database_snapshot(page, base_url, project_config, device):
    """定值单库（路由表补充页面）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    page.goto_route(base_url, "valueDatabase")
    page.take_snapshot("DZGK - 定值单库", full_page=True)
    print("[debug] dzgk: 定值单库快照已提交", flush=True)
