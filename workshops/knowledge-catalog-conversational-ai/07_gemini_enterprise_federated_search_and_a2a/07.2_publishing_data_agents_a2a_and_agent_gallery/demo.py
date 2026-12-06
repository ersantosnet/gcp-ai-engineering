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
"""Lesson 07.2 demo: A2A (v0.3 compat) publishing, dual-header auth, Gallery states, and quotas."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402

MIN_AGENTS_CLI_VERSION: tuple[int, int, int] = (1, 15, 0)
A2A_PROTOCOL_VERSION: str = "0.3"
_SEMVER_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")

GALLERY_STATES: tuple[str, ...] = ("Private", "Enabled", "Suspended", "Disabled")
ALLOWED_GALLERY_TRANSITIONS: dict[str, frozenset[str]] = {
    "Private": frozenset({"Enabled", "Disabled"}),
    "Enabled": frozenset({"Suspended", "Disabled"}),
    "Suspended": frozenset({"Enabled", "Disabled"}),
    "Disabled": frozenset(),
}

DAILY_CREATION_QUOTAS: dict[str, int] = {
    "Standard": 1,
    "Plus": 10,
    "Frontline": 0,
}


def parse_semver(raw: str) -> tuple[int, int, int]:
    """Extract `(major, minor, patch)` from a CLI version string."""
    match = _SEMVER_RE.search(raw or "")
    if match is None:
        raise ValueError(f"Could not parse semantic version from {raw!r}.")
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def assert_agents_cli_supported(version_output: str) -> tuple[int, int, int]:
    """Verify `agents-cli >= 1.15.0`."""
    parsed = parse_semver(version_output)
    if parsed < MIN_AGENTS_CLI_VERSION:
        min_str = ".".join(str(x) for x in MIN_AGENTS_CLI_VERSION)
        got_str = ".".join(str(x) for x in parsed)
        raise ValueError(f"agents-cli {got_str} is below required minimum {min_str}.")
    return parsed


def build_a2a_agent_card(
    *,
    agent_id: str,
    display_name: str,
    service_url: str,
) -> dict[str, Any]:
    """Construct an A2A `v0.3`-compatible Agent Card for a governed BigQuery Data Agent."""
    base = service_url.rstrip("/")
    return {
        "name": agent_id,
        "displayName": display_name,
        "description": (
            "Certified conversational analyst backed by Knowledge Catalog glossaries "
            "and BigQuery Data Agents (kc_ai_workshop)."
        ),
        "protocolVersion": A2A_PROTOCOL_VERSION,
        "url": base,
        "endpoints": {
            "card": f"{base}/v1/card",
            "send": f"{base}/v1/message:send",
            "stream": f"{base}/v1/message:stream",
        },
        "capabilities": {"streaming": True, "stateTransitionHistory": True},
        "authentication": {
            "transport": {
                "header": "X-Serverless-Authorization",
                "scheme": "OIDC",
                "purpose": "Cloud Run IAM roles/run.invoker verification",
            },
            "endUser": {
                "header": "Authorization",
                "scheme": "OAuth 2.0",
                "purpose": "Per-user delegated BigQuery/Looker authorization",
            },
        },
        "skills": [
            {
                "id": "net-realized-margin",
                "name": "Retail Net Realized Margin",
                "tags": ["retail", "certified", "p1-example-query"],
            },
            {
                "id": "fintech-credit-risk",
                "name": "Regulatory Default & 30+ DPD",
                "tags": ["fintech", "certified", "glossary-grounded"],
            },
        ],
    }


def build_publish_command(project_id: str, location: str, gemini_app_id: str) -> list[str]:
    """Return literal-token `agents-cli publish gemini --gemini-app-id` invocation."""
    if not gemini_app_id.strip():
        raise ValueError("`gemini_app_id` must be non-empty.")
    return [
        "agents-cli",
        "publish",
        "gemini",
        "--gemini-app-id",
        gemini_app_id.strip(),
        "--project",
        project_id.strip(),
        "--location",
        location.strip(),
    ]


def validate_dual_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Ensure OIDC `X-Serverless-Authorization` and `OAuth 2.0` `Authorization` stay distinct."""
    lowered = {k.lower(): v.strip() for k, v in headers.items()}
    oidc_hdr = lowered.get("x-serverless-authorization", "")
    user_hdr = lowered.get("authorization", "")
    if not oidc_hdr.startswith("Bearer ") or len(oidc_hdr) <= 7:
        raise ValueError("Missing valid Bearer OIDC value in X-Serverless-Authorization.")
    if not user_hdr.startswith("Bearer ") or len(user_hdr) <= 7:
        raise ValueError("Missing valid Bearer OAuth 2.0 value in Authorization.")
    if oidc_hdr == user_hdr:
        raise ValueError(
            "X-Serverless-Authorization (OIDC) and Authorization (user OAuth 2.0) must be distinct."
        )
    return {"transport_auth": "OIDC_OK", "end_user_auth": "OAUTH2_OK"}


