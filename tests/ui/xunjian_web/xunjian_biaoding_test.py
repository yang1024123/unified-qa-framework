"""巡检系统 (xunjian_web) holter标定/标检记录 功能测试。

菜单：holter标定 -> 标检记录（真机 DOM 探针确认的结构）：
    筛选：请输入产品编号 / 请输入操作人 / 连接时间起 / 连接时间止
    按钮：查 询 / 重 置 / 导 出；表格 13 列，操作列「详情」
    分页：el-pagination（共 90 条 / 20 条/页 / 5 页，带「前往 x 页」跳页）
    详情页：返回 / 导出PDF + 键值对（产品编号/设备编号/串口/软件版本/
            操作人/累计写入次数/连接时间/断开时间/结果保存时刻/...）

测试数据：产品编号 720101260011（含子串 0011）、操作人 周长昂。
全部用例使用 session 级 logged_in_driver，不触发单点互踢；
每条用例开头重新进入标检记录页（重进即清筛选，天然互不污染）。
"""

import time

import pytest

PRODUCT_FILTER = "0011"
TERMINAL_CODE = "720101260011"
OPERATOR = "周长昂"
TABLE_HEADERS = (
    "序号", "产品编号", "设备编号", "检测状态", "操作人", "连接时间",
    "断开时间", "结果状态", "极限开合", "外观", "充电箱", "写入次数", "操作",
)
PAGE_SIZE = 20


# ---------------------------------------------------------------------------
# 辅助动作（真机探针验证过的 JS 实现）
# ---------------------------------------------------------------------------
def _open_biaoding(d):
    """展开 holter标定 菜单并进入标检记录（重进即清筛选）。"""
    d.execute_script(
        "var lis = Array.from(document.querySelectorAll('li.el-sub-menu'));"
        "var target = lis.find(function(e){ return /holter标定/.test(e.textContent); });"
        "if (target && !/is-opened/.test(target.className))"
        "  target.querySelector('.el-sub-menu__title').click();"
        "setTimeout(function(){"
        "  var items = Array.from(document.querySelectorAll('li.el-menu-item'))"
        "    .filter(function(e){ return e.textContent.trim() === '标检记录'; });"
        "  if (items.length) items[items.length - 1].click();"
        "}, 800);"
    )
    time.sleep(3.5)


def _search(d, product="", operator=""):
    """按产品编号/操作人筛选并点击查询。"""
    d.execute_script(
        "var p = document.querySelector(\"input[placeholder='请输入产品编号']\");"
        "var o = document.querySelector(\"input[placeholder='请输入操作人']\");"
        "if (p) { p.value = arguments[0];"
        "  p.dispatchEvent(new Event('input', {bubbles: true})); }"
        "if (o) { o.value = arguments[1];"
        "  o.dispatchEvent(new Event('input', {bubbles: true})); }",
        product, operator,
    )
    time.sleep(1)
    d.execute_script(
        "var btn = Array.from(document.querySelectorAll('button'))"
        ".find(function(b){"
        "  return b.textContent.replace(/\\s/g, '') === '查询'; });"
        "if (btn) btn.click();"
    )
    time.sleep(3)


def _read_rows(d) -> list:
    """读取表格行（压缩空白后的每行文本）。"""
    return d.execute_script(
        "return Array.from(document.querySelectorAll('.el-table__body tr'))"
        ".map(function(t){"
        "  return t.innerText.replace(/\\s+/g, ' ').trim().slice(0, 80); });"
    )


def _column_index(d, header: str) -> int:
    """按表头文本定位列的 DOM 索引。

    勾选框列占 index 0，DOM 列索引与视觉列序差一位（真机踩坑：cells[11]
    读到的是「充电箱」的 "-"，「写入次数」实际在 cells[12]），必须按表头
    动态对齐，不能写死索引。
    """
    return d.execute_script(
        "var headers = Array.from("
        "document.querySelectorAll('.el-table__header th'))"
        ".map(function(t){ return t.innerText.trim(); });"
        "return headers.indexOf(arguments[0]);",
        header,
    )


