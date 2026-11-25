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
"""Lesson l01_3 Exercise: Loopback playground, remote run commands & return-policy triage."""

from __future__ import annotations


def build_playground_command(
    *,
    host: str = "127.0.0.1",
    port: int = 8080,
    reload_agents: bool = True,
) -> list[str]:
    """TODO: Build `agents-cli playground` argv list; raise ValueError for non-loopback hosts."""
    raise NotImplementedError("Implement build_playground_command() with loopback enforcement.")


def build_remote_run_command(url: str, mode: str, prompt: str) -> list[str]:
    """TODO: Build `agents-cli run` argv list for remote `--url` validating `mode in {'a2a', 'adk', 'adk_live'}`."""
    raise NotImplementedError("Implement build_remote_run_command().")


def evaluate_return_policy_case(order_total_usd: float, days_since_delivery: int) -> str:
    """TODO: Return `ELIGIBLE`, `NEEDS_SUPERVISOR_APPROVAL`, or `INELIGIBLE_WINDOW_EXPIRED`."""
    raise NotImplementedError("Implement evaluate_return_policy_case().")


def run_checks() -> None:
    """Run local assertions verifying your exercise implementation."""
    cmd = build_playground_command()
    assert cmd[:4] == ["agents-cli", "playground", "--host", "127.0.0.1"]
    remote = build_remote_run_command("https://thelook.run.app", "adk", "Top categories?")
    assert "--mode" in remote and "adk" in remote
    assert evaluate_return_policy_case(620.0, 10) == "NEEDS_SUPERVISOR_APPROVAL"
    print("All l01_3 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
