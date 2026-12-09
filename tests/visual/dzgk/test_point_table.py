"""DZGK「点表维护」模块：父菜单默认页 + 二级分栏，共 2 个用例。

顶部「点表维护」是 div.el-submenu__title，点击跳 /manage/pointTable；
展开后的「设备定值管理」用路由直达 /manage/deviceValueManage（该路由不在
静态路由表里，由应用动态注册，headless 诊断已验证可达）。
"""
import pytest

from pages.dzgk.home_page import HomePage


@pytest.mark.order(10)
@pytest.mark.dzgk
@pytest.mark.point_table
def test_dzgk_point_table_snapshot(page, base_url, project_config, device):
    """点表维护列表（编号 / 主站 / 厂家 / 定值区 / 设备类型）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    page.navigate_to("点表维护")
    page.take_snapshot("DZGK - 点表维护", full_page=True)
    print("[debug] dzgk: 点表维护快照已提交", flush=True)


@pytest.mark.order(11)
@pytest.mark.dzgk
@pytest.mark.device_value_manage
def test_dzgk_device_value_manage_snapshot(page, base_url, project_config, device):
    """设备定值管理（点表维护下二级分栏）。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    page.goto_route(base_url, "deviceValueManage")
    page.take_snapshot("DZGK - 设备定值管理", full_page=True)
    print("[debug] dzgk: 设备定值管理快照已提交", flush=True)
