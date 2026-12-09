"""巡检标定 一级菜单下的二级页面用例（按一级菜单划分 tests）。

系统升级后一级菜单由「标定检测」改名为「巡检标定」，二级页面由原来的
「蓝牙检测 / 标检记录」换成 4 个页面。新增两条用 order=25/26 追加在末尾，
不影响既有 order 的相对顺序（真实顺序由 conftest 的登录置顶 + order 细分控制）。
"""

import pytest

from pages.xh_esolution.home_page import build_menu_page
from pages.xh_esolution.calibration_detection_page import CalibrationDetectionPage


@pytest.fixture
def page(driver, device, request):
    """按本一级菜单构造页面对象（覆盖 conftest 的通用 page fixture）。"""
    return build_menu_page(CalibrationDetectionPage, driver, device, request.config)


@pytest.mark.order(16)
@pytest.mark.xh_esolution
def test_signal_source_product_detection(page):
    page.go("信号源产品检测")
    page.snapshot_leaf("信号源产品检测")


@pytest.mark.order(17)
@pytest.mark.xh_esolution
def test_signal_source_calibration_record(page):
    page.go("信号源标检记录")
    page.snapshot_leaf("信号源标检记录")


@pytest.mark.order(25)
@pytest.mark.xh_esolution
def test_clamp_meter_incoming_detection(page):
    page.go("智能钳表来料检测")
    page.snapshot_leaf("智能钳表来料检测")


@pytest.mark.order(26)
@pytest.mark.xh_esolution
def test_clamp_meter_product_detection(page):
    page.go("智能钳表产品检测")
    page.snapshot_leaf("智能钳表产品检测")
