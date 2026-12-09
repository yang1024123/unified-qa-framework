"""巡检系统 (xunjian_web) 权限管理 — 角色管理功能测试。

执行顺序（按文件内定义顺序，遵循「先读后写」原则）：
    一、查询与分页（只读，不影响数据）
        1. 列表加载与表头校验
        2. 按角色名称查询
        3. 查询不存在的角色（空结果）
        4. 重置筛选
        5. 分页切换
    二、写操作（新增 / 编辑 / 删除，放在最后，避免脏数据影响查询类断言）
        6. 新增角色：表单校验（空值、长度越界，不产生数据）
        7. 新增角色：成功创建并在列表校验（结束后自动清理）
        8. 编辑角色：改名后列表可查到新名称（结束后自动清理）
        9. 删除角色：列表不再返回该角色
       10. 删除角色：确认框点「取消」后数据保留

说明：
- 所有用例复用 logged_in_driver（会话级登录态），不会反复登录
- 已在角色管理页时只重置筛选，不重新加载页面（避免侧边栏反复展开）
- 「分配菜单」功能按需求不纳入用例设计
"""

import time

import allure
import pytest

from page_objects.role_manage_page import RoleManagePage


@pytest.fixture(scope="function")
def role_page(logged_in_driver):
    """打开角色管理页，返回 Page Object。

    已在角色管理页时只重置筛选条件，不重新加载页面（避免侧边栏反复展开）。
    """
    page = RoleManagePage(logged_in_driver)
    page.ensure_open()
    return page


def _unique_role_name(prefix="auto"):
    """生成唯一的角色名称（前端限制 2~20 个字符）。"""
    return f"{prefix}{str(int(time.time() * 1000))[-8:]}"


def _cleanup(role_page, role_name):
    """清理测试角色（失败不掩盖主断言）。"""
    try:
        role_page.delete_role(role_name)
    except Exception as exc:  # noqa: BLE001
        print(f"[警告] 清理角色 {role_name} 失败：{exc}")


# ======================================================================
# 一、查询与分页（只读）
# ======================================================================
@allure.feature("权限管理-角色管理")
def test_role_list_loaded(role_page):
    """列表正常加载，表头包含核心字段，且有数据。"""
    headers = role_page.get_headers()
    for col in RoleManagePage.EXPECTED_COLUMNS:
        assert col in headers, f"表头缺少字段：{col}，实际表头：{headers}"

    assert role_page.get_row_count() > 0, "角色列表未加载到数据"
    total = role_page.get_total()
    assert total and total > 0, f"分页总数异常：{total}"


@allure.feature("权限管理-角色管理")
def test_search_by_role_name(role_page):
    """按角色名称查询：用首行角色名查询，结果包含该角色且均为匹配项。"""
    names = role_page.get_names()
    assert names, "全量列表无数据，无法构造查询"

    keyword = names[0]
    allure.attach(keyword, name="查询关键字", attachment_type=allure.attachment_type.TEXT)
    role_page.search_by_name(keyword)

    rows = role_page.get_rows()
    assert rows, f"按角色名称 {keyword} 查询无结果"
    for row in rows:
        assert keyword in row.get("角色名称", ""), f"结果含不匹配记录：{row}"


@allure.feature("权限管理-角色管理")
def test_search_no_result(role_page):
    """查询不存在的角色名称，返回空列表。"""
    role_page.search_by_name("不存在的角色zzz999")
    # 查询是异步的，请求返回前表格里仍是上一次的数据，必须等行数归零再断言
    assert role_page.wait_empty(), f"查询不存在的角色应返回空列表，实际：{role_page.get_rows()}"


@allure.feature("权限管理-角色管理")
def test_reset_filters(role_page):
    """查询后重置，筛选条件清空且列表恢复全量。"""
    baseline = role_page.get_row_count()
    assert baseline > 0, "初始列表无数据"

    role_page.search_by_name("不存在的角色zzz999")
    assert role_page.wait_empty(), "查询不存在的角色应返回空列表"

    role_page.click_reset()
    assert role_page.wait_rows_present(), "重置后列表未恢复"
    assert role_page.get_search_value() == "", "重置后筛选输入框未清空"


@allure.feature("权限管理-角色管理")
def test_pagination_switch(role_page):
    """分页切换：切到第 2 页后当前页标记与数据均变化。

    默认每页 20 条，若总数不足先切到 10 条/页让分页生效；仍不足则跳过。
    """
    total = role_page.get_total()
    if not total:
        pytest.skip("未能解析分页总数")

    if total <= 10:
        pytest.skip(f"角色数据量不足以分页（total={total}）")

    if role_page.get_page_count() <= 1:
        role_page.set_page_size(10)
        if role_page.get_page_count() <= 1:
            # 还原每页容量后再跳过，避免把 10 条/页的状态残留给后续用例
            role_page.set_page_size(20)
            pytest.skip(f"切换每页条数后仍只有 1 页（total={total}）")

    first_row = role_page.get_rows()[0]
    role_page.go_to_page(2)

    assert role_page.get_active_page() == "2", "页码未切换到第 2 页"
    rows = role_page.get_rows()
    assert rows, "第 2 页无数据"
    assert rows[0] != first_row, "第 2 页数据与第 1 页相同，分页可能未生效"

    # 还原到每页 20 条，避免影响后续用例的每页容量
    role_page.set_page_size(20)


