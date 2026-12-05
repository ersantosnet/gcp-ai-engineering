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
"""Lesson 08.1 Demo: Point-in-Time Features, RLS & TRANSFORM_ONLY Pipelines.

Supports:
  --print-plan   Offline SQL rendering and guardrail verification (zero credentials).
  --sql-dry-run  Live BigQuery dry-run byte estimation on independent steps (USD 0.00 billed).
  (default)      Guarded live BigQuery execution (`maximum_bytes_billed >= 50 MiB`).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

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
        "create_demo_banking_customer_features",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_customer_features` AS
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-07-15 00:00:00+00') AS feature_timestamp,
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y,
  loan_purpose,
  region
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
UNION ALL
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-09-15 00:00:00+00') AS feature_timestamp,
  annual_income_usd,
  ROUND(debt_to_income + IF(default_flag = 1, 0.25, 0.01), 3) AS debt_to_income,
  credit_score - IF(default_flag = 1, 110, 0) AS credit_score,
  delinquencies_2y + IF(default_flag = 1, 3, 0) AS delinquencies_2y,
  loan_purpose,
  region
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip(),
    ),
    (
        "create_demo_banking_loan_applications",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_loan_applications` AS
SELECT
  application_id AS entity_id,
  TIMESTAMP_ADD(
    TIMESTAMP('2026-08-01 00:00:00+00'),
    INTERVAL MOD(ABS(FARM_FINGERPRINT(application_id)), 14) DAY
  ) AS time,
  loan_amount_usd,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip(),
    ),
    (
        "snapshot_features_at_time",
        """
SELECT
  COUNT(*) AS entities_at_cutoff,
  ROUND(AVG(credit_score), 1) AS avg_credit_score,
  ROUND(AVG(delinquencies_2y), 2) AS avg_delinquencies_2y,
  MAX(feature_timestamp) AS latest_feature_ts
FROM ML.FEATURES_AT_TIME(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_customer_features`,
  time => TIMESTAMP('2026-08-15 00:00:00+00'),
  num_rows => 1,
  ignore_feature_nulls => TRUE
)
""".strip(),
    ),
    (
        "create_demo_banking_pit_training",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_pit_training` AS
SELECT
  pit.*,
  apps.loan_amount_usd,
  apps.default_flag
FROM ML.ENTITY_FEATURES_AT_TIME(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_customer_features`,
  (SELECT entity_id, time FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_loan_applications`),
  num_rows => 1,
  ignore_feature_nulls => TRUE
) AS pit
JOIN `${PROJECT_ID}.${BQ_DATASET}.demo_banking_loan_applications` AS apps
  ON pit.entity_id = apps.entity_id
  AND pit.feature_timestamp = apps.time
""".strip(),
    ),
    (
        "compare_naive_vs_pit_leakage",
        """
WITH naive_latest AS (
  SELECT a.entity_id, a.default_flag, f.delinquencies_2y
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_loan_applications` AS a
  JOIN `${PROJECT_ID}.${BQ_DATASET}.demo_banking_customer_features` AS f
    ON a.entity_id = f.entity_id
  WHERE f.feature_timestamp = TIMESTAMP('2026-09-15 00:00:00+00')
)
SELECT 'naive_latest_join_LEAKED' AS join_strategy, default_flag,
       ROUND(AVG(delinquencies_2y), 2) AS avg_delinquencies_2y
FROM naive_latest
GROUP BY default_flag
UNION ALL
SELECT 'ML.ENTITY_FEATURES_AT_TIME_CLEAN' AS join_strategy, default_flag,
       ROUND(AVG(delinquencies_2y), 2) AS avg_delinquencies_2y
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_pit_training`
GROUP BY default_flag
ORDER BY join_strategy, default_flag
""".strip(),
    ),
    (
        "create_demo_transform_only_model",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_feature_transform`
TRANSFORM (
  entity_id,
  ML.STANDARD_SCALER(annual_income_usd) OVER () AS scaled_income,
  ML.MIN_MAX_SCALER(credit_score) OVER () AS scaled_credit_score,
  ML.QUANTILE_BUCKETIZE(debt_to_income, 4) OVER () AS dti_quartile,
  loan_purpose,
  default_flag
)
OPTIONS (model_type = 'TRANSFORM_ONLY') AS
SELECT entity_id, annual_income_usd, credit_score, debt_to_income, loan_purpose, default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_pit_training`
""".strip(),
    ),
    (
        "apply_ml_transform",
        """
SELECT
  entity_id,
  ROUND(scaled_income, 3) AS scaled_income,
  ROUND(scaled_credit_score, 3) AS scaled_credit_score,
  dti_quartile,
  loan_purpose,
  default_flag
FROM ML.TRANSFORM(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_feature_transform`,
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_banking_pit_training`
)
ORDER BY entity_id
LIMIT 10
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 08.1 Demo: Point-in-Time Features, RLS & Online Serving."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run free BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 08.1 Demo Plan (Offline Render & Guardrail Audit) ===")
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
    print(f"=== Lesson 08.1 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
    independent = {"create_demo_banking_customer_features", "create_demo_banking_loan_applications"}
    total_bytes = 0
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        if step_name not in independent:
            print(f"Step {idx} ({step_name}): deferred until prerequisite feature tables exist live.")
            continue
        est = dry_run_query(raw_sql, cfg)
        total_bytes += est.total_bytes_processed
        print(f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | est_usd=${est.estimated_usd:.6f}")
    print(f"Total dry-run bytes across independent steps: {total_bytes:,}")
    return 0


def run_live(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 08.1 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    created_tables = {
        "create_demo_banking_customer_features": "demo_banking_customer_features",
        "create_demo_banking_loan_applications": "demo_banking_loan_applications",
        "create_demo_banking_pit_training": "demo_banking_pit_training",
    }
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        step_cap = (
            max(cfg.max_bytes_billed, 1_073_741_824)
            if step_name == "create_demo_transform_only_model"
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
                metadata={"lesson": "08.1", "scope": "demo"},
            )
        elif step_name == "create_demo_transform_only_model":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_banking_feature_transform",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.1", "scope": "demo"},
            )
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
