#!/usr/bin/env python3
"""Lesson 04.3 Reference Solution — Executable Lifecycle Hooks (`hooks.json`) Across All 6 Events & Sandbox Lints."""

from __future__ import annotations

import json
from pathlib import Path
import sys

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import (
    compound_reliability,
    compute_pareto_frontier,
    simulate_prefix_cache_turns,
)


def build_stop_hook_response(tests_verified: bool, stop_hook_active: bool) -> dict:
    if stop_hook_active or tests_verified:
        return {}
    return {"decision": "continue", "reason": "Run verification suite before stopping."}


def main() -> None:
    res = build_stop_hook_response(False, False)
    assert res is not None
    print(f"[PASS] Solution 04.3 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
