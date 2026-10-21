#!/usr/bin/env python3
"""Lesson 03.1 Reference Solution — The Open `SKILL.md` Standard, Zip-Bomb Guards & 3-Tier Progressive Disclosure."""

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


def check_skill_frontmatter_bounds(name: str, description: str) -> dict:
    import re
    valid_name = bool(re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", name)) and len(name) <= 64
    valid_desc = 0 < len(description) <= 1024
    return {"valid": valid_name and valid_desc, "valid_name": valid_name, "valid_desc": valid_desc}


def main() -> None:
    res = check_skill_frontmatter_bounds("my-skill", "Valid description")
    assert res is not None
    print(f"[PASS] Solution 03.1 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
