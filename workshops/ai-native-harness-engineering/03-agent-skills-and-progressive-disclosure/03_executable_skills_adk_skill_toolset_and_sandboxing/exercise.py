#!/usr/bin/env python3
"""Lesson 03.3 Exercise — Executable Skills (`scripts/`), ADK `SkillToolset`, `agent_skill` BUILD & Sandboxing."""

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


def generate_agent_skill_build_rule(skill_name: str, has_scripts: bool = True) -> str:
    """TODO: Generate a monorepo agent_skill(...) BUILD target string."""
    raise NotImplementedError("TODO: Format agent_skill BUILD target.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    generate_agent_skill_build_rule("my-skill")


if __name__ == "__main__":
    main()
