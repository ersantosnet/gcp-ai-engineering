# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson l01_3 6-stage CLI runner: Local inner loop (playground, run, lint) on reference_app/."""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from google.adk.agents import RunConfig
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.runners import InMemoryRunner
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
_COPY_IGNORE = shutil.ignore_patterns(
    ".venv", "__pycache__", "*.pyc", ".adk", ".env", "uv.lock", ".pytest_cache", ".ruff_cache"
)
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


@dataclass
class AgentCliWorkspace:
    """Isolated temporary copy of `reference_app/` for inner-loop verification."""

    temp_root: Path
    project_dir: Path
    home_dir: Path
    adk_app: Any | None = None
    root_agent: Any | None = None
    notes: list[str] = field(default_factory=list)

    def cli_env(self) -> dict[str, str]:
        env = os.environ.copy()
        env["HOME"] = str(self.home_dir)
        env["GOOGLE_GENAI_USE_ENTERPRISE"] = "TRUE"
        env["GOOGLE_GENAI_USE_VERTEXAI"] = "TRUE"
        env["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] = "false"
        return env

    def cleanup(self) -> None:
        shutil.rmtree(self.temp_root, ignore_errors=True)


def build_playground_argv(*, host: str = "127.0.0.1", port: int = 8080, reload_agents: bool = True) -> list[str]:
    """Build loopback-enforced `agents-cli playground` arguments."""
    if host not in _LOOPBACK_HOSTS:
        raise ValueError(f"Refusing non-loopback playground host {host!r}; bind 127.0.0.1 or localhost.")
    cmd = ["agents-cli", "playground", "--host", host, "--port", str(port)]
    cmd.append("--reload_agents" if reload_agents else "--no-reload_agents")
    return cmd


def run_lint_gate(target_dir: Path) -> tuple[bool, str]:
    """Run `ruff check` (or AST syntax check fallback) against `target_dir`."""
    ruff_bin = Path(sys.executable).parent / "ruff"
    if not ruff_bin.is_file():
        found = shutil.which("ruff")
        ruff_bin = Path(found) if found else Path()

    if ruff_bin and ruff_bin.is_file():
        res = subprocess.run(
            [str(ruff_bin), "check", "--no-cache", str(target_dir)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        output = (res.stdout + "\n" + res.stderr).strip()
        return res.returncode == 0, output or "All checks passed!"

    errors: list[str] = []
    for py_file in sorted(target_dir.rglob("*.py")):
        try:
            ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        except SyntaxError as exc:
            errors.append(f"{py_file.name}:{exc.lineno}: {exc.msg}")
    return len(errors) == 0, "\n".join(errors) if errors else "AST syntax check passed."


def _set_workspace_bq_client(workspace: AgentCliWorkspace, client: Any | None) -> None:
    if workspace.root_agent is None:
        return
    for tool in getattr(workspace.root_agent, "tools", ()):
        fn_globals = getattr(tool, "__globals__", None)
        if isinstance(fn_globals, dict) and callable(fn_globals.get("set_bigquery_client")):
            fn_globals["set_bigquery_client"](client)
            return


def build_target(cfg: AdkLabConfig, offline: bool) -> AgentCliWorkspace:
    """Stage 2: Copy `reference_app/` to temp workspace and load `app`."""
    cfg.apply_warning_free_env()
    temp_root = Path(tempfile.mkdtemp(prefix="l01_3_inner_loop_"))
    project_dir = temp_root / "thelook-analyst"
    home_dir = temp_root / "home"
    home_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(REFERENCE_APP_DIR, project_dir, ignore=_COPY_IGNORE)

    loader = NestedAgentLoader(str(project_dir))
    loaded = loader.load_agent("app")
    root_agent = getattr(loaded, "root_agent", loaded)
    if not offline:
        bind_live_model_locations(loaded, cfg)
    return AgentCliWorkspace(
        temp_root=temp_root,
        project_dir=project_dir,
        home_dir=home_dir,
        adk_app=loaded,
        root_agent=root_agent,
    )


async def run_stage(
    workspace: AgentCliWorkspace,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Stage 3: Run 2-turn inner-loop session (revenue + high-value return) and lint gate."""
    _ = cfg
    try:
        playground_cmd = build_playground_argv(host="127.0.0.1", port=8080, reload_agents=True)
        lint_ok, lint_detail = run_lint_gate(workspace.project_dir / "app")
        if not lint_ok:
            raise RuntimeError(f"Lint gate failed on reference_app/app:\n{lint_detail}")

        if offline:
            _set_workspace_bq_client(workspace, FakeBigQueryClient())

        runner = InMemoryRunner(app=workspace.adk_app)
        await runner.session_service.create_session(
            app_name=workspace.adk_app.name,
            user_id="learner_01",
            session_id="l01_3_session",
        )
        events: list[Any] = []
        for prompt in prompts:
            msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            async for event in runner.run_async(
                user_id="learner_01",
                session_id="l01_3_session",
                new_message=msg,
                run_config=run_config,
            ):
                events.append(event)

        state = {
            "lint_passed": lint_ok,
            "playground_host": playground_cmd[3],
            "playground_port": int(playground_cmd[5]),
            "turns_executed": len(prompts),
        }
        return {"events": events, "state": state, "extra": {"lint_detail": lint_detail}}
    finally:
        _set_workspace_bq_client(workspace, None)
        workspace.cleanup()


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Stage 5: Inject an unused import and syntax defect into a temp copy and verify lint fails."""
    bind_live_model_locations(None, cfg)
    with tempfile.TemporaryDirectory(prefix="l01_3_break_it_") as td:
        tmp_app = Path(td) / "app"
        shutil.copytree(REFERENCE_APP_DIR / "app", tmp_app, ignore=_COPY_IGNORE)
        broken_file = tmp_app / "broken_tool.py"
        broken_file.write_text(
            "import os\n\ndef bad_helper(x: int)\n    return x + 1\n",
            encoding="utf-8",
        )
        lint_ok, lint_detail = run_lint_gate(tmp_app)
        if lint_ok:
            raise AssertionError("Break-it expected lint gate to reject broken_tool.py.")
        first_line = lint_detail.splitlines()[0] if lint_detail else "lint failure"
        prefix = "[offline] " if offline else "[live] "
        return f"{prefix}Break-It verified: lint gate blocked promotion ({first_line})."


def main(argv: Sequence[str] | None = None) -> dict[str, Any]:
    return run_lesson_demo(
        lesson_name="l01_3_development_inner_loop",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "List the top 3 TheLook categories by completed revenue.",
            "Can a customer return a 620 USD coat delivered 10 days ago?",
        ],
        owner_tag="lesson:agentcli:l01_3_development_inner_loop",
        runner_fn=run_stage,
        break_it_fn=run_break_it,
        argv=sys.argv[1:] if argv is None else list(argv),
    )


if __name__ == "__main__":
    main()
