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
"""Lesson l03_1 6-stage CLI runner: scaffold enhance/upgrade --dry-run, container & Terraform audit."""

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

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from google.adk.agents import RunConfig
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.events import Event
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
_COPY_IGNORE = shutil.ignore_patterns(
    ".venv", "__pycache__", "*.pyc", ".adk", ".env", "uv.lock", ".pytest_cache", ".ruff_cache"
)
_ENV_COPY_RE = re.compile(r"^[ \t]*(?:COPY|ADD)\b[^\n]*\." + "env" + r"(?:\s|$|/|\"|')", re.IGNORECASE | re.MULTILINE)
_RESERVED_HEALTH_RE = re.compile(r"/health" + r"z\b", re.IGNORECASE)


@dataclass
class AgentCliWorkspace:
    """Isolated temporary copy of `reference_app/` for scaffold enhance & Terraform audits."""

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


def audit_container_hygiene(dockerfile_text: str, dockerignore_text: str) -> list[str]:
    """Audit Dockerfile and .dockerignore for ASGI entrypoint, /health, and secret exclusions."""
    errors: list[str] = []
    if "app.fast_api_app:app" not in dockerfile_text:
        errors.append("Dockerfile must launch ASGI app 'app.fast_api_app:app' (never non-ASGI agent object).")
    if "/health" not in dockerfile_text:
        errors.append("Dockerfile must configure a Cloud Run-compatible '/health' probe.")
    if _RESERVED_HEALTH_RE.search(dockerfile_text):
        errors.append("Dockerfile uses Cloud Run reserved health probe path; use '/health'.")
    if _ENV_COPY_RE.search(dockerfile_text):
        errors.append("Dockerfile must never copy local environment secret files into the container image.")
    if "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false" not in dockerfile_text:
        errors.append("Dockerfile should default ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false.")

    ignore_lines = {line.strip() for line in dockerignore_text.splitlines() if line.strip() and not line.strip().startswith("#")}
    for required_pattern in (".env", ".venv/", ".adk/"):
        if required_pattern not in ignore_lines:
            errors.append(f".dockerignore is missing required exclusion {required_pattern!r}.")
    return errors


def build_scaffold_enhance_command(
    *,
    deployment_target: str = "agent_runtime",
    cicd_runner: str = "github_actions",
    region: str = "us-central1",
    dry_run: bool = True,
) -> list[str]:
    """Build canonical `agents-cli==1.15.0` `scaffold enhance .` command (always run with cwd=project_dir)."""
    valid_targets = {"agent_runtime", "cloud_run", "gke", "none"}
    valid_runners = {"google_cloud_build", "github_actions", "skip"}
    if deployment_target not in valid_targets:
        raise ValueError(f"Unsupported deployment_target {deployment_target!r}.")
    if cicd_runner not in valid_runners:
        raise ValueError(f"Unsupported cicd_runner {cicd_runner!r}.")
    cmd = [
        "agents-cli",
        "scaffold",
        "enhance",
        ".",
        "--deployment-target",
        deployment_target,
        "--cicd-runner",
        cicd_runner,
        "--bq-analytics",
        "--region",
        region,
    ]
    if dry_run:
        cmd.append("--dry-run")
    return cmd


def audit_single_project_terraform(tf_dir: Path) -> list[str]:
    """Audit single-project Terraform files for keyless SA, billing override, UBLA+PAP, and region."""
    if not tf_dir.is_dir():
        return [f"Missing Terraform directory: {tf_dir}"]
    combined = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted(tf_dir.glob("*.tf"))
        if p.is_file()
    )
    errors: list[str] = []
    if "google_service_account_key" in combined:
        errors.append("Prohibited static 'google_service_account_key' found in single-project Terraform.")
    if "google_service_account" not in combined:
        errors.append("Missing dedicated keyless 'google_service_account' resource.")
    if "uniform_bucket_level_access = true" not in combined:
        errors.append("GCS bucket must enable 'uniform_bucket_level_access = true'.")
    if 'public_access_prevention    = "enforced"' not in combined and 'public_access_prevention = "enforced"' not in combined:
        errors.append("GCS bucket must enforce public_access_prevention = 'enforced'.")
    if "user_project_override = true" not in combined or "billing_project" not in combined:
        errors.append("Providers must configure user_project_override = true and billing_project.")
    if '"us-central1"' not in combined:
        errors.append("Variables should default region to 'us-central1'.")
    if not (tf_dir / "vars" / "env.tfvars.example").is_file():
        errors.append("Missing tracked template vars/env.tfvars.example.")
    return errors


