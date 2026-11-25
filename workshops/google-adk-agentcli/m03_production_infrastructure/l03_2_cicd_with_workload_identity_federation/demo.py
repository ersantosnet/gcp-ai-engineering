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
"""Lesson l03_2 6-stage CLI runner: Keyless CI/CD with Workload Identity Federation (WIF)."""

from __future__ import annotations

import json
import os
import re
import shutil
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
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
_COPY_IGNORE = shutil.ignore_patterns(
    ".venv", "__pycache__", "*.pyc", ".adk", ".env", "uv.lock", ".pytest_cache", ".ruff_cache"
)
_POSITIONAL_DEPLOY_RE = re.compile(r"\bagents-cli\s+deploy\s+(?!-)\S+")


@dataclass
class AgentCliWorkspace:
    """Isolated temporary copy of `reference_app/` for WIF Terraform & workflow audits."""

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


def audit_wif_terraform(wif_tf_text: str) -> list[str]:
    """Audit WIF Terraform HCL for OIDC issuer, repo-scoped attribute_condition, and zero SA keys."""
    errors: list[str] = []
    if "google_iam_workload_identity_pool" not in wif_tf_text:
        errors.append("Missing 'google_iam_workload_identity_pool' resource.")
    if "https://token.actions.githubusercontent.com" not in wif_tf_text:
        errors.append("Missing GitHub OIDC issuer_uri 'https://token.actions.githubusercontent.com'.")
    if "attribute_condition" not in wif_tf_text or "repository" not in wif_tf_text:
        errors.append("Missing repo-scoped 'attribute_condition' restricting assertion.repository.")
    if "roles/iam.workloadIdentityUser" not in wif_tf_text or "principalSet://" not in wif_tf_text:
        errors.append("Missing 'roles/iam.workloadIdentityUser' binding to 'principalSet://...'.")
    if "google_service_account_key" in wif_tf_text:
        errors.append("Prohibited static 'google_service_account_key' violates Org Policy disableServiceAccountKeyCreation.")
    return errors


def audit_github_workflow_wif(workflow_yaml: dict[str, Any], *, require_prod_env: bool = False) -> list[str]:
    """Audit a GitHub Actions workflow mapping for keyless WIF OIDC and safe deploy flags."""
    errors: list[str] = []
    perms = workflow_yaml.get("permissions") or {}
    if not isinstance(perms, dict) or perms.get("id-token") != "write":
        errors.append("Workflow missing top-level 'permissions: id-token: write' required for OIDC.")

    raw_text = yaml.safe_dump(workflow_yaml, sort_keys=False)
    if "credentials_json" in raw_text:
        errors.append("Prohibited static 'credentials_json' detected; use keyless workload_identity_provider.")
    if "google-github-actions/auth@v2" not in raw_text:
        errors.append("Workflow must authenticate with 'google-github-actions/auth@v2'.")
    if "workload_identity_provider" not in raw_text:
        errors.append("Workflow missing 'workload_identity_provider' input.")
    if _POSITIONAL_DEPLOY_RE.search(raw_text):
        errors.append("Workflow uses positional deploy target; pass '--deployment-target <target>'.")
    if "agents-cli deploy" in raw_text and "--deployment-target" not in raw_text:
        errors.append("Workflow invokes 'agents-cli deploy' without explicit '--deployment-target'.")

    if require_prod_env:
        jobs = workflow_yaml.get("jobs") or {}
        has_prod_env = any(
            isinstance(job, dict) and str(job.get("environment", "")).strip() == "production"
            for job in (jobs.values() if isinstance(jobs, dict) else [])
        )
        if not has_prod_env:
            errors.append("Production workflow must require manual approval via 'environment: production'.")
    return errors


def build_infra_cicd_command(
    staging_project: str,
    prod_project: str,
    *,
    cicd_runner: str = "github_actions",
    region: str = "us-central1",
    apply: bool = False,
) -> list[str]:
    """Build canonical `agents-cli==1.15.0` `infra cicd` command (plan by default)."""
    if not staging_project.strip() or not prod_project.strip():
        raise ValueError("staging_project and prod_project must be non-empty.")
    if cicd_runner not in {"github_actions", "google_cloud_build"}:
        raise ValueError(f"Unsupported cicd_runner {cicd_runner!r}.")
    cmd = [
        "agents-cli",
        "infra",
        "cicd",
        "--staging-project",
        staging_project,
        "--prod-project",
        prod_project,
        "--cicd-runner",
        cicd_runner,
        "--region",
        region,
    ]
    if apply:
        cmd.append("--apply")
    return cmd


