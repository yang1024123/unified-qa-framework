"""临时探针：已完成行单元格读取对比（用完即删）。"""
import json
import pytest

from page_objects.holter_aging_page import HolterAgingPage


@pytest.mark.order(1)
def test_probe_cells(logged_in_driver):
    page = HolterAgingPage(logged_in_driver)
    page.go("已完成")
    r = logged_in_driver.execute_script("""
        var tr = document.querySelector('.el-table__body-wrapper tbody tr');
        if (!tr) return {no_row: true};
        var tds = Array.from(tr.querySelectorAll('td'));
        return {
            td_count: tds.length,
            td13_text: tds[13] ? tds[13].innerText : 'NO_TD',
            td13_html: tds[13] ? tds[13].innerHTML.slice(0, 120) : '',
            td13_cell_div: tds[13] && tds[13].querySelector('.cell')
                ? tds[13].querySelector('.cell').innerText : 'NO_CELL_DIV',
            inner_split: tr.innerText.split(String.fromCharCode(10))
                .map(function(s){ return s.trim(); }).slice(0, 25),
        };
    """)
    print("[CELL] " + json.dumps(r, ensure_ascii=True), flush=True)