def _read_column(d, header: str) -> list:
    """按表头文本读取整列的原始值列表。"""
    idx = _column_index(d, header)
    assert idx >= 0, f"表头中找不到列「{header}」"
    return d.execute_script(
        "var idx = arguments[0];"
        "return Array.from(document.querySelectorAll('.el-table__body tr'))"
        ".map(function(t){"
        "  var cells = t.querySelectorAll('td');"
        "  return cells.length > idx ? cells[idx].innerText.trim() : '?'; });",
        idx,
    )


def _read_write_counts(d) -> list:
    """读取「写入次数」列的原始值列表（按表头动态对齐）。"""
    return _read_column(d, "写入次数")


def _active_page(d):
    """当前页码（兼容 Element UI 的 active / Element Plus 的 is-active）。"""
    return d.execute_script(
        "var p = document.querySelector('.el-pagination');"
        "var act = p ? p.querySelector('.el-pager li.number.is-active,"
        ".el-pager li.number.active') : null;"
        "return act ? act.textContent.trim() : '?';"
    )


def _goto_page(d, page: int):
    """通过「前往 x 页」跳页输入跳转到指定页。"""
    inp = d.execute_script(
        "var p = document.querySelector('.el-pagination');"
        "return p ? p.querySelector('.el-pagination__jump input') : null;"
    )
    assert inp, "分页器无「前往 x 页」跳页输入"
    # Vue 受控输入：clear() 只清 DOM 会残留旧值（真机踩坑：输入 3 变 33
    # 越界被修正到最后一页）——用 Ctrl+A 全选覆盖 + 回读校验
    from selenium.webdriver.common.keys import Keys
    inp.click()
    inp.send_keys(Keys.CONTROL, "a")
    # 全选状态下直接输入替换（DELETE 会触发 Vue 回填当前页码，
    # 真机踩坑：回填"1"+输入"1" => "11"）
    inp.send_keys(str(page))
    val = inp.get_attribute("value")
    assert val == str(page), f"跳页输入未生效（残留旧值）: {val!r}"
    inp.send_keys(Keys.ENTER)
    time.sleep(3)


def _first_row_serial(d) -> str:
    """当前页第一行的序号列文本（el-table 有 fixed 列副本，td 直查会拿到
    隐藏副本的空文本——统一走行文本解析）。"""
    rows = _read_rows(d)
    if not rows:
        return ""
    parts = [s for s in rows[0].split(" ") if s]
    return parts[0] if parts else ""


def _click_reset(d):
    d.execute_script(
        "var btn = Array.from(document.querySelectorAll('button'))"
        ".find(function(b){"
        "  return b.textContent.replace(/\\s/g, '') === '重置'; });"
        "if (btn) btn.click();"
    )
    time.sleep(3)


# ---------------------------------------------------------------------------
# 页面结构
# ---------------------------------------------------------------------------
@pytest.mark.xunjian_web
def test_biaoding_page_ready(logged_in_driver):
    """标检记录页面结构断言：筛选条件/操作按钮/表格列/分页器齐全且有数据。"""
    _open_biaoding(logged_in_driver)
    info = logged_in_driver.execute_script("""
        return {
            inputs: Array.from(document.querySelectorAll('input'))
                .filter(function(i){ return i.getBoundingClientRect().width > 0; })
                .map(function(i){ return i.placeholder; }).filter(Boolean),
            buttons: Array.from(document.querySelectorAll('button'))
                .filter(function(b){ return b.getBoundingClientRect().width > 0; })
                .map(function(b){ return b.textContent.replace(/\\s/g, ''); }),
            headers: Array.from(document.querySelectorAll('.el-table__header th'))
                .map(function(t){ return t.textContent.trim(); }).filter(Boolean),
            rows: document.querySelectorAll('.el-table__body tr').length,
            pagination: !!document.querySelector('.el-pagination'),
        };
    """)
    for ph in ("请输入产品编号", "请输入操作人", "连接时间起", "连接时间止"):
        assert ph in info["inputs"], f"缺少筛选条件「{ph}」: {info['inputs']!r}"
    for btn in ("查询", "重置", "导出"):
        assert btn in info["buttons"], f"缺少按钮「{btn}」: {info['buttons']!r}"
    for h in TABLE_HEADERS:
        assert h in info["headers"], f"表格缺少列「{h}」: {info['headers']!r}"
    assert info["rows"] > 0, "标检记录表格无数据"
    assert info["pagination"], "缺少分页器"
    print(f"[debug] test_biaoding_page_ready: 结构断言通过，{info['rows']} 行数据",
          flush=True)


