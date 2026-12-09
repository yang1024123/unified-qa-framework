# unified-qa-fra*mework*

*把&#x20;****`percy-selenium-demo`（视觉回归）****&#x20;与&#x20;****`autotest_framework`（功能自动化）****&#x20; 
合并成一套 pytest 工程：****功能用例照常跑，Percy 视觉快照是执行过程中的可选旁路****。*

- *新项目目录：`D:\unified-qa-framework`*
- *两个原项目****只读复制，未做任何修改***
- *自带 `venv`，PyCharm `File > Open` 选该目录即可*

---

## 1. 两个原项目梳理

| 维度        | percy-selenium-demo                                           | autotest_framework                                            |
| --------- | ------------------------------------------------------------- | ------------------------------------------------------------- |
| 位置        | `C:\Users\Admin\Desktop\percy-selenium-demo`                  | `D:\autotest_framework`                                       |
| 定位        | 多站点 Percy 视觉快照（5 个站点 / 33 个测试文件 / 56 个用例）                     | 多业务系统功能自动化（UI + API + DB）                                     |
| 用例命名      | `test_*.py`，集中在 `tests/<站点slug>/`                             | `*_test.py`，按业务目录平铺（`xunjian_web`、`nx`、`xingbo`…）             |
| pytest 配置 | `pytest.ini` 注册大量 marker，`--strict-markers`，`-p no:order`     | `pytest.ini` 只跑 `testpaths = xunjian_web`                     |
| conftest  | 单根文件，含选项 / driver / 设备模拟 / 登录门禁 / 排序 / 熔断                     | 根 conftest 统一 `--browser/--headless` 与 driver；子目录只放业务 fixture |
| driver    | 自己 new Chrome，带窗口宽度对齐、mobileEmulation、启动看门狗                   | `common/webdriver_factory.create_driver`，Chrome 路径探测 + 版本校验   |
| 页面对象      | `pages/common/base_page.py`：长截图、撑开滚动容器、隐藏 fixed 栏             | `common/base_page.py`：`ensure_on_page`、`clear_input`、`type`   |
| 视觉能力      | `from percy import percy_snapshot` **硬依赖**，必须 `percy exec` 才跑 | 只在 `.env` 留了 `PERCY_TOKEN`，无实现                                |
| 配置        | `config/projects.py` 站点注册表 + 每站点 token，`.percy.yml`           | `common/config.py` 集中读 `.env`                                 |
| 顺序        | `login` marker 强制置顶 + `order` 数值细分                            | 靠文件内定义顺序 / fixture 复用                                         |
| 主要痛点      | 视觉只能独立跑一遍，跑功能用例时无法顺手取样；不开 percy exec 就全程空转                    | 想加视觉基线得重新造一套 driver / 登录态                                     |

### 整合时的冲突与取舍

| 冲突点                                                        | 处理                                                                                                            |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| 命名 `test_*.py` vs `*_test.py`                              | `python_files = test_*.py *_test.py` 两种都收                                                                     |
| `--headless`（旧功能工程：默认有界面）与 `--no-headless`（旧视觉工程：默认无头）语义相反 | 统一为 `--headless` / `--headed` 两个显式开关，默认由 `.env` 的 `HEADLESS=1` 决定                                             |
| 两处 driver 创建逻辑                                             | 只保留 `core/driver_factory.py` 一个入口，融合版本探测、代理绕行、视口对齐、移动模拟、超时看门狗                                                 |
| 两套 BasePage                                                | 统一为 `core/base_page.py`（功能侧）+ `pages/common/base_page.py`（视觉侧长屏专用），SDK 导入统一改指网关；兼容层已移除，页面对象直接继承 `core.base_page`  |
| 视觉用例硬依赖 `percy` 包                                          | 网关延迟导入 + 兼容入口 `core.percy_gateway.percy_snapshot`，**OFF 模式不需要安装 percy-selenium**                              |
| 多站点 token 不能混跑                                             | 保留 `--project` 过滤；`--percy on` 时 `run.py` 自动注入该站点专属 token 并用 `percy exec` 包装                                  |
| 设备模式参数化会连带把功能用例也参数化                                        | 取消隐式参数化，改 `--mobile` / `--desktop` 显式切换，分次运行                                                                  |

---

## 2. 整合后的结构

