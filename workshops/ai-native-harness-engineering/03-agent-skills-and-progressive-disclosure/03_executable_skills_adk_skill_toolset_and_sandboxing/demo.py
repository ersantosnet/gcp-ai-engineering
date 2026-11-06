#!/usr/bin/env python3
"""Lesson 03.3 Demo — Executable Skills (`scripts/`), ADK `SkillToolset`, `agent_skill` BUILD & Sandboxing."""

from __future__ import annotations

import json
from pathlib import Path
import sys

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import (
    EIGHT_PRIMITIVES,
    RuleEntry,
    benchmark_cli_skills_mcp,
    compound_reliability,
    compute_pareto_frontier,
    compute_skill_disclosure_tokens,
    discover_and_budget_rules,
    parse_cli_flags,
    recommend_architecture,
    score_8_primitives,
    simulate_prefix_cache_turns,
    simulate_workflow_vs_agent,
    validate_skill_archive,
    validate_skill_directory,
)


def run_demo() -> dict:
    try:
        from google.adk.skills import load_skills_from_dir
    except ImportError:
        from google.adk.skills import load_skill_from_dir

        def load_skills_from_dir(skills_dir: Path) -> list:
            return [
                load_skill_from_dir(p)
                for p in sorted(Path(skills_dir).iterdir())
                if p.is_dir() and ((p / "SKILL.md").exists() or (p / "skill.md").exists())
            ]

    from google.adk.tools.skill_toolset import SkillToolset

    skills = load_skills_from_dir(WORKSHOP_ROOT / "harness_pack" / "skills")
    toolset = SkillToolset(skills=skills)
    build_rule = 'agent_skill(name = "architecture_adr_auditor", srcs = ["SKILL.md"])'
    assert len(skills) == 3 and toolset is not None
    result = {
        "loaded_skill_names": [s.frontmatter.name for s in skills],
        "bazel_build_rule": build_rule,
        "sandbox_runtimes": ["PYTHON_DATA_SCIENCE", "SHELL", "COMPUTER_USE"],
    }
    return result


def main() -> None:
    args = parse_cli_flags("03.3 — Executable Skills (`scripts/`), ADK `SkillToolset`, `agent_skill` BUILD & Sandboxing")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 03.3 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