# ---------------------------------------------------------------------------
# 筛选：单条件
# ---------------------------------------------------------------------------
@pytest.mark.xunjian_web
def test_biaoding_filter_by_product(logged_in_driver):
    """按产品编号筛选 0011：列表所有行的设备编号均为 720101260011。"""
    _open_biaoding(logged_in_driver)
    _search(logged_in_driver, product=PRODUCT_FILTER)

    rows = _read_rows(logged_in_driver)
    assert rows, "筛选 0011 后列表为空（预期存在该设备的标检记录）"
    bad = [r for r in rows if TERMINAL_CODE not in r]
    assert not bad, f"筛选结果混入其他设备: {bad!r}"
    kept = logged_in_driver.execute_script(
        "var e = document.querySelector(\"input[placeholder='请输入产品编号']\");"
        "return e ? e.value : '';"
    )
    assert kept == PRODUCT_FILTER, f"搜索框值应保持 {PRODUCT_FILTER!r}: {kept!r}"
    print(f"[debug] test_biaoding_filter_by_product: {len(rows)} 行均为 "
          f"{TERMINAL_CODE}", flush=True)


@pytest.mark.xunjian_web
def test_biaoding_filter_by_operator(logged_in_driver):
    """按操作人筛选「周长昂」：列表所有行的操作人列均为该操作人。"""
    _open_biaoding(logged_in_driver)
    _search(logged_in_driver, operator=OPERATOR)

    rows = _read_rows(logged_in_driver)
    assert rows, f"筛选操作人 {OPERATOR!r} 后列表为空"
    operators = _read_column(logged_in_driver, "操作人")
    bad = [o for o in operators if OPERATOR not in o]
    assert not bad, f"筛选结果混入其他操作人: {bad!r}"
    print(f"[debug] test_biaoding_filter_by_operator: {len(rows)} 行操作人均为 "
          f"{OPERATOR!r}", flush=True)


@pytest.mark.xunjian_web
def test_biaoding_filter_by_connect_time(logged_in_driver):
    """按连接时间范围筛选：列表行的连接时间均落在起止范围内。"""
    _open_biaoding(logged_in_driver)
    start, end = "2026-12-01 00:00:00", "2026-12-09 23:59:59"
    # el-date-editor 输入框 readonly=False，真实键入 + Enter 确认
    for ph, val in (("连接时间起", start), ("连接时间止", end)):
        inp = logged_in_driver.execute_script(
            "return document.querySelector("
            "\"input[placeholder='" + ph + "']\");"
        )
        assert inp, f"未找到时间筛选输入「{ph}」"
        inp.click()
        time.sleep(0.5)
        inp.clear()
        inp.send_keys(val)
        inp.send_keys(u"\ue007")        # Keys.ENTER 确认
        time.sleep(1)
    _search(logged_in_driver)           # 仅点查询（不带文本条件）

    rows = _read_rows(logged_in_driver)
    assert rows, "时间范围筛选后列表为空（范围内应有记录）"
    # 连接时间是第 7 列（index 6），格式 YYYY-MM-DD HH:MM:SS
    conns = _read_column(logged_in_driver, "连接时间")
    for c in conns:
        if c in ("-", "?", ""):
            continue
        assert c >= start[:10], f"连接时间早于筛选起点: {c!r}"
        assert c[:10] <= end[:10], f"连接时间晚于筛选终点: {c!r}"
    print(f"[debug] test_biaoding_filter_by_connect_time: {len(rows)} 行时间均在"
          f"[{start[:10]}, {end[:10]}] 内", flush=True)
    _click_reset(logged_in_driver)      # 恢复


# ---------------------------------------------------------------------------
# 组合查询 / 重置
# ---------------------------------------------------------------------------
@pytest.mark.xunjian_web
def test_biaoding_combined_search(logged_in_driver):
    """组合查询：产品编号 0011 + 操作人 周长昂，两条件同时满足。"""
    _open_biaoding(logged_in_driver)
    _search(logged_in_driver, product=PRODUCT_FILTER, operator=OPERATOR)

    rows = _read_rows(logged_in_driver)
    assert rows, "组合查询后列表为空"
    bad_product = [r for r in rows if TERMINAL_CODE not in r]
    assert not bad_product, f"组合查询混入其他设备: {bad_product!r}"
    operators = _read_column(logged_in_driver, "操作人")
    bad_op = [o for o in operators if OPERATOR not in o]
    assert not bad_op, f"组合查询混入其他操作人: {bad_op!r}"
    print(f"[debug] test_biaoding_combined_search: {len(rows)} 行同时满足"
          f"设备 {TERMINAL_CODE} + 操作人 {OPERATOR}", flush=True)


