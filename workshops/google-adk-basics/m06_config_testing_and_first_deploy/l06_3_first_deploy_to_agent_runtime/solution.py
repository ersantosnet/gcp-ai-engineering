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
"""Lesson l06_3 Reference Solution — Agent Runtime Deploy CLI & Zero-Orphan Ledger Lifecycle."""

from __future__ import annotations

import argparse
import tempfile
from collections.abc import Sequence
from pathlib import Path

from adk_lab.config import AdkLabConfig
from adk_lab.ledger import list_resources, record_resource
from adk_lab.teardown import teardown_owner


def construct_agent_engine_deploy_args(
    project_id: str,
    region: str,
    agent_dir: Path,
) -> list[str]:
    """Build a valid ADK 2.15 `adk deploy agent_engine` command list."""
    if not project_id.strip():
        raise ValueError("project_id must not be empty.")
    if not region.strip() or region.strip().lower() == "global":
        raise ValueError("Agent Runtime requires a regional location such as 'us-central1'.")
    return [
        "adk",
        "deploy",
        "agent_engine",
        "--project",
        project_id.strip(),
        "--region",
        region.strip(),
        "--display_name",
        "thelook-basics-l06-3",
        "--python_version",
        "3.12",
        "--otel_to_cloud",
        "--agent_engine_config_file",
        str(agent_dir / ".agent_engine_config.json"),
        str(agent_dir),
    ]


def verify_ledger_lifecycle(tmp_ledger: Path) -> dict[str, int]:
    """Record a dry-run Reasoning Engine entry, tear it down, and confirm 0 active entries."""
    owner = "l06_3_solution_check"
    record_resource(
        "agent_runtime_engine",
        "projects/my-project-id/locations/us-central1/reasoningEngines/9001",
        owner_tag=owner,
        workshop="google-adk-basics",
        metadata={"project_id": "my-project-id", "location": "us-central1", "dry_run": True},
        ledger_path=tmp_ledger,
    )
    before = len(list_resources(owner_tag=owner, active_only=True, ledger_path=tmp_ledger))
    summary = teardown_owner(
        owner,
        config=AdkLabConfig.from_env(),
        dry_run=False,
        ledger_path=tmp_ledger,
    )
    after = int(summary["remaining_active"])
    return {"active_before": before, "deleted": len(summary["deleted"]), "active_after": after}


def run_checks() -> None:
    """Verify deploy CLI arguments and isolated ledger teardown lifecycle."""
    cmd = construct_agent_engine_deploy_args(
        "my-project-id",
        "us-central1",
        Path(__file__).resolve().parent,
    )
    assert "--otel_to_cloud" in cmd
    assert "--python_version" in cmd and "3.12" in cmd
    assert "--trace_to_cloud" not in cmd

    with tempfile.TemporaryDirectory(prefix="adk_l06_3_sol_") as td:
        counts = verify_ledger_lifecycle(Path(td) / ".adk_lab_state.json")
    assert counts["active_before"] == 1
    assert counts["deleted"] == 1
    assert counts["active_after"] == 0
    print("[offline] l06_3 solution checks passed:", counts)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l06_3 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
