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
"""Exercise stub for Lesson l03_4: Sandbox Code Executor Selection."""

from __future__ import annotations

from typing import Any


def select_sandbox_executor(
    deployment_target: str,
    needs_stateful_workspace: bool,
) -> Any:
    """Return the appropriate ADK 2.15 production sandbox executor for the deployment target.

    Rules:
      - `deployment_target == "agent_runtime"`: return `AgentEngineSandboxCodeExecutor()`
        (omitting static `sandbox_resource_name`).
      - `deployment_target == "cloud_run"` and `not needs_stateful_workspace`: return
        `CloudRunSandboxCodeExecutor(timeout_seconds=300, allow_egress=False)`.
      - `deployment_target == "cloud_run"` and `needs_stateful_workspace`: raise `ValueError`
        explaining that Cloud Run Sandbox is strictly stateless.
      - Any other target: raise `ValueError`.
    """
    raise NotImplementedError(
        "TODO: Implement select_sandbox_executor(deployment_target, needs_stateful_workspace)."
    )


def run_checks() -> None:
    """Verify exact ADK sandbox executor selection and invalid stateful Cloud Run rejection."""
    select_sandbox_executor("agent_runtime", needs_stateful_workspace=True)


if __name__ == "__main__":
    run_checks()
