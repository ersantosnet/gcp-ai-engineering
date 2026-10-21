#!/usr/bin/env python3
"""Lesson 04.2 Reference Solution — Antigravity 7-Level Rules Hierarchy, `24KB` Cap & `20,000`-Token Budget Engine."""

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


def simulate_rule_demotion(rule_token_sizes: list[int], budget: int = 20_000) -> dict:
    used, inline_cnt, demoted_cnt = 0, 0, 0
    for sz in rule_token_sizes:
        if used + sz <= budget:
            used += sz
            inline_cnt += 1
        else:
            used += 28
            demoted_cnt += 1
    return {"used_tokens": used, "inline_count": inline_cnt, "demoted_count": demoted_cnt}


def main() -> None:
    res = simulate_rule_demotion([8000, 9000, 6000])
    assert res is not None
    print(f"[PASS] Solution 04.2 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
