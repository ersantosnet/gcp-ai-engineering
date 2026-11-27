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
"""Lesson l03_1 Reference Solution: Container hygiene, scaffold enhance & Terraform audits."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from adk_lab.offline import is_offline_mode, offline_mode_context

REFERENCE_APP_DIR = Path(__file__).resolve().parents[2] / "reference_app"
_ENV_COPY_RE = re.compile(r"^[ \t]*(?:COPY|ADD)\b[^\n]*\." + "env" + r"(?:\s|$|/|\"|')", re.IGNORECASE | re.MULTILINE)
_RESERVED_HEALTH_RE = re.compile(r"/health" + r"z\b", re.IGNORECASE)


def audit_container_hygiene(dockerfile_text: str, dockerignore_text: str) -> list[str]:
    """Return container hygiene violations across Dockerfile and `.dockerignore`."""
    errors: list[str] = []
    if "app.fast_api_app:app" not in dockerfile_text:
        errors.append("Dockerfile must launch ASGI 'app.fast_api_app:app'.")
    if "/health" not in dockerfile_text:
        errors.append("Dockerfile must probe '/health'.")
    if _RESERVED_HEALTH_RE.search(dockerfile_text):
        errors.append("Dockerfile uses Cloud Run reserved health route; use '/health'.")
    if _ENV_COPY_RE.search(dockerfile_text):
        errors.append("Dockerfile copies local environment secret files into the image.")

    ignored = {ln.strip() for ln in dockerignore_text.splitlines() if ln.strip() and not ln.strip().startswith("#")}
    for pat in (".env", ".venv/", ".adk/"):
        if pat not in ignored:
            errors.append(f".dockerignore missing exclusion {pat!r}.")
    return errors


def build_scaffold_enhance_command(
    *,
    deployment_target: str = "agent_runtime",
    cicd_runner: str = "github_actions",
    region: str = "us-central1",
    dry_run: bool = True,
) -> list[str]:
    """Build canonical `agents-cli==1.15.0` `scaffold enhance .` argv list."""
    if deployment_target not in {"agent_runtime", "cloud_run", "gke", "none"}:
        raise ValueError(f"Invalid deployment_target: {deployment_target!r}")
    if cicd_runner not in {"google_cloud_build", "github_actions", "skip"}:
        raise ValueError(f"Invalid cicd_runner: {cicd_runner!r}")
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
    """Audit single-project Terraform root for keyless SA, UBLA+PAP storage, and billing override."""
    if not tf_dir.is_dir():
        return [f"Missing directory: {tf_dir}"]
    hcl = "\n".join(p.read_text(encoding="utf-8") for p in sorted(tf_dir.glob("*.tf")))
    errors: list[str] = []
    if "google_service_account_key" in hcl:
        errors.append("Static google_service_account_key is prohibited.")
    if "google_service_account" not in hcl:
        errors.append("Missing keyless google_service_account resource.")
    if "uniform_bucket_level_access = true" not in hcl:
        errors.append("Missing uniform_bucket_level_access = true.")
    if "public_access_prevention" not in hcl or '"enforced"' not in hcl:
        errors.append("Missing public_access_prevention = 'enforced'.")
    if "user_project_override = true" not in hcl or "billing_project" not in hcl:
        errors.append("Missing user_project_override = true / billing_project.")
    if not (tf_dir / "vars" / "env.tfvars.example").is_file():
        errors.append("Missing vars/env.tfvars.example template.")
    return errors


def run_checks(*, offline: bool = False) -> None:
    """Verify clean reference_app container/Terraform posture and mutation rejection."""
    prefix = "[offline] " if offline else ""
    df = (REFERENCE_APP_DIR / "Dockerfile").read_text(encoding="utf-8")
    di = (REFERENCE_APP_DIR / ".dockerignore").read_text(encoding="utf-8")
    assert audit_container_hygiene(df, di) == []
    assert audit_single_project_terraform(REFERENCE_APP_DIR / "deployment" / "terraform" / "single-project") == []

    bad_errors = audit_container_hygiene(df.replace("app.fast_api_app:app", "agent:root_agent"), "")
    assert len(bad_errors) >= 4

    cmd = build_scaffold_enhance_command(dry_run=True)
    assert cmd[:4] == ["agents-cli", "scaffold", "enhance", "."]
    assert "--dry-run" in cmd
    print(f"{prefix}All l03_1 solution checks passed (container hygiene & single-project TF verified).")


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
