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
"""Lesson 05.3 [LIVE-CORE] — Zero-ETL Federation, Continuous Queries & Reverse ETL Demo."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import (  # noqa: E402
    DEFAULT_GEMINI_MODEL,
    LakehouseConfig,
    resolve_model_location,
)
from lakehouse_lab.medallion_model import bigquery_join_billing_floor  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

LESSON_ID = "05.3"
LESSON_TITLE = "Operational DB Zero-ETL Federation, Continuous Queries & Reverse ETL"
EXEC_TAG: ExecTag = "LIVE-CORE"

OperationalEngine = Literal["alloydb", "cloud_sql", "spanner", "bigtable"]
ReverseEtlTarget = Literal["pubsub", "bigtable", "spanner", "vertex_feature_store"]

FEDERATION_ISOLATION_RULES: dict[OperationalEngine, dict[str, str]] = {
    "alloydb": {
        "mechanism": "EXTERNAL_QUERY",
        "isolation": "Dedicated AlloyDB read pool with columnar engine enabled",
    },
    "cloud_sql": {
        "mechanism": "EXTERNAL_QUERY",
        "isolation": "Dedicated Cloud SQL read replica (never primary OLTP writer)",
    },
    "spanner": {
        "mechanism": "EXTERNAL_QUERY",
        "isolation": "Spanner Data Boost isolated serverless compute",
    },
    "bigtable": {
        "mechanism": "BigQuery External Table",
        "isolation": "Dedicated low-priority batch-analytics App Profile",
    },
}

LIVE_TRIAGE_SQL = """
SELECT
  CONCAT(c.region, '#', c.customer_id, '#', o.order_id) AS bigtable_rowkey,
  o.order_id,
  c.customer_id,
  c.tier AS customer_tier,
  o.region,
  CAST(o.total_usd AS FLOAT64) AS total_usd,
  CASE
    WHEN o.total_usd >= NUMERIC '300.00' AND c.tier = 'ENTERPRISE' THEN 'P1_VIP'
    WHEN o.total_usd >= NUMERIC '200.00' THEN 'P2_PRIORITY'
    ELSE 'P3_STANDARD'
  END AS dispatch_priority
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw` AS o
INNER JOIN `${PROJECT_ID}.lakehouse_silver.customers` AS c
  ON o.customer_id = c.customer_id
WHERE o.status IN ('COMPLETED', 'SHIPPED')
ORDER BY o.total_usd DESC
LIMIT 10
""".strip()


def evaluate_federation_vs_cdc(
    *,
    monthly_queries: int,
    gb_per_filtered_query: float,
    monthly_cdc_gb: float,
) -> dict[str, Any]:
    """Compare monthly bytes transferred by `EXTERNAL_QUERY` against CDC replication."""
    if monthly_queries < 0 or gb_per_filtered_query < 0.0 or monthly_cdc_gb < 0.0:
        raise ValueError("All volume and count inputs must be non-negative.")
    federated_gb = round(monthly_queries * gb_per_filtered_query, 4)
    strategy = "EXTERNAL_QUERY" if federated_gb < monthly_cdc_gb else "CDC_TO_LAKEHOUSE"
    return {
        "federated_gb_month": federated_gb,
        "monthly_cdc_gb": round(monthly_cdc_gb, 4),
        "recommended_strategy": strategy,
    }


def build_reverse_etl_export_sql(
    cfg: LakehouseConfig,
    *,
    target: ReverseEtlTarget,
    resource_name: str,
) -> str:
    """Render a canonical BigQuery Continuous Query / Reverse ETL `EXPORT DATA` template."""
    if target == "pubsub":
        return (
            "EXPORT DATA OPTIONS (\n"
            "  format = 'CLOUD_PUBSUB',\n"
            f"  uri = 'https://pubsub.googleapis.com/projects/{cfg.project_id}/topics/{resource_name}'\n"
            ") AS\n"
            "SELECT TO_JSON_STRING(STRUCT(order_id, region, CAST(total_usd AS FLOAT64) AS total_usd)) AS message\n"
            f"FROM APPENDS(TABLE `{cfg.project_id}.lakehouse_bronze.orders_raw`, "
            "TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 10 MINUTE), NULL);"
        )
    if target == "bigtable":
        return (
            "EXPORT DATA OPTIONS (\n"
            "  format = 'CLOUD_BIGTABLE',\n"
            f"  uri = 'https://bigtable.googleapis.com/projects/{cfg.project_id}/instances/lakehouse-bt/tables/{resource_name}'\n"
            ") AS\n"
            "SELECT CONCAT(region, '#', customer_id) AS rowkey, STRUCT(tier) AS profile\n"
            f"FROM `{cfg.project_id}.lakehouse_silver.customers`;"
        )
    if target == "spanner":
        return (
            f"-- Target Spanner database/table `{resource_name}` via BigQuery Reverse ETL / Dataflow sink\n"
            "SELECT customer_id, region, tier, CURRENT_TIMESTAMP() AS synced_ts\n"
            f"FROM `{cfg.project_id}.lakehouse_silver.customers`;"
        )
    if target == "vertex_feature_store":
        return (
            f"-- Target Vertex AI / Gemini Enterprise Agent Platform FeatureOnlineStore FeatureView `{resource_name}`\n"
            "-- Sync this Gold BigQuery view on a schedule or continuous trigger (see Lesson 10.1).\n"
            "SELECT customer_id AS entity_id, region, tier, CURRENT_TIMESTAMP() AS feature_timestamp\n"
            f"FROM `{cfg.project_id}.lakehouse_silver.customers`;"
        )
    raise ValueError(f"Unsupported Reverse ETL target: {target!r}")


def _run_live(cfg: LakehouseConfig) -> int:
    """Execute the guarded us-central1 Reverse ETL triage projection against seeded tables."""
    rows = execute_query_guarded(
        LIVE_TRIAGE_SQL,
        cfg,
        readonly=True,
        location=cfg.bq_location,
    )
    floor = bigquery_join_billing_floor(table_actual_bytes=[4_096, 2_048])
    print(
        json.dumps(
            {
                "location": cfg.bq_location,
                "enrichment_model": DEFAULT_GEMINI_MODEL,
                "enrichment_model_location": resolve_model_location(DEFAULT_GEMINI_MODEL),
                "max_bytes_billed_cap": cfg.max_bytes_billed,
                "two_table_join_billing_floor": floor,
                "rows_returned": len(rows),
                "sample_rows": rows[:5],
            },
            indent=2,
            default=str,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for Lesson 05.3."""
    steps = (
        (
            "Zero-ETL Federation Matrix",
            "Route live reads to AlloyDB read pools, Cloud SQL read replicas, Spanner Data Boost, "
            "and Bigtable batch App Profiles (OLTP DBA tuning & Apigee/App Integration kept as boundaries).",
        ),
        (
            "Federation vs. CDC Break-Even",
            "Compare Q * b_pred against monthly CDC log volume (400 lookups -> EXTERNAL_QUERY; "
            "5,000 BI scans -> CDC).",
        ),
        (
            "Continuous Queries + Gemini 3.8 Flash",
            f"Shape APPENDS() streaming SQL enriched with canonical `{DEFAULT_GEMINI_MODEL}` "
            f"(endpoint location `{resolve_model_location(DEFAULT_GEMINI_MODEL)}`).",
        ),
        (
            "Reverse ETL & Guarded Live Query",
            "Build Pub/Sub / Bigtable / Spanner / Vertex AI FeatureOnlineStore (FeatureView, Lesson 10.1) "
            "export contracts and execute PII-minimized triage join in `us-central1` "
            "(`maximum_bytes_billed >= 50 MiB`).",
        ),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