```
unified-qa-framework/
├── conftest.py                  # 唯一入口：选项 / driver / 登录态 / 顺序 / 网关 / 报告
├── pytest.ini                   # 双命名规则 + 全量 marker 注册 + 禁用 pytest-order
├── run.py / run.bat             # 统一运行入口（自动 percy exec + token 注入）
├── .env / .env.example          # 两个旧项目配置合并；example 为脱敏模板
├── .percy.yml / pyproject.toml / requirements.txt
├── config/
│   ├── settings.py              # 统一运行参数（PERCY_MODE / HEADLESS / 视口…）
│   ├── projects.py              # 5 个站点注册表（从视觉工程迁入）
│   └── runtime.py
├── core/
│   ├── percy_gateway.py         # ★ 可选快照网关（模式 / 范围 / 降级 / 台账）
│   ├── driver_factory.py        # 融合后的唯一 WebDriver 入口
│   ├── base_page.py             # 融合后的页面基类（含 snapshot()）
│   └── no_proxy.py              # 回环通信绕开代理
├── pages/                       # 5 个站点的视觉页面对象（原样迁入）
├── common/                      # config.py（.env 读取）+ http_client.py（API 封装）
├── page_objects/                # UI 侧页面对象：xunjian_web（根）+ xj_dz/ + xhdl_fault/
├── tests/                       # ★ 顶层按用例类型分层，层内按系统分子目录
│   ├── api/                     # 14 个接口用例（requests，不启浏览器）
│   │   ├── xingbo/              #    3 个：行波线路查询接口（RSA 加密登录拿 token）
│   │   └── ztyxsjsji/           #   11 个：科研院案例接口（含造数/清数 fixture）
│   ├── db/                      # 4 个数据库用例（PyMySQL 查库 + Excel 报表）
│   │   └── nx/                  #    4 个：定值统计 -> reports/nx/*.xlsx
│   ├── ui/                      # 35 个 UI 用例（Selenium 驱动浏览器）
│   │   ├── xunjian_web/         #   48 个：登录/用户/角色管理 + holter老化22条流水线用例
│   │   ├── xj_dz/               #    4 个：哈密定值流程（UI 登录 + 工单增删）
│   │   └── xhdl_fault/          #   11 个：事件列表功能用例（XHDL-Fault 9095）
│   └── visual/                  # 57 个视觉快照用例（5 个站点，Percy 可选上传）
├── uploads/                     # xj_dz 流程上传用的夹具文件（example.jpg）
└── reports/                     # snapshots.json 台账、local_snapshots/、nx/ Excel 报表
```

**用例类型分层约定**：`tests/<类型>/<系统>/<用例文件>`。类型即执行方式——
`api` 只发 HTTP 请求、`db` 只连数据库、`ui`/`visual` 才会启动浏览器；
fixture 也按层隔离（接口 token 在 `tests/api/conftest.py`，DB 连接在
`tests/db/conftest.py`，登录态在 `tests/ui/<系统>/conftest.py`），
互不牵连。收集钩子自动给用例打上 `api` / `db` / `ui` / `visual` marker，
并按 api → db → ui → visual 的固定顺序执行。

---

## 3. 可选快照：三层开关

| 层级  | 怎么控制                                               | 效果                                                  |
| --- | -------------------------------------------------- | --------------------------------------------------- |
| 全局  | `--percy off/on/local`（或 `.env` 的 `PERCY_MODE`）    | `off` 默认：所有快照 no-op，不 import SDK、不连 agent、不需要 token |
| 用例  | `@pytest.mark.visual` + `--percy-scope marked`（默认） | 只上传打过标记的用例；`scope=all` 则任何用例都能上传                    |
| 调用点 | `visual.snapshot("登录成功页")` / `--percy-name-filter` | 精确到「某一步、某一张」，名称正则再过滤                                |

**三种模式**

| 模式        | 行为                                                                                  |
| --------- | ----------------------------------------------------------------------------------- |
| `off`（默认） | 快照调用返回 `skipped`，业务断言完全不变，零外部依赖                                                     |
| `local`   | 只把 Selenium 截图存到 `reports/local_snapshots/`，不上传（调试基线用）                              |
| `on`      | 调用 `percy_snapshot()` 提交给本地 agent；`run.py` 会自动注入 token 并 `percy exec -- pytest ...` |

**降级策略**：`on` 模式下 agent 没起 / SDK 缺失 / token 没配，只打印 warn 并自动降级  
`local`，**不阻断功能用例**；CI 里加 `--percy-strict` 才让环境缺失显式失败。

