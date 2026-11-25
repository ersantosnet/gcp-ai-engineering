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
"""Lesson l01_3 Reference Solution: Loopback playground, remote run & return-policy triage."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from adk_lab.offline import is_offline_mode, offline_mode_context

_SAFE_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_VALID_REMOTE_MODES = frozenset({"a2a", "adk", "adk_live"})


def build_playground_command(
    *,
    host: str = "127.0.0.1",
    port: int = 8080,
    reload_agents: bool = True,
) -> list[str]:
    """Build `agents-cli playground` argv list while rejecting wildcard binds."""
    if host not in _SAFE_HOSTS:
        raise ValueError(f"Prohibited non-loopback bind host {host!r}; use '127.0.0.1' or 'localhost'.")
    if not (1024 <= int(port) <= 65535):
        raise ValueError(f"Port {port} must be an unprivileged port in [1024, 65535].")
    cmd = ["agents-cli", "playground", "--host", host, "--port", str(port)]
    cmd.append("--reload_agents" if reload_agents else "--no-reload_agents")
    return cmd


def build_remote_run_command(url: str, mode: str, prompt: str) -> list[str]:
    """Build `agents-cli run` argv list for remote endpoints (`a2a`, `adk`, or `adk_live`)."""
    if not url.startswith("https://"):
        raise ValueError(f"Remote agent URL must use HTTPS, got {url!r}.")
    if mode not in _VALID_REMOTE_MODES:
        raise ValueError(f"Unsupported mode {mode!r}; expected one of {sorted(_VALID_REMOTE_MODES)}.")
    if not prompt.strip():
        raise ValueError("Prompt must be non-empty.")
    return ["agents-cli", "run", prompt, "--url", url, "--mode", mode]


def evaluate_return_policy_case(order_total_usd: float, days_since_delivery: int) -> str:
    """Classify a TheLook return request under the 30-day window and 500 USD threshold."""
    if order_total_usd < 0 or days_since_delivery < 0:
        raise ValueError("order_total_usd and days_since_delivery must be non-negative.")
    if days_since_delivery > 30:
        return "INELIGIBLE_WINDOW_EXPIRED"
    if order_total_usd > 500.0:
        return "NEEDS_SUPERVISOR_APPROVAL"
    return "ELIGIBLE"


def run_checks(*, offline: bool = False) -> None:
    """Verify loopback enforcement, remote mode validation, and all 3 policy branches."""
    prefix = "[offline] " if offline else ""
    cmd = build_playground_command(host="127.0.0.1", port=8080, reload_agents=True)
    assert cmd == ["agents-cli", "playground", "--host", "127.0.0.1", "--port", "8080", "--reload_agents"]

    rejected_wildcard = False
    try:
        build_playground_command(host="198.51.100.1")
    except ValueError:
        rejected_wildcard = True
    assert rejected_wildcard

    remote = build_remote_run_command("https://thelook-analyst.run.app", "adk", "Top categories?")
    assert "--url" in remote and "--mode" in remote

    assert evaluate_return_policy_case(120.0, 12) == "ELIGIBLE"
    assert evaluate_return_policy_case(620.0, 10) == "NEEDS_SUPERVISOR_APPROVAL"
    assert evaluate_return_policy_case(210.0, 45) == "INELIGIBLE_WINDOW_EXPIRED"
    print(f"{prefix}All l01_3 solution checks passed (loopback enforced, 3/3 policy outcomes verified).")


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
