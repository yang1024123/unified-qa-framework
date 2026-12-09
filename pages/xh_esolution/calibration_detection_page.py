"""巡检标定 一级菜单的页面对象（按一级菜单划分 pages）。

系统升级后一级菜单由「标定检测」改名为「巡检标定」，二级页面也整体换血：
  原：蓝牙检测、标检记录
  现：信号源产品检测、信号源标检记录、智能钳表来料检测、智能钳表产品检测
测试步骤集中放在 tests/xh_esolution/test_calibration_detection.py。
"""

from pages.xh_esolution.home_page import MenuPage


class CalibrationDetectionPage(MenuPage):
    MENU = "巡检标定"
