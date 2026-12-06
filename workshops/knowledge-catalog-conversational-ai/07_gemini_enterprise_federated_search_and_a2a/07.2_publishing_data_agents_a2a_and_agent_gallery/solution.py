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
"""Lesson 07.2 reference solution: `agents-cli`, dual-header auth, Gallery states, and quotas."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402

_SEMVER_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")
_QUOTAS: dict[str, int] = {"Standard": 1, "Plus": 10, "Frontline": 0}
_TRANSITIONS: dict[str, frozenset[str]] = {
    "Private": frozenset({"Enabled", "Disabled"}),
    "Enabled": frozenset({"Suspended", "Disabled"}),
    "Suspended": frozenset({"Enabled", "Disabled"}),
    "Disabled": frozenset(),
}


def check_agents_cli_version(version_str: str) -> tuple[int, int, int]:
    """Parse `major.minor.patch` and raise `ValueError` if below `(1, 15, 0)`."""
    match = _SEMVER_RE.search(version_str or "")
    if match is None:
        raise ValueError(f"Unrecognized version string: {version_str!r}")
    ver = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    if ver < (1, 15, 0):
        raise ValueError(f"agents-cli {ver[0]}.{ver[1]}.{ver[2]} < required 1.15.0.")
    return ver


def validate_dual_auth_headers(headers: Mapping[str, str]) -> bool:
    """Return True only when distinct `Bearer ` values exist in both auth headers."""
    norm = {k.lower(): v.strip() for k, v in headers.items()}
    oidc = norm.get("x-serverless-authorization", "")
    oauth = norm.get("authorization", "")
    if not oidc.startswith("Bearer ") or len(oidc) <= 7:
        raise ValueError("Missing Bearer OIDC header: X-Serverless-Authorization.")
    if not oauth.startswith("Bearer ") or len(oauth) <= 7:
        raise ValueError("Missing Bearer OAuth 2.0 header: Authorization.")
    if oidc == oauth:
        raise ValueError("OIDC and end-user OAuth 2.0 headers must carry distinct values.")
    return True


def can_create_agent(edition: str, created_today: int) -> bool:
    """Enforce daily creation quotas: `Standard=1`, `Plus=10`, `Frontline=0`."""
    if edition not in _QUOTAS:
        raise ValueError(f"Unknown Gemini Enterprise edition: {edition!r}")
    if isinstance(created_today, bool) or created_today < 0:
        raise ValueError("`created_today` must be a non-negative integer.")
    return created_today < _QUOTAS[edition]


def validate_gallery_transition(current_state: str, target_state: str) -> None:
    """Validate Agent Gallery state transitions across Private/Enabled/Suspended/Disabled."""
    if current_state not in _TRANSITIONS or target_state not in _TRANSITIONS:
        raise ValueError(f"Invalid Gallery state pair: {current_state!r} -> {target_state!r}.")
    if target_state not in _TRANSITIONS[current_state]:
        raise ValueError(f"Transition {current_state!r} -> {target_state!r} is disallowed.")


def _verify_solution() -> dict[str, Any]:
    ver = check_agents_cli_version("v1.15.2")
    hdr_ok = validate_dual_auth_headers(
        {
            "X-Serverless-Authorization": "Bearer sample-oidc-value",
            "Authorization": "Bearer sample-oauth2-value",
        }
    )
    assert can_create_agent("Standard", 0) is True and can_create_agent("Standard", 1) is False
    assert can_create_agent("Plus", 9) is True and can_create_agent("Plus", 10) is False
    assert can_create_agent("Frontline", 0) is False
    validate_gallery_transition("Private", "Enabled")
    validate_gallery_transition("Enabled", "Suspended")
    validate_gallery_transition("Suspended", "Disabled")
    return {
        "parsed_cli_version": list(ver),
        "dual_headers_valid": hdr_ok,
        "quotas": _QUOTAS,
        "lifecycle_states": list(_TRANSITIONS.keys()),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification and exit 0.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        _ = load_config()
        print(json.dumps({"lesson": "07.2_solution", **_verify_solution()}, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    print(
        json.dumps(
            {"lesson": "07.2_solution", "project": cfg.masked_project_id, **_verify_solution()},
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
