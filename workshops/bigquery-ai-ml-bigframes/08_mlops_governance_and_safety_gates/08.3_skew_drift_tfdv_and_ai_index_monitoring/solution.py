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
"""Lesson 08.3 Solution: Skew, Drift, TFDV Validation & Fail-Closed Index Health.

Uses `solution_` prefixed tables so concurrent runs never collide with `demo_`.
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
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def build_drift_monitoring_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated SQL steps for 0.15-threshold drift detection, TFDV validation, and index audit."""
    del cfg
    return [
        (
            "create_solution_banking_drift_window",
            """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_drift_window` AS
SELECT
  annual_income_usd,
  ROUND(debt_to_income + 0.28, 3) AS debt_to_income,
  credit_score - 55 AS credit_score,
  delinquencies_2y,
  loan_purpose,
  IF(MOD(ABS(FARM_FINGERPRINT(application_id)), 4) < 3, 'west', region) AS region
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip(),
        ),
        (
            "detect_solution_drift_anomalies",
            """
SELECT input, metric, threshold, ROUND(value, 4) AS divergence_value, is_anomaly
FROM ML.VALIDATE_DATA_DRIFT(
  (SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region
   FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`),
  TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_drift_window`,
  STRUCT(0.15 AS categorical_default_threshold, 0.15 AS numerical_default_threshold)
)
WHERE is_anomaly = TRUE
ORDER BY divergence_value DESC
""".strip(),
        ),
        (
            "validate_solution_tfdv",
            """
WITH base_tfdv AS (
  SELECT dataset_feature_statistics_list
  FROM ML.TFDV_DESCRIBE(
    (SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region
     FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`)
  )
),
shifted_tfdv AS (
  SELECT dataset_feature_statistics_list
  FROM ML.TFDV_DESCRIBE(TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_banking_drift_window`)
)
SELECT
  ML.TFDV_VALIDATE(
    base_tfdv.dataset_feature_statistics_list,
    shifted_tfdv.dataset_feature_statistics_list
  ) AS tfdv_anomalies
FROM base_tfdv
CROSS JOIN shifted_tfdv
""".strip(),
        ),
        (
            "audit_solution_tables_and_indexes",
            """
SELECT
  t.table_name,
  t.table_type,
  v.index_name,
  v.coverage_percentage
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES` AS t
LEFT JOIN `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.VECTOR_INDEXES` AS v
  ON t.table_name = v.table_name
WHERE t.table_name IN ('fintech_credit_applications', 'solution_banking_drift_window')
ORDER BY t.table_name
""".strip(),
        ),
    ]


def check_catalog_fail_closed(table_name: str, cfg: BqAiConfig) -> dict[str, Any]:
    """Retry Dataplex Knowledge Catalog lookup, then fail-closed against INFORMATION_SCHEMA.TABLES."""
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
    client = dataplex_v1.CatalogServiceClient()
    for attempt in range(1, 4):
        try:
            client.lookup_entry(
                request=dataplex_v1.LookupEntryRequest(
                    name=f"projects/{cfg.project_id}/locations/{bq_loc}",
                    entry=entry_name,
                )
            )
            return {"table_name": table_name, "governed": True, "source": "dataplex", "attempts": attempt}
        except (ServiceUnavailable, DeadlineExceeded):
            if attempt < 3:
                time.sleep(0.2 * attempt)
        except (NotFound, PermissionDenied, GoogleAPICallError):
            break

    rows = [
        dict(r)
        for r in execute_query_guarded(
            "SELECT table_name FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES` WHERE table_name = @table_name LIMIT 1",
            cfg,
            params={"table_name": table_name},
            readonly_only=True,
        )
    ]
    return {
        "table_name": table_name,
        "governed": len(rows) == 1,
        "source": "information_schema_fail_closed",
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 08.3 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 08.3 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_drift_monitoring_steps(cfg), start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail violation in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_drift_monitoring_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 08.3 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        est = dry_run_query(steps[0][1], cfg)
        print(f"Step 1 ({steps[0][0]}): bytes={est.total_bytes_processed:,} | est_usd=${est.estimated_usd:.6f}")
        return 0

    print(f"=== Lesson 08.3 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    anomalies: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "create_solution_banking_drift_window":
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_banking_drift_window",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.3", "scope": "solution"},
            )
        elif step_name == "detect_solution_drift_anomalies":
            anomalies = rows

    assert len(anomalies) >= 1, "Expected >= 1 drifted feature anomaly under 0.15 threshold."
    gov_ok = check_catalog_fail_closed("solution_banking_drift_window", cfg)
    gov_missing = check_catalog_fail_closed("nonexistent_table_guard_test", cfg)
    assert gov_ok["governed"] is True and gov_missing["governed"] is False
    print(f"Solution verified: {len(anomalies)} drift anomalies detected | catalog_guard={gov_ok}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
