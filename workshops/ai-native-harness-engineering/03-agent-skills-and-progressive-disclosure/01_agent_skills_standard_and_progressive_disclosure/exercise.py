#!/usr/bin/env python3
"""Lesson 03.1 Exercise — The Open `SKILL.md` Standard, Zip-Bomb Guards & 3-Tier Progressive Disclosure."""

from __future__ import annotations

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
    """TODO: Validate skill name (<=64, lowercase-hyphen) and description (<=1024)."""
    raise NotImplementedError("TODO: Check Skill Registry frontmatter bounds.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    check_skill_frontmatter_bounds("my-skill", "Valid description")


if __name__ == "__main__":
    main()
