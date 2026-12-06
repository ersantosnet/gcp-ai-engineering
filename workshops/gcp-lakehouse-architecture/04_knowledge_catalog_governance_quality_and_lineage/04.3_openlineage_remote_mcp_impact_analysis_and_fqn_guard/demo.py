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
"""Lesson 04.3 [LIVE-CORE, Break-It #7]: OpenLineage, 3 Remote MCPs, Impact & FQN Guard."""

from __future__ import annotations

import sys
import uuid
from collections import deque
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import (  # noqa: E402
    fetch_dataplex_entry_guarded,
    validate_dataplex_fqn,
)
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent

KNOWLEDGE_CATALOG_MCP_ENDPOINTS: dict[str, dict[str, Any]] = {
    "catalog": {
        "url": "https://dataplex.googleapis.com/mcp",
        "path": "dataplex/mcp",
        "tools": ["search_entries", "lookup_entry", "lookup_context"],
        "maxResourcesPerContextCall": 10,
    },
    "data_products": {
        "url": "https://dataplex.googleapis.com/mcp/data-products",
        "path": "dataplex/mcp/data-products",
        "tools": ["list_data_products", "get_data_product", "list_data_assets"],
    },
    "data_lineage": {
        "url": "https://datalineage.googleapis.com/mcp",
        "path": "datalineage/mcp",
        "tools": ["search_lineage"],
    },
}

_SOURCE_RANK: dict[str, int] = {
    "USER": 0,
    "TABLE_CONSTRAINTS": 1,
    "QUERY_HISTORY": 2,
    "AGENT": 3,
}


def build_openlineage_rest_request(
    cfg: LakehouseConfig,
    *,
    job_name: str = "silver_to_gold_orders_sync",
    event_type: str = "COMPLETE",
    run_id: str | None = None,
) -> dict[str, Any]:
    """Build a `processOpenLineageRunEvent` REST payload for `AuthorizedSession`."""
    resolved_run_id = run_id or str(uuid.uuid5(uuid.NAMESPACE_URL, f"{cfg.project_id}/{job_name}"))
    parent = f"projects/{cfg.project_id}/locations/{cfg.bq_location}"
    return {
        "method": "POST",
        "url": f"https://datalineage.googleapis.com/v1/{parent}:processOpenLineageRunEvent",
        "headers": {
            "x-goog-user-project": cfg.project_id,
            "Content-Type": "application/json",
        },
        "body": {
            "eventType": event_type,
            "eventTime": datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "producer": "https://github.com/ersantosnet/gcp-ai-engineering/workshops/gcp-lakehouse-architecture",
            "schemaURL": "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent",
            "run": {"runId": resolved_run_id},
            "job": {
                "namespace": f"lakehouse://{cfg.region}",
                "name": job_name,
            },
            "inputs": [
                {
                    "namespace": "bigquery",
                    "name": f"{cfg.project_id}.lakehouse_bronze.orders_raw",
                },
                {
                    "namespace": "bigquery",
                    "name": f"{cfg.project_id}.lakehouse_silver.customers",
                },
            ],
            "outputs": [
                {
                    "namespace": "bigquery",
                    "name": f"{cfg.project_id}.{cfg.bq_dataset}.gold_order_lineage_v",
                }
            ],
        },
    }


