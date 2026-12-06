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
"""Lesson 03.3 [LIVE-CORE]: Hybrid Medallion, Certified Data Products & ApprovalWorkflowService."""

from __future__ import annotations

import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.ledger import record_resource  # noqa: E402
from lakehouse_lab.medallion_model import (  # noqa: E402
    bigquery_join_billing_floor,
    medallion_storage_amplification,
)
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_ID = "03.3"
TITLE = "Hybrid Medallion, Certified Data Products, Approvals & Analytical Modeling"

MAX_ASSETS_PER_DATA_PRODUCT = 50
MAX_ACCESS_GROUPS_PER_DATA_PRODUCT = 3
MAX_BATCH_CHANGE_REQUEST_OPS = 250
CHANGE_REQUEST_TTL_DAYS = 90
CHANGE_REQUEST_STATES: tuple[str, ...] = ("NEW", "APPROVED", "REJECTED", "EXPIRED", "REVOKED")


def build_certified_data_product_manifest(cfg: LakehouseConfig) -> dict[str, Any]:
    """Build a Knowledge Catalog `DataProduct` manifest honoring location, asset, and group caps."""
    return {
        "dataProductId": "retail-gold-revenue-v1",
        "location": cfg.bq_location,
        "displayName": "Certified Retail Gold Revenue",
        "ownerEmails": ["retail-data-owner@acme.example.com"],
        "contract": {
            "refreshCadence": "HOURLY",
            "freshnessThresholdMinutes": 90,
            "qualityPassRateMinPct": 99.5,
        },
        "accessGroups": {
            "analyst": {
                "id": "analyst",
                "displayName": "BI Analyst",
                "principal": "group:retail-analysts@acme.example.com",
            },
            "steward": {
                "id": "steward",
                "displayName": "Domain Steward",
                "principal": "group:retail-stewards@acme.example.com",
            },
            "ml_reader": {
                "id": "ml_reader",
                "displayName": "ML Feature Reader",
                "principal": "group:retail-ml-readers@acme.example.com",
            },
        },
        "dataAssets": [
            {
                "id": "obt_customer_sales",
                "location": cfg.bq_location,
                "resource": (
                    f"//bigquery.googleapis.com/projects/{cfg.project_id}/"
                    "datasets/lakehouse_gold/tables/l033_obt_customer_sales"
                ),
                "accessGroupConfigs": {
                    "analyst": {"iamRoles": ["roles/bigquery.dataViewer"]},
                    "steward": {"iamRoles": ["roles/bigquery.dataEditor"]},
                    "ml_reader": {"iamRoles": ["roles/bigquery.dataViewer"]},
                },
            }
        ],
    }


def chunk_batch_metadata_changes(
    operations: Sequence[dict[str, Any]],
    *,
    batch_size: int = MAX_BATCH_CHANGE_REQUEST_OPS,
) -> list[dict[str, Any]]:
    """Split `requestBatchMetadataChange` operations into <= 250-op idempotent chunks.

    ApprovalWorkflowService applies batch entries without transactional rollback, so each chunk
    records explicit sequence bounds for compensating replay on partial failure.
    """
    if not (1 <= batch_size <= MAX_BATCH_CHANGE_REQUEST_OPS):
        raise ValueError(f"batch_size must be in 1..{MAX_BATCH_CHANGE_REQUEST_OPS}.")
    total = len(operations)
    num_chunks = math.ceil(total / batch_size) if total else 0
    chunks: list[dict[str, Any]] = []
    for idx in range(num_chunks):
        start = idx * batch_size
        end = min(start + batch_size, total)
        chunks.append(
            {
                "chunk_index": idx + 1,
                "chunk_total": num_chunks,
                "op_range": (start, end - 1),
                "op_count": end - start,
                "transactional_rollback": False,
                "ttl_days": CHANGE_REQUEST_TTL_DAYS,
                "operations": list(operations[start:end]),
            }
        )
    return chunks


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "demo.sql").read_text(encoding="utf-8")
    managed_tables = (
        "lakehouse_silver.l033_hub_customer",
        "lakehouse_silver.l033_sat_customer_tier",
        "lakehouse_gold.l033_dim_date",
        "lakehouse_gold.l033_dim_item",
        "lakehouse_gold.l033_fact_store_sales",
        "lakehouse_gold.l033_obt_customer_sales",
    )
    try:
        rows = execute_query_guarded(sql_text, cfg, readonly=False)
    finally:
        for tbl in managed_tables:
            record_resource("bq_table", f"{cfg.project_id}.{tbl}", owner_tag="lesson_03_3")
    print(f"[LIVE-CORE] Executed Lesson 03.3 demo.sql in {cfg.bq_location}; OBT rows={len(rows)}")
    for row in rows:
        print(f"  - {row}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 03.3 CLI (`--print-plan`, `--sql-dry-run`, or live GCP execution)."""
    cfg = LakehouseConfig.from_env()
    manifest = build_certified_data_product_manifest(cfg)
    sample_ops = [{"op": "UPSERT_ASPECT", "entry_idx": i} for i in range(620)]
    chunks = chunk_batch_metadata_changes(sample_ops)
    hybrid = medallion_storage_amplification(
        bronze_tb=10.0, pattern="hybrid", tier_count=3, daily_churn_pct=5.0, retention_days=30
    )
    star_floor = bigquery_join_billing_floor(table_actual_bytes=[8_192, 4_096, 4_096, 4_096, 2_048])
    obt_floor = bigquery_join_billing_floor(table_actual_bytes=[22_528])

    steps = [
        (
            "Hybrid Storage Baseline (Deterministic Model)",
            f"10 TiB Bronze -> {hybrid['effective_total_tb']:.2f} TiB "
            f"({hybrid['amplification_factor']:.2f}x, USD {hybrid['monthly_storage_usd']:.2f}/mo).",
        ),
        (
            "Certified DataProduct Manifest",
            f"id={manifest['dataProductId']}, location={manifest['location']}, "
            f"assets={len(manifest['dataAssets'])}/{MAX_ASSETS_PER_DATA_PRODUCT}, "
            f"accessGroups={len(manifest['accessGroups'])}/{MAX_ACCESS_GROUPS_PER_DATA_PRODUCT}.",
        ),
        (
            "ApprovalWorkflowService Batch Chunking",
            f"620 ops -> {len(chunks)} chunks (<= {MAX_BATCH_CHANGE_REQUEST_OPS} ops, "
            f"rollback=False, TTL={CHANGE_REQUEST_TTL_DAYS}d, states={','.join(CHANGE_REQUEST_STATES)}).",
        ),
        (
            "Star vs. OBT Per-Table Billing Floor (Formula #5)",
            f"5-table tiny Star={star_floor['billed_bytes']:,} B vs. "
            f"1-table OBT={obt_floor['billed_bytes']:,} B (tpc_ds_1g concepts in us-central1).",
        ),
    ]
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=LESSON_DIR / "demo.sql",
        live_runner=_run_live,
    )


if __name__ == "__main__":
    raise SystemExit(main())