**两条调用路径**

```python
# A. 新功能用例：任意步骤插入一次快照（关掉时这行就是 no-op）
def test_login(setup_driver, visual):
    page = LoginPage(setup_driver)
    page.navigate()
    page.login(USER, PWD)
    assert page.wait_login_success()
    visual.snapshot("登录成功页", driver=setup_driver)   # 可加 widths=[1440]

# B. 迁移过来的老视觉用例：一行都不用改
#    pages/common/base_page.py 的 percy_snapshot 已改指向网关，
#    tests/visual/ 下用例自动带 visual marker
def test_home_snapshot(login_page, device):
    login_page.open_home()
    login_page.take_snapshot("Home Page")
```

会话结束会写 `reports/snapshots.json`（每条状态：uploaded / local / skipped / failed）  
并在终端打印汇总，方便确认「这轮到底传了几张」。

---

## 4. 运行

```bash
cd /d/unified-qa-framework

# 按类型选择性执行：接口 / 数据库 / UI（默认都不上传快照）
python run.py --suite api
python run.py --suite db
python run.py --suite ui

# 只跑某个系统的用例（目录直选，不需要 --suite）
venv\Scripts\python.exe -m pytest tests/api/ztyxsjsji
venv\Scripts\python.exe -m pytest tests/api/xingbo
venv\Scripts\python.exe -m pytest tests/db/nx
venv\Scripts\python.exe -m pytest tests/ui/xunjian_web
venv\Scripts\python.exe -m pytest tests/ui/xj_dz

# 执行过程中按需上传 Percy 快照（自动 percy exec 并注入项目 token）
python run.py --suite ui --percy on --project XH-Esolution
python run.py --suite api --percy on --percy-scope all

# 只跑某个站点的视觉用例
python run.py --suite visual --project DZGK
python run.py --suite visual --project DZGK --percy on

# 全量 / 调试 / 挑选
python run.py --suite all --percy off        # 全量：api -> db -> ui -> visual
python run.py --suite ui -k login --headed --slowmo 0.5
python run.py --suite all --collect-only
```

**观看浏览器里的用户操作过程**（演示模式）：

```bash
# 推荐：有界面 + 每步停顿 1s + 操作元素高亮（红框黄底）
python run.py --suite ui --demo
# 等价于 --headed --slowmo 1；停顿快慢用 --slowmo 0.5 自定
python run.py --suite ui --headed --slowmo 0.5
```

效果：弹出可见 Chrome 窗口，每次打开页面 / 输入 / 点击前元素先高亮 1.2s 再执行，
控制台同步打印 `[step] 打开.../输入.../点击...` 日志，肉眼可跟随用户操作。
日常回归（无头、不停顿）不受影响——不加这些参数就是默认的 `HEADLESS=1` 快速跑。

⚠️ **`--demo` 与 `--percy on` 互斥**（demo 会强制关闭上传，避免演示操作污染基线）。
要「上传快照 + 看操作过程」请用显式组合：

```bash
python run.py --suite visual --project XHDL-Fault --percy on --headed --slowmo 1
```

等价的裸 pytest（已手动起 agent 时用）：

```bash
venv\Scripts\python.exe -m pytest tests/ui --percy local --percy-scope all
percy exec -- venv\Scripts\python.exe -m pytest tests/visual --project DZGK --percy on
```

**Allure 报告**：每轮执行自动把结果数据写入 `reports/allure-results/`（pytest.ini 的
`--alluredir`，追加模式）；看 HTML 报告两种方式：

```bash
# 方式一：run.py 一键生成并打开（推荐）
python run.py --suite ui --allure-open

# 方式二：手动（本机已装 allure 2.32.2 + Java 21）
allure generate reports/allure-results --clean -o reports/allure-report
allure open reports/allure-report
```

`--allure-open` 在 pytest 结束后自动执行 generate + open；未装 allure CLI 时只打印提示
不报错。**历史趋势已自动化**：generate 前自动把上一轮 `reports/allure-report/history`
拷回 `reports/allure-results/history`，新报告自带趋势图，多轮后曲线逐步累积。
趋势按"轮次"统计，多轮结果混在一个 results 里会失真——按轮看趋势时加 `--allure-clean`：
`python run.py --suite ui --allure-open --allure-clean   # 干净单轮 + 自动打开报告`