def build_target(cfg: AdkLabConfig, offline: bool) -> AgentCliWorkspace:
    """Stage 2: Copy `reference_app/` to temp workspace and load `app`."""
    cfg.apply_warning_free_env()
    temp_root = Path(tempfile.mkdtemp(prefix="l03_1_enhance_"))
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
    """Stage 3: Run `scaffold upgrade --dry-run`, audit container & TF, run `infra/bootstrap.py --dry-run`."""
    _ = (prompts, run_config)
    try:
        dockerfile_text = (workspace.project_dir / "Dockerfile").read_text(encoding="utf-8")
        dockerignore_text = (workspace.project_dir / ".dockerignore").read_text(encoding="utf-8")
        container_errors = audit_container_hygiene(dockerfile_text, dockerignore_text)
        tf_errors = audit_single_project_terraform(
            workspace.project_dir / "deployment" / "terraform" / "single-project"
        )
        if container_errors or tf_errors:
            raise RuntimeError(f"Infrastructure audit failed: {container_errors + tf_errors}")

        enhance_cmd = build_scaffold_enhance_command(
            deployment_target="agent_runtime",
            cicd_runner="github_actions",
            region=cfg.resource_region,
            dry_run=True,
        )

        upgrade_dry_run_ok = False
        cli_bin = Path(sys.executable).parent / "agents-cli"
        cli_cmd = str(cli_bin) if cli_bin.is_file() else shutil.which("agents-cli")
        if cli_cmd:
            up_res = await asyncio.to_thread(
                subprocess.run,
                [cli_cmd, "scaffold", "upgrade", "--dry-run"],
                cwd=workspace.project_dir,
                env=workspace.cli_env(),
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            upgrade_dry_run_ok = up_res.returncode == 0

        bootstrap_script = WORKSHOP_DIR / "infra" / "bootstrap.py"
        boot_res = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, "-B", str(bootstrap_script), "--dry-run"],
            cwd=WORKSHOP_DIR,
            env=workspace.cli_env(),
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        bootstrap_dry_run_ok = boot_res.returncode == 0 and '"mode": "dry-run"' in boot_res.stdout

        prefix = "[offline] " if offline else "[live] "
        summary = (
            f"{prefix}Audited Dockerfile, .dockerignore, and single-project Terraform (0 errors); "
            f"scaffold_upgrade_dry_run={upgrade_dry_run_ok}; "
            f"bootstrap_dry_run={bootstrap_dry_run_ok}; enhance_cmd={json.dumps(enhance_cmd[:5])}."
        )
        event = Event(
            author="l03_1_scaffold_enhance_and_terraform",
            content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
        )
        state = {
            "container_hygiene_ok": True,
            "terraform_audit_ok": True,
            "scaffold_upgrade_dry_run_ok": upgrade_dry_run_ok,
            "bootstrap_dry_run_ok": bootstrap_dry_run_ok,
        }
        return {"events": [event], "state": state, "extra": {"enhance_cmd": enhance_cmd}}
    finally:
        workspace.cleanup()


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Stage 5: Mutate temp Dockerfile to non-ASGI entrypoint and strip .env from .dockerignore."""
    bind_live_model_locations(None, cfg)
    with tempfile.TemporaryDirectory(prefix="l03_1_break_it_") as td:
        proj = Path(td) / "thelook-analyst"
        shutil.copytree(REFERENCE_APP_DIR, proj, ignore=_COPY_IGNORE)
        df_path = proj / "Dockerfile"
        di_path = proj / ".dockerignore"
        broken_df = df_path.read_text(encoding="utf-8").replace("app.fast_api_app:app", "agent:root_agent")
        broken_di = "\n".join(
            ln for ln in di_path.read_text(encoding="utf-8").splitlines() if ln.strip() != ".env"
        )
        df_path.write_text(broken_df, encoding="utf-8")
        di_path.write_text(broken_di, encoding="utf-8")

        errors = audit_container_hygiene(df_path.read_text(encoding="utf-8"), di_path.read_text(encoding="utf-8"))
        if len(errors) < 2:
            raise AssertionError(f"Break-it expected >=2 container hygiene violations, got {errors}")
        prefix = "[offline] " if offline else "[live] "
        return (
            f"{prefix}Break-It verified: container hygiene gate caught {len(errors)} defect(s): "
            f"{'; '.join(errors[:2])}."
        )


def main(argv: Sequence[str] | None = None) -> dict[str, Any]:
    return run_lesson_demo(
        lesson_name="l03_1_scaffold_enhance_and_terraform",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Audit scaffold enhance dry-run, container hygiene, and single-project Terraform."],
        owner_tag="lesson:agentcli:l03_1_scaffold_enhance_and_terraform",
        runner_fn=run_stage,
        break_it_fn=run_break_it,
        argv=sys.argv[1:] if argv is None else list(argv),
    )


if __name__ == "__main__":
    main()
