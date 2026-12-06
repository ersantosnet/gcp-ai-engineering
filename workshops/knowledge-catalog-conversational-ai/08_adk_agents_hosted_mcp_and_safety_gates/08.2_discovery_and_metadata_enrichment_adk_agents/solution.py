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
"""Lesson 08.2 reference solution: NestedAgentLoader guard, reranker & HITL enrichment."""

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

from adk_agents.enrichment_agent.agent import (  # noqa: E402
    compute_metadata_diff,
    submit_overview_change_request,
)
from kc_ai_lab.catalog_ops import (  # noqa: E402
    MAX_LOOKUP_CONTEXT_RESOURCES,
    build_bigquery_entry_name,
)
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.datasets import (  # noqa: E402
    CERTIFIED_TABLES,
    RESTRICTED_TABLES,
    TRAP_TABLES,
)


def validate_adk_package_path(agent_py_path: Path, workshop_root: Path) -> bool:
    """Return True iff every parent folder relative to `workshop_root` is identifier-safe."""
    rel_parts = agent_py_path.resolve().relative_to(workshop_root.resolve()).parts[:-1]
    return bool(rel_parts) and all(
        seg.isidentifier() and not seg[0].isdigit() and "." not in seg for seg in rel_parts
    )


def rerank_discovery_candidates(
    candidates: Sequence[Mapping[str, Any]],
    *,
    max_resources: int = MAX_LOOKUP_CONTEXT_RESOURCES,
) -> list[dict[str, Any]]:
    """Filter out trap/PII tables, prioritize `CERTIFIED_TABLES`, and cap at `<= 10` entries."""
    cap = min(max(1, max_resources), MAX_LOOKUP_CONTEXT_RESOURCES)
    filtered = [
        dict(c)
        for c in candidates
        if str(c.get("table", "")).split(".")[-1].lower() not in (TRAP_TABLES | RESTRICTED_TABLES)
        and str(c.get("table", "")).strip()
    ]
    filtered.sort(
        key=lambda c: (
            1 if str(c["table"]).split(".")[-1].lower() in CERTIFIED_TABLES else 0,
            float(c.get("score", c.get("semantic_score", 0.0))),
        ),
        reverse=True,
    )
    return filtered[:cap]


def prepare_hitl_enrichment(
    entry_name: str,
    current_overview: str,
    proposed_overview: str,
    summary: str,
) -> dict[str, Any]:
    """Generate a unified diff and an unapproved `changeRequest` preview (zero direct mutation)."""
    diff = compute_metadata_diff(current_overview, proposed_overview)
    if not diff["has_changes"]:
        return {"status": "NO_CHANGES", "diff": diff, "change_request": None}
    preview = submit_overview_change_request(
        entry_name=entry_name,
        proposed_overview=proposed_overview,
        summary=summary,
        approved=False,
    )
    return {"status": preview["status"], "diff": diff, "change_request": preview}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan.")
    parser.add_argument("--dry-run", action="store_true", help="Self-verify solution offline.")
    parser.parse_args(list(argv) if argv is not None else None)

    assert validate_adk_package_path(
        WORKSHOP_ROOT / "adk_agents" / "discovery_agent" / "agent.py", WORKSHOP_ROOT
    )
    assert not validate_adk_package_path(Path(__file__).with_name("agent.py"), WORKSHOP_ROOT)

    ranked = rerank_discovery_candidates(
        [
            {"table": "tmp_retail_revenue_dump_v2", "score": 0.99},
            {"table": "thelook_users_copy", "score": 0.95},
            {"table": "fintech_loan_ledger", "score": 0.84},
            {"table": "thelook_orders_copy", "score": 0.90},
        ]
    )
    assert [r["table"] for r in ranked] == ["fintech_loan_ledger", "thelook_orders_copy"]

    cfg = load_config()
    label = cfg.masked_project_id if cfg.is_valid_project else "example-project"
    entry = build_bigquery_entry_name(label, cfg.bq_location, "kc_ai_workshop", "fintech_loan_ledger")
    res = prepare_hitl_enrichment(
        entry,
        "Loan ledger table.\n",
        "Certified loan ledger (`dpd_bkt_cd='B4'` OR `woff_flg=1` = regulatory default).\n",
        "Add regulatory default definition.",
    )
    assert res["status"] == "PENDING_HITL_APPROVAL"
    print(
        json.dumps(
            {
                "lesson": "08.2",
                "status": "verified",
                "ranked_tables": [r["table"] for r in ranked],
                "hitl_status": res["status"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
