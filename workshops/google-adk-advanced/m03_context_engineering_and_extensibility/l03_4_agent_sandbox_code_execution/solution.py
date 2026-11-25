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
"""Reference solution for Lesson l03_4: Sandbox Code Executor Selection."""

from __future__ import annotations

import argparse
import sys
from typing import Any

from adk_lab.offline import is_offline_mode, offline_mode_context
from google.adk.code_executors.agent_engine_sandbox_code_executor import (
    AgentEngineSandboxCodeExecutor,
)
from google.adk.integrations.cloud_run import CloudRunSandboxCodeExecutor


def select_sandbox_executor(
    deployment_target: str,
    needs_stateful_workspace: bool,
) -> Any:
    """Select the production ADK 2.15 sandbox executor matching deployment & statefulness needs."""
    target = deployment_target.strip().lower()
    if target == "agent_runtime":
        return AgentEngineSandboxCodeExecutor()
    if target == "cloud_run":
        if needs_stateful_workspace:
            raise ValueError(
                "CloudRunSandboxCodeExecutor is strictly stateless; use `agent_runtime` "
                "(AgentEngineSandboxCodeExecutor) for stateful multi-turn workspaces."
            )
        return CloudRunSandboxCodeExecutor(timeout_seconds=300, allow_egress=False)
    raise ValueError(f"Unsupported deployment_target={deployment_target!r}")


def run_checks() -> None:
    """Assert exact ADK 2.15 sandbox classes and error paths."""
    ae = select_sandbox_executor("agent_runtime", needs_stateful_workspace=True)
    assert isinstance(ae, AgentEngineSandboxCodeExecutor)
    assert ae.sandbox_resource_name is None

    cr = select_sandbox_executor("cloud_run", needs_stateful_workspace=False)
    assert isinstance(cr, CloudRunSandboxCodeExecutor)
    assert cr.allow_egress is False and cr.stateful is False

    try:
        select_sandbox_executor("cloud_run", needs_stateful_workspace=True)
        raise AssertionError("Expected ValueError for cloud_run + needs_stateful_workspace=True.")
    except ValueError:
        pass
    print("[offline] l03_4 solution checks passed (AgentEngine + CloudRun sandbox selection verified).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l03_4 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