@pytest.mark.xunjian_web
def test_biaoding_no_match_reset(logged_in_driver):
    """筛选不存在的编号 -> 空态；点「重置」-> 列表恢复且搜索框清空。"""
    _open_biaoding(logged_in_driver)
    _search(logged_in_driver, product="ZZZNOCALIB999")

    rows = _read_rows(logged_in_driver)
    assert not rows, f"筛选不存在编号后列表应为空态: {rows[:3]!r}"
    print("[debug] test_biaoding_no_match_reset: 空态确认", flush=True)

    _click_reset(logged_in_driver)
    rows = _read_rows(logged_in_driver)
    assert rows, "点击重置后列表未恢复数据"
    kept = logged_in_driver.execute_script(
        "var e = document.querySelector(\"input[placeholder='请输入产品编号']\");"
        "return e ? e.value : '';"
    )
    assert kept == "", f"重置后搜索框应清空: {kept!r}"
    print("[debug] test_biaoding_no_match_reset: 重置恢复确认", flush=True)


@pytest.mark.xunjian_web
def test_biaoding_reset_multi_fields(logged_in_driver):
    """多条件输入（产品+操作人）后点「重置」：两个输入框全部清空。"""
    _open_biaoding(logged_in_driver)
    _search(logged_in_driver, product=PRODUCT_FILTER, operator=OPERATOR)

    _click_reset(logged_in_driver)
    vals = logged_in_driver.execute_script(
        "var p = document.querySelector(\"input[placeholder='请输入产品编号']\");"
        "var o = document.querySelector(\"input[placeholder='请输入操作人']\");"
        "return {product: p ? p.value : null, operator: o ? o.value : null};"
    )
    assert vals["product"] == "", f"重置后产品编号未清空: {vals!r}"
    assert vals["operator"] == "", f"重置后操作人未清空: {vals!r}"
    rows = _read_rows(logged_in_driver)
    assert rows, "重置后列表未恢复数据"
    print(f"[debug] test_biaoding_reset_multi_fields: 多条件重置确认，"
          f"恢复 {len(rows)} 行", flush=True)


# ---------------------------------------------------------------------------
# 分页与跳页
# ---------------------------------------------------------------------------
@pytest.mark.xunjian_web
def test_biaoding_pagination_next(logged_in_driver):
    """分页：点「下一页」后行内容变化（第 1 页序号 1 -> 第 2 页序号 21）。"""
    _open_biaoding(logged_in_driver)
    serial_before = _first_row_serial(logged_in_driver)
    assert serial_before == "1", f"起始应为第 1 页（首行序号 1）: {serial_before!r}"

    logged_in_driver.execute_script(
        "var n = document.querySelector('.el-pagination .btn-next');"
        "if (n) n.click();"
    )
    time.sleep(3)
    serial_after = _first_row_serial(logged_in_driver)
    assert serial_after == str(PAGE_SIZE + 1), (
        f"下一页后首行序号应为 {PAGE_SIZE + 1}: {serial_after!r}"
    )
    page = _active_page(logged_in_driver)
    assert page == "2", f"当前页码应为 2: {page!r}"
    print(f"[debug] test_biaoding_pagination_next: 第 2 页首行序号 "
          f"{serial_after}", flush=True)
    _goto_page(logged_in_driver, 1)     # 恢复第 1 页


