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
"""Lesson l01_2 Exercise: Project naming, manifest checks & agents-cli 1.15.0 scaffold command."""

from __future__ import annotations

from pathlib import Path

REFERENCE_MANIFEST = Path(__file__).resolve().parents[2] / "reference_app" / "agents-cli-manifest.yaml"


def validate_project_name(name: str) -> list[str]:
    """TODO: Validate lowercase slug using [a-z0-9-], starting with a letter, length <= 26."""
    raise NotImplementedError("Implement validate_project_name().")


def validate_manifest(manifest_path: Path) -> list[str]:
    """TODO: Validate `agents-cli-manifest.yaml` required fields and existing `agent_directory`."""
    raise NotImplementedError("Implement validate_manifest().")


def build_scaffold_create_command(
    project_name: str,
    *,
    region: str = "us-central1",
    prototype: bool = True,
    bq_analytics: bool = True,
) -> list[str]:
    """TODO: Build canonical `agents-cli==1.15.0` `scaffold create` argv list."""
    raise NotImplementedError("Implement build_scaffold_create_command().")


def run_checks() -> None:
    """Run local assertions verifying your exercise implementation."""
    assert validate_project_name("thelook-analyst") == []
    assert validate_project_name("TheLook_Too_Long_Invalid_Name_2026")
    assert validate_manifest(REFERENCE_MANIFEST) == []
    cmd = build_scaffold_create_command("thelook-analyst")
    assert cmd[:3] == ["agents-cli", "scaffold", "create"]
    assert "--agent-guidance-filename" in cmd
    print("All l01_2 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
