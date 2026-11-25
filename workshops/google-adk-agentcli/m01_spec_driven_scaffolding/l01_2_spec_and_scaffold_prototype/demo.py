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
"""Lesson l01_2 6-stage CLI runner: Phase 0 Spec Gate, scaffold create & TheLook BigQuery tool."""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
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
_PROJECT_NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,25}$")
_REQUIRED_SPEC_SECTIONS: tuple[str, ...] = ("Problem Statement", "Tools", "Safety", "Deployment")


@dataclass
class AgentCliWorkspace:
    """Isolated temporary copy of `reference_app/` with loaded ADK App."""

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


def validate_project_name(name: str) -> list[str]:
    """Validate GCP-safe project slug (lowercase letters, digits, hyphens, <= 26 chars)."""
    errors: list[str] = []
    if not name:
        return ["Project name must be non-empty."]
    if len(name) > 26:
        errors.append(f"Project name {name!r} exceeds 26-character limit ({len(name)}).")
    if not _PROJECT_NAME_RE.match(name):
        errors.append(f"Project name {name!r} must start with a lowercase letter and use [a-z0-9-].")
    return errors


def validate_spec_and_manifest(project_dir: Path) -> list[str]:
    """Validate `.agents-cli-spec.md` sections and `agents-cli-manifest.yaml` contract."""
    errors: list[str] = []
    spec_path = project_dir / ".agents-cli-spec.md"
    if not spec_path.is_file():
        errors.append("Missing .agents-cli-spec.md")
    else:
        spec_text = spec_path.read_text(encoding="utf-8")
        for heading in _REQUIRED_SPEC_SECTIONS:
            if f"## {heading}" not in spec_text:
                errors.append(f"Missing required spec section '## {heading}'")

    manifest_path = project_dir / "agents-cli-manifest.yaml"
    if not manifest_path.is_file():
        errors.append("Missing agents-cli-manifest.yaml")
        return errors

    data = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        return ["agents-cli-manifest.yaml must be a YAML mapping"]

    errors.extend(validate_project_name(str(data.get("name", ""))))
    agent_dir_rel = str(data.get("agent_directory", "")).strip()
    if not agent_dir_rel or not (project_dir / agent_dir_rel).is_dir():
        errors.append(f"Manifest agent_directory {agent_dir_rel!r} does not exist on disk.")
    if not str(data.get("region", "")).strip():
        errors.append("Manifest missing 'region'.")
    create_params = data.get("create_params") or {}
    if not isinstance(create_params, dict) or not create_params.get("deployment_target"):
        errors.append("Manifest missing 'create_params.deployment_target'.")
    return errors


def _set_workspace_bq_client(workspace: AgentCliWorkspace, client: Any | None) -> None:
    if workspace.root_agent is None:
        return
    for tool in getattr(workspace.root_agent, "tools", ()):
        fn_globals = getattr(tool, "__globals__", None)
        if isinstance(fn_globals, dict) and callable(fn_globals.get("set_bigquery_client")):
            fn_globals["set_bigquery_client"](client)
            return


def build_target(cfg: AdkLabConfig, offline: bool) -> AgentCliWorkspace:
    """Stage 2: Copy `reference_app/` to temp workspace and load `app` via NestedAgentLoader."""
    cfg.apply_warning_free_env()
    temp_root = Path(tempfile.mkdtemp(prefix="l01_2_scaffold_"))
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
    """Stage 3: Validate spec/manifest and run a TheLook BigQuery revenue turn."""
    try:
        validation_errors = validate_spec_and_manifest(workspace.project_dir)
        if validation_errors:
            raise RuntimeError(f"Spec/manifest validation failed: {validation_errors}")

        manifest = yaml.safe_load(
            (workspace.project_dir / "agents-cli-manifest.yaml").read_text(encoding="utf-8")
        )
        live_scaffold_checked = False
        if not offline:
            cli_bin = Path(sys.executable).parent / "agents-cli"
            if cli_bin.is_file():
                scaffold_out = workspace.temp_root / "scaffold_check"
                scaffold_out.mkdir(exist_ok=True)
                res = await asyncio.to_thread(
                    subprocess.run,
                    [
                        str(cli_bin),
                        "scaffold",
                        "create",
                        "thelook-proto",
                        "--agent",
                        "adk",
                        "--deployment-target",
                        "agent_runtime",
                        "--prototype",
                        "--bq-analytics",
                        "--region",
                        cfg.resource_region,
                        "--root-agent-name",
                        "thelook_analyst",
                        "--agent-guidance-filename",
                        "AGENT_GUIDANCE.md",
                        "--output-dir",
                        str(scaffold_out),
                        "--skip-checks",
                        "--yes",
                    ],
                    cwd=scaffold_out,
                    env=workspace.cli_env(),
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
                live_scaffold_checked = res.returncode == 0

        if offline:
            _set_workspace_bq_client(workspace, FakeBigQueryClient())

        runner = InMemoryRunner(app=workspace.adk_app)
        await runner.session_service.create_session(
            app_name=workspace.adk_app.name,
            user_id="learner_01",
            session_id="l01_2_session",
        )
        events: list[Any] = []
        for prompt in prompts:
            msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            async for event in runner.run_async(
                user_id="learner_01",
                session_id="l01_2_session",
                new_message=msg,
                run_config=run_config,
            ):
                events.append(event)

        state = {
            "spec_valid": True,
            "manifest_name": str(manifest.get("name", "")),
            "deployment_target": str((manifest.get("create_params") or {}).get("deployment_target", "")),
            "guidance_file": str((manifest.get("create_params") or {}).get("agent_guidance_filename", "")),
            "live_scaffold_checked": live_scaffold_checked,
        }
        return {"events": events, "state": state, "extra": {}}
    finally:
        _set_workspace_bq_client(workspace, None)
        workspace.cleanup()


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Stage 5: Confirm invalid project name and broken manifest agent_directory fail validation."""
    bind_live_model_locations(None, cfg)
    bad_name_errors = validate_project_name("TheLook_Invalid_Project_Name_Over_26_Chars")
    with tempfile.TemporaryDirectory(prefix="l01_2_break_it_") as td:
        broken_dir = Path(td) / "broken_app"
        broken_dir.mkdir()
        (broken_dir / ".agents-cli-spec.md").write_text("## Problem Statement\nOnly one section.\n", encoding="utf-8")
        (broken_dir / "agents-cli-manifest.yaml").write_text(
            "name: thelook-analyst\nagent_directory: nonexistent_dir\nregion: us-central1\n"
            "create_params:\n  deployment_target: agent_runtime\n",
            encoding="utf-8",
        )
        manifest_errors = validate_spec_and_manifest(broken_dir)

    if not bad_name_errors or not manifest_errors:
        raise AssertionError("Break-it check expected non-empty name and manifest errors.")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: rejected invalid name ({len(bad_name_errors)} error(s)) "
        f"and broken manifest ({len(manifest_errors)} error(s), e.g. {manifest_errors[-1]})."
    )


def main(argv: Sequence[str] | None = None) -> dict[str, Any]:
    return run_lesson_demo(
        lesson_name="l01_2_spec_and_scaffold_prototype",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Show the top 3 TheLook product categories by completed revenue."],
        owner_tag="lesson:agentcli:l01_2_spec_and_scaffold_prototype",
        runner_fn=run_stage,
        break_it_fn=run_break_it,
        argv=sys.argv[1:] if argv is None else list(argv),
    )


if __name__ == "__main__":
    main()