**PyCharm**：`File > Open` 选 `D:\unified-qa-framework` → 解释器选  
`venv\Scripts\python.exe` → 右键 `tests` 或某个用例文件运行。  
运行前可在 Run Configuration 的 Parameters 里加 `--percy on --project DZGK`。

**旧命令映射**

| 旧命令                                                      | 新命令                                                                       |
| -------------------------------------------------------- | ------------------------------------------------------------------------- |
| `percy exec -- pytest --project Esolution_APP`           | `python run.py --suite visual --project Esolution_APP --percy on`         |
| `.\run.ps1 -Project DZGK`                                | `python run.py --suite visual --project DZGK --percy on`                  |
| `pytest --project XH-Esolution --no-headless --slowmo 1` | `python run.py --suite visual --project XH-Esolution --headed --slowmo 1` |
| `pytest xunjian_web --headless`                          | `python run.py --suite ui --headless`                                    |

---

## 5. 迁移范围（已全部完成，共 128 个可收集用例）

- 视觉侧：`pages/` 全部 5 个站点页面对象、`tests/visual/` 全部 34 个文件（57 个用例）、  
  `config/projects.py` 注册表、`.percy.yml`、每站点 token / 凭证
- 功能侧（`autotest_framework` 全部 5 个业务模块 + holter老化/XHDL事件列表新增，83 个用例，按类型分层）：
  - `tests/ui/xunjian_web/`：48 个，登录 / 用户 / 角色管理 + holter老化 24 条
    操作用例（一操作一条独立断言：切10条/切20条/翻页跳第二页/查询正负向/
    操作人员正负向/时间范围正负向/检测状态正负向/多条件组合/重置，× 三列表页；另含 1 条端到端
    检测生命周期用例：开始检测(定值整定写入) -> 检测中 -> 结束检测 -> 已完成 +1；
    参数化按叶子分组 + PO 当前页缓存，24 条只导航 3 次；
    数据不足或页面无对应筛选时显式 skip 带原因）
  - `tests/ui/xj_dz/`：4 个，哈密定值流程（UI 登录 + 工单创建/删除，页面对象在 `page_objects/xj_dz/`）
  - `tests/ui/xhdl_fault/`：11 个，事件列表功能用例（XHDL-Fault 9095，页面对象
    `page_objects/xhdl_fault/event_list_page.py`；一切查询都在清日期后的有数据
    态执行：市级/事件类型/线路/厂家正向命中 + 负向 + 组合，样本取自首行真实
    数据；page_load 验证默认本周日期态，query_reset 收尾恢复默认态）
  - `tests/api/xingbo/`：3 个，行波线路查询接口（RSA 公钥加密登录拿 token）
  - `tests/api/ztyxsjsji/`：11 个，科研院案例接口（含造数 `setup_addcase` / 清数 `teardown_deletecase`）
  - `tests/db/nx/`：4 个，定值统计（`db_cursor` 查库 + xlsxwriter 导出 Excel 到 `reports/nx/`）
**类型分层的适配点**（业务逻辑零改动）：

| 适配 | 说明 |
| --- | --- |
| 按类型分层 | 44 个功能用例按执行方式拆入 `tests/ui/`（26）、`tests/api/`（14）、`tests/db/`（4），每系统一个子目录，各自 `__init__.py` 避免同名文件冲突 |
| fixture 按层隔离 | 会话级 token（`bjdky` / `xjdz` / `xingbo`）放 `tests/api/conftest.py`；DB 连接（`db_connection` / `db_cursor`）放 `tests/db/conftest.py`；`logged_in_driver` 留在 `tests/ui/xunjian_web/conftest.py`——跑 UI 用例不会触碰接口/数据库 fixture，反之亦然 |
| 自动类型 marker | 收集钩子按目录自动打 `api` / `db` / `ui` / `visual` marker，可用 `-m api`、`-m "ui and login"` 等表达式筛选 |
| 执行顺序 | api → db → ui → visual（不启浏览器的层先出结果），层内按系统分组、`login` 置顶、`order` 细分 |
| 页面对象命名空间 | `xj_dz` 的 PO 放 `page_objects/xj_dz/`，与 xunjian 的 `login_page.py` 同名不冲突 |
| Excel 输出路径 | `nx` 报表从 `nx/xxx.xlsx` 改到 `reports/nx/`（运行时自动建目录），不再散落源码树 |
| 依赖补齐 | `requirements.txt` / `pyproject.toml` 增加 `xlsxwriter>=3.1`、`pytest-rerunfailures>=12` |

