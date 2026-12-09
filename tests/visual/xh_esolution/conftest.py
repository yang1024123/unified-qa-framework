"""XH-Esolution 项目专属 conftest。

作用：配置未就绪时（还没填地址 / token / 凭证）自动 skip 而不是报错失败，
这样跑全量回归（.\\run.ps1）时不会被尚未配置完的项目拖垮。

其他项目要照抄本文件时，只需改 PROJECT_KEY。
"""

import pytest

from config import projects as projects_registry

PROJECT_KEY = "XH-Esolution"


@pytest.fixture(autouse=True)
def _require_project_config():
    cfg = projects_registry.get(PROJECT_KEY)
    problems = cfg.validate()
    if problems:
        pytest.skip(
            f"项目 {cfg.key}（{cfg.name}）配置未就绪，已跳过：\n  - "
            + "\n  - ".join(problems)
            + "\n请在 .env 补齐后重跑（详见 README 多项目章节）。"
        )
