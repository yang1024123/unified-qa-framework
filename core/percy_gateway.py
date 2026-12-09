"""可选 Percy 视觉快照网关（本整合项目的核心）。

设计目标
--------
把「视觉快照」从「一个独立工程、一次独立运行」降级成「功能测试过程里的一次可选旁路」：

    * 默认 OFF：任何 snapshot() 调用都是 no-op，不 import percy、不启动 agent、
      不需要 token、不产生任何网络请求；功能用例完全不受影响。
    * 三种模式：off / on（上传 Percy）/ local（只存本地截图，用于调试基线）。
    * 两种范围：marked（仅带 visual 标记的用例）/ all（所有用例）。
    * 三个粒度：全局 CLI 开关 -> 用例 marker -> 代码里的显式调用点。
    * 降级不阻断：ON 模式下 agent 未启动 / SDK 缺失 / token 没配，只告警并自动
      降级成 local 截图；加 --percy-strict 才让这类环境问题显式失败（CI 用）。

两条调用路径
------------
1) 新用例（推荐）：fixture `visual.snapshot("登录页")`，可读、可控、可统计。
2) 迁移过来的老页面对象：仍调用 `from percy import percy_snapshot` 风格的
   `percy_snapshot(driver, name, **kwargs)`。本模块提供同名兼容入口，由 conftest
   在会话开始时注入 active gateway；老代码一行不改即可受开关控制。
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

# Percy CLI 在本地起的 agent 端口（percy exec 时监听）
PERCY_AGENT_URL = os.getenv("PERCY_AGENT_URL", "http://127.0.0.1:5338").rstrip("/")

MODES = ("off", "on", "local")
SCOPES = ("marked", "all")

# 由 conftest 在 pytest_runtest_setup / teardown 里维护，供兼容入口读取当前用例上下文
_CONTEXT: dict[str, Any] = {"marks": (), "test": ""}
_ACTIVE_GATEWAY: "SnapshotGateway | None" = None


# ---------------------------------------------------------------------------
# 会话上下文（给老页面对象的兼容入口用）
# ---------------------------------------------------------------------------
def set_active(gateway: "SnapshotGateway | None") -> None:
    global _ACTIVE_GATEWAY
    _ACTIVE_GATEWAY = gateway


def get_active() -> "SnapshotGateway | None":
    return _ACTIVE_GATEWAY


def set_context(marks: Iterable[str] = (), test: str = "") -> None:
    _CONTEXT["marks"] = tuple(marks)
    _CONTEXT["test"] = test


def clear_context() -> None:
    _CONTEXT["marks"] = ()
    _CONTEXT["test"] = ""


def _slugify(name: str) -> str:
    s = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "_", str(name)).strip("_")
    return (s or "snapshot")[:80]


@dataclass
class SnapshotRecord:
    """一条快照台账，会话结束写进 reports/snapshots.json。"""

    name: str
    status: str                 # uploaded | local | skipped | failed
    test: str = ""
    mode: str = ""
    reason: str = ""
    path: str = ""
    at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def as_dict(self) -> dict:
        return {
            "name": self.name, "status": self.status, "test": self.test,
            "mode": self.mode, "reason": self.reason, "path": self.path, "at": self.at,
        }


class SnapshotGateway:
    """快照决策中心。所有「要不要拍、往哪拍」的判断只在这里做一次。"""

    def __init__(
        self,
        mode: str = "off",
        scope: str = "marked",
        report_dir: str | Path = "reports",
        project: str = "",
        strict: bool = False,
        name_filter: str = "",
    ) -> None:
        mode = str(mode or "off").strip().lower()
        scope = str(scope or "marked").strip().lower()
        if mode not in MODES:
            raise ValueError(f"未知 Percy 模式 {mode!r}，可选 {MODES}")
        if scope not in SCOPES:
            raise ValueError(f"未知 Percy 范围 {scope!r}，可选 {SCOPES}")

        self.mode = mode
        self.scope = scope
        self.project = project
        self.strict = bool(strict)
        self.name_filter = re.compile(name_filter) if name_filter else None
        self.report_dir = Path(report_dir)
        self.records: list[SnapshotRecord] = []
        self._sdk = None            # 延迟加载的 percy_snapshot 函数
        self._warned: set[str] = set()
        self._agent_checked = False
        self._agent_ok = False
        self.report_dir.mkdir(parents=True, exist_ok=True)

    # ---------- 对外状态 ----------
    @property
    def enabled(self) -> bool:
        return self.mode != "off"

    def _warn(self, key: str, message: str) -> None:
        if key not in self._warned:
            self._warned.add(key)
            print(f"[percy][warn] {message}", flush=True)

    # ---------- agent / SDK 探测 ----------
    def agent_alive(self, refresh: bool = False) -> bool:
        """探测 percy exec 启动的本地 agent。

        用空 ProxyHandler 绕开公司代理，避免 127.0.0.1 请求被劫持（两个旧项目
        都踩过这个坑）。结果缓存，一轮会话只探一次。
        """
        if self._agent_checked and not refresh:
            return self._agent_ok
        self._agent_checked = True
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(f"{PERCY_AGENT_URL}/percy/healthcheck", timeout=1.5) as resp:
                self._agent_ok = 200 <= resp.status < 300
        except Exception:
            self._agent_ok = False
        return self._agent_ok

    def _load_sdk(self):
        """只在真正要上传时才 import percy-selenium；OFF 模式永远不碰它。"""
        if self._sdk is not None:
            return self._sdk
        try:
            from percy import percy_snapshot as _fn
        except ImportError as exc:
            self._sdk = False
            self._warn("sdk", f"未安装 percy-selenium（{exc}），无法上传；请 pip install -r requirements.txt")
            return False
        self._sdk = _fn
        return self._sdk

    # ---------- 本地降级截图 ----------
    def _local_shot(self, driver, name: str) -> tuple[str, str]:
        """用 Selenium 自带截图落盘，返回 (状态, 说明/路径)。"""
        try:
            folder = self.report_dir / "local_snapshots"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{int(time.time() * 1000)}_{_slugify(name)}.png"
            driver.save_screenshot(str(path))
            return "local", str(path)
        except Exception as exc:
            return "failed", f"本地截图失败：{exc}"

    # ---------- 主入口 ----------
    def snapshot(
        self,
        driver,
        name: str,
        *,
        marks: Iterable[str] = (),
        test: str = "",
        widths: list[int] | None = None,
        percy_css: str | None = None,
        **kwargs: Any,
    ) -> SnapshotRecord:
        """提交一次快照。永远不抛异常（除非 strict 且环境不具备上传条件）。

        :param marks: 当前用例的 marker 名集合，供 scope=marked 判定
        :param widths / percy_css: 透传给 percy_snapshot；老页面对象的参数原样保留
        """
        marks = tuple(marks or ())
        base = {"test": test or _CONTEXT["test"], "mode": self.mode}

        def add(status: str, reason: str = "", path: str = "") -> SnapshotRecord:
            rec = SnapshotRecord(name=name, status=status, reason=reason, path=path, **base)
            self.records.append(rec)
            return rec

        if self.mode == "off":
            return add("skipped", "--percy off（功能用例照常执行，快照未采集）")

        if self.scope == "marked" and "visual" not in marks:
            return add("skipped", "scope=marked 且当前用例无 @pytest.mark.visual")

        if self.name_filter and not self.name_filter.search(str(name)):
            return add("skipped", f"快照名不匹配 --percy-name-filter={self.name_filter.pattern}")

        if self.mode == "local":
            status, info = self._local_shot(driver, name)
            print(f"[percy][local] {name} -> {info}", flush=True)
            return add(status, "local 模式：仅本地截图，不上传", info if status == "local" else "")

        # ---- mode == on ----
        sdk = self._load_sdk()
        alive = self.agent_alive()
        if sdk is False or not alive:
            reason = "Percy agent 未运行（需 percy exec -- pytest ...）" if sdk is not False \
                else "percy-selenium 未安装"
            if self.strict:
                rec = add("failed", f"--percy-strict：{reason}")
                raise RuntimeError(f"Percy 上传环境未就绪：{reason}")
            self._warn("downgrade", f"{reason}，自动降级为本地截图（功能用例不中断）")
            status, info = self._local_shot(driver, name)
            return add(status, reason, info if status == "local" else "")

        payload: dict[str, Any] = dict(kwargs)
        if widths is not None:
            payload["widths"] = widths
        if percy_css:
            payload["percy_css"] = percy_css
        try:
            sdk(driver, name, **payload)
            print(f"[percy][upload] {name} (widths={widths})", flush=True)
            return add("uploaded", "已提交 Percy agent")
        except Exception as exc:
            if self.strict:
                raise
            self._warn("upload", f"percy_snapshot 调用异常（{exc}），降级为本地截图")
            status, info = self._local_shot(driver, name)
            return add(status, f"上传异常：{exc}", info if status == "local" else "")

    # ---------- 台账 ----------
    def summary(self) -> dict[str, int]:
        out = {"uploaded": 0, "local": 0, "skipped": 0, "failed": 0}
        for rec in self.records:
            out[rec.status] = out.get(rec.status, 0) + 1
        return out

    def write_report(self, extra: dict | None = None) -> Path:
        path = self.report_dir / "snapshots.json"
        payload = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "mode": self.mode,
            "scope": self.scope,
            "project": self.project,
            "agent_alive": self._agent_ok if self._agent_checked else None,
            "summary": self.summary(),
            "extra": extra or {},
            "records": [r.as_dict() for r in self.records],
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path


class VisualRecorder:
    """function 级 fixture 暴露给用例的极简 API。

    driver 是 lazy 的：纯 API 用例请求 visual 不会凭空启动浏览器；真正调用
    snapshot() 时才从 driver_provider 取当前会话里已有的 driver。
    """

    def __init__(self, gateway: SnapshotGateway, item, driver=None, driver_provider=None):
        self.gateway = gateway
        self.item = item
        self.driver = driver
        self.driver_provider = driver_provider

    @property
    def enabled(self) -> bool:
        return self.gateway.enabled

    @property
    def marks(self) -> tuple[str, ...]:
        return tuple(m.name for m in self.item.iter_markers())

    def snapshot(self, name: str, driver=None, **kwargs) -> SnapshotRecord:
        drv = driver or self.driver
        if drv is None and self.driver_provider:
            try:
                drv = self.driver_provider()
            except Exception:
                drv = None
        return self.gateway.snapshot(
            drv, name,
            marks=kwargs.pop("marks", self.marks),
            test=kwargs.pop("test", self.item.nodeid),
            **kwargs,
        )


# ---------------------------------------------------------------------------
# 兼容入口：迁移过来的老页面对象 `from percy import percy_snapshot` 改为
# `from core.percy_gateway import percy_snapshot`，其余代码一行不改。
# ---------------------------------------------------------------------------
def percy_snapshot(driver, name, **kwargs):
    gw = get_active()
    if gw is None:
        return None     # 没跑在 pytest 里 / 网关未注入 -> 静默 no-op
    return gw.snapshot(driver, name, marks=_CONTEXT["marks"], **kwargs)