def apply_naive_patch(
    _existing_joins: Sequence[Mapping[str, Any]],
    incoming_joins: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Illustrate Break-It #7b: `UpdateEntryLink` PATCH replaces the full aspect without merging."""
    return [dict(item) for item in incoming_joins]


def merge_schema_join_aspect_rmw(
    existing_joins: Sequence[Mapping[str, Any]],
    incoming_joins: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Safe Read-Modify-Write merge for `dataplex-types.global.schema-join` `UpdateEntryLink`."""
    merged: dict[tuple[str, str, str, str], dict[str, Any]] = {}

    def _pair_key(rec: Mapping[str, Any]) -> tuple[str, str, str, str]:
        return (
            str(rec.get("leftTable", "")).strip().lower(),
            str(rec.get("leftColumn", "")).strip().lower(),
            str(rec.get("rightTable", "")).strip().lower(),
            str(rec.get("rightColumn", "")).strip().lower(),
        )

    def _priority(rec: Mapping[str, Any]) -> int:
        if rec.get("userManaged"):
            return -1
        return _SOURCE_RANK.get(str(rec.get("inferenceSource", "AGENT")).upper(), 99)

    for rec in existing_joins:
        merged[_pair_key(rec)] = dict(rec)
    for rec in incoming_joins:
        key = _pair_key(rec)
        current = merged.get(key)
        if current is None or _priority(rec) < _priority(current):
            merged[key] = dict(rec)

    return [merged[k] for k in sorted(merged.keys())]


def compute_downstream_blast_radius(
    edges: Sequence[tuple[str, str, str, bool]],
    root_fqn: str,
) -> dict[str, Any]:
    """Run cycle-safe BFS over `(src, dst, dst_region, propagates_pii)` tuples."""
    adjacency: dict[str, list[tuple[str, str, bool]]] = {}
    for src, dst, region, has_pii in edges:
        adjacency.setdefault(src, []).append((dst, region, has_pii))

    visited: dict[str, dict[str, Any]] = {}
    queue: deque[tuple[str, int, bool]] = deque([(root_fqn, 0, True)])
    while queue:
        node, depth, pii_in = queue.popleft()
        for dst, region, edge_pii in adjacency.get(node, ()):
            if dst == root_fqn:
                continue
            next_pii = pii_in and edge_pii
            prev = visited.get(dst)
            if prev is None:
                visited[dst] = {"region": region, "hops": depth + 1, "pii_exposed": next_pii}
                queue.append((dst, depth + 1, next_pii))
            elif next_pii and not prev["pii_exposed"]:
                prev["pii_exposed"] = True
                queue.append((dst, depth + 1, True))

    return {
        "root": root_fqn,
        "blast_radius": len(visited),
        "pii_exposed_assets": sorted(k for k, v in visited.items() if v["pii_exposed"]),
        "regions_impacted": sorted({v["region"] for v in visited.values()}),
    }


def _run_live(cfg: LakehouseConfig) -> int:
    """Verify Break-It #7a fail-closed FQN guard + run multi-region lineage impact SQL."""
    bad_fqn = f"{cfg.project_id}.{cfg.bq_dataset}.INFORMATION_SCHEMA.COLUMNS"
    try:
        fetch_dataplex_entry_guarded(cfg, bad_fqn)
    except ValueError as exc:
        print(f"[BREAK-IT #7a GUARDED] {exc}")

    sql_text = (
        "WITH sample_edges AS ("
        "  SELECT 'lakehouse_silver.customers' AS src, 'lakehouse_gold.regional_revenue_v' AS dst"
        ") SELECT COUNT(*) AS edge_count FROM sample_edges"
    )
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(f"[BQ LINEAGE OK] {rows[0] if rows else {}}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    cfg = LakehouseConfig.from_env()
    ol_req = build_openlineage_rest_request(cfg)
    bad_fqn = f"{cfg.project_id}.{cfg.bq_dataset}.INFORMATION_SCHEMA.COLUMNS"
    ok_bad, bad_reason = validate_dataplex_fqn(bad_fqn)
    ok_good, _ = validate_dataplex_fqn(f"{cfg.project_id}.{cfg.bq_dataset}.gold_orders")

    existing = [
        {
            "leftTable": "orders",
            "leftColumn": "customer_id",
            "rightTable": "customers",
            "rightColumn": "customer_id",
            "inferenceSource": "USER",
            "userManaged": True,
        }
    ]
    incoming = [
        {
            "leftTable": "orders",
            "leftColumn": "shipment_id",
            "rightTable": "shipments",
            "rightColumn": "shipment_id",
            "inferenceSource": "QUERY_HISTORY",
        }
    ]
    wiped_count = len(apply_naive_patch(existing, incoming))
    safe_count = len(merge_schema_join_aspect_rmw(existing, incoming))

    impact = compute_downstream_blast_radius(
        [
            ("silver.customers", "gold.regional_revenue_v", "us-central1", False),
            ("silver.customers", "gold.customer_support_360", "us-central1", True),
            ("gold.customer_support_360", "dr.customer_support_360", "us-east4", True),
        ],
        "silver.customers",
    )

    steps = [
        (
            "OpenLineage REST Event",
            f"POST {ol_req['url']} (x-goog-user-project attribution)",
        ),
        (
            "3 Hosted Knowledge Catalog Remote MCPs",
            ", ".join(ep["path"] for ep in KNOWLEDGE_CATALOG_MCP_ENDPOINTS.values()),
        ),
        (
            "Multi-Region PII Blast Radius",
            f"blast_radius={impact['blast_radius']}, regions={impact['regions_impacted']}, "
            f"pii_assets={len(impact['pii_exposed_assets'])}",
        ),
        (
            "Break-It #7a (INFORMATION_SCHEMA Guard)",
            f"valid_table={ok_good}, info_schema={ok_bad} ({bad_reason})",
        ),
        (
            "Break-It #7b (UpdateEntryLink PATCH Trap)",
            f"naive_patch_joins={wiped_count} (wiped USER join!) vs rmw_merged_joins={safe_count}",
        ),
    ]
    return run_lesson_cli(
        lesson_id="04.3",
        title="OpenLineage, 3 Remote MCPs, Impact Analysis & Break-It #7",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
