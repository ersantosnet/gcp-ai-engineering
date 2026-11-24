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
"""Lesson l06_3 Exercise — ADK 2.15 Agent Runtime Deploy CLI & Zero-Orphan Ledger Lifecycle."""

from __future__ import annotations

from pathlib import Path


def construct_agent_engine_deploy_args(
    project_id: str,
    region: str,
    agent_dir: Path,
) -> list[str]:
    """TODO 1: Build a valid ADK 2.15 `adk deploy agent_engine` command list.

    Requirements:
      - Include `--project`, `--region`, `--python_version 3.12`, `--otel_to_cloud`,
        and `--agent_engine_config_file <agent_dir>/.agent_engine_config.json`.
      - Never include deprecated flags (`--trace_to_cloud`, `--staging_bucket`, `--adk_app`).
      - Reject empty `project_id` or `region == "global"` (`ValueError`).
    """
    raise NotImplementedError("TODO 1: Implement construct_agent_engine_deploy_args().")


def verify_ledger_lifecycle(tmp_ledger: Path) -> dict[str, int]:
    """TODO 2: Record an `agent_runtime_engine` dry-run entry, tear it down, and return counts."""
    raise NotImplementedError("TODO 2: Implement verify_ledger_lifecycle(tmp_ledger).")


def run_checks() -> None:
    """Run exercise assertions (raises NotImplementedError until implemented)."""
    construct_agent_engine_deploy_args("my-project-id", "us-central1", Path(__file__).resolve().parent)


if __name__ == "__main__":
    run_checks()
