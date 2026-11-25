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
"""Lesson l03_1 Exercise: Container hygiene, scaffold enhance & single-project Terraform audits."""

from __future__ import annotations

from pathlib import Path

REFERENCE_APP_DIR = Path(__file__).resolve().parents[2] / "reference_app"


def audit_container_hygiene(dockerfile_text: str, dockerignore_text: str) -> list[str]:
    """TODO: Audit Dockerfile (`app.fast_api_app:app`, `/health`, no secret copy) & `.dockerignore`."""
    raise NotImplementedError("Implement audit_container_hygiene().")


def build_scaffold_enhance_command(
    *,
    deployment_target: str = "agent_runtime",
    cicd_runner: str = "github_actions",
    region: str = "us-central1",
    dry_run: bool = True,
) -> list[str]:
    """TODO: Build canonical `agents-cli scaffold enhance .` argv list (for execution with cwd=project_dir)."""
    raise NotImplementedError("Implement build_scaffold_enhance_command().")


def audit_single_project_terraform(tf_dir: Path) -> list[str]:
    """TODO: Audit single-project Terraform for keyless SA, billing override, UBLA+PAP, and env.tfvars.example."""
    raise NotImplementedError("Implement audit_single_project_terraform().")


def run_checks() -> None:
    """Run local assertions verifying your exercise implementation."""
    df = (REFERENCE_APP_DIR / "Dockerfile").read_text(encoding="utf-8")
    di = (REFERENCE_APP_DIR / ".dockerignore").read_text(encoding="utf-8")
    assert audit_container_hygiene(df, di) == []
    assert audit_single_project_terraform(REFERENCE_APP_DIR / "deployment" / "terraform" / "single-project") == []
    cmd = build_scaffold_enhance_command(dry_run=True)
    assert cmd[:4] == ["agents-cli", "scaffold", "enhance", "."]
    print("All l03_1 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
