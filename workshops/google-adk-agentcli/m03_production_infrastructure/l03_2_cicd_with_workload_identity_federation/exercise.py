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
"""Lesson l03_2 Exercise: Keyless Workload Identity Federation (WIF) Terraform & GitHub Actions audits."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REFERENCE_APP_DIR = Path(__file__).resolve().parents[2] / "reference_app"


def audit_wif_terraform(wif_tf_text: str) -> list[str]:
    """TODO: Audit WIF HCL for pool, GitHub OIDC issuer, repo attribute_condition, and zero SA keys."""
    raise NotImplementedError("Implement audit_wif_terraform().")


def audit_github_workflow_wif(workflow_yaml: dict[str, Any]) -> list[str]:
    """TODO: Audit GitHub Actions workflow for `id-token: write`, `auth@v2`, WIF provider, and zero static keys."""
    raise NotImplementedError("Implement audit_github_workflow_wif().")


def build_infra_cicd_command(
    staging_project: str,
    prod_project: str,
    *,
    cicd_runner: str = "github_actions",
    region: str = "us-central1",
    apply: bool = False,
) -> list[str]:
    """TODO: Build canonical `agents-cli infra cicd` argv list (plan by default, `--apply` optional)."""
    raise NotImplementedError("Implement build_infra_cicd_command().")


def run_checks() -> None:
    """Run local assertions verifying your exercise implementation."""
    wif_text = (REFERENCE_APP_DIR / "deployment" / "terraform" / "cicd" / "wif.tf").read_text(encoding="utf-8")
    assert audit_wif_terraform(wif_text) == []
    staging_wf = yaml.safe_load((REFERENCE_APP_DIR / ".github" / "workflows" / "staging.yaml").read_text(encoding="utf-8"))
    assert audit_github_workflow_wif(staging_wf) == []
    cmd = build_infra_cicd_command("your-staging-project-id", "your-prod-project-id")
    assert cmd[:3] == ["agents-cli", "infra", "cicd"]
    assert "--apply" not in cmd
    print("All l03_2 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
