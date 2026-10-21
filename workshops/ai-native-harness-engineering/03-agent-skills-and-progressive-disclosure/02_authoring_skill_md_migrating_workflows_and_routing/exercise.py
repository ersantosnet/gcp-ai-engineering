#!/usr/bin/env python3
"""Lesson 03.2 Exercise — Authoring `SKILL.md`, Migrating Legacy Workflows & Routing Precision/Recall."""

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


def convert_legacy_workflow_to_skill_md(slug: str, description: str, body: str) -> str:
    """TODO: Convert a legacy .agents/workflows/<slug>.md file into a valid SKILL.md string."""
    raise NotImplementedError("TODO: Emit YAML frontmatter with name + description + markdown body.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    convert_legacy_workflow_to_skill_md("deploy", "Deploy app", "Step 1")


if __name__ == "__main__":
    main()
