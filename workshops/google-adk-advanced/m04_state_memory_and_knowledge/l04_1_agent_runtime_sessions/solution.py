# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l04_1: Agent Runtime session URIs and user-scoped filters."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from typing import Any

from adk_lab.offline import activate_offline_mode, is_offline_mode


def build_session_service_uri(project_id: str, location: str, engine_id: str) -> str:
    """Build a regional `agentengine://` URI for VertexAiSessionService."""
    proj = project_id.strip()
    loc = location.strip()
    eng = engine_id.strip().rsplit("/", 1)[-1]
    if not proj or not loc or not eng:
        raise ValueError("project_id, location, and engine_id must all be non-empty.")
    if loc.lower() == "global":
        raise ValueError("Agent Runtime Sessions require a concrete regional location (e.g., us-central1), not 'global'.")
    return f"agentengine://projects/{proj}/locations/{loc}/reasoningEngines/{eng}"


def merge_user_filters(state: dict[str, Any], key: str, value: str) -> dict[str, Any]:
    """Return a copy of `state` storing `value` under a normalized `user:filter_<key>` key."""
    norm_key = key.strip().lower().removeprefix("user:").removeprefix("filter_").replace(" ", "_")
    norm_val = value.strip()
    if not norm_key or not norm_val:
        raise ValueError("Both filter key and value must be non-empty.")
    updated = dict(state)
    updated[f"user:filter_{norm_key}"] = norm_val
    return updated


def run_checks(offline: bool = True) -> None:
    uri = build_session_service_uri("my-project-id", "us-central1", "1234567890")
    assert uri == "agentengine://projects/my-project-id/locations/us-central1/reasoningEngines/1234567890"
    try:
        build_session_service_uri("my-project-id", "global", "1234567890")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for global Agent Engine location.")

    merged = merge_user_filters({"session_note": "q4"}, "Region", "US")
    merged = merge_user_filters(merged, "user:filter_category", "Outerwear & Coats")
    assert merged["user:filter_region"] == "US"
    assert merged["user:filter_category"] == "Outerwear & Coats"
    assert merged["session_note"] == "q4"
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l04_1 solution checks passed: {uri}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l04_1 reference solution.")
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
