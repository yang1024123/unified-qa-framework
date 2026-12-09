"""DZGK「基础数据」页面视觉快照（顶部一级菜单）。

路由：/manage/dataBase?countyId=... （应用自动补默认区域参数）
进入方式：点击顶部 li.el-menu-item「基础数据」。
"""
import pytest

from pages.dzgk.home_page import HomePage


@pytest.mark.order(3)
@pytest.mark.dzgk
@pytest.mark.basic_data
def test_dzgk_basic_data_snapshot(page, base_url, project_config, device):
    """基础数据：馈线 / FTU / DTU 台账列表。"""
    assert isinstance(page, HomePage), f"页面对象类型不符：{type(page)}"

    page.navigate_to("基础数据")
    page.take_snapshot("DZGK - 基础数据", full_page=True)
    print("[debug] dzgk: 基础数据快照已提交", flush=True)
