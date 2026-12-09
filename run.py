"""统一运行入口：一条命令决定「跑哪类用例」+「要不要上传 Percy 快照」。

用例类型（tests/ 按类型分目录，每类下面再按系统分子目录）
------------------------------------------------------
    tests/api/     接口用例（requests）：xingbo / ztyxsjsji
    tests/db/      数据库用例（PyMySQL + Excel 报表）：nx
    tests/ui/      UI 用例（Selenium）：xunjian_web / xj_dz
    tests/visual/  视觉快照（5 个站点，Percy 可选上传）

示例
----
    python run.py --suite api                          # 只跑接口用例，Percy 关闭
    python run.py --suite db                           # 只跑数据库用例
    python run.py --suite ui                           # 只跑 UI 用例
    python run.py --suite ui --percy on                # UI 用例 + 上传快照（自动 percy exec）
    python run.py --suite visual --project DZGK        # 只跑 DZGK 视觉用例，不上传
    python run.py --suite all                          # 全量执行（api -> db -> ui -> visual）
    python run.py --suite all --percy on --project XH-Esolution
    python run.py --suite ui -k login --headed --slowmo 0.5

只跑某个系统的用例（pytest 路径直选，不需要 --suite）：
    venv\\Scripts\\python.exe -m pytest tests/api/xingbo
    venv\\Scripts\\python.exe -m pytest tests/ui/xunjian_web

框架健康检查（无 unit/smoke 自检目录，用这两招）：
    python run.py --suite all --collect-only          # 全量收集，导入/marker 错误即暴露
    python run.py --suite api                          # 任跑一条业务用例即验证环境

--percy on 时本脚本会自动：
  1) 按 --project 找到该站点专属的 PERCY_TOKEN_<SLUG> 并注入 PERCY_TOKEN
  2) 用 `percy exec -- pytest ...` 包住 pytest 进程（agent 在同一进程树里）
  3) 没装 @percy/cli 时给出明确安装命令，而不是静默不上传
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = Path(sys.executable)
if (ROOT / "venv" / "Scripts" / "python.exe").is_file():
    PY = ROOT / "venv" / "Scripts" / "python.exe"

SUITES = {
    "api": ["tests/api"],
    "db": ["tests/db"],
    "ui": ["tests/ui"],
    "visual": ["tests/visual"],
    "all": ["tests"],
    # 子集：系统目录直选（--suite ui 的细分，避免 -k 匹配不到文件路径）
    "ui/xunjian_web": ["tests/ui/xunjian_web"],
    "ui/xj_dz": ["tests/ui/xj_dz"],
}


def _load_dotenv_values() -> dict[str, str]:
    values: dict[str, str] = {}
    env_file = ROOT / ".env"
    if not env_file.is_file():
        return values
    for line in env_file.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            values[k.strip()] = v.strip()
    return values


def _project_token(project: str, values: dict[str, str]) -> tuple[str, str]:
    """返回 (token, 说明)。按项目取专属 token，未指定项目时用通用 PERCY_TOKEN。"""
    if project:
        sys.path.insert(0, str(ROOT))
        from config import projects as registry
        cfg = registry.resolve(project)
        key = cfg.token_env_name
        return values.get(key, "") or values.get("PERCY_TOKEN", ""), key
    return values.get("PERCY_TOKEN", ""), "PERCY_TOKEN"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="统一自动化测试框架运行入口",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="其余参数原样透传给 pytest（如 -k / -m / --collect-only / -x）。",
    )
    p.add_argument("--suite", required=True,
                   help="用例集：预设 key（api / db / ui / visual / all / "
                        "ui/xunjian_web / ui/xj_dz）或直接传文件/目录路径"
                        "（如 ui/xunjian_web/xunjian_biaoding_test.py）")
    p.add_argument("--percy", choices=["off", "on", "local"], default=None,
                   help="覆盖 .env 的 PERCY_MODE；on 会自动包装 percy exec")
    p.add_argument("--percy-scope", choices=["marked", "all"], default=None)
    p.add_argument("--percy-strict", action="store_true",
                   help="Percy 环境未就绪时直接失败（CI）")
    p.add_argument("--percy-name-filter", default=None)
    p.add_argument("--skip-visual", action="store_true")
    p.add_argument("--project", default=None, help="站点 key，如 XH-Esolution / DZGK")
    p.add_argument("--mobile", action="store_true")
    p.add_argument("--desktop", action="store_true")
    p.add_argument("--headed", action="store_true")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--slowmo", type=float, default=None)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--no-wrapper", action="store_true",
                   help="--percy on 时不自动包装 percy exec（已手动启动时用）")
    p.add_argument("--allure-open", action="store_true",
                   help="跑完后自动 allure generate 并打开 HTML 报告"
                        "（结果数据默认已写入 reports/allure-results）")
    p.add_argument("--allure-clean", action="store_true",
                   help="跑之前清空 reports/allure-results（趋势图按轮次统计时建议加，"
                        "否则多轮结果累积会混在同一个 report 里）")
    return p


def main() -> int:
    parser = build_parser()
    args, passthrough = parser.parse_known_args()
    values = _load_dotenv_values()
    mode = args.percy or values.get("PERCY_MODE", "off")

    # suite 解析：预设 key 或存在路径（文件/目录均支持，便于单文件细跑）
    if args.suite in SUITES:
        suite_paths = SUITES[args.suite]
    else:
        # 路径直选：原样或 tests/ 前缀均可（与预设 key 的写法对齐）
        suite_paths = None
        for cand in (Path(args.suite), Path("tests") / args.suite):
            if cand.exists():
                suite_paths = [str(cand)]
                break
        if not suite_paths:
            print(f"[run] --suite {args.suite!r} 既不是预设用例集"
                  f"（{list(SUITES)}），也不是存在的文件/目录", flush=True)
            return 2
    pytest_cmd: list[str] = [str(PY), "-m", "pytest", *suite_paths]
    if args.percy is not None:
        pytest_cmd += ["--percy", mode]
    if args.percy_scope:
        pytest_cmd += ["--percy-scope", args.percy_scope]
    if args.percy_strict:
        pytest_cmd.append("--percy-strict")
    if args.percy_name_filter:
        pytest_cmd += ["--percy-name-filter", args.percy_name_filter]
    if args.skip_visual:
        pytest_cmd.append("--skip-visual")
    if args.project:
        pytest_cmd += ["--project", args.project]
    for flag in ("mobile", "desktop", "headed", "headless", "demo"):
        if getattr(args, flag):
            pytest_cmd.append(f"--{flag}")
    if args.slowmo is not None:
        pytest_cmd += ["--slowmo", str(args.slowmo)]
    pytest_cmd += passthrough

    env = os.environ.copy()
    cmd: list[str] = pytest_cmd

    if mode == "on" and not args.no_wrapper:
        token, key = _project_token(args.project or values.get("PERCY_PROJECT", ""), values)
        if not token:
            print(f"[run] [warn] 未找到 Percy token（{key}），Percy agent 可能上传失败；"
                  f"请在 .env 补齐后重跑。", flush=True)
        else:
            env["PERCY_TOKEN"] = token
            print(f"[run] 已注入 {key} 到 PERCY_TOKEN", flush=True)
        percy = shutil.which("percy") or shutil.which("percy.cmd")
        if not percy:
            print("[run] [warn] 未找到 @percy/cli，改为直接运行 pytest（agent 不可达时"
                  "网关会降级为本地截图）。安装：npm i -g @percy/cli", flush=True)
        else:
            cmd = [percy, "exec", "--", *pytest_cmd]
            print("[run] 已用 percy exec 包装 pytest（agent 会在同一进程树启动）", flush=True)

    print(f"[run] suite={args.suite} percy={mode} project={args.project or '-'}")
    print(f"[run] $ {subprocess.list2cmdline(cmd)}\n", flush=True)

    if args.allure_clean:
        results = ROOT / "reports" / "allure-results"
        if results.is_dir():
            shutil.rmtree(results, ignore_errors=True)
            print(f"[run] 已清空 {results}（--allure-clean）", flush=True)

    try:
        code = subprocess.call(cmd, cwd=str(ROOT), env=env, shell=False)
    except OSError as exc:
        # Windows 上 npm 全局命令常是 .cmd，CreateProcess 不能直接执行
        print(f"[run] 直接调用失败（{exc}），改用 shell 重试", flush=True)
        code = subprocess.call(subprocess.list2cmdline(cmd), cwd=str(ROOT), env=env, shell=True)

    if args.allure_open:
        _open_allure_report(env)

    return code


def _open_allure_report(env: dict[str, str]) -> None:
    """用本机 Allure CLI 生成并打开 HTML 报告（需要已安装 allure + Java）。"""
    allure = shutil.which("allure") or shutil.which("allure.bat") or shutil.which("allure.cmd")
    results = ROOT / "reports" / "allure-results"
    if not allure:
        print("[run] [warn] 未找到 allure 命令，无法生成 HTML 报告。"
              "结果数据在 reports/allure-results/；安装 Allure CLI 后执行：\n"
              "      allure generate reports/allure-results --clean -o reports/allure-report\n"
              "      allure open reports/allure-report", flush=True)
        return
    if not results.is_dir() or not any(results.iterdir()):
        print(f"[run] [warn] {results} 为空，跳过报告生成", flush=True)
        return
    report = ROOT / "reports" / "allure-report"
    # 历史趋势：generate 前把上一轮报告的 history 拷回结果目录，
    # 新报告才会带着历史趋势图（trend / retry 等图表）。
    _inherit_allure_history(results, report)
    print("[run] 正在生成 Allure 报告 ...", flush=True)
    subprocess.call([allure, "generate", str(results), "--clean", "-o", str(report)],
                    cwd=str(ROOT), env=env, shell=False)
    print(f"[run] 报告已生成：{report}，正在打开浏览器 ...", flush=True)
    subprocess.call([allure, "open", str(report)], cwd=str(ROOT), env=env, shell=False)


def _inherit_allure_history(results, report) -> None:
    """把上一轮 allure-report/history 拷回 allure-results/history。

    allure generate --clean 会重建报告目录，趋势数据只能来自 results/history；
    上一轮报告不存在（首次运行）时静默跳过。失败只告警，不阻断报告生成。
    """
    prev_history = report / "history"
    if not prev_history.is_dir():
        return
    dst = results / "history"
    try:
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(prev_history, dst)
        print("[run] 已继承上一轮报告 history（Allure 趋势图）", flush=True)
    except Exception as exc:
        print(f"[run] [warn] 继承 history 失败（趋势图缺失，报告不受影响）: {exc}", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
