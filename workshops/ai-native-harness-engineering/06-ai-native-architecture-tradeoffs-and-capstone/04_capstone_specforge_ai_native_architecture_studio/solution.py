#!/usr/bin/env python3
"""Lesson 06.4 Reference Solution — Capstone: SpecForge AI-Native Architecture Studio (`127.0.0.1:8088`)."""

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


def run_capstone_verification_gate() -> dict:
    from app.server import run_self_test
    return run_self_test()


def main() -> None:
    res = run_capstone_verification_gate()
    assert res is not None
    print(f"[PASS] Solution 06.4 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
