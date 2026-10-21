#!/usr/bin/env python3
"""Lesson 04.4 Demo — Custom Agents, Plugin Bundles (`plugin.json`), Runnable UI Sidecars & `agentapi`."""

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
    import subprocess, sys
    plugin_meta = json.loads((WORKSHOP_ROOT / "harness_pack" / "plugin.json").read_text(encoding="utf-8"))
    sidecar_script = WORKSHOP_ROOT / "harness_pack" / "sidecars" / "harness_inspector" / "server.py"
    sidecar_out = json.loads(subprocess.check_output([sys.executable, str(sidecar_script), "--self-test"], text=True))
    assert plugin_meta["name"] == "ai-native-harness-pack"
    assert sidecar_out["rules_budget_limit_tokens"] == 20_000
    result = {"plugin": plugin_meta, "sidecar_status": sidecar_out}
    return result


def main() -> None:
    args = parse_cli_flags("04.4 — Custom Agents, Plugin Bundles (`plugin.json`), Runnable UI Sidecars & `agentapi`")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 04.4 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
