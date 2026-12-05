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
"""Lesson 08.1 Solution: Point-in-Time Features & Reusable TRANSFORM_ONLY Model.

Uses `solution_` prefixed tables and models so concurrent runs never collide with `demo_`.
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
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def build_pit_feature_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated SQL steps for sparse NULL backfill and `TRANSFORM_ONLY` scoring."""
    del cfg
    return [
        (
            "create_solution_banking_features_hist",
            """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_features_hist` AS
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-07-01 00:00:00+00') AS feature_timestamp,
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
UNION ALL
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-08-01 00:00:00+00') AS feature_timestamp,
  CAST(NULL AS FLOAT64) AS annual_income_usd,
  debt_to_income,
  credit_score,
  CAST(NULL AS INT64) AS delinquencies_2y
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
UNION ALL
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-10-01 00:00:00+00') AS feature_timestamp,
  annual_income_usd,
  ROUND(debt_to_income + 0.30, 3) AS debt_to_income,
  credit_score - 95 AS credit_score,
  delinquencies_2y + 4 AS delinquencies_2y
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip(),
        ),
        (
            "create_solution_banking_apps",
            """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_apps` AS
SELECT
  application_id AS entity_id,
  TIMESTAMP('2026-08-10 00:00:00+00') AS time,
  region,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip(),
        ),
        (
            "create_solution_banking_pit_training",
            """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_pit_training` AS
SELECT
  pit.*,
  apps.region,
  apps.default_flag
FROM ML.ENTITY_FEATURES_AT_TIME(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_features_hist`,
  (SELECT entity_id, time FROM `${PROJECT_ID}.${BQ_DATASET}.solution_banking_apps`),
  num_rows => 1,
  ignore_feature_nulls => TRUE
) AS pit
JOIN `${PROJECT_ID}.${BQ_DATASET}.solution_banking_apps` AS apps
  ON pit.entity_id = apps.entity_id
  AND pit.feature_timestamp = apps.time
""".strip(),
        ),
        (
            "create_solution_banking_transform_only",
            """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_transform_only`
TRANSFORM (
  entity_id,
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS robust_income,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS scaled_dti,
  credit_score,
  delinquencies_2y,
  region,
  default_flag
)
OPTIONS (model_type = 'TRANSFORM_ONLY') AS
SELECT entity_id, annual_income_usd, debt_to_income, credit_score, delinquencies_2y, region, default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_banking_pit_training`
""".strip(),
        ),
        (
            "verify_solution_transform_outputs",
            """
SELECT
  COUNT(*) AS row_count,
  COUNTIF(robust_income IS NULL) AS null_income_rows,
  ROUND(AVG(scaled_dti), 4) AS avg_scaled_dti,
  MAX(delinquencies_2y) AS max_delinquencies_at_cutoff
FROM ML.TRANSFORM(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_transform_only`,
  TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_pit_training`
)
""".strip(),
        ),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 08.1 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 08.1 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_pit_feature_steps(cfg), start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail violation in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_pit_feature_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 08.1 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(steps, start=1):
            if step_name not in {"create_solution_banking_features_hist", "create_solution_banking_apps"}:
                print(f"Step {idx} ({step_name}): deferred until prerequisite tables exist live.")
                continue
            est = dry_run_query(raw_sql, cfg)
            print(f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | est_usd=${est.estimated_usd:.6f}")
        return 0

    print(f"=== Lesson 08.1 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    table_map = {
        "create_solution_banking_features_hist": "solution_banking_features_hist",
        "create_solution_banking_apps": "solution_banking_apps",
        "create_solution_banking_pit_training": "solution_banking_pit_training",
    }
    verify_rows: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        step_cap = (
            max(cfg.max_bytes_billed, 1_073_741_824)
            if step_name == "create_solution_banking_transform_only"
            else cfg.max_bytes_billed
        )
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=step_cap)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name in table_map:
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.{table_map[step_name]}",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.1", "scope": "solution"},
            )
        elif step_name == "create_solution_banking_transform_only":
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_banking_transform_only",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.1", "scope": "solution"},
            )
        elif step_name == "verify_solution_transform_outputs":
            verify_rows = rows

    assert len(verify_rows) == 1
    summary = verify_rows[0]
    assert int(summary["null_income_rows"]) == 0, "Expected zero NULL income rows after backfill."
    assert int(summary["max_delinquencies_at_cutoff"]) <= 3, "Future Oct delinquencies leaked!"
    print(f"Solution verified (zero NULL gaps, zero future leakage): {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
