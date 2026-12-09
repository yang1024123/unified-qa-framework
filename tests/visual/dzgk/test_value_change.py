"""DZGK「定值异动」模块：父菜单默认页 + 两个二级分栏，共 3 个用例。

顶部「定值异动」是 div.el-submenu__title（带子菜单），点击即跳默认页
/manage/valueChange；展开后的分栏用路由直达（诊断已验证登录态保持、参数自动补齐）：
    台账异动 -> /manage/ledgerChange
    定值巡检 -> /manage/lineCheck（路由 title 为「线路巡检」）
"""
import pytest

from pages.dzgk.home_page import HomePage


@pytest.mark.order(4)
@pytest.mark.dzgk
@pytest.mark.value_change
def test_dzgk_value_change_snapshot(page, base_url, project_config, device):
    """定值异动列表（父菜单默认页）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    page.navigate_to("定值异动")
    page.take_snapshot("DZGK - 定值异动", full_page=True)
    print("[debug] dzgk: 定值异动快照已提交", flush=True)


@pytest.mark.order(5)
@pytest.mark.dzgk
@pytest.mark.ledger_change
def test_dzgk_ledger_change_snapshot(page, base_url, project_config, device):
    """台账异动（定值异动下二级分栏）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    page.goto_route(base_url, "ledgerChange")
    page.take_snapshot("DZGK - 台账异动", full_page=True)
    print("[debug] dzgk: 台账异动快照已提交", flush=True)


@pytest.mark.order(6)
@pytest.mark.dzgk
@pytest.mark.line_check
def test_dzgk_line_check_snapshot(page, base_url, project_config, device):
    """定值巡检 / 线路巡检（定值异动下二级分栏）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    page.goto_route(base_url, "lineCheck")
    page.take_snapshot("DZGK - 定值巡检", full_page=True)
    print("[debug] dzgk: 定值巡检快照已提交", flush=True)
