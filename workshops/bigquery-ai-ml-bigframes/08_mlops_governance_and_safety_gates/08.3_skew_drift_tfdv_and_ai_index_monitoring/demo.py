#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 08.3 Demo: Skew, Drift, TFDV, Index Coverage & Fail-Closed Knowledge Catalog Guard.

Supports:
  --print-plan   Offline SQL rendering, guardrail validation, and retry policy plan.
  --sql-dry-run  Live BigQuery dry-run byte estimation on independent steps (USD 0.00 billed).
  (default)      Guarded live skew/drift/TFDV execution + Dataplex retry & fail-closed check.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "create_demo_banking_serving_baseline",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_baseline` AS
SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region, default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip(),
    ),
    (
        "create_demo_banking_serving_shifted",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_shifted` AS
SELECT
  ROUND(annual_income_usd * 0.82, 2) AS annual_income_usd,
  ROUND(debt_to_income + 0.24, 3) AS debt_to_income,
  credit_score - 65 AS credit_score,
  delinquencies_2y + 1 AS delinquencies_2y,
  IF(MOD(ABS(FARM_FINGERPRINT(application_id)), 10) < 7, 'debt_consolidation', loan_purpose) AS loan_purpose,
  region
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip(),
    ),
    (
        "train_demo_banking_monitor_model",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_monitor_model`
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['default_flag'],
  max_iterations = 10
) AS
SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region, default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_baseline`
""".strip(),
    ),
    (
        "validate_data_skew",
        """
SELECT input, metric, threshold, ROUND(value, 4) AS divergence_value, is_anomaly
FROM ML.VALIDATE_DATA_SKEW(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_monitor_model`,
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_shifted`,
  STRUCT(0.2 AS categorical_default_threshold, 0.2 AS numerical_default_threshold)
)
ORDER BY divergence_value DESC
""".strip(),
    ),
    (
        "validate_data_drift",
        """
SELECT input, metric, threshold, ROUND(value, 4) AS divergence_value, is_anomaly
FROM ML.VALIDATE_DATA_DRIFT(
  (SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region
   FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_baseline`),
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_shifted`,
  STRUCT(0.2 AS categorical_default_threshold, 0.2 AS numerical_default_threshold)
)
ORDER BY divergence_value DESC
""".strip(),
    ),
    (
        "validate_tfdv_profiles",
        """
WITH base_stats AS (
  SELECT dataset_feature_statistics_list
  FROM ML.TFDV_DESCRIBE(
    (SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region
     FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_baseline`)
  )
),
shifted_stats AS (
  SELECT dataset_feature_statistics_list
  FROM ML.TFDV_DESCRIBE(TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_serving_shifted`)
)
SELECT
  ML.TFDV_VALIDATE(
    base_stats.dataset_feature_statistics_list,
    shifted_stats.dataset_feature_statistics_list
  ) AS tfdv_validation_anomalies
FROM base_stats
CROSS JOIN shifted_stats
""".strip(),
    ),
    (
        "monitor_vector_index_coverage",
        """
SELECT table_name, index_name, index_status, coverage_percentage, last_refresh_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEXES`
ORDER BY coverage_percentage ASC
""".strip(),
    ),
)


def verify_table_governance_fail_closed(
    table_name: str,
    cfg: BqAiConfig,
    *,
    max_attempts: int = 3,
    base_backoff_sec: float = 0.25,
) -> dict[str, Any]:
    """Check Dataplex Knowledge Catalog with bounded retry, falling back fail-closed to INFORMATION_SCHEMA."""
    from google.api_core.exceptions import (
        DeadlineExceeded,
        GoogleAPICallError,
        NotFound,
        PermissionDenied,
        ServiceUnavailable,
    )
    from google.cloud import dataplex_v1

    bq_loc = cfg.bq_location.lower()
    entry_name = (
        f"projects/{cfg.project_id}/locations/{bq_loc}/entryGroups/@bigquery/"
        f"entries/bigquery.googleapis.com/projects/{cfg.project_id}/datasets/{cfg.bq_dataset}/tables/{table_name}"
    )
    catalog_status = "UNCHECKED"
    attempts = 0
    client = dataplex_v1.CatalogServiceClient()
    for attempt in range(1, max_attempts + 1):
        attempts = attempt
        try:
            entry = client.lookup_entry(
                request=dataplex_v1.LookupEntryRequest(
                    name=f"projects/{cfg.project_id}/locations/{bq_loc}",
                    entry=entry_name,
                )
            )
            return {
                "table_name": table_name,
                "governed": True,
                "source": "dataplex_knowledge_catalog",
                "attempts": attempts,
                "entry_type": str(getattr(entry, "entry_type", "")),
            }
        except (ServiceUnavailable, DeadlineExceeded) as exc:
            catalog_status = f"RETRYABLE_{type(exc).__name__}"
            if attempt < max_attempts:
                time.sleep(base_backoff_sec * (2 ** (attempt - 1)))
        except (NotFound, PermissionDenied, GoogleAPICallError) as exc:
            catalog_status = f"FALLBACK_{type(exc).__name__}"
            break

    # Fail-closed fallback: verify exact existence in INFORMATION_SCHEMA.TABLES
    check_sql = """
SELECT table_name, table_type
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name = @table_name
LIMIT 1
""".strip()
    rows = [
        dict(r)
        for r in execute_query_guarded(
            check_sql,
            cfg,
            params={"table_name": table_name},
            readonly_only=True,
        )
    ]
    return {
        "table_name": table_name,
        "governed": len(rows) == 1,
        "source": "information_schema_fail_closed",
        "attempts": attempts,
        "catalog_status": catalog_status,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 08.3 Demo: Skew, Drift, TFDV & AI/Vector Index Monitoring."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run free BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 08.3 Demo Plan (Offline Render & Guardrail Audit) ===")
    print("Dataplex Knowledge Catalog Policy: bounded exponential retry -> INFORMATION_SCHEMA fail-closed guard.")
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)

    finops = estimate_workload_cost(bytes_scanned=10_485_760, tables_referenced=2)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 08.3 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
    independent = {
        "create_demo_banking_serving_baseline",
        "create_demo_banking_serving_shifted",
        "monitor_vector_index_coverage",
    }
    total_bytes = 0
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        if step_name not in independent:
            print(f"Step {idx} ({step_name}): deferred until demo baseline/shifted tables & model exist live.")
            continue
        est = dry_run_query(raw_sql, cfg)
        total_bytes += est.total_bytes_processed
        print(f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | est_usd=${est.estimated_usd:.6f}")
    print(f"Total dry-run bytes across independent steps: {total_bytes:,}")
    return 0


def run_live(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 08.3 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    created_tables = {
        "create_demo_banking_serving_baseline": "demo_banking_serving_baseline",
        "create_demo_banking_serving_shifted": "demo_banking_serving_shifted",
    }
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        step_cap = (
            max(cfg.max_bytes_billed, 1_073_741_824)
            if step_name == "train_demo_banking_monitor_model"
            else cfg.max_bytes_billed
        )
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=step_cap)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name in created_tables:
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.{created_tables[step_name]}",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.3", "scope": "demo"},
            )
        elif step_name == "train_demo_banking_monitor_model":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_banking_monitor_model",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.3", "scope": "demo"},
            )

    existing_check = verify_table_governance_fail_closed("demo_banking_serving_shifted", cfg)
    missing_check = verify_table_governance_fail_closed("nonexistent_shadow_table_999", cfg)
    assert existing_check["governed"] is True
    assert missing_check["governed"] is False
    print(f"\nFail-closed Knowledge Catalog verification: existing={existing_check} | missing={missing_check}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        return run_print_plan(BqAiConfig.from_env())
    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        return run_dry_run(cfg)
    return run_live(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
