"""页面对象基类：封装通用 Selenium 操作与 Percy 快照。

抽取自 percy_app_main.py，专门适配本项目遇到的几个坑：
- headless + Vant 下真实输入框被 Selenium 误报为不可见(displayed=False)，
  因此定位只要求 is_enabled()，填写/点击统一走 JS 兜底；
- 登录表单可能包在 <iframe> 中，locate 自动回退搜索 iframe；
- 移动(App)模式下 Percy 的 widths 会清掉 Chrome 设备模拟，故移动模式不传 widths，
  交给 .percy.yml(430) + mobileEmulation 控制。
"""

import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
# 整合后统一走可选快照网关：--percy off 时为 no-op，不依赖 percy SDK / agent / token
from core.percy_gateway import percy_snapshot

# 桌面模式默认渲染宽度（移动模式不传 widths，依赖 .percy.yml 的 430 + mobileEmulation）
DESKTOP_WIDTHS = [1440]

# iPhone 14 Pro 设备模拟参数
IPHONE_14_PRO_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
    "Mobile/15E148 Safari/604.1"
)

# 全局隐藏 vConsole 调试浮层（与 .percy.yml 的 percyCSS 等效，二选一保留）
HIDE_CONSOLE_CSS = (
    "#__vconsole, .vc-switch, .vconsole, .vc-mask, .vc-panel { display: none !important; }"
)

# 演示模式（--slowmo）下给即将操作的元素加的高亮样式：红框 + 半透明黄底，
# 1.2s 后自动还原原始 style，不污染页面、也不影响随后提交的 Percy 快照。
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


