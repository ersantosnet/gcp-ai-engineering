#!/usr/bin/env python3
"""Dual-Transport FastMCP Server (`harness_pack/mcp_server/server.py`).

Supports:
1. Local `stdio` transport (`--transport stdio`)
2. Stateless `Streamable HTTP` (`/mcp`, `2026-07-28` spec headers)
3. MCP Server Primitives: Tools (`evaluate_pareto_architecture`, `audit_kv_prefix_layout`,
   `federated_query_preview`), Resources (`harness://rules/budget`, `harness://matrix/8-primitives`),
   and Prompts (`architecture_review_prompt`).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from mcp.server.fastmcp import FastMCP

SERVER_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = SERVER_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import (
    EIGHT_PRIMITIVES,
    recommend_architecture,
    simulate_prefix_cache_turns,
)

mcp = FastMCP("harness-architecture-mcp")


@mcp.tool()
def evaluate_pareto_architecture(
    max_p99_latency_ms: float = 2000.0,
    max_monthly_cost_usd: float = 350.0,
    min_pass_rate: float = 0.96,
) -> dict[str, Any]:
    """Recommend the Pareto-optimal AI-Native architecture satisfying latency, cost, and pass-rate bounds."""
    rec = recommend_architecture(
        max_p99_latency_ms=max_p99_latency_ms,
        max_monthly_cost_usd=max_monthly_cost_usd,
        min_pass_rate=min_pass_rate,
    )
    return {
        "recommended": rec["recommended"],
        "feasible_count": rec["feasible_count"],
    }


@mcp.tool()
def audit_kv_prefix_layout(inject_timestamp_at_top: bool = False) -> dict[str, Any]:
    """Simulate 64-token KV-cache block hits for a prompt layout."""
    static_prefix = " ".join(f"rule_tok_{i}" for i in range(640))
    turns = [
        "Turn 1: Explain SKILL.md progressive disclosure",
        "Turn 2: Compare stdio vs Streamable HTTP",
        "Turn 3: Check Stop hook contract",
        "Turn 4: Evaluate Pareto latency bounds",
        "Turn 5: Inspect Agent Gateway SPIFFE ABAC",
        "Turn 6: Verify zero native browser alerts",
    ]
    sim = simulate_prefix_cache_turns(
        static_prefix=static_prefix,
        dynamic_turn_messages=turns,
        inject_timestamp_at_top=inject_timestamp_at_top,
    )
    return {
        "layout_name": sim.layout_name,
        "cache_hit_rate": sim.cache_hit_rate,
        "cached_prefill_ms": sim.cached_prefill_ms,
        "cost_usd_per_1k_sessions": sim.cost_usd_per_1k_sessions,
    }


@mcp.tool()
def federated_query_preview(
    engine: str = "BigQuery",
    principal_spiffe: str = "principal://agents.global.org-123.system.id.goog/resources/agents/specforge-router",
) -> dict[str, Any]:
    """Simulate zero-copy Federated Query execution over BigQuery, Spanner, Cloud SQL, or AlloyDB."""
    supported = {"BigQuery", "Spanner", "Cloud SQL", "AlloyDB"}
    allowed = engine in supported and principal_spiffe.startswith("principal://")
    return {
        "engine": engine,
        "federated_zero_copy": True,
        "per_user_oauth21_delegated": True,
        "spiffe_principal": principal_spiffe,
        "abac_decision": "ALLOW" if allowed else "DENY",
    }


@mcp.resource("harness://rules/budget")
def get_rules_budget_resource() -> str:
    """Read-only resource returning Antigravity's 20,000-token rules budget & 24KB cap specification."""
    return json.dumps(
        {
            "max_rule_file_bytes": 24_000,
            "default_rules_budget_tokens": 20_000,
            "overflow_behavior": "demoted_to_pointer",
        },
        indent=2,
    )


@mcp.resource("harness://matrix/8-primitives")
def get_eight_primitives_resource() -> str:
    """Read-only resource returning the Master 8-Primitive Decision Matrix."""
    return json.dumps(EIGHT_PRIMITIVES, indent=2)


@mcp.prompt()
def architecture_review_prompt(service_name: str, target_sla_ms: int = 2000) -> str:
    """Structured prompt template for reviewing an AI-Native service design."""
    return (
        f"Review the AI-Native service '{service_name}' with target p99 SLA <= {target_sla_ms}ms "
        "against the 4-Plane Stack, 8-Primitive Matrix, and OWASP Agentic Top 10 (ASI02/03/08/10)."
    )


def run_self_test() -> dict[str, Any]:
    """Verify Tools, Resources, and Prompts in-process for fast <1s test verification."""
    pareto = evaluate_pareto_architecture(max_p99_latency_ms=2000.0, max_monthly_cost_usd=300.0, min_pass_rate=0.96)
    kv_good = audit_kv_prefix_layout(inject_timestamp_at_top=False)
    kv_bad = audit_kv_prefix_layout(inject_timestamp_at_top=True)
    fed = federated_query_preview(engine="BigQuery")
    res_budget = json.loads(get_rules_budget_resource())
    prompt_txt = architecture_review_prompt("SpecForge", 1800)
    return {
        "server": "harness-architecture-mcp",
        "recommended_arch": pareto["recommended"]["arch_id"],
        "kv_good_hit_rate": kv_good["cache_hit_rate"],
        "kv_bad_hit_rate": kv_bad["cache_hit_rate"],
        "federated_abac": fed["abac_decision"],
        "rules_budget_tokens": res_budget["default_rules_budget_tokens"],
        "prompt_length": len(prompt_txt),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Harness Architecture FastMCP Server")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic self-test and print JSON")
    args = parser.parse_args()

    if args.self_test:
        print(json.dumps(run_self_test(), indent=2))
        return

    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