@pytest.mark.xunjian_web
def test_biaoding_pagination_jump(logged_in_driver):
    """页码跳转：「前往 3 页」后首行序号 41，页码高亮 3。"""
    _open_biaoding(logged_in_driver)
    _goto_page(logged_in_driver, 3)

    page = _active_page(logged_in_driver)
    assert page == "3", f"跳页后页码高亮应为 3: {page!r}"
    # 数据量动态增长，首行序号按「(页码-1)*每页条数 + 1」相对推算
    serial = _first_row_serial(logged_in_driver)
    expected = (int(page) - 1) * PAGE_SIZE + 1
    assert serial == str(expected), (
        f"第 {page} 页首行序号应为 {expected}: {serial!r}"
    )
    print(f"[debug] test_biaoding_pagination_jump: 第 3 页首行序号 {serial}",
          flush=True)
    _goto_page(logged_in_driver, 1)     # 恢复第 1 页


# ---------------------------------------------------------------------------
# 详情（写入次数 > 0 的记录）
# ---------------------------------------------------------------------------
@pytest.mark.xunjian_web
def test_biaoding_detail_nonzero_writes(logged_in_driver):
    """详情查看（写入次数 > 0 的记录）：翻页找到该记录，详情累计写入次数一致。

    当前批次数据写入次数列多为「-」/ 0——全表遍历仍无 >0 记录时 skip
    带原因（等待产生写入数据后自动转真实执行）。
    """
    _open_biaoding(logged_in_driver)

    target = None                        # (页码, 行内设备编号, 写入次数)
    total_pages = 5                      # 共 90 条 / 20 条/页 = 5 页
    for pg in range(1, total_pages + 1):
        if pg > 1:
            _goto_page(logged_in_driver, pg)
        counts = _read_write_counts(logged_in_driver)
        for idx, v in enumerate(counts):
            if v not in ("-", "", "?", "0") and v.isdigit() and int(v) > 0:
                dev_idx = _column_index(logged_in_driver, "设备编号")
                row_dev = logged_in_driver.execute_script(
                    "var t = document.querySelectorAll('.el-table__body tr')"
                    f"[{idx}];"
                    "var c = t ? t.querySelectorAll('td') : [];"
                    "return c.length > arguments[0] ?"
                    "  c[arguments[0]].innerText.trim() : '';",
                    dev_idx,
                )
                target = (pg, idx, row_dev, v)
                break
        if target:
            break
    if not target:
        pytest.skip("全部 5 页均无「写入次数 > 0」的标检记录"
                    "（等待老化流程产生写入数据后自动转真实执行）")
    pg, row_idx, row_dev, writes = target
    print(f"[debug] 找到写入次数 {writes} 的记录：第 {pg} 页 设备 {row_dev}",
          flush=True)

    # 点目标行的「详情」（按行索引定位，不是页面第一个详情）
    clicked = logged_in_driver.execute_script(
        "var idx = arguments[0];"
        "var rows = document.querySelectorAll("
        "'.el-table__body-wrapper tbody tr');"
        "var row = rows[idx];"
        "if (!row) return false;"
        "var link = Array.from(row.querySelectorAll('a, button, span'))"
        ".find(function(e){ return e.textContent.trim() === '详情'; });"
        "if (!link) return false;"
        "link.click(); return true;",
        row_idx,
    )
    assert clicked, f"第 {pg} 页第 {row_idx} 行未找到「详情」按钮"
    time.sleep(3)
    body = logged_in_driver.execute_script(
        "var parts = document.body.innerText.split(String.fromCharCode(10));"
        "return parts.filter(function(s){ return s.trim(); }).join(' | ');"
    )
    for keyword in ("返回", "导出PDF", "产品编号", "操作人", "累计写入次数"):
        assert keyword in body, f"详情页缺少「{keyword}」: {body[:150]!r}"
    # 详情页「累计写入次数」与列表值一致
    import re as _re
    m = _re.search(r"累计写入次数\s*(\d+)", body.replace(" | ", "\n"))
    assert m, f"详情页未读到累计写入次数: {body[:200]!r}"
    assert int(m.group(1)) == int(writes), (
        f"详情累计写入次数 {m.group(1)} 与列表值 {writes} 不一致"
    )
    print(f"[debug] test_biaoding_detail_nonzero_writes: 详情累计写入次数 "
          f"{m.group(1)} 与列表一致", flush=True)

    # 返回列表
    logged_in_driver.back()
    for _ in range(6):
        if "标检记录" in logged_in_driver.execute_script(
                "return document.body.innerText;"):
            break
        time.sleep(1)
        logged_in_driver.back()
    print("[debug] test_biaoding_detail_nonzero_writes: 已返回列表页", flush=True)
