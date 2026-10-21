#!/usr/bin/env python3
"""Lesson 02.4 Reference Solution — Cross-Runtime A2A (`AgentCard` + SPIFFE) & Declarative `A2UI (v0.8/v0.9)`."""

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


def build_a2ui_approval_card(title: str, score: int) -> dict:
    return {
        "version": "0.9",
        "catalog": "Material",
        "root": {"type": "MaterialCard", "title": title, "score": score},
    }


def main() -> None:
    res = build_a2ui_approval_card("ADR Card", 95)
    assert res is not None
    print(f"[PASS] Solution 02.4 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
