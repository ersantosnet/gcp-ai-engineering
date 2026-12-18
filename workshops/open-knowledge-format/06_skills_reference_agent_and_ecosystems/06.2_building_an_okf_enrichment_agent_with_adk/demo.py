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
"""Lesson 06.2 demo: ADK 2.15 okf_enricher, _SHARD_SUFFIX_RE, non-shrinkage, anti-fabrication, and lite index synthesis."""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from adk_agents.okf_enricher.agent import (  # noqa: E402
    SUMMARY_MODEL,
    plan_enrichment_write,
    preview_index_regeneration,
    root_agent,
    summarize_directory_for_index,
)
from okf_lab.parser import parse_okf_file  # noqa: E402
from okf_lab.pricing import estimate_gemini_cost_usd  # noqa: E402

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
_SHARD_SUFFIX_RE: re.Pattern[str] = re.compile(r"^(?P<prefix>.+?)(?P<suffix>\d{6,8})$")

SAMPLE_BQ_TABLES: tuple[str, ...] = (
    "events_20261101",
    "events_20261102",
    "events_20261103",
    "events_20261104",
    "audit_202610",
    "audit_202611",
    "orders",
    "order_lines",
)


def collapse_bq_table_shards(table_names: Sequence[str]) -> dict[str, list[str]]:
    """Collapse YYYYMM/YYYYMMDD BigQuery shards using `_SHARD_SUFFIX_RE` into concept targets."""
    grouped: dict[str, list[str]] = defaultdict(list)
    for name in sorted(table_names):
        m = _SHARD_SUFFIX_RE.match(name)
        concept_id = f"tables/{m.group('prefix')}" if m else f"tables/{name}"
        grouped[concept_id].append(name)
    return dict(sorted(grouped.items()))


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Exercise `adk_agents/okf_enricher/` guardrails, shard collapsing, and index preview offline."""
    orders_doc = parse_okf_file(BUNDLE_V03_DIR, BUNDLE_V03_DIR / "tables" / "orders.md")

    # 1. Safe additive update (preserves ## Schema, sources, and existing verified verbatim)
    safe_fm = copy.deepcopy(orders_doc.frontmatter)
    safe_body = (
        orders_doc.body.rstrip()
        + "\n\n## Enrichment Note\n\nPartitioned daily on `order_date` in UTC.\n"
    )
    safe_plan = plan_enrichment_write(
        "tables/orders",
        safe_fm,
        safe_body,
        bundle_path=str(BUNDLE_V03_DIR),
        dry_run=True,
    )

    # 2. Break-It 1: Drop `## Schema` -> blocked by non-shrinkage guard
    shrunk_body = "# Orders\n\nShort summary that omits the schema table.\n"
    dropped_schema = plan_enrichment_write(
        "tables/orders",
        copy.deepcopy(orders_doc.frontmatter),
        shrunk_body,
        bundle_path=str(BUNDLE_V03_DIR),
        dry_run=True,
    )

    # 3. Break-It 2: Drop `sources` -> blocked by non-shrinkage guard
    no_sources_fm = copy.deepcopy(orders_doc.frontmatter)
    no_sources_fm.pop("sources", None)
    dropped_sources = plan_enrichment_write(
        "tables/orders",
        no_sources_fm,
        orders_doc.body,
        bundle_path=str(BUNDLE_V03_DIR),
        dry_run=True,
    )

    # 4. Break-It 3: Fabricate `verified[]` on a brand-new concept -> blocked
    fabricated_verified = plan_enrichment_write(
        "tables/new_inventory_draft",
        {
            "type": "BigQuery Table",
            "title": "Inventory Draft",
            "generated": {"by": "okf-enricher/0.3", "at": "2026-12-01T00:00:00Z"},
            "verified": [{"by": "human:fabricated-reviewer", "at": "2026-12-01T00:01:00Z"}],
        },
        "# Inventory Draft\n\n## Schema\n\n| Column | Type |\n| :--- | :--- |\n| `sku` | `STRING` |\n",
        bundle_path=str(BUNDLE_V03_DIR),
        dry_run=True,
    )

    # 5. Low-cost `gemini-3.5-flash-lite` index summary & regeneration preview
    sample_summary = summarize_directory_for_index(
        "tables", ["tables/orders", "tables/events_"], use_llm=False
    )
    index_preview = preview_index_regeneration(bundle_path=str(BUNDLE_V03_DIR), dry_run=True)
    sub_indexes_clean = all(
        not content.startswith("---")
        for rel, content in index_preview["indexes"].items()
        if rel != "index.md"
    )

    lite_cost = estimate_gemini_cost_usd(SUMMARY_MODEL, input_tokens=20_000, output_tokens=1_000)
    pro_cost = estimate_gemini_cost_usd("gemini-4-argon", input_tokens=20_000, output_tokens=1_000)

    return {
        "lesson": "06.2_building_an_okf_enrichment_agent_with_adk",
        "dry_run": dry_run,
        "adk_agent": {
            "name": root_agent.name,
            "model": str(root_agent.model),
            "summary_model": SUMMARY_MODEL,
            "tool_count": len(root_agent.tools),
        },
        "shard_collapsing": {
            "regex": _SHARD_SUFFIX_RE.pattern,
            "raw_tables": len(SAMPLE_BQ_TABLES),
            "collapsed_concepts": collapse_bq_table_shards(SAMPLE_BQ_TABLES),
        },
        "guardrail_results": {
            "safe_additive_allowed": safe_plan["allowed"],
            "safe_additive_written": safe_plan["written"],
            "safe_additive_historical_warning": safe_plan["historical_verification_warning"],
            "dropped_schema_allowed": dropped_schema["allowed"],
            "dropped_schema_violations": dropped_schema["violations"],
            "dropped_sources_allowed": dropped_sources["allowed"],
            "dropped_sources_violations": dropped_sources["violations"],
            "fabricated_verified_allowed": fabricated_verified["allowed"],
            "fabricated_verified_violations": fabricated_verified["violations"],
        },
        "index_synthesis": {
            "sample_summary": sample_summary,
            "index_count": index_preview["index_count"],
            "root_index_has_frontmatter": index_preview["indexes"]["index.md"].startswith("---"),
            "all_subdir_indexes_frontmatter_free": sub_indexes_clean,
            "lite_vs_pro_cost_usd": {
                "gemini_3_5_flash_lite": round(lite_cost, 6),
                "gemini_4_argon": round(pro_cost, 6),
                "savings_factor": round(pro_cost / lite_cost, 1),
            },
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 06.2: Building an OKF Enrichment Agent with ADK 2.15.0"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run offline ADK okf_enricher guardrails and index preview (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