def validate_transition(current: str, target: str) -> bool:
    """Validate Agent Gallery lifecycle transition (`Private`/`Enabled`/`Suspended`/`Disabled`)."""
    if current not in ALLOWED_GALLERY_TRANSITIONS:
        raise ValueError(f"Unknown current state {current!r}; valid: {GALLERY_STATES}.")
    if target not in ALLOWED_GALLERY_TRANSITIONS:
        raise ValueError(f"Unknown target state {target!r}; valid: {GALLERY_STATES}.")
    if target not in ALLOWED_GALLERY_TRANSITIONS[current]:
        raise ValueError(f"Disallowed Agent Gallery transition: {current} -> {target}.")
    return True


def check_daily_quota(edition: str, created_today: int) -> dict[str, Any]:
    """Evaluate Gemini Enterprise edition daily agent-creation quota."""
    if edition not in DAILY_CREATION_QUOTAS:
        raise ValueError(f"Unknown edition {edition!r}; valid: {sorted(DAILY_CREATION_QUOTAS)}.")
    if created_today < 0:
        raise ValueError("`created_today` must be >= 0.")
    limit = DAILY_CREATION_QUOTAS[edition]
    remaining = max(0, limit - created_today)
    return {
        "edition": edition,
        "daily_limit": limit,
        "created_today": created_today,
        "remaining": remaining,
        "allowed": created_today < limit,
    }


def run_live_readiness(cfg: KcAiConfig) -> dict[str, Any]:
    """Inspect local `agents-cli` version and `GEMINI_ENTERPRISE_APP_ID` without mutating prod."""
    cli_path = shutil.which("agents-cli")
    cli_info: dict[str, Any]
    if cli_path is None:
        cli_info = {"installed": False, "required_min": "1.15.0"}
    else:
        proc = subprocess.run(  # noqa: S603
            [cli_path, "--version"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        raw_out = (proc.stdout or proc.stderr).strip()
        try:
            ver = assert_agents_cli_supported(raw_out)
            cli_info = {"installed": True, "version": ".".join(map(str, ver)), "supported": True}
        except ValueError as exc:
            cli_info = {"installed": True, "raw": raw_out, "supported": False, "error": str(exc)}

    app_id = os.environ.get("GEMINI_ENTERPRISE_APP_ID", "").strip()
    ge_loc = os.environ.get("GEMINI_ENTERPRISE_LOCATION", cfg.location).strip() or "global"
    return {
        "project": cfg.masked_project_id,
        "agents_cli": cli_info,
        "gemini_enterprise_app_configured": bool(app_id),
        "publish_command_preview": (
            build_publish_command(cfg.masked_project_id, ge_loc, app_id) if app_id else None
        ),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print A2A card & publish plan.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline version/auth/quota checks.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        proj_label = cfg.masked_project_id if cfg.is_valid_project else "example-project"
        card = build_a2a_agent_card(
            agent_id="kc-ai-certified-analyst",
            display_name="KC AI Certified Analyst",
            service_url="https://kc-ai-analyst-example.us-central1.run.app",
        )
        cmd = build_publish_command(proj_label, "global", "kc-ai-ge-app")
        # Construct non-secret structural examples for dual-header verification.
        header_check = validate_dual_headers(
            {
                "X-Serverless-Authorization": "Bearer example-oidc-invoker-assertion",
                "Authorization": "Bearer example-oauth2-delegated-grant",
            }
        )
        assert assert_agents_cli_supported("agents-cli 1.15.0") == (1, 15, 0)
        assert validate_transition("Private", "Enabled")
        assert validate_transition("Enabled", "Suspended")
        assert validate_transition("Suspended", "Enabled")
        quotas = [check_daily_quota(ed, 0) for ed in ("Standard", "Plus", "Frontline")]
        report = {
            "lesson": "07.2",
            "min_agents_cli_version": "1.15.0",
            "publish_command": " ".join(cmd),
            "agent_card": card,
            "dual_header_check": header_check,
            "gallery_lifecycle_states": list(GALLERY_STATES),
            "daily_creation_quotas": quotas,
        }
        print(json.dumps(report, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(run_live_readiness(cfg), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
