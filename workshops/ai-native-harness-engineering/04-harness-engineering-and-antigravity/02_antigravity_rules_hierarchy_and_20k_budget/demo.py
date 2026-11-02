#!/usr/bin/env python3
"""Lesson 04.2 Demo — Antigravity 7-Level Rules Hierarchy, `.agents/` vs. `.gemini/`, `24KB` Cap & `20,000`-Token Budget Engine."""

from __future__ import annotations

import json
from pathlib import Path
import sys

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import (
    CUSTOMIZATION_DOT_DIRS,
    EIGHT_PRIMITIVES,
    RuleEntry,
    benchmark_cli_skills_mcp,
    classify_customization_path,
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
    assert CUSTOMIZATION_DOT_DIRS == (".agents", ".agent")
    path_checks = {
        "workspace_agents_dir": classify_customization_path(".agents/rules/01-style.md"),
        "workspace_gemini_config": classify_customization_path(".gemini/config.json"),
        "unscanned_workspace_gemini_rules": classify_customization_path(".gemini/rules/01-style.md"),
        "global_gemini_config": classify_customization_path("~/.gemini/config/rules/global.md"),
    }
    assert path_checks["workspace_agents_dir"]["auto_discovered"] is True
    assert path_checks["workspace_gemini_config"]["auto_discovered"] is True
    assert path_checks["unscanned_workspace_gemini_rules"]["auto_discovered"] is False
    assert path_checks["global_gemini_config"]["auto_discovered"] is True

    sample_rules = [
        RuleEntry("personal_override", "configs/users/dev/.agents/rules/personal.md", 1, "Personal", "always_on", "rule " * 3000),
        RuleEntry("workspace_agents", "AGENTS.md", 2, "Workspace", "always_on", "rule " * 4500),
        RuleEntry("repo_shared_arch", ".agents/rules/arch.md", 3, "Shared", "always_on", "rule " * 4500),
        RuleEntry("global_defaults", "~/.gemini/GEMINI.md", 5, "Global", "always_on", "rule " * 4500),
        RuleEntry("plugin_overflow", "~/.gemini/config/plugins/p1/rules/r.md", 6, "Plugin", "always_on", "rule " * 4500),
        RuleEntry("mcp_security", ".agents/rules/mcp.md", 2, "Workspace", "model_decision", "rule " * 2000),
    ]
    budget_report = discover_and_budget_rules(sample_rules, token_budget=20_000)
    assert budget_report["demoted_rules_count"] >= 1
    assert budget_report["used_startup_tokens"] <= 20_000
    budget_report["path_classification_checks"] = path_checks
    return budget_report


def main() -> None:
    args = parse_cli_flags("04.2 — Antigravity 7-Level Rules Hierarchy, `24KB` Cap & `20,000`-Token Budget Engine")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 04.2 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
