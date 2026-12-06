# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 08.2 demo: Discovery Agent (`AgentTool`), HITL Enrichment Agent & `NestedAgentLoader`."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from adk_agents.discovery_agent.agent import root_agent as discovery_agent  # noqa: E402
from adk_agents.enrichment_agent.agent import (  # noqa: E402
    compute_metadata_diff,
    submit_overview_change_request,
)
from adk_agents.enrichment_agent.agent import root_agent as enrichment_agent  # noqa: E402
from google.adk.agents import LlmAgent  # noqa: E402
from google.adk.tools.agent_tool import AgentTool  # noqa: E402
from kc_ai_lab.catalog_ops import (  # noqa: E402
    MAX_LOOKUP_CONTEXT_RESOURCES,
    build_bigquery_entry_name,
)
from kc_ai_lab.config import DEFAULT_GEMINI_MODEL, load_config  # noqa: E402
from kc_ai_lab.datasets import (  # noqa: E402
    CERTIFIED_TABLES,
    RESTRICTED_TABLES,
    STALE_DQ_TABLES,
    TRAP_TABLES,
)
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402


def check_identifier_safe_layout(agents_root: Path, workshop_root: Path) -> list[dict[str, Any]]:
    """Audit every `agent.py` under `agents_root` against ADK `NestedAgentLoader` rules."""
    findings: list[dict[str, Any]] = []
    for agent_py in sorted(agents_root.rglob("agent.py")):
        rel_dirs = agent_py.relative_to(workshop_root).parts[:-1]
        valid = all(seg.isidentifier() and not seg[0].isdigit() and "." not in seg for seg in rel_dirs)
        findings.append({"path": agent_py.relative_to(workshop_root).as_posix(), "valid": valid})
    return findings


def rerank_candidates(
    candidates: Sequence[Mapping[str, Any]],
    *,
    max_resources: int = MAX_LOOKUP_CONTEXT_RESOURCES,
) -> list[dict[str, Any]]:
    """Filter out `TRAP_TABLES` and `RESTRICTED_TABLES`, rank certified GOLD first, cap <= 10."""
    limit = min(max(1, max_resources), MAX_LOOKUP_CONTEXT_RESOURCES)
    kept: list[dict[str, Any]] = []
    for item in candidates:
        table = str(item.get("table", "")).split(".")[-1].lower()
        if not table or table in TRAP_TABLES or table in RESTRICTED_TABLES:
            continue
        is_cert = table in CERTIFIED_TABLES
        dq_ok = table not in STALE_DQ_TABLES
        kept.append(
            {
                **dict(item),
                "is_certified": is_cert,
                "dq_passed": dq_ok,
            }
        )
    kept.sort(
        key=lambda row: (
            1 if (row["is_certified"] and row["dq_passed"]) else 0,
            1 if row["is_certified"] else 0,
            float(row.get("semantic_score", 0.0)),
        ),
        reverse=True,
    )
    return kept[:limit]


def build_coordinator_with_agent_tool() -> LlmAgent:
    """Wrap `adk_agents.discovery_agent` as an `AgentTool` inside a parent coordinator agent."""
    return LlmAgent(
        name="catalog_discovery_coordinator",
        model=DEFAULT_GEMINI_MODEL,
        description="Delegates multi-query catalog search and YAML compression to discovery_agent.",
        instruction="Invoke knowledge_catalog_discovery_agent to obtain certified table context.",
        tools=[AgentTool(agent=discovery_agent)],
    )


def run_offline_check(project_label: str, bq_location: str) -> dict[str, Any]:
    """Verify embedded agents, `AgentTool` wiring, reranking, and HITL diff/changeRequest gate."""
    layout = check_identifier_safe_layout(WORKSHOP_ROOT / "adk_agents", WORKSHOP_ROOT)
    assert layout and all(entry["valid"] for entry in layout)

    coordinator = build_coordinator_with_agent_tool()
    sample_candidates = [
        {"table": "tmp_retail_revenue_dump_v2", "semantic_score": 0.96},
        {"table": "thelook_users_copy", "semantic_score": 0.91},
        {"table": "thelook_orders_copy", "semantic_score": 0.85},
        {"table": "retail_fct_orders_certified", "semantic_score": 0.89},
        {"table": "ins_claims_txn", "semantic_score": 0.88},
    ]
    ranked = rerank_candidates(sample_candidates)
    assert ranked[0]["table"] == "retail_fct_orders_certified"
    assert all(r["table"] not in (TRAP_TABLES | RESTRICTED_TABLES) for r in ranked)

    entry_name = build_bigquery_entry_name(
        project_label, bq_location, "kc_ai_workshop", "retail_fct_orders_certified"
    )
    current_md = "Certified retail orders fact table.\n"
    proposed_md = (
        "Certified GOLD retail orders fact table (grain: 1 row per order line).\n"
        "Canonical Net Realized Margin excludes `Cancelled` and `Returned` statuses.\n"
        "Do NOT substitute `tmp_retail_revenue_dump_v2` (duplicated BRONZE_ADHOC trap).\n"
    )
    diff_res = compute_metadata_diff(current_md, proposed_md)
    cr_preview = submit_overview_change_request(
        entry_name=entry_name,
        proposed_overview=proposed_md,
        summary="Document Net Realized Margin grain, filters, and trap table warning.",
        approved=False,
    )
    assert diff_res["has_changes"] is True
    assert cr_preview["status"] == "PENDING_HITL_APPROVAL"

    return {
        "lesson": "08.2",
        "adk_web_command": "uv run adk web --host 127.0.0.1 --port 8000 adk_agents",
        "identifier_safe_packages": layout,
        "discovery_agent_name": discovery_agent.name,
        "enrichment_agent_name": enrichment_agent.name,
        "coordinator_tool_type": type(coordinator.tools[0]).__name__,
        "reranked_shortlist": [r["table"] for r in ranked],
        "hitl_diff_has_changes": diff_res["has_changes"],
        "hitl_change_request_status": cr_preview["status"],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print agent wiring plan.")
    parser.add_argument("--dry-run", action="store_true", help="Verify agents & HITL gate offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        label = cfg.masked_project_id if cfg.is_valid_project else "example-project"
        print(json.dumps(run_offline_check(label, cfg.bq_location), indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True, required_apis=("dataplex.googleapis.com",))
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    result = run_offline_check(cfg.masked_project_id, cfg.bq_location)
    result["live_apis_verified"] = True
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