def build_target(cfg: AdkLabConfig, offline: bool) -> AgentCliWorkspace:
    """Stage 2: Copy `reference_app/` to temp workspace and load `app`."""
    cfg.apply_warning_free_env()
    temp_root = Path(tempfile.mkdtemp(prefix="l03_2_wif_"))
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
    """Stage 3: Audit WIF Terraform in reference_app and workshop infra/, plus all 3 workflows."""
    _ = (prompts, run_config)
    try:
        ref_wif_text = (
            workspace.project_dir / "deployment" / "terraform" / "cicd" / "wif.tf"
        ).read_text(encoding="utf-8")
        workshop_tf_text = (WORKSHOP_DIR / "infra" / "main.tf").read_text(encoding="utf-8")

        tf_errors = audit_wif_terraform(ref_wif_text) + audit_wif_terraform(workshop_tf_text)
        if tf_errors:
            raise RuntimeError(f"WIF Terraform audit failed: {tf_errors}")

        wf_dir = workspace.project_dir / ".github" / "workflows"
        wf_checks = [
            ("pr_checks.yaml", False),
            ("staging.yaml", False),
            ("deploy-to-prod.yaml", True),
        ]
        wf_errors: list[str] = []
        for fname, require_prod in wf_checks:
            parsed = yaml.safe_load((wf_dir / fname).read_text(encoding="utf-8")) or {}
            for err in audit_github_workflow_wif(parsed, require_prod_env=require_prod):
                wf_errors.append(f"{fname}: {err}")
        if wf_errors:
            raise RuntimeError(f"GitHub Actions WIF audit failed: {wf_errors}")

        cicd_cmd = build_infra_cicd_command(
            staging_project="your-staging-project-id",
            prod_project="your-prod-project-id",
            cicd_runner="github_actions",
            region=cfg.resource_region,
            apply=False,
        )

        prefix = "[offline] " if offline else "[live] "
        summary = (
            f"{prefix}Audited keyless WIF Terraform (reference_app + workshop infra/main.tf) "
            f"and 3/3 GitHub Actions workflows (0 errors, 0 static SA keys); "
            f"plan_cmd={json.dumps(cicd_cmd[:5])}."
        )
        event = Event(
            author="l03_2_cicd_with_workload_identity_federation",
            content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
        )
        state = {
            "wif_terraform_valid": True,
            "workflows_audited": 3,
            "static_keys_found": 0,
            "prod_approval_gate_verified": True,
            "plan_mode_default": "--apply" not in cicd_cmd,
        }
        return {"events": [event], "state": state, "extra": {"cicd_cmd": cicd_cmd}}
    finally:
        workspace.cleanup()


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Stage 5: Strip attribute_condition from temp wif.tf and inject credentials_json into pr_checks.yaml."""
    bind_live_model_locations(None, cfg)
    with tempfile.TemporaryDirectory(prefix="l03_2_break_it_") as td:
        proj = Path(td) / "thelook-analyst"
        shutil.copytree(REFERENCE_APP_DIR, proj, ignore=_COPY_IGNORE)
        wif_path = proj / "deployment" / "terraform" / "cicd" / "wif.tf"
        broken_wif = "\n".join(
            ln for ln in wif_path.read_text(encoding="utf-8").splitlines() if "attribute_condition" not in ln
        )
        wif_path.write_text(broken_wif, encoding="utf-8")

        pr_path = proj / ".github" / "workflows" / "pr_checks.yaml"
        pr_yaml = yaml.safe_load(pr_path.read_text(encoding="utf-8"))
        pr_yaml["jobs"]["lint-and-test"]["steps"][1]["with"]["credentials_json"] = "${{ secrets.GCP_SA_KEY }}"

        wif_errs = audit_wif_terraform(wif_path.read_text(encoding="utf-8"))
        wf_errs = audit_github_workflow_wif(pr_yaml)
        if not wif_errs or not wf_errs:
            raise AssertionError("Break-it expected both WIF Terraform and workflow security failures.")
        prefix = "[offline] " if offline else "[live] "
        return (
            f"{prefix}Break-It verified: caught unguarded WIF pool ({wif_errs[0]}) "
            f"and static key leak ({wf_errs[0]})."
        )


def main(argv: Sequence[str] | None = None) -> dict[str, Any]:
    return run_lesson_demo(
        lesson_name="l03_2_cicd_with_workload_identity_federation",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Audit keyless WIF Terraform and 3-stage GitHub Actions CI/CD workflows."],
        owner_tag="lesson:agentcli:l03_2_cicd_with_workload_identity_federation",
        runner_fn=run_stage,
        break_it_fn=run_break_it,
        argv=sys.argv[1:] if argv is None else list(argv),
    )


if __name__ == "__main__":
    main()
