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
"""Lesson l03_2 Reference Solution: Keyless WIF Terraform, GitHub Actions & infra cicd builder."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml
from adk_lab.offline import is_offline_mode, offline_mode_context

REFERENCE_APP_DIR = Path(__file__).resolve().parents[2] / "reference_app"
_POSITIONAL_DEPLOY_RE = re.compile(r"\bagents-cli\s+deploy\s+(?!-)\S+")


def audit_wif_terraform(wif_tf_text: str) -> list[str]:
    """Return WIF security violations in Terraform HCL."""
    errors: list[str] = []
    if "google_iam_workload_identity_pool" not in wif_tf_text:
        errors.append("Missing google_iam_workload_identity_pool.")
    if "https://token.actions.githubusercontent.com" not in wif_tf_text:
        errors.append("Missing GitHub OIDC issuer_uri.")
    if "attribute_condition" not in wif_tf_text or "repository" not in wif_tf_text:
        errors.append("Missing repo-scoped attribute_condition.")
    if "roles/iam.workloadIdentityUser" not in wif_tf_text or "principalSet://" not in wif_tf_text:
        errors.append("Missing roles/iam.workloadIdentityUser principalSet binding.")
    if "google_service_account_key" in wif_tf_text:
        errors.append("Prohibited static google_service_account_key resource.")
    return errors


def audit_github_workflow_wif(workflow_yaml: dict[str, Any]) -> list[str]:
    """Return keyless OIDC WIF or deploy-flag violations in a GitHub Actions workflow dict."""
    errors: list[str] = []
    perms = workflow_yaml.get("permissions") or {}
    if not isinstance(perms, dict) or perms.get("id-token") != "write":
        errors.append("Missing permissions.id-token = write.")
    dumped = yaml.safe_dump(workflow_yaml, sort_keys=False)
    if "credentials_json" in dumped:
        errors.append("Prohibited static credentials_json key.")
    if "google-github-actions/auth@v2" not in dumped:
        errors.append("Missing google-github-actions/auth@v2 action.")
    if "workload_identity_provider" not in dumped:
        errors.append("Missing workload_identity_provider input.")
    if _POSITIONAL_DEPLOY_RE.search(dumped):
        errors.append("Prohibited positional deploy target; use --deployment-target.")
    return errors


def build_infra_cicd_command(
    staging_project: str,
    prod_project: str,
    *,
    cicd_runner: str = "github_actions",
    region: str = "us-central1",
    apply: bool = False,
) -> list[str]:
    """Build canonical `agents-cli==1.15.0` `infra cicd` argv list."""
    if not staging_project.strip() or not prod_project.strip():
        raise ValueError("staging_project and prod_project must be non-empty.")
    if cicd_runner not in {"github_actions", "google_cloud_build"}:
        raise ValueError(f"Invalid cicd_runner: {cicd_runner!r}")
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


def run_checks(*, offline: bool = False) -> None:
    """Verify reference WIF Terraform, all 3 GitHub Actions workflows, and negative catches."""
    prefix = "[offline] " if offline else ""
    wif_text = (REFERENCE_APP_DIR / "deployment" / "terraform" / "cicd" / "wif.tf").read_text(encoding="utf-8")
    assert audit_wif_terraform(wif_text) == []

    for wf_name in ("pr_checks.yaml", "staging.yaml", "deploy-to-prod.yaml"):
        wf = yaml.safe_load((REFERENCE_APP_DIR / ".github" / "workflows" / wf_name).read_text(encoding="utf-8"))
        assert audit_github_workflow_wif(wf) == [], f"{wf_name} failed audit"

    assert audit_wif_terraform(wif_text.replace("attribute_condition", "removed_cond"))
    assert audit_github_workflow_wif({"permissions": {"contents": "read"}, "jobs": {"j": {"steps": [{"with": {"credentials_json": "x"}}]}}})

    plan_cmd = build_infra_cicd_command("your-staging-project-id", "your-prod-project-id", apply=False)
    apply_cmd = build_infra_cicd_command("your-staging-project-id", "your-prod-project-id", apply=True)
    assert "--apply" not in plan_cmd and "--apply" in apply_cmd
    print(f"{prefix}All l03_2 solution checks passed (WIF Terraform + 3/3 GitHub workflows verified).")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify lesson reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
