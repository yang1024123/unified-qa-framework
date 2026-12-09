"""统一页面对象基类。

* 来自 autotest_framework/common/base_page.py 的交互能力：
  find / find_all / click / ensure_on_page（SPA 禁止重复整页重载）/ clear_input
  （Vue 受控组件用 Ctrl+A + Delete）/ type（输入后校验兜底）/ get_text
* 新增过程演示能力：demo_step()——`--headed --slowmo 0.5`（或 --demo）时，
  每次点击/输入先在浏览器里高亮目标元素（红框黄底 1.2s）再操作，控制台同步
  打印 [step] 日志，肉眼可跟随"用户操作"。slowmo=0 时只打印日志、零停顿。
* 新增视觉能力：snapshot() / take_snapshot()，统一走 core.percy_gateway，
  受 --percy 开关与 scope 约束；OFF 时是零成本 no-op。

视觉侧的页面对象（pages/ 下，来自 percy-selenium-demo）仍继承自己的
pages.common.base_page.BasePage（保留长截图 / 内部滚动容器撑开等专用能力），
但它的 percy_snapshot 导入已改指向网关，因此同样受统一开关控制。
"""
from __future__ import annotations

import time
from typing import Any, Callable

from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from core import percy_gateway

# conftest.pytest_configure 会把命令行 --slowmo（--demo 时为 max(slowmo,1)）
# 同步到这里；不经过 pytest 的场景保持 0，只打印日志不停顿不高亮。
ACTIVE_SLOWMO = 0.0

# 演示模式高亮：红框 + 半透明黄底，1.2s 后还原原始 style，不污染页面与快照
_HIGHLIGHT_JS = """
(function(el, ms){
    try{
        var old = el.style.cssText;
        el.style.outline = '3px solid #ff2d2d';
        el.style.outlineOffset = '2px';
        el.style.backgroundColor = 'rgba(255,235,59,0.35)';
        el.style.transition = 'none';
        setTimeout(function(){ el.style.cssText = old; }, ms);
    }catch(e){}
})(arguments[0], arguments[1]);
"""


def _short(value, limit: int = 60) -> str:
    """定位器/文本太长时截断，控制台日志保持一行可读。"""
    text = str(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."


class BasePage:
    """所有功能页面对象的基类。"""

    def __init__(self, driver, timeout: int = 10):
        self.driver = driver
        self.timeout = timeout
        self.wait = WebDriverWait(driver, timeout)

    # ---------- 过程演示（--headed --slowmo / --demo 时肉眼可见） ----------
    def demo_step(self, label: str, element=None, pause: float | None = None):
        """打印步骤日志；演示模式下先高亮元素再停顿。

        - label：步骤说明，如「输入 15029638837」；
        - element：即将操作的元素，slowmo>0 时高亮 1.2s；
        - pause：本次停顿秒数，默认取全局 --slowmo。
        """
        print(f"[step] {label}", flush=True)
        slowmo = ACTIVE_SLOWMO if pause is None else float(pause)
        if slowmo <= 0:
            return
        if element is not None:
            try:
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block:'center'});", element
                )
                self.driver.execute_script(_HIGHLIGHT_JS, element, 1200)
            except Exception as exc:
                print(f"[warn] 高亮失败（继续）: {exc}", flush=True)
        time.sleep(slowmo)

    # ---------- 元素定位 ----------
    def find(self, locator):
        return self.wait.until(EC.presence_of_element_located(locator))

    def find_all(self, locator):
        return self.wait.until(EC.presence_of_all_elements_located(locator))

    def click(self, locator):
        element = self.wait.until(EC.element_to_be_clickable(locator))
        self.demo_step(f"点击 {_short(locator[1])}", element)
        element.click()
        return element

    def ensure_on_page(
        self,
        url: str,
        marker: str | None = None,
        ready: Callable | None = None,
        reset: Callable | None = None,
        fallback_reload: bool = True,
    ) -> bool:
        """确保处于目标页；已在目标页时只做 reset 清场，不整页重载。

        SPA 用 driver.get() 重载会丢掉侧边栏折叠、已展开菜单、tab、滚动位置。
        返回 True 表示本次执行了导航，False 表示复用当前页面。
        """
        marker = marker or url
        current = self.driver.current_url or ""
        if marker and marker in current:
            try:
                if reset:
                    reset()
                if ready:
                    ready()
                return False
            except Exception:
                if not fallback_reload:
                    raise
        self.demo_step(f"打开页面 {url}")
        self.driver.get(url)
        if ready:
            ready()
        return True

    def clear_input(self, element):
        """清空受控输入框：Ctrl+A + Delete，再按需派发 input 事件兜底。"""
        try:
            element.click()
            element.send_keys(Keys.CONTROL, "a")
            element.send_keys(Keys.DELETE)
        except Exception:
            pass
        if element.get_attribute("value"):
            element.clear()
            try:
                self.driver.execute_script(
                    "arguments[0].dispatchEvent(new Event('input', {bubbles: true}));", element
                )
            except Exception:
                pass

    def type(self, locator, text):
        element = self.wait.until(EC.element_to_be_clickable(locator))
        self.demo_step(f"输入 {text!r} -> {_short(locator[1])}", element)
        self.clear_input(element)
        element.send_keys(text)
        if element.get_attribute("value") != text:
            self.driver.execute_script(
                "arguments[0].value = arguments[1];"
                "arguments[0].dispatchEvent(new Event('input', {bubbles: true}));",
                element, text,
            )
        return element

    def get_text(self, locator):
        element = self.find(locator)
        self.demo_step(f"读取文本 -> {_short(locator[1])}")
        return element.text

    # ---------- 可选视觉快照 ----------
    def snapshot(self, name: str, **kwargs: Any):
        """在功能用例的任意步骤插入一次视觉快照；--percy off 时完全 no-op。"""
        return percy_gateway.percy_snapshot(self.driver, name, **kwargs)

    # 兼容老页面对象里可能存在的调用名
    take_snapshot = snapshot