# ======================================================================
# 二、写操作（新增 / 编辑 / 删除）
# ======================================================================
@allure.feature("权限管理-角色管理-新增")
def test_add_role_required_validation(role_page):
    """新增角色：表单校验。

    - 名称为空 → 提示「请输入角色名称」
    - 名称长度不足 2 / 超过 20 → 提示「长度在 2 到 20 个字符」
    - 校验失败时弹窗保持打开，点击「取消」可正常关闭且不产生数据
    """
    baseline_total = role_page.get_total()

    role_page.click_add()

    # 1. 空值校验
    errors = role_page.submit_dialog_expect_failure()
    assert any("请输入角色名称" in e for e in errors), f"空值未提示必填：{errors}"
    assert role_page.is_dialog_open(), "校验失败时弹窗不应关闭"

    # 2. 长度不足（1 个字符）
    role_page.fill_role_name("A")
    errors = role_page.submit_dialog_expect_failure()
    assert any("长度在 2 到 20 个字符" in e for e in errors), f"长度 1 未提示长度校验：{errors}"

    # 3. 长度超限（21 个字符）
    role_page.fill_role_name("A" * 21)
    errors = role_page.submit_dialog_expect_failure()
    assert any("长度在 2 到 20 个字符" in e for e in errors), f"长度 21 未提示长度校验：{errors}"

    # 4. 取消关闭弹窗，且不产生数据
    role_page.close_dialog()
    assert not role_page.is_dialog_open(), "点击取消后弹窗未关闭"
    assert role_page.get_total() == baseline_total, "校验用例不应改变角色总数"


@allure.feature("权限管理-角色管理-新增")
def test_add_role_success(role_page):
    """新增角色：填写合法名称后保存成功，列表可查到该角色。

    成功后页面只弹 toast 提示（无确认弹窗），以弹窗关闭 + 列表出现新数据为成功信号。
    用例结束会删除新建角色，避免污染环境。
    """
    role_name = _unique_role_name()
    allure.attach(role_name, name="新增角色名", attachment_type=allure.attachment_type.TEXT)

    try:
        row = role_page.add_role(role_name)
        allure.attach(str(row), name="新增后行数据", attachment_type=allure.attachment_type.TEXT)
        assert row.get("角色名称") == role_name, f"新增角色名称不符：{row}"

        assert not role_page.is_dialog_open(), "保存成功后弹窗应自动关闭"
    finally:
        _cleanup(role_page, role_name)


@allure.feature("权限管理-角色管理-编辑")
def test_edit_role(role_page):
    """编辑角色：把角色改名为新名称，列表随之更新。

    编辑前先校验弹窗已正确回显原角色名（验证编辑 open 的数据回填）。
    """
    old_name = _unique_role_name()
    new_name = _unique_role_name(prefix="edit")

    role_page.add_role(old_name)
    try:
        allure.attach(
            f"{old_name} -> {new_name}", name="改名映射", attachment_type=allure.attachment_type.TEXT
        )
        role_page.click_edit(old_name)

        # 编辑弹窗应回显当前角色名称
        current = role_page.get_dialog_input_value()
        assert current == old_name, f"编辑弹窗未回显原角色名，实际：{current!r}"

        # 弹窗已打开，直接改名提交（不再二次点「修改」，避免弹窗遮挡名单）
        role_page.fill_role_name(new_name)
        role_page.submit_dialog()

        row = role_page.wait_row_present(new_name)
        assert row is not None, (
            f"编辑后未查到新角色名 {new_name}，当前列表：{role_page.get_names()}"
        )
        assert row.get("角色名称") == new_name, f"编辑后名称不符：{row}"

        # 旧名称应已查不到（列表内不再存在）
        role_page.search_by_name(old_name)
        assert role_page.wait_empty(), f"改名后仍能查到旧名称 {old_name}"

        role_page.click_reset()
        role_page.search_by_name(new_name)
        assert role_page.wait_row_present(new_name) is not None, "改名后查不到新角色名"
    finally:
        _cleanup(role_page, new_name)


@allure.feature("权限管理-角色管理-删除")
def test_delete_role(role_page):
    """删除角色：新增一条数据后删除，列表不再返回该角色。

    删除走二次确认弹窗；目标通过「角色名称精确匹配」锁定，避免误删。
    """
    role_name = _unique_role_name()
    role_page.add_role(role_name)

    allure.attach(role_name, name="待删除角色", attachment_type=allure.attachment_type.TEXT)
    assert role_page.get_row_by_name(role_name) is not None, f"新增角色 {role_name} 未出现在列表"

    assert role_page.delete_role(role_name), f"删除失败或角色已不存在：{role_name}"
    assert role_page.get_row_by_name(role_name) is None, f"删除后仍能查到角色 {role_name}"


@allure.feature("权限管理-角色管理-删除")
def test_delete_role_cancel(role_page):
    """删除角色：确认框点「取消」后数据不应被删除。

    删除属破坏性操作，取消分支必须验证，避免「点了删除再反悔」仍然丢失数据。
    """
    role_name = _unique_role_name()
    role_page.add_role(role_name)
    allure.attach(role_name, name="取消删除的角色", attachment_type=allure.attachment_type.TEXT)

    try:
        assert role_page.cancel_delete_role(role_name), (
            f"确认框点取消后角色 {role_name} 应仍然存在"
        )

        # 独立复核：重新按名称查询，确认数据仍在
        role_page.search_by_name(role_name)
        assert role_page.wait_row_present(role_name) is not None, "取消删除后角色丢失"
    finally:
        _cleanup(role_page, role_name)
