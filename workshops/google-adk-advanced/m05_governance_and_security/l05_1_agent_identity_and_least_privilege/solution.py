# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l05_1: SPIFFE Agent Identity principals and config validation."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from typing import Any

from adk_lab.offline import activate_offline_mode, is_offline_mode


def format_spiffe_agent_principal(
    org_id: str,
    project_number: str,
    location: str,
    engine_id: str,
) -> str:
    """Return a validated org-scoped SPIFFE Agent Identity principal."""
    vals = [org_id.strip(), project_number.strip(), location.strip(), engine_id.strip()]
    if any(not v for v in vals):
        raise ValueError("org_id, project_number, location, and engine_id must all be non-empty.")
    if vals[2].lower() == "global":
        raise ValueError("Agent Runtime Engines require a concrete region (e.g., us-central1), not 'global'.")
    return (
        f"principal://agents.global.org-{vals[0]}.system.id.goog/resources/aiplatform/"
        f"projects/{vals[1]}/locations/{vals[2]}/reasoningEngines/{vals[3]}"
    )


def validate_engine_identity_config(config_dict: dict[str, Any]) -> bool:
    """Enforce `identity_type == 'AGENT_IDENTITY'` and prohibit static key fields."""
    if config_dict.get("identity_type") != "AGENT_IDENTITY":
        raise ValueError("Engine config must set identity_type='AGENT_IDENTITY' at creation time.")
    for key in config_dict:
        low = str(key).lower()
        if "service_account_key" in low or "private_key" in low or "json_key" in low:
            raise ValueError(f"Static credential field '{key}' is prohibited; use keyless Agent Identity.")
    return True


def run_checks(offline: bool = True) -> None:
    spiffe = format_spiffe_agent_principal("ORG123", "111222333", "us-central1", "ENG99")
    assert spiffe == (
        "principal://agents.global.org-ORG123.system.id.goog/resources/aiplatform/"
        "projects/111222333/locations/us-central1/reasoningEngines/ENG99"
    )
    assert validate_engine_identity_config({"identity_type": "AGENT_IDENTITY", "region": "us-central1"}) is True
    for bad in [{"identity_type": "DEFAULT_SA"}, {"identity_type": "AGENT_IDENTITY", "private_key": "x"}]:
        try:
            validate_engine_identity_config(bad)
        except ValueError:
            continue
        raise AssertionError(f"Expected ValueError for invalid identity config: {bad}")
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l05_1 solution checks passed: spiffe={spiffe}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l05_1 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    activate_offline_mode(True)
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
