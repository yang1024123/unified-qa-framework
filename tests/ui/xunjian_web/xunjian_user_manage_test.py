"""巡检系统 (xunjian_web) 权限管理 — 用户管理功能测试。

执行顺序（按文件内定义顺序，遵循「先读后写」原则）：
    一、查询与分页（只读，不影响数据）
        1. 列表加载与表头校验
        2. 按用户名查询
        3. 按角色查询
        4. 按状态筛选（冻结）
        5. 组合查询（用户名 + 角色 + 状态）
        6. 分页切换
        7. 重置筛选
    二、写操作（新增/删除，放在最后，避免脏数据影响查询类断言）
        8. 新增用户：必填校验（不产生数据）
        9. 新增用户：成功创建并在列表校验（结束后自动清理）
       10. 删除用户：新增后删除，列表不再返回

说明：
- 所有用例复用 logged_in_driver（会话级登录态），不会反复登录
- 已在用户管理页时只重置筛选，不重新加载页面（避免侧边栏反复展开）
"""

import time

import allure
import pytest

from page_objects.user_manage_page import UserManagePage


@pytest.fixture(scope="function")
def user_page(logged_in_driver):
    """打开用户管理页，返回 Page Object。

    已在用户管理页时只重置筛选条件，不重新加载页面（避免侧边栏反复展开）。
    """
    page = UserManagePage(logged_in_driver)
    page.ensure_open()
    return page


# ======================================================================
# 一、查询与分页（只读）
# ======================================================================
@allure.feature("权限管理-用户管理")
def test_user_list_loaded(user_page):
    """列表正常加载，表头包含核心字段，且有数据。"""
    headers = user_page.get_headers()
    for col in UserManagePage.EXPECTED_COLUMNS:
        assert col in headers, f"表头缺少字段：{col}，实际表头：{headers}"

    assert user_page.get_row_count() > 0, "用户列表未加载到数据"
    total = user_page.get_total()
    assert total and total > 0, f"分页总数异常：{total}"


@allure.feature("权限管理-用户管理")
def test_search_by_username(user_page):
    """按用户名查询，返回结果均包含该关键字。"""
    keyword = "15029638837"
    user_page.search_by_username(keyword)

    rows = user_page.get_rows()
    assert rows, f"按用户名 {keyword} 查询无结果"
    for row in rows:
        assert keyword in row.get("用户名", ""), f"结果含不匹配记录：{row}"


@allure.feature("权限管理-用户管理")
def test_search_by_role(user_page):
    """按角色查询：动态取角色下拉首个选项，结果角色均为该角色。"""
    role = user_page.select_role_first_option()
    user_page.click_search()

    rows = user_page.get_rows()
    assert rows, f"按角色「{role}」查询无数据"
    for row in rows:
        assert row.get("角色") == role, f"结果含非「{role}」记录：{row}"


@allure.feature("权限管理-用户管理")
def test_filter_by_status_frozen(user_page):
    """按状态「冻结」筛选，结果状态均为冻结，且总数不超过全量。"""
    baseline_total = user_page.get_total()

    user_page.select_status("冻结")
    user_page.click_search()

    rows = user_page.get_rows()
    for row in rows:
        assert row.get("状态") == "冻结", f"结果含非冻结状态记录：{row}"

    frozen_total = user_page.get_total()
    if baseline_total is not None and frozen_total is not None:
        assert frozen_total <= baseline_total, (
            f"筛选后总数 {frozen_total} 不应大于全量 {baseline_total}"
        )


@allure.feature("权限管理-用户管理")
def test_combined_search(user_page):
    """组合查询：用户名 + 角色 + 状态，结果需同时满足三个条件。

    组合条件从全量列表首行动态取，保证一定存在匹配数据。
    """
    baseline_rows = user_page.get_rows()
    assert baseline_rows, "全量列表无数据，无法构造组合查询"

    sample = baseline_rows[0]
    username = sample.get("用户名")
    role = sample.get("角色")
    status = sample.get("状态")
    assert username and role and status, f"样本数据字段缺失：{sample}"

    user_page.type(user_page.USERNAME_INPUT, username)
    user_page.select_role(role)
    user_page.select_status(status)
    user_page.click_search()

    rows = user_page.get_rows()
    assert rows, f"组合查询无结果（用户名={username} 角色={role} 状态={status}）"
    for row in rows:
        assert row.get("用户名") == username, f"用户名不匹配：{row}"
        assert row.get("角色") == role, f"角色不匹配：{row}"
        assert row.get("状态") == status, f"状态不匹配：{row}"


