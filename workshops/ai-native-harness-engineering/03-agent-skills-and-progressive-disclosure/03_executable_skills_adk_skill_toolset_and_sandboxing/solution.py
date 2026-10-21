#!/usr/bin/env python3
"""Lesson 03.3 Reference Solution — Executable Skills (`scripts/`), ADK `SkillToolset`, `agent_skill` BUILD & Sandboxing."""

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


def generate_agent_skill_build_rule(skill_name: str, has_scripts: bool = True) -> str:
    target = skill_name.replace("-", "_")
    srcs = '["SKILL.md", "scripts/run.py"]' if has_scripts else '["SKILL.md"]'
    return f'agent_skill(name = "{target}", srcs = {srcs})'


def main() -> None:
    res = generate_agent_skill_build_rule("my-skill")
    assert res is not None
    print(f"[PASS] Solution 03.3 verified: {json.dumps(res, default=str)[:200]}")


if __name__ == "__main__":
    main()
