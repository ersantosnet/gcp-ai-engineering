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
"""Lesson l01_2 Reference Solution: Project naming, manifest checks & scaffold create builder."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

import yaml
from adk_lab.offline import is_offline_mode, offline_mode_context

REFERENCE_MANIFEST = Path(__file__).resolve().parents[2] / "reference_app" / "agents-cli-manifest.yaml"
_PROJECT_NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,25}$")
_VALID_TARGETS = frozenset({"agent_runtime", "cloud_run", "gke", "none"})


def validate_project_name(name: str) -> list[str]:
    """Validate lowercase project slug using `[a-z0-9-]`, starting with a letter, <= 26 chars."""
    errors: list[str] = []
    if not name:
        return ["Project name must not be empty."]
    if len(name) > 26:
        errors.append(f"Project name exceeds 26 characters ({len(name)}).")
    if not _PROJECT_NAME_RE.match(name):
        errors.append("Project name must match ^[a-z][a-z0-9-]{0,25}$.")
    return errors


def validate_manifest(manifest_path: Path) -> list[str]:
    """Validate `agents-cli-manifest.yaml` keys, target value, and `agent_directory` path."""
    if not manifest_path.is_file():
        return [f"Missing manifest file: {manifest_path}"]
    data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return ["Manifest must parse as a YAML mapping."]

    errors: list[str] = []
    errors.extend(validate_project_name(str(data.get("name", ""))))
    agent_dir = str(data.get("agent_directory", "")).strip()
    if not agent_dir:
        errors.append("Manifest missing 'agent_directory'.")
    elif not (manifest_path.parent / agent_dir).is_dir():
        errors.append(f"Manifest agent_directory {agent_dir!r} does not exist.")
    if not str(data.get("region", "")).strip():
        errors.append("Manifest missing 'region'.")
    params = data.get("create_params")
    if not isinstance(params, dict):
        errors.append("Manifest missing 'create_params' mapping.")
    else:
        target = str(params.get("deployment_target", "")).strip()
        if target not in _VALID_TARGETS:
            errors.append(f"Invalid deployment_target {target!r}; expected one of {sorted(_VALID_TARGETS)}.")
    return errors


def build_scaffold_create_command(
    project_name: str,
    *,
    region: str = "us-central1",
    prototype: bool = True,
    bq_analytics: bool = True,
) -> list[str]:
    """Build canonical `agents-cli==1.15.0` `scaffold create` command arguments."""
    name_errors = validate_project_name(project_name)
    if name_errors:
        raise ValueError("; ".join(name_errors))
    cmd = [
        "agents-cli",
        "scaffold",
        "create",
        project_name,
        "--agent",
        "adk",
        "--deployment-target",
        "agent_runtime",
        "--root-agent-name",
        "thelook_analyst",
        "--cloud-run-identity-default",
        "agent_identity",
        "--agent-runtime-identity-default",
        "agent_identity",
        "--region",
        region,
        "--agent-guidance-filename",
        "AGENT_GUIDANCE.md",
        "--skip-checks",
        "--yes",
    ]
    if prototype:
        cmd.append("--prototype")
    if bq_analytics:
        cmd.append("--bq-analytics")
    return cmd


def run_checks(*, offline: bool = False) -> None:
    """Verify project slug rules, reference manifest validation, and scaffold command flags."""
    prefix = "[offline] " if offline else ""
    assert validate_project_name("thelook-analyst") == []
    assert len(validate_project_name("TheLook_Invalid_Project_Name_Over_26_Chars")) >= 2
    assert validate_manifest(REFERENCE_MANIFEST) == []
    cmd = build_scaffold_create_command("thelook-analyst", region="us-central1", prototype=True, bq_analytics=True)
    assert cmd[:4] == ["agents-cli", "scaffold", "create", "thelook-analyst"]
    assert "--root-agent-name" in cmd
    assert "--cloud-run-identity-default" in cmd
    assert "--agent-guidance-filename" in cmd
    assert "AGENT_GUIDANCE.md" in cmd
    print(f"{prefix}All l01_2 solution checks passed (manifest valid, {len(cmd)} CLI tokens).")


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
