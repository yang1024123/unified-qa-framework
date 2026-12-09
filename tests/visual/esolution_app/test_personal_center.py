"""个人中心视觉快照测试（一级菜单 = 一个用例，菜单页 + 下级页面都在本用例内）。

流程：会话已登录 -> 进入个人中心 -> 快照个人中心（含关于我们/查看解决方案/
产品说明书等卡片，均为页内内容，随菜单页一起截到）-> 点产品说明书「查看更多」
跳 /personal/productMove 子页并快照。返回用 return_to_menu('personal')。
内容在 .user-content 内部滚动，用 take_long_snapshot 分段拍摄避免超长页被截断。
移动模式进入/返回后兜底重应用 iPhone 14 Pro 设备模拟。

注：关于我们 / 查看解决方案 / 产品说明书 是页内卡片（点击不跳路由），
已包含在上一步菜单页快照里，无需单独再拍。
"""

import pytest

from pages.esolution_app.login_page import LoginPage


@pytest.mark.order(5)
@pytest.mark.esolution_app
@pytest.mark.personal_center
def test_personal_center_snapshot(login_page, device):
    """个人中心：菜单页（含各卡片）+ 产品说明书「查看更多」子页。"""
    mobile = device == "mobile"
    page = login_page

    # 1) 一级菜单：个人中心（关于我们/查看解决方案/产品说明书 等卡片随菜单页一起截到）
    page.go_to_menu("personal")
    name = "Personal Center - iPhone 14 Pro App Mode" if mobile else "Personal Center"
    page.take_long_snapshot(name, page.PERSONAL_CENTER_SCROLL_CONTAINER)

    # 2) 下级页面：产品说明书「查看更多」（跳 /personal/productMove）
    page.click_product_more()
    page.take_snapshot(
        "Personal Center - 产品说明书更多" if mobile else "Personal Center - 产品说明书更多",
        full_page=True,
    )
    page.return_to_menu("personal")
