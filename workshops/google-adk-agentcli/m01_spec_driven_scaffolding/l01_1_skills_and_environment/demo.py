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
"""Lesson l01_1 6-stage CLI runner: Agent Skills, agents-cli 1.15.0 toolchain & preflight."""

from __future__ import annotations

import asyncio
import json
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
from google.adk.agents import RunConfig
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.events import Event
from google.adk.skills import load_skill_from_dir
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
_COPY_IGNORE = shutil.ignore_patterns(
    ".venv", "__pycache__", "*.pyc", ".adk", ".env", "uv.lock", ".pytest_cache", ".ruff_cache"
)
_SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass
class AgentCliWorkspace:
    """Isolated temporary copy of `reference_app/` with sandbox-safe HOME."""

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


def resolve_agents_cli() -> str | None:
    """Locate `agents-cli` in the active virtualenv, PATH, or user local bin."""
    venv_bin = Path(sys.executable).parent / "agents-cli"
    if venv_bin.is_file() and os.access(venv_bin, os.X_OK):
        return str(venv_bin)
    on_path = shutil.which("agents-cli")
    if on_path:
        return on_path
    user_bin = Path.home() / ".local" / "bin" / "agents-cli"
    if user_bin.is_file() and os.access(user_bin, os.X_OK):
        return str(user_bin)
    return None


def validate_skill_spec(skill_dir: Path) -> list[str]:
    """Validate open Agent Skills (`agentskills.io`) frontmatter and folder alignment."""
    errors: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"Missing SKILL.md inside {skill_dir.name}"]
    text = skill_md.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return ["SKILL.md must start with YAML frontmatter delimiter '---'"]
    end_idx = -1
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx == -1:
        return ["SKILL.md YAML frontmatter is missing closing delimiter '---'"]

    meta = yaml.safe_load("\n".join(lines[1:end_idx])) or {}
    if not isinstance(meta, dict):
        return ["SKILL.md frontmatter must be a YAML mapping"]

    name = str(meta.get("name", "")).strip()
    desc = str(meta.get("description", "")).strip()
    if not name or not _SKILL_NAME_RE.match(name):
        errors.append(f"Invalid skill name {name!r}; use lowercase hyphenated slug")
    if name and name != skill_dir.name:
        errors.append(f"Skill name {name!r} does not match directory name {skill_dir.name!r}")
    if not desc:
        errors.append("Skill description must be non-empty")
    elif len(desc) > 1024:
        errors.append(f"Skill description exceeds 1024 chars ({len(desc)})")
    return errors


def build_target(cfg: AdkLabConfig, offline: bool) -> AgentCliWorkspace:
    """Stage 2: Copy `reference_app/` to an isolated temp workspace and load `app`."""
    cfg.apply_warning_free_env()
    temp_root = Path(tempfile.mkdtemp(prefix="l01_1_skills_"))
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
    """Stage 3: Validate toolchain, open Agent Skill, and `agents-cli-manifest.yaml`."""
    _ = (prompts, run_config)
    try:
        skill_dir = workspace.project_dir / "app" / "skills" / "thelook-kpi-analyst"
        spec_errors = validate_skill_spec(skill_dir)
        if spec_errors:
            raise RuntimeError(f"Skill validation failed: {spec_errors}")

        loaded_skill = load_skill_from_dir(skill_dir)
        manifest_path = workspace.project_dir / "agents-cli-manifest.yaml"
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
        manifest_valid = (
            manifest.get("name") == "thelook-analyst"
            and manifest.get("agent_directory") == "app"
            and manifest.get("acli_version") == "1.15.0"
        )

        cli_bin = resolve_agents_cli()
        cli_version = "unavailable"
        if cli_bin:
            ver_res = await asyncio.to_thread(
                subprocess.run,
                [cli_bin, "--version"],
                cwd=workspace.project_dir,
                env=workspace.cli_env(),
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if ver_res.returncode == 0:
                cli_version = ver_res.stdout.strip()

        tools_present = {
            "python3": bool(shutil.which("python3")),
            "uv": bool(shutil.which("uv")),
            "agents_cli": bool(cli_bin),
            "gcloud": bool(shutil.which("gcloud")),
        }

        if not offline and cli_bin:
            info_res = await asyncio.to_thread(
                subprocess.run,
                [cli_bin, "info", "--json"],
                cwd=workspace.project_dir,
                env=workspace.cli_env(),
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if info_res.returncode == 0:
                try:
                    info_data = json.loads(info_res.stdout)
                    manifest_valid = manifest_valid and info_data.get("project_name") == "thelook-analyst"
                except json.JSONDecodeError:
                    pass

        mode_prefix = "[offline] " if offline else "[live] "
        summary = (
            f"{mode_prefix}Validated skill `{loaded_skill.name}` ({len(loaded_skill.instructions)} chars), "
            f"manifest_valid={manifest_valid}, cli_version={cli_version!r}, "
            f"tools={json.dumps(tools_present, sort_keys=True)}."
        )
        event = Event(
            author="l01_1_skills_and_environment",
            content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
        )
        state = {
            "skill_name": loaded_skill.name,
            "manifest_valid": manifest_valid,
            "cli_version": cli_version,
            "acli_version": str(manifest.get("acli_version", "")),
            "region": str(manifest.get("region", cfg.resource_region)),
        }
        return {"events": [event], "state": state, "extra": {"tools_present": tools_present}}
    finally:
        workspace.cleanup()


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Stage 5: Verify mismatched SKILL.md folder name is rejected deterministically."""
    bind_live_model_locations(None, cfg)
    with tempfile.TemporaryDirectory(prefix="l01_1_break_it_") as td:
        bad_dir = Path(td) / "bad-folder-name"
        bad_dir.mkdir(parents=True, exist_ok=True)
        (bad_dir / "SKILL.md").write_text(
            "---\n"
            "name: thelook-kpi-analyst\n"
            "description: Mismatched folder name break-it fixture.\n"
            "---\n\n"
            "# Broken Skill\n",
            encoding="utf-8",
        )
        errors = validate_skill_spec(bad_dir)
        loader_rejected = False
        try:
            load_skill_from_dir(bad_dir)
        except Exception:  # noqa: BLE001
            loader_rejected = True
        prefix = "[offline] " if offline else "[live] "
        if not errors:
            raise AssertionError("Break-it check expected skill folder mismatch error.")
        return (
            f"{prefix}Break-It verified: validate_skill_spec caught {len(errors)} error(s) "
            f"({errors[0]}); load_skill_from_dir rejected={loader_rejected}."
        )


def main(argv: Sequence[str] | None = None) -> dict[str, Any]:
    return run_lesson_demo(
        lesson_name="l01_1_skills_and_environment",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Verify local agents-cli 1.15.0 environment and open Agent Skill."],
        owner_tag="lesson:agentcli:l01_1_skills_and_environment",
        runner_fn=run_stage,
        break_it_fn=run_break_it,
        argv=sys.argv[1:] if argv is None else list(argv),
    )


if __name__ == "__main__":
    main()
