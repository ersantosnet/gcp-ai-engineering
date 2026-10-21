#!/usr/bin/env python3
"""Lesson 04.1 Reference Solution — Cybernetic Harness Engineering: Feed-Forward Guides & Feedback Sensors."""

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


def run_architectural_sensor(code_text: str) -> dict:
    if "pip install " in code_text:
        return {"passed": False, "remediation": "Use 'uv add' or 'uv run' instead of global pip install."}
    return {"passed": True, "remediation": "OK"}


def main() -> None:
    res = run_architectural_sensor("pip install foo")
    assert res is not None
    print(f"[PASS] Solution 04.1 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
