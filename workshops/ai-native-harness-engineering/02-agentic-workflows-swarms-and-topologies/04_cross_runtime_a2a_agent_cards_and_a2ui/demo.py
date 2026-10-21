#!/usr/bin/env python3
"""Lesson 02.4 Demo — Cross-Runtime A2A (`AgentCard` + SPIFFE) & Declarative `A2UI (v0.8/v0.9)`."""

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
    agent_card = {
        "name": "specforge-remote-auditor",
        "protocolVersion": "0.2.6",
        "url": "https://specforge.internal.example/a2a",
        "spiffeIdentity": "principal://agents.global.org-123.system.id.goog/resources/agents/specforge-auditor",
        "capabilities": {"streaming": True, "a2uiVersion": "0.9"},
    }
    a2ui_payload = {
        "version": "0.9",
        "catalog": "Material",
        "root": {
            "type": "MaterialCard",
            "title": "ADR Governance Approval",
            "children": [
                {"type": "MaterialTable", "columns": ["Pillar", "Score"], "rows": [["Determinism", "20/20"]]},
                {"type": "ChoicePicker", "id": "decision", "options": ["Approve", "Request Changes"]},
            ],
        },
    }
    assert agent_card["spiffeIdentity"].startswith("principal://")
    result = {"agent_card": agent_card, "a2ui_surface": a2ui_payload}
    return result


def main() -> None:
    args = parse_cli_flags("02.4 — Cross-Runtime A2A (`AgentCard` + SPIFFE) & Declarative `A2UI (v0.8/v0.9)`")
    out = run_demo()
    mode = "dry-run" if args.dry_run else "live"
    print(f"[PASS] Lesson 02.4 ({mode}): {json.dumps(out, default=str)[:240]}")


if __name__ == "__main__":
    main()