---

## 6. 验证记录

| 检查                                               | 结果                                                       |
| ------------------------------------------------ | -------------------------------------------------------- |
| `python -m compileall`                           | 通过                                                       |
| `pytest --collect-only`（全量）                      | **128 items collected**，无导入错误 / marker 告警 / 同名模块冲突        |
| 可选快照三模式（off=skipped / local=落盘 / on=无 agent 降级 local） | 机制保留，已在历史轮次验证                          |
| 真实功能用例 `tests/ui/xunjian_web/xunjian_login_test.py::test_valid_login` | **1 passed / 6.67s**（`--percy off`，业务断言零改动）             |
| 真实视觉用例 `tests/visual/web10879/test_login.py`     | **1 passed / 39.00s**（`--percy off`，登录门禁 + 页面对象链路正常）     |
| 分层收集（api 14 / db 4 / ui 26 / visual 56）        | 全部通过；`run.py --suite api|db|ui` 目录入口与 `--collect-only` 透传均正常 |
| 新迁 4 模块（nx / xingbo / xj_dz / ztyxsjsji）        | 收集全部通过（4+3+4+11=22）；实跑依赖对应内网 DB/服务可用性，见下方提示          |
| 快照台账 `reports/snapshots.json`                    | 记录状态 / 用例 / 原因 / 路径，可复核                                  |

**迁移后新模块的实跑前提**（本轮探测）：`XJDZ_BASE_URL` 主机可达（根路径 404 属正常，  
登录页带 `/xhdl/hmdz/homePage` 前缀）；`XINGBO_BASE_URL` / `BJDKY_BASE_URL` 当前连接被拒  
（服务未开或 IP 变更，`.env` 更新后即可跑）；`nx` 依赖达梦/MySQL 数据库连通。  
用例本身不做任何 mock，失败即显式暴露。

**未做**：`--percy on` 的真实云端上传（需要有效 token + `percy exec` 起 agent，且会消耗  
快照配额）。降级路径已验证：agent 不可达时自动落本地截图、不阻断用例。

**本机环境提示**：`percy exec` 启动时 CLI 会调用 `wmic.exe` / `reg.exe` 做环境探测，  
若被安全策略拦截只是噪音日志；已手动起 agent 时可用 `run.py --no-wrapper` 跳过自动包装。

---

## 7. 沿用下来的排坑经验

1. **Chrome / chromedriver 主版本必须一致**：错配时报的是 `cannot find Chrome binary`，  
   不是版本提示；`core/driver_factory.py` 会主动打印两边主版本。
2. **本地回环必须绕代理**：`http_proxy` 没排除 `127.0.0.1` 时，session 建得起来但  
   每条 WebDriver 命令都 `unhandled request`；`core/no_proxy.py` 在 import 阶段补齐。
3. **视口宽度必须与 Percy widths 对齐**，禁用 `--start-maximized`（不同机器分辨率不同，  
   基线无法复现）；`full_window` 站点会把云端宽度对齐到屏幕宽度。
4. **SPA 禁止重复整页重载**：`ensure_on_page()` 已在目标页时只做 reset 清场。
5. **受控输入框用 Ctrl+A + Delete**，`clear()` 不同步 Vue state。
6. **一次 `percy exec` 只能绑一个 token**：多站点请 `--project` 分次跑。
7. **`--demo` 等价于 `--headed --slowmo 1` 且强制 `--percy off`**，避免演示时污染 build。
8. 顺序由 `conftest.py` 的收集钩子统一控制（api → db → ui → visual，  
   层内按站点分组、`login` 置顶、`order` 细分），**不依赖 pytest-order 插件**。

---

## 8. 环境

- Python 3.13（venv 已预建）、pytest 9.2、selenium 4.53、percy-selenium 2.2.1
- pip 全局配的是清华源，部分包会报 `from versions: none`；  
  重建环境请用 `python -m pip install -r requirements.txt -i https://pypi.org/simple`
- `@percy/cli` 全局已装（`percy --version` 可用），`--percy on` 会自动调用
- `CHROMEDRIVER_PATH` / `CHROME_BINARY` 可覆盖驱动与浏览器路径；驱动也可放在 `drivers/`