@allure.feature("权限管理-用户管理")
def test_pagination_switch(user_page):
    """分页切换到第 2 页，当前页标记与数据均变化。"""
    total = user_page.get_total()
    if not total or total <= 20:
        pytest.skip(f"数据量不足以分页（total={total}）")

    first_page_first_row = user_page.get_rows()[0]

    user_page.go_to_page(2)
    assert user_page.get_active_page() == "2", "页码未切换到第 2 页"

    second_page_rows = user_page.get_rows()
    assert second_page_rows, "第 2 页无数据"
    assert second_page_rows[0] != first_page_first_row, "第 2 页数据与第 1 页相同，分页可能未生效"


@allure.feature("权限管理-用户管理")
def test_reset_filters(user_page):
    """查询不存在用户后重置，列表恢复全量。"""
    baseline = user_page.get_row_count()
    assert baseline > 0, "初始列表无数据"

    # 查询不存在的用户名
    user_page.search_by_username("不存在的用户zzz999")
    assert user_page.is_empty(), "查询不存在的用户应返回空列表"

    # 重置后恢复
    user_page.click_reset()
    assert user_page.get_row_count() > 0, "重置后列表未恢复"


# ======================================================================
# 二、写操作（新增 / 删除）
# ======================================================================
def _unique_user():
    """生成一组唯一的账号/手机号/昵称，避免用例间数据冲突。"""
    suffix = str(int(time.time() * 1000))[-9:]
    username = f"auto{suffix}"      # 13 位，满足 ≤15 位
    phone = "13" + suffix           # 11 位，满足 1[3-9]\d{9}
    real_name = f"自动化{suffix[-4:]}"
    return username, phone, real_name


def _create_user(user_page):
    """通过 UI 新增一个用户（不手动选角色，直接保存），返回三要素。"""
    username, phone, real_name = _unique_user()
    user_page.click_add()
    user_page.fill_add_form(phone=phone, username=username, real_name=real_name)
    user_page.submit_add()          # 跳过选角色；若表单强制要求则自动补管理员
    user_page.confirm_success_dialog("操作成功")
    return username, phone, real_name

@allure.feature("权限管理-用户管理-新增")
def test_add_user_success(user_page):
    """新增用户成功：不选角色直接保存，列表可查到该用户。

    密码为前端自动生成的只读字段，无需填写。
    用例结束会删除新建用户，避免污染环境。
    """
    username, phone, real_name = _create_user(user_page)

    try:
        user_page.search_by_username(username)
        rows = user_page.get_rows()
        matched = [r for r in rows if r.get("用户名") == username]
        assert matched, f"新增用户 {username} 未出现在列表中，实际返回：{rows[:3]}"

        row = matched[0]
        assert row.get("昵称") == real_name, f"昵称不符：{row}"
        assert row.get("手机号") == phone, f"手机号不符：{row}"
        assert row.get("状态") == "正常", f"新增用户状态应为正常：{row}"
    finally:
        # 清理：删除本次新增的用户（失败不掩盖主断言）
        try:
            user_page.delete_user(username)
        except Exception as exc:  # noqa: BLE001
            print(f"[警告] 清理新增用户 {username} 失败：{exc}")


@allure.feature("权限管理-用户管理-删除")
def test_delete_user(user_page):
    """删除用户：新增一条数据后删除，列表不再返回该用户。

    删除目标通过「用户名精确匹配」锁定，避免模糊查询误删其他账号。
    """
    username, _phone, _real_name = _create_user(user_page)
    allure.attach(username, name="待删除账号", attachment_type=allure.attachment_type.TEXT)

    user_page.search_by_username(username)
    matched = user_page.wait_rows_by_username(username, timeout=8)
    if not matched:
        import json as _json
        diag = user_page.dump_search_diagnostics(username)
        print(f"[diag] delete_user 未命中现场：{_json.dumps(diag, ensure_ascii=False)}", flush=True)
        allure.attach(_json.dumps(diag, ensure_ascii=False), name="删除前未命中诊断", attachment_type=allure.attachment_type.TEXT)
    assert matched, f"新增用户 {username} 未出现在列表，无法执行删除"
    allure.attach(str(matched[0]), name="删除前行数据", attachment_type=allure.attachment_type.TEXT)

    assert user_page.delete_user(username), f"删除失败或账号已不存在：{username}"
    assert user_page.wait_username_gone(username), f"删除后仍能查到用户 {username}"
