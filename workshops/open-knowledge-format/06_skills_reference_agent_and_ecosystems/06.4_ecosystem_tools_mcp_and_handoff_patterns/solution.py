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
"""Lesson 06.4 reference solution: Data Agent Kit capability router, compact OKF handoff builder, and FinOps savings."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.pricing import estimate_gemini_cost_usd  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
REFERENCE_AS_OF = datetime.datetime(2026, 12, 11, 0, 0, tzinfo=datetime.UTC)

_TASK_ROUTING: dict[str, tuple[str, bool, str]] = {
    "draft_context_set_notes": (
        "data_agent_kit_curate_context",
        True,
        "Supported: conversational drafting of Context Set descriptions and learnings.",
    ),
    "modify_iam_policy": (
        "terraform_infra_main_tf",
        False,
        "Unsupported in Data Agent Kit: certify entries and modify IAM via Terraform or Cloud IAM.",
    ),
    "create_glossary_term": (
        "dataplex_v1_glossary_api",
        False,
        "Unsupported in Data Agent Kit: manage Business Glossaries via Dataplex APIs.",
    ),
    "attach_bigquery_aspect": (
        "okf_lab_catalog_bridge_path_a",
        False,
        "Unsupported in Data Agent Kit: attach custom aspects to @bigquery entries via GA Path A.",
    ),
    "create_schema_join_link": (
        "dataplex_v1_entry_link_api",
        False,
        "Unsupported in Data Agent Kit: create schema-join EntryLinks via Dataplex EntryLink APIs.",
    ),
    "author_ossie_yaml": (
        "git_okf_steward_pr",
        False,
        "Unsupported in Data Agent Kit: author and SHA-256-pin Apache Ossie YAML in Git.",
    ),
}


def route_governance_task(task_kind: str) -> dict[str, Any]:
    """Route a metadata/governance task respecting Data Agent Kit (`curate-context`)'s 4 documented bounds."""
    key = task_kind.strip().lower()
    if key not in _TASK_ROUTING:
        raise ValueError(f"Unknown governance task_kind {task_kind!r}; expected one of {sorted(_TASK_ROUTING)}.")
    owner, supported_by_dak, reason = _TASK_ROUTING[key]
    return {
        "task_kind": key,
        "recommended_owner": owner,
        "supported_by_data_agent_kit": supported_by_dak,
        "reason": reason,
    }


def build_compact_okf_handoff(
    bundle_root: Path,
    concept_ids: Sequence[str],
    *,
    attested_receipts: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build a compact structured OKF handoff excluding deprecated/unknown concepts and tagging receipts."""
    wanted = set(concept_ids)
    receipts = dict(attested_receipts or {})
    entries = scan_bundle(bundle_root, current_only=True, as_of=REFERENCE_AS_OF)

    selected: list[dict[str, Any]] = []
    for entry in entries:
        if entry.concept_id not in wanted:
            continue
        receipt_id = receipts.get(entry.concept_id)
        selected.append(
            {
                "concept_id": entry.concept_id,
                "type": entry.type,
                "status": entry.status,
                "trust_tier": entry.trust_tier,
                "stale": entry.stale,
                "attested_ok": bool(receipt_id),
                "receipt_id": receipt_id,
                "summary": entry.description[:140],
            }
        )
    return {"schema": "okf-handoff/v0.3", "items": selected}


def measure_handoff_savings(
    raw_chars: int,
    handoff_chars: int,
    *,
    runs: int = 1_000,
    model: str = "gemini-3.8-flash",
) -> dict[str, float | int]:
    """Compute token reduction percentage and USD savings across `runs` via `estimate_gemini_cost_usd`."""
    if raw_chars <= 0 or handoff_chars <= 0:
        raise ValueError("`raw_chars` and `handoff_chars` must be positive.")
    raw_tokens = max(1, raw_chars // 4)
    handoff_tokens = max(1, handoff_chars // 4)
    reduction_pct = round((1.0 - (handoff_tokens / raw_tokens)) * 100.0, 2)
    raw_cost = runs * estimate_gemini_cost_usd(model, input_tokens=raw_tokens, output_tokens=0)
    handoff_cost = runs * estimate_gemini_cost_usd(model, input_tokens=handoff_tokens, output_tokens=0)
    return {
        "raw_tokens": raw_tokens,
        "handoff_tokens": handoff_tokens,
        "reduction_pct": reduction_pct,
        "raw_cost_usd": round(raw_cost, 4),
        "handoff_cost_usd": round(handoff_cost, 4),
        "saved_usd": round(raw_cost - handoff_cost, 4),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 06.4 reference solution")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args(list(argv) if argv is not None else None)

    routes = {
        k: route_governance_task(k)
        for k in (
            "draft_context_set_notes",
            "modify_iam_policy",
            "create_glossary_term",
            "attach_bigquery_aspect",
            "create_schema_join_link",
            "author_ossie_yaml",
        )
    }
    handoff = build_compact_okf_handoff(
        BUNDLE_V03_DIR,
        [
            "tables/orders",
            "metrics/gross-margin",
            "metrics/gross-margin-legacy",  # deprecated -> excluded automatically
            "computations/gross-margin-period",
        ],
        attested_receipts={"computations/gross-margin-period": "bq-job-20261211-001"},
    )
    savings = measure_handoff_savings(raw_chars=32_000, handoff_chars=960, runs=1_000)

    assert routes["draft_context_set_notes"]["supported_by_data_agent_kit"] is True
    assert routes["modify_iam_policy"]["supported_by_data_agent_kit"] is False
    assert routes["create_glossary_term"]["supported_by_data_agent_kit"] is False
    assert all(i["concept_id"] != "metrics/gross-margin-legacy" for i in handoff["items"])
    assert savings["reduction_pct"] > 90.0

    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "routing_summary": {
                    k: {"owner": v["recommended_owner"], "dak": v["supported_by_data_agent_kit"]}
                    for k, v in routes.items()
                },
                "handoff_items": len(handoff["items"]),
                "savings": savings,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
