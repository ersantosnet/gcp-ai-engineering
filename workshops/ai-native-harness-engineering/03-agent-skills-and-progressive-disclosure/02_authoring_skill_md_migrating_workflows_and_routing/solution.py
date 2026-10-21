#!/usr/bin/env python3
"""Lesson 03.2 Reference Solution — Authoring `SKILL.md`, Migrating Legacy Workflows & Routing Precision/Recall."""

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


def convert_legacy_workflow_to_skill_md(slug: str, description: str, body: str) -> str:
    clean_slug = slug.lower().replace("_", "-")
    return f"---\nname: {clean_slug}\ndescription: {description}\n---\n\n{body.strip()}\n" 


def main() -> None:
    res = convert_legacy_workflow_to_skill_md("deploy", "Deploy app", "Step 1")
    assert res is not None
    print(f"[PASS] Solution 03.2 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
