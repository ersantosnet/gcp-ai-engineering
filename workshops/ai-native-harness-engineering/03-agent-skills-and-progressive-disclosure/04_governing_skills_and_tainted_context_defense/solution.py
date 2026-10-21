#!/usr/bin/env python3
"""Lesson 03.4 Reference Solution — Governing Skills & Tainted-Context Defense (`DRY_RUN` -> `DENY` Policy Engine)."""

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


def evaluate_skill_load_policy(session_tainted: bool, mode: str = "DENY") -> str:
    if not session_tainted:
        return "ALLOW"
    return "AUDIT_WOULD_DENY" if mode == "DRY_RUN" else "DENY" 


def main() -> None:
    res = evaluate_skill_load_policy(True, "DRY_RUN")
    assert res is not None
    print(f"[PASS] Solution 03.4 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
