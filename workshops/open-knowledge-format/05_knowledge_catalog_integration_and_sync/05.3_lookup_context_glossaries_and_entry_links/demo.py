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
"""Lesson 05.3 demo: Retrieval triad, Glossaries, schema-join, Data Products, IAM traps, async lag, and demo.sql FQN guard."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from google.api_core.exceptions import NotFound

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402
    SqlGuardError,
    canonicalize_googlesql,
    check_fqn_allowed,
    extract_sql_table_fqns,
)
from okf_lab.catalog_bridge import (  # noqa: E402
    MAX_LOOKUP_CONTEXT_RESOURCES,
    SCHEMA_JOIN_PRECEDENCE,
    lookup_entry_context,
    map_okf_doc_to_catalog_entry,
    wait_for_bigquery_entry,
)
from okf_lab.config import load_config  # noqa: E402
from okf_lab.parser import parse_okf_file  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402

LESSON_DIR = Path(__file__).resolve().parent
DEMO_SQL_PATH = LESSON_DIR / "demo.sql"
BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"

GOVERNANCE_LIMITS: dict[str, dict[str, int]] = {
    "search_entries": {"keyword_max": 500, "semantic_max": 100},
    "lookup_context": {"max_resources": MAX_LOOKUP_CONTEXT_RESOURCES},
    "business_glossaries": {
        "max_terms": 5_000,
        "max_categories": 200,
        "max_nesting_levels": 3,
        "overview_max_bytes": 120_000,
        "description_max_bytes": 1_000,
    },
    "entry_links": {"max_system_aspects_per_link": 1},
    "data_products": {
        "max_per_project_region": 1_000,
        "max_assets_added_per_call": 10,
        "max_assets_per_product": 50,
        "max_access_groups": 3,
    },
}


@dataclass
class ContextResponse:
    """Compact response container matching `LookupContextResponse.context`."""

    context: str


class LocalCatalogAdapter:
    """Pure-Python adapter exercising `lookup_entry_context` and `wait_for_bigquery_entry`."""

    def __init__(self, entries: Mapping[str, Mapping[str, Any]], *, lag_attempts: int = 2) -> None:
        self._entries = dict(entries)
        self._remaining_lag = lag_attempts
        self.lookup_calls = 0

    def lookup_context(self, *, request: Mapping[str, Any]) -> ContextResponse:
        resources = list(request.get("resources", ()))
        options = dict(request.get("options", {}))
        fmt = options.get("format", "yaml")
        budget = int(options.get("context_budget", 4000))
        lines: list[str] = [f"format: {fmt}", "entries:"]
        for res in resources:
            entry = self._entries.get(res, {"name": res, "entry_source": {"display_name": res}})
            title = entry.get("entry_source", {}).get("display_name", res)
            lines.append(f"  - name: {res}")
            lines.append(f"    title: {title}")
        text = "\n".join(lines)[:budget]
        return ContextResponse(context=text)

    def lookup_entry(self, *, request: Mapping[str, Any]) -> dict[str, Any]:
        self.lookup_calls += 1
        entry_name = str(request.get("entry", ""))
        if self._remaining_lag > 0:
            self._remaining_lag -= 1
            raise NotFound(f"Async @bigquery entry not yet registered: {entry_name}")
        return {"name": entry_name, "entry_type": "bigquery-table", "state": "REGISTERED"}


def _split_sql(sql_path: Path) -> list[str]:
    lines = [
        line for line in sql_path.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("--")
    ]
    return [stmt.strip() for stmt in "\n".join(lines).split(";") if stmt.strip()]


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Demonstrate retrieval triad, schema-join precedence, async @bigquery retry, IAM traps, and demo.sql guard."""
    cfg = load_config(environ={"GOOGLE_CLOUD_PROJECT": "my-project-id"})
    mapped_entries: dict[str, dict[str, Any]] = {}
    for item in scan_bundle(BUNDLE_V03_DIR):
        doc = parse_okf_file(BUNDLE_V03_DIR, BUNDLE_V03_DIR / item.rel_path)
        entry = map_okf_doc_to_catalog_entry(doc, cfg)
        mapped_entries[entry["name"]] = entry

    adapter = LocalCatalogAdapter(mapped_entries, lag_attempts=2)

    # 1. Retrieval triad: lookupContext <= 10 entries + cap rejection at 11
    top_resources = sorted(mapped_entries.keys())[:3]
    ctx_resp = lookup_entry_context(
        adapter,
        cfg.project_id,
        cfg.resource_region,
        top_resources,
        output_format="yaml",
        context_budget=1800,
    )
    eleven_resources = [f"{cfg.entry_group_name}/entries/e-{i}" for i in range(11)]
    try:
        lookup_entry_context(adapter, cfg.project_id, cfg.resource_region, eleven_resources)
        cap_blocked = False
    except ValueError as exc:
        cap_blocked = str(exc)

    # 2. schema-join precedence ranking
    join_candidates = [
        {"origin": "AGENT", "join": "orders.id = order_lines.id"},
        {"origin": "QUERY_HISTORY", "join": "orders.order_id = order_lines.order_id"},
        {"origin": "USER", "join": "orders.order_id = order_lines.order_id (certified 4-COGS)"},
        {"origin": "TABLE_CONSTRAINTS", "join": "FK orders.order_id -> order_lines.order_id"},
    ]
    rank_map = {origin: idx for idx, origin in enumerate(SCHEMA_JOIN_PRECEDENCE)}
    ranked_joins = sorted(join_candidates, key=lambda c: rank_map[c["origin"]])

    # 3. Async `@bigquery` lag retry (lowercase `us` multi-region location)
    bq_entry_name = (
        f"projects/{cfg.project_id}/locations/{cfg.dataplex_entry_location}"
        f"/entryGroups/@bigquery/entries/bigquery.googleapis.com/"
        f"projects/{cfg.project_id}/datasets/{cfg.bq_dataset}/tables/orders"
    )
    sleep_delays: list[float] = []
    bq_entry = wait_for_bigquery_entry(
        adapter,
        bq_entry_name,
        max_attempts=5,
        base_delay_s=0.5,
        sleep_fn=sleep_delays.append,
    )

    # 4. demo.sql canonicalization & FQN allowlist verification + Break-It negative probes
    allowed_projects = {cfg.project_id}
    demo_sql_audit: list[dict[str, Any]] = []
    for idx, stmt in enumerate(_split_sql(DEMO_SQL_PATH), start=1):
        tokens = canonicalize_googlesql(stmt)
        fqns = extract_sql_table_fqns(stmt)
        validated = [check_fqn_allowed(f, allowed_projects) for f in fqns]
        demo_sql_audit.append(
            {"statement_index": idx, "token_count": len(tokens), "validated_fqns": validated}
        )

    blocked_probes: dict[str, str] = {}
    for label, probe_sql in (
        ("information_schema_backticked", "SELECT * FROM `my-project-id.okf_workshop.INFORMATION_SCHEMA.TABLES`"),
        ("cross_project_fqn", "SELECT * FROM `unauthorized-prod.okf_workshop.orders`"),
    ):
        try:
            canonicalize_googlesql(probe_sql)
            for fqn in extract_sql_table_fqns(probe_sql):
                check_fqn_allowed(fqn, allowed_projects)
            blocked_probes[label] = "UNEXPECTED_ALLOW"
        except SqlGuardError as exc:
            blocked_probes[label] = str(exc)

    return {
        "lesson": "05.3_lookup_context_glossaries_and_entry_links",
        "dry_run": dry_run,
        "governance_limits": GOVERNANCE_LIMITS,
        "lookup_context_demo": {
            "requested_count": len(top_resources),
            "context_chars": len(ctx_resp.context),
            "eleven_resource_cap_blocked": cap_blocked,
        },
        "schema_join_precedence": list(SCHEMA_JOIN_PRECEDENCE),
        "schema_join_winner": ranked_joins[0],
        "async_bigquery_retry": {
            "dataplex_entry_location": cfg.dataplex_entry_location,
            "attempts_used": adapter.lookup_calls,
            "backoff_delays_s": sleep_delays,
            "resolved_state": bq_entry["state"],
        },
        "iam_break_it_notes": {
            "entry_group_viewer_risk": "Project roles/viewer includes dataplex.entryGroups.export with zero entry-level ACLs.",
            "context_set_agent_pairing": ["roles/dataplex.contentUser", "roles/dataplex.catalogViewer"],
            "creator_lock_in": "First kcmd push grants roles/dataplex.contentAdmin strictly to the creator.",
        },
        "demo_sql_audit": demo_sql_audit,
        "sql_fqn_break_it_blocks": blocked_probes,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 05.3: lookupContext, Glossaries, EntryLinks, IAM Traps & demo.sql FQN Guard"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run offline retrieval triad, async retry, IAM checks, and demo.sql FQN validation (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
