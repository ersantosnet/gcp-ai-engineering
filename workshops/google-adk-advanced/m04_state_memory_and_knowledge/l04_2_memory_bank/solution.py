# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l04_2: Choosing between preload_memory and load_memory."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from adk_lab.offline import activate_offline_mode, is_offline_mode


def select_memory_tool_mode(latency_budget_ms: int, always_need_context: bool) -> str:
    """Return `"preload_memory"` for always-on context within budget, else `"load_memory"`."""
    if latency_budget_ms <= 0:
        raise ValueError("latency_budget_ms must be positive.")
    if always_need_context and latency_budget_ms >= 200:
        return "preload_memory"
    return "load_memory"


def format_memory_scope(app_name: str, user_id: str) -> dict[str, str]:
    """Return a validated Memory Bank `(app_name, user_id)` isolation scope."""
    clean_app = app_name.strip()
    clean_user = user_id.strip()
    if not clean_app or not clean_user or any(ch.isspace() for ch in clean_app + clean_user):
        raise ValueError("app_name and user_id must be non-empty identifiers without whitespace.")
    return {"app_name": clean_app, "user_id": clean_user}


def run_checks(offline: bool = True) -> None:
    assert select_memory_tool_mode(300, True) == "preload_memory"
    assert select_memory_tool_mode(150, True) == "load_memory"
    assert select_memory_tool_mode(400, False) == "load_memory"
    scope = format_memory_scope("thelook_app", "merchandising_lead_01")
    assert scope == {"app_name": "thelook_app", "user_id": "merchandising_lead_01"}
    try:
        format_memory_scope("bad app", "u1")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for whitespace in app_name.")
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l04_2 solution checks passed: scope={scope}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l04_2 reference solution.")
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