class BasePage:
    # ---- 可按项目覆盖的类属性（多项目时每个项目的页面对象子类自行定义）----
    # 桌面模式渲染宽度；移动模式不传 widths（会清掉设备模拟，交给 .percy.yml 的 430）
    desktop_widths = DESKTOP_WIDTHS
    # 截图时注入的 CSS（默认隐藏 vConsole 调试浮层）
    percy_css = HIDE_CONSOLE_CSS

    # 演示模式：每步操作前的停顿秒数（0 = 关闭）。由页面对象构造参数传入，
    # 配合 --no-headless 就能肉眼看清 Selenium 每一步点了什么、填了什么。
    slowmo = 0.0

    def __init__(self, driver, mobile=False, slowmo: float = 0.0):
        self.driver = driver
        self.mobile = mobile
        self.slowmo = float(slowmo or 0.0)
        # Percy 渲染宽度覆盖：None 时沿用类属性 desktop_widths；
        # full_window 模式下由 conftest / build_menu_page 设为 [屏幕宽度]，
        # 使云端渲染宽度 == 捕获窗口宽度，消除按钮错位。
        self.render_widths = None

    # ---------- 演示模式（肉眼观察操作过程）----------
    def demo_step(self, label, element=None, pause: float = 0.0):
        """打印步骤日志；演示模式下高亮元素并停顿，方便肉眼跟随。

        - label：步骤说明（如「填写账号」），无论是否开启演示都会打印；
        - element：即将操作的元素，开启演示时会被红框+黄底高亮 1.2s；
        - pause：额外停顿秒数，默认取 self.slowmo。
        """
        print(f"[step] {label}", flush=True)
        if not self.slowmo and not pause:
            return
        if element is not None:
            try:
                self.driver.execute_script(_HIGHLIGHT_JS, element, 1200)
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block:'center', behavior:'smooth'});",
                    element,
                )
            except Exception as e:
                print(f"[warn] demo_step 高亮失败（继续）: {e}", flush=True)
        time.sleep(pause or self.slowmo)

    # ---------- 元素定位 ----------
    def _first_interactable(self, context, xpaths, timeout=10):
        """返回第一个「存在且 enabled」的元素。
        不硬性要求 is_displayed()，绕开 headless+Vant 的误报。"""
        for xpath in xpaths:
            try:
                els = context.find_elements(By.XPATH, xpath)
            except Exception:
                continue
            for el in els:
                try:
                    WebDriverWait(context, timeout).until(lambda d: el.is_enabled())
                    return el
                except Exception:
                    continue
        return None

    def locate_elements(self, xpaths_groups):
        """xpaths_groups: {role: [xpath,...]} -> {role: el} 或 (None, None)。
        先在顶层文档找，找不到再逐个 iframe 回退。返回 (elements, frame)。"""

        def try_in(context):
            result = {}
            for role, xpaths in xpaths_groups.items():
                el = self._first_interactable(context, xpaths)
                if el is None:
                    return None
                result[role] = el
            return result

        res = try_in(self.driver)
        if res:
            return res, None

        try:
            frames = self.driver.find_elements(By.TAG_NAME, "iframe")
        except Exception:
            frames = []
        for frame in frames:
            try:
                self.driver.switch_to.frame(frame)
                res = try_in(self.driver)
                if res:
                    return res, frame
            except Exception:
                pass
            finally:
                self.driver.switch_to.default_content()
        return None, None

    def find_element_robust(self, xpaths, timeout=10):
        """查找「存在且 enabled」的元素，找不到时回退搜索 iframe。
        返回 (el, frame)；el 为 None 表示主文档与各 iframe 都没匹配到。
        适用于非 input 类的普通元素（如底部 tab、按钮容器）。"""
        el = self._first_interactable(self.driver, xpaths, timeout)
        if el is not None:
            return el, None
        try:
            frames = self.driver.find_elements(By.TAG_NAME, "iframe")
        except Exception:
            frames = []
        for frame in frames:
            try:
                self.driver.switch_to.frame(frame)
                el = self._first_interactable(self.driver, xpaths, timeout)
                if el is not None:
                    return el, frame
            except Exception:
                pass
            finally:
                self.driver.switch_to.default_content()
        return None, None

    def diagnose(self):
        """找不到元素时打印诊断信息（主文档 + 各 iframe 的所有 input）。"""
        lines = []

        def dump(ctx, where):
            try:
                inputs = ctx.find_elements(By.TAG_NAME, "input")
            except Exception as e:
                lines.append(f"[{where}] 读取 input 失败: {e}")
                return
            lines.append(f"[{where}] 共 {len(inputs)} 个 <input>:")
            for i, el in enumerate(inputs):
                try:
                    lines.append(
                        f"  #{i} name={el.get_attribute('name')!r} "
                        f"type={el.get_attribute('type')!r} "
                        f"displayed={el.is_displayed()} enabled={el.is_enabled()} "
                        f"placeholder={el.get_attribute('placeholder')!r}"
                    )
                except Exception as e:
                    lines.append(f"  #{i} 读取失败: {e}")

        dump(self.driver, "主文档")
        try:
            frames = self.driver.find_elements(By.TAG_NAME, "iframe")
            lines.append(f"[主文档] 共 {len(frames)} 个 iframe")
            for idx, f in enumerate(frames):
                try:
                    self.driver.switch_to.frame(f)
                    dump(self.driver, f"iframe#{idx}")
                except Exception as e:
                    lines.append(f"[iframe#{idx}] 切换失败: {e}")
                finally:
                    self.driver.switch_to.default_content()
        except Exception:
            pass
        return "\n".join(lines)

    # ---------- 填写与点击 ----------
    def set_value_js(self, el, value):
        """通过 JS 写入值并触发 Vue/Vant 的 input/change 事件。"""
        self.driver.execute_script(
            "arguments[0].value = arguments[1]; "
            "arguments[0].dispatchEvent(new Event('input', {bubbles:true})); "
            "arguments[0].dispatchEvent(new Event('change', {bubbles:true}));",
            el, value,
        )

    def fill_input(self, el, value, label=""):
        self.demo_step(f"填写{label or '输入框'} -> {value!r}", el)
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
        if el.get_attribute("readonly"):
            self.driver.execute_script("arguments[0].removeAttribute('readonly');", el)
        try:
            el.click()
            el.send_keys(Keys.CONTROL + "a")
            el.send_keys(Keys.DELETE)
            el.send_keys(value)
        except Exception:
            self.set_value_js(el, value)
        try:
            if el.get_attribute("value") != value:
                self.set_value_js(el, value)
        except Exception:
            pass

    def click_el(self, el, label=""):
        self.demo_step(f"点击{label or '元素'}", el)
        try:
            el.click()
        except Exception:
            self.driver.execute_script("arguments[0].click();", el)

    def apply_mobile_emulation(self):
        """通过 CDP 重新应用 iPhone 14 Pro 设备模拟（登录后若发生整页跳转，
        设备模拟可能被重置，这里兜底恢复 App 模式）。"""
        self.driver.execute_cdp_cmd(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": 430,
                "height": 932,
                "deviceScaleFactor": 3.0,
                "mobile": True,
                "touch": True,
            },
        )
        self.driver.execute_cdp_cmd(
            "Emulation.setUserAgentOverride",
            {"userAgent": IPHONE_14_PRO_UA},
        )

    # ---------- Percy 快照 ----------
    def scroll_through_page(self, step=300, pause=0.4, max_iter=200):
        """截图前先整窗滚到底再回顶，触发整窗级懒加载（图片/列表分段加载），
        确保 percy 截长屏(full_page)时视口外的内容也已被加载、能拍到。
        自适应：一直滚到「scrollY + 视口高度 >= 文档高度」或达 max_iter 为止，
        并在每步手动派发 scroll 事件兜底（部分框架只监听 scroll 事件而非 scrollTop）。
        失败时仅打印告警，不中断后续截图。"""
        print(f"[debug] 进入 scroll_through_page()", flush=True)
        try:
            for _ in range(max_iter):
                h = self.driver.execute_script(
                    "return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);"
                )
                vh = self.driver.execute_script("return window.innerHeight;")
                y = self.driver.execute_script("return window.scrollY || window.pageYOffset || 0;")
                if y + vh >= h - 2:
                    break
                nxt = min(y + step, h)
                self.driver.execute_script(f"window.scrollTo(0, {nxt});")
                self.driver.execute_script("window.dispatchEvent(new Event('scroll', {bubbles:true}));")
                time.sleep(pause)
            # 回到顶部，让长屏从首屏开始拼接
            self.driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(0.6)
            final_h = self.driver.execute_script(
                "return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);"
            )
            print(f"[debug] scroll_through_page: 最终 document 高度={final_h}px", flush=True)
        except Exception as e:
            print(f"[warn] scroll_through_page 失败(继续拍快照): {e}")

    # ---------- 内部滚动容器长屏处理 ----------
    def scroll_through_container(self, xpath, step=150, pause=0.4, max_iter=300):
        """在指定的内部滚动容器内滚到底再回顶，触发容器内懒加载
        （图片/列表分段加载），避免长屏下半截空白。

        关键点：Vant 个人中心这类页面的懒加载通常监听「内层容器」的 scroll 事件。
        必须在撑开容器前把内层滚到底（让全部内容加载出来）；撑开后 overflow 变 visible、
        内层不再滚动，懒加载就再没机会触发。故这里自适应滚到底：
        循环到「scrollTop + clientHeight >= scrollHeight」或达 max_iter，并手动派发
        scroll 事件兜底；scrollHeight 持续增长（无限加载）时靠 max_iter 收口。
        失败时仅打印告警，不中断后续截图。"""
        print(f"[debug] 进入 scroll_through_container({xpath!r})", flush=True)
        try:
            el, _ = self.find_element_robust([xpath])
            if el is None:
                print(f"[warn] scroll_through_container: 未找到容器 {xpath!r}，跳过", flush=True)
                return
            for _ in range(max_iter):
                sh = self.driver.execute_script("return arguments[0].scrollHeight;", el)
                ch = self.driver.execute_script("return arguments[0].clientHeight;", el)
                cur = self.driver.execute_script("return arguments[0].scrollTop;", el)
                if cur + ch >= sh - 2:
                    break
                nxt = min(cur + step, sh)
                self.driver.execute_script("arguments[0].scrollTop = arguments[1];", el, nxt)
                self.driver.execute_script(
                    "arguments[0].dispatchEvent(new Event('scroll', {bubbles:true}));", el
                )
                time.sleep(pause)
            self.driver.execute_script("arguments[0].scrollTop = 0;", el)
            time.sleep(0.6)
        except Exception as e:
            print(f"[warn] scroll_through_container({xpath!r}) 失败(继续拍快照): {e}")

    def expand_scroll_container(self, xpath, timeout=10):
        """把内部滚动容器（及其所有会裁剪内容的祖先节点）一并撑开，让全部内容进入
        document 流，从而让 Percy 的整页截图能截到全长。

        核心难点：移动端 App 壳通常多层嵌套 —— 内容锁在 .user-content 这种固定高度、
        overflow:auto 的容器里，外层还可能套着 height:100vh / overflow:hidden 的页面壳。
        只撑开 .user-content 还不够：父级照样把它裁剪掉，document 高度不变，Percy 整页
        仍只截到一屏。

        所以这里分三步：
        1) 找到目标容器，设 height:auto / max-height:none / overflow:visible；
        2) 沿 DOM 向上遍历所有祖先，凡是 overflow 不为 visible 或带固定高度/最大高度的，
           一律改为 overflow:visible + height:auto + max-height:none（连带 html/body），
           让内容真正流入 document；
        3) 触发 reflow、滚回顶部并等待布局稳定，打印 document 高度变化供核对。
        失败时仅打印告警，不中断后续截图。"""
        print(f"[debug] 进入 expand_scroll_container({xpath!r})", flush=True)
        try:
            el, _ = self.find_element_robust([xpath], timeout)
            if el is None:
                print(f"[warn] expand_scroll_container: 未找到容器 {xpath!r}，跳过", flush=True)
                return False

            # 0) 先诊断容器本身有多少内容
            diag = self.driver.execute_script(
                """
                return {
                    scrollHeight: arguments[0].scrollHeight,
                    clientHeight: arguments[0].clientHeight,
                    childCount: arguments[0].childElementCount,
                    textLen: arguments[0].textContent.length
                };
                """,
                el,
            )
            print(f"[debug] expand_scroll_container: 容器诊断={diag}", flush=True)

            # 1) 撑开目标容器本身
            self.driver.execute_script(
                "arguments[0].style.height='auto';"
                "arguments[0].style.maxHeight='none';"
                "arguments[0].style.overflow='visible';"
                "arguments[0].style.overflowY='visible';"
                "arguments[0].style.position='static';",
                el,
            )

            # 2) 向上遍历祖先，解除所有裁剪 / 固定高度（含 html/body）
            self.driver.execute_script(
                """
                (function(){
                  var el = arguments[0];
                  function relax(node){
                    if(!node || node.nodeType !== 1) return;
                    var s = node.style;
                    var cs = window.getComputedStyle(node);
                    var need = (cs.overflow && cs.overflow !== 'visible')
                            || (cs.overflowY && cs.overflowY !== 'visible')
                            || (cs.height && cs.height !== 'auto')
                            || (cs.maxHeight && cs.maxHeight !== 'none');
                    if(need){
                      s.height='auto';
                      s.maxHeight='none';
                      s.overflow='visible';
                      s.overflowY='visible';
                    }
                  }
                  var p = el.parentElement;
                  while(p && p !== document.body && p !== document.documentElement){
                    relax(p);
                    p = p.parentElement;
                  }
                  document.documentElement.style.height='auto';
                  document.documentElement.style.overflow='visible';
                  document.documentElement.style.overflowY='visible';
                  document.body.style.height='auto';
                  document.body.style.overflow='visible';
                  document.body.style.overflowY='visible';
                  void document.body.offsetHeight;  // 触发 reflow
                })(arguments[0]);
                """,
                el,
            )

            # 3) 等待布局稳定，并报告 document 高度（> 视口 1.05 倍即视为已撑开长屏）
            time.sleep(0.8)
            doc_h = self.driver.execute_script(
                "return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);"
            )
            win_h = self.driver.execute_script("return window.innerHeight;")
            long_ok = "是" if doc_h > win_h * 1.05 else "否(疑似外层仍被裁剪)"
            print(f"[debug] expand_scroll_container: document 高度={doc_h}px, "
                  f"视口={win_h}px, 长屏已撑开={long_ok}", flush=True)
            self.driver.execute_script("window.scrollTo(0,0);")
            time.sleep(0.3)
            return True
        except Exception as e:
            print(f"[warn] expand_scroll_container({xpath!r}) 失败(继续拍快照): {e}")
            return False

    def take_snapshot(self, name, full_page=False):
        """封装 percy_snapshot。
        注意：Percy 默认即「整页截图」，不接受 full_page 参数（透传会被 CLI 报
        unknown property 并忽略）。真正的长屏靠调用方先 expand_scroll_container()
        把内部滚动容器撑开、让全部内容进入 document 流。故这里不再透传 full_page。
        移动模式不传 widths（避免清掉设备模拟）；桌面模式按 self.desktop_widths 渲染
        （各项目可在自己的页面对象子类里覆盖 desktop_widths / percy_css）。"""
        kwargs = {"percy_css": self.percy_css}
        if not self.mobile:
            # full_window 时 render_widths 被设为 [屏幕宽度]，否则回退 desktop_widths
            kwargs["widths"] = self.render_widths or self.desktop_widths
        print(f"[debug] take_snapshot: calling percy_snapshot('{name}', mobile={self.mobile}, kwargs={kwargs})", flush=True)
        # 演示模式下在提交快照前停一下，肉眼确认即将拍的正是这一屏
        self.demo_step(f"提交快照 -> {name}")
        percy_snapshot(self.driver, name, **kwargs)
        print(f"[debug] take_snapshot: percy_snapshot('{name}') returned", flush=True)

    def _hide_fixed_bottom_bars(self):
        """临时隐藏页面底部导航栏（如 tab-bar / van-tabbar），避免长截图时遮挡内容。
        返回隐藏的元素总个数，并打印诊断信息（每个 frame 上下文的 url、.tab-bar 是否找到、
        它的 position/top/bottom、fixed 元素计数、iframe 数量），定位『已隐藏 0 个』的原因。

        关键坑：App 常整体位于与主文档不同的 <iframe> 中（甚至可能嵌套多层），单纯在
        主文档 querySelector('.tab-bar') 会得到 0。这里递归进入每一层 iframe，在各自的
        document 上下文里隐藏，并把备份存到该 frame 的 window.__percy_fixed_backup。"""
        try:
            import json
            total = 0
            diag = []

            def walk(context_label):
                nonlocal total
                info = self._hide_in_document(self.driver)
                # info 是 JSON 字符串，解析出 count 用于累计
                try:
                    d = json.loads(info) if info and info != "none" else {}
                except Exception:
                    d = {}
                c = d.get("count", 0)
                total += c
                url = d.get("url", "?")
                diag.append(f"{context_label}[url={url[:60]}]:hide={c},{info}")
                # 递归进入当前上下文内的嵌套 iframe
                try:
                    subs = self.driver.find_elements(By.TAG_NAME, "iframe")
                except Exception:
                    subs = []
                for j, sf in enumerate(subs):
                    try:
                        self.driver.switch_to.frame(sf)
                        walk(f"{context_label}>iframe[{j}]")
                    except Exception as e:
                        diag.append(f"{context_label}>iframe[{j}]_err={e}")
                    finally:
                        self.driver.switch_to.parent_frame()

            walk("main")
            print(f"[debug] _hide_fixed_bottom_bars: {' | '.join(diag)}", flush=True)
            return total
        except Exception as e:
            print(f"[warn] _hide_fixed_bottom_bars 失败: {e}", flush=True)
            return 0

    def _hide_in_document(self, driver):
        """在指定 document 上下文内隐藏底部栏。返回 JSON 字符串诊断信息
        （含 count / tabbar 是否存在 / 定位 / fixed 计数 / iframe 数 / url）。"""
        try:
            return driver.execute_script(
                """
                return (function(){
                    if(!window.__percy_fixed_backup) window.__percy_fixed_backup = [];
                    var backup = window.__percy_fixed_backup;
                    var vh = window.innerHeight;
                    var out = {count: 0, tabbar: false, tabbarPos: null,
                               fixed: 0, iframes: document.querySelectorAll('iframe').length,
                               url: location.href};
                    // 诊断：.tab-bar 是否存在及其定位信息
                    var tb = document.querySelector('.tab-bar');
                    if(tb){
                        out.tabbar = true;
                        var cs = window.getComputedStyle(tb);
                        var r = tb.getBoundingClientRect();
                        out.tabbarPos = {pos: cs.position,
                                         top: Math.round(r.top),
                                         bottom: Math.round(r.bottom),
                                         h: Math.round(r.height)};
                    }
                    // 1) 自动检测 fixed/sticky 且贴近视口下沿的元素
                    var all = document.querySelectorAll('*');
                    for(var i=0; i<all.length; i++){
                        var cs = window.getComputedStyle(all[i]);
                        if(cs.position === 'fixed' || cs.position === 'sticky'){
                            out.fixed++;
                            // 按需求保留 .tab-bar 底部导航栏，不隐藏
                            if(all[i].matches && all[i].matches('.tab-bar')){ continue; }
                            var r = all[i].getBoundingClientRect();
                            if(r.top < vh && r.bottom >= vh - 10 && r.height < vh * 0.35){
                                backup.push({el: all[i], old: all[i].style.cssText});
                                all[i].style.display = 'none';
                            }
                        }
                    }
                    // 2) 已知 class 兜底（底部导航栏容器，可能自身 absolute 定位）
                    //    注意：.tab-bar 按需求保留显示，已从黑名单移除
                    var known = ['.van-tabbar', '.tabbar',
                                 '.bottom-bar', '.bottom-nav', '.app-tabbar'];
                    known.forEach(function(sel){
                        var nodes = document.querySelectorAll(sel);
                        for(var j=0; j<nodes.length; j++){
                            var node = nodes[j];
                            var dup = backup.some(function(b){ return b.el === node; });
                            if(!dup){
                                backup.push({el: node, old: node.style.cssText});
                                node.style.display = 'none';
                            }
                        }
                    });
                    out.count = backup.length;
                    return JSON.stringify(out);
                })();
                """
            ) or "none"
        except Exception as e:
            print(f"[warn] _hide_in_document 失败: {e}", flush=True)
            return f"err={e}"

    def _restore_fixed_bottom_bars(self):
        """递归恢复 _hide_fixed_bottom_bars 隐藏的底部栏（含嵌套 iframe）。"""

        def walk():
            self._restore_in_document(self.driver)
            try:
                subs = self.driver.find_elements(By.TAG_NAME, "iframe")
            except Exception:
                subs = []
            for sf in subs:
                try:
                    self.driver.switch_to.frame(sf)
                    walk()
                except Exception:
                    pass
                finally:
                    self.driver.switch_to.parent_frame()

        try:
            walk()
        except Exception as e:
            print(f"[warn] _restore_fixed_bottom_bars 失败: {e}", flush=True)

    def _restore_in_document(self, driver):
        """在指定 document 上下文内恢复被隐藏的底部栏。"""
        try:
            driver.execute_script(
                """
                if(window.__percy_fixed_backup){
                    window.__percy_fixed_backup.forEach(function(item){
                        item.el.style.cssText = item.old;
                    });
                    window.__percy_fixed_backup = [];
                }
                """
            )
        except Exception as e:
            print(f"[warn] _restore_in_document 失败: {e}", flush=True)

    def _pin_tabbar_to_flow(self):
        """把 .tab-bar 从 fixed/sticky 临时改成 relative，让它进入普通文档流、
        跟在内容后面，而不是 fixed 在视口底部压住内容。拍照后调用
        _restore_tabbar_position 恢复。返回是否成功。"""
        try:
            res = self.driver.execute_script(
                """
                return (function(){
                    var tb = document.querySelector('.tab-bar');
                    if(!tb) return {ok:false, reason:'not_found'};
                    var cs = window.getComputedStyle(tb);
                    if(window.__percy_tabbar_backup){
                        return {ok:true, already:true, pos:cs.position, h:Math.round(tb.getBoundingClientRect().height)};
                    }
                    window.__percy_tabbar_backup = {
                        el: tb,
                        cssText: tb.style.cssText,
                        position: tb.style.position,
                        top: tb.style.top,
                        bottom: tb.style.bottom,
                        left: tb.style.left,
                        right: tb.style.right,
                        width: tb.style.width,
                        zIndex: tb.style.zIndex
                    };
                    tb.style.position = 'relative';
                    tb.style.top = 'auto';
                    tb.style.bottom = 'auto';
                    tb.style.left = 'auto';
                    tb.style.right = 'auto';
                    tb.style.width = '100%';
                    return {ok:true, already:false, pos:cs.position, h:Math.round(tb.getBoundingClientRect().height)};
                })();
                """
            )
            print(f"[debug] _pin_tabbar_to_flow: {res}", flush=True)
            return bool(res and res.get("ok"))
        except Exception as e:
            print(f"[warn] _pin_tabbar_to_flow 失败: {e}", flush=True)
            return False

    def _restore_tabbar_position(self):
        """恢复 _pin_tabbar_to_flow 对 .tab-bar 的 position 修改。"""
        try:
            self.driver.execute_script(
                """
                if(window.__percy_tabbar_backup){
                    var b = window.__percy_tabbar_backup;
                    if(b.cssText !== undefined){
                        b.el.style.cssText = b.cssText;
                    } else {
                        b.el.style.position = b.position;
                        b.el.style.top = b.top;
                        b.el.style.bottom = b.bottom;
                        b.el.style.left = b.left;
                        b.el.style.right = b.right;
                        b.el.style.width = b.width;
                        b.el.style.zIndex = b.zIndex;
                    }
                    window.__percy_tabbar_backup = null;
                }
                """
            )
            print("[debug] _restore_tabbar_position: 已恢复 .tab-bar", flush=True)
        except Exception as e:
            print(f"[warn] _restore_tabbar_position 失败: {e}", flush=True)

    def take_long_snapshot(self, name, container_xpath=None, slice_px=9000):
        """超长页面分段拍摄，绕开 Percy 移动端整页「10 屏≈9320px」硬上限。

        Percy 移动端整页最多渲染 10 屏（430×932 ≈ 9320px），超出部分会被静默截断，
        表现为「截到了但不是最下面」。本方法把页面切成若干 ≤ slice_px 的片段，
        每段各拍一张 Percy 快照，合起来就是完整长图。

        流程：
        1) 若给了 container_xpath：先 expand_scroll_container 撑开 + scroll_through_page
           滚完，确保全部懒加载内容已进入 DOM；
        2) 量出 document 总高 H，切成 n = ceil(H / slice_px) 段（slice_px 留余量 < 9320）；
        3) 对每个片段 i：把容器设成「固定高度 slice_px + overflow:hidden + scrollTop=i*slice_px」
           只显示该段，临时隐藏底部 fixed tab 栏避免遮挡，拍 Percy 快照「name (Part i+1/n)」。
        若总高 ≤ slice_px 或没给容器，也先隐藏底部 fixed 栏再拍单张，避免整页截图被遮挡。
        """
        if container_xpath:
            self.expand_scroll_container(container_xpath)
            self.scroll_through_page()
        h_doc = self.driver.execute_script(
            "return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);"
        )
        n = max(1, (h_doc + slice_px - 1) // slice_px)
        print(f"[debug] take_long_snapshot: 总高={h_doc}px, 切成 {n} 段(每段≤{slice_px}px)", flush=True)
        if container_xpath and n > 1:
            el, _ = self.find_element_robust([container_xpath])
            if el is None:
                print(f"[warn] take_long_snapshot: 未找到容器 {container_xpath!r}，退化为单张", flush=True)
                self.take_snapshot(name, full_page=True)
                return
            for i in range(n):
                start = i * slice_px
                self.driver.execute_script(
                    "arguments[0].style.height=arguments[1]+'px';"
                    "arguments[0].style.maxHeight=arguments[1]+'px';"
                    "arguments[0].style.overflow='hidden';"
                    "arguments[0].scrollTop=arguments[2];",
                    el, slice_px, start,
                )
                time.sleep(0.5)
                hidden = self._hide_fixed_bottom_bars()
                print(f"[debug] take_long_snapshot: 已隐藏 {hidden} 个底部 fixed/sticky 元素", flush=True)
                # 与单张分支保持一致：把 .tab-bar 从 fixed 改成 relative，
                # 让它跟在每段内容之后，而不是 fixed 在视口底压住内容。
                # （用户明确要求「显示但不隐藏 .tab-bar」，故这里 pin 而非 hide）
                self._pin_tabbar_to_flow()
                time.sleep(0.3)
                self.take_snapshot(f"{name} (Part {i+1}/{n})", full_page=True)
                self._restore_tabbar_position()
                self._restore_fixed_bottom_bars()
                print(f"[debug] take_long_snapshot: 已拍 Part {i+1}/{n} (scrollTop={start})", flush=True)
        else:
            hidden = self._hide_fixed_bottom_bars()
            print(f"[debug] take_long_snapshot: 已隐藏 {hidden} 个底部 fixed/sticky 元素", flush=True)
            # 把 .tab-bar 从 fixed 改成 relative，让它跟在内容后面，避免压住底部内容
            self._pin_tabbar_to_flow()
            time.sleep(0.5)
            # 诊断：确认 tab-bar 改成 relative 后的位置和 document 高度
            try:
                diag = self.driver.execute_script(
                    """
                    var tb = document.querySelector('.tab-bar');
                    var uc = document.querySelector('.user-content');
                    var tbR = tb ? tb.getBoundingClientRect() : null;
                    var ucR = uc ? uc.getBoundingClientRect() : null;
                    return {
                        docH: Math.max(document.body.scrollHeight, document.documentElement.scrollHeight),
                        tb: tbR ? {top:Math.round(tbR.top), bottom:Math.round(tbR.bottom), w:Math.round(tbR.width), h:Math.round(tbR.height)} : null,
                        uc: ucR ? {top:Math.round(ucR.top), bottom:Math.round(ucR.bottom), h:Math.round(ucR.height)} : null
                    };
                    """
                )
                print(f"[debug] take_long_snapshot: pin后诊断={diag}", flush=True)
            except Exception as e:
                print(f"[warn] take_long_snapshot: 诊断失败 {e}", flush=True)
            self.take_snapshot(name, full_page=True)
            self._restore_tabbar_position()
            self._restore_fixed_bottom_bars()


def wait_until(driver, predicate, timeout=20, on_timeout=None):
    """通用等待：满足 predicate(driver) 即返回；超时执行 on_timeout（如打印告警）。"""
    try:
        WebDriverWait(driver, timeout).until(predicate)
    except Exception:
        if on_timeout:
            on_timeout()
