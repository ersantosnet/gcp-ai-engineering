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
"""Lesson 08.2 Solution: Vertex AI Registry Registration, Labeling & Portable Export.

Uses `solution_` prefixed models and GCS prefixes so concurrent runs never collide with `demo_`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.datasets import build_billing_project_kwargs  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def build_registry_export_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated SQL steps for `solution_banking_credit_v1` lifecycle and export."""
    del cfg
    return [
        (
            "train_solution_banking_credit_v1",
            """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_credit_v1`
TRANSFORM (
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS robust_income,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS scaled_dti,
  ML.MIN_MAX_SCALER(credit_score) OVER () AS scaled_credit_score,
  delinquencies_2y,
  employment_years,
  loan_purpose,
  region,
  default_flag
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['default_flag'],
  max_iterations = 15,
  model_registry = 'VERTEX_AI',
  vertex_ai_model_id = 'bq-ai-solution-banking-credit',
  vertex_ai_model_version_aliases = ['challenger']
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y,
  employment_years,
  loan_purpose,
  region,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip(),
        ),
        (
            "alter_solution_model_labels",
            """
ALTER MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_credit_v1`
SET OPTIONS (
  description = 'Solution regulated banking credit model with embedded /transform preprocessing',
  labels = [('vertical', 'banking'), ('stage', 'challenger'), ('owner', 'solution')]
)
""".strip(),
        ),
        (
            "evaluate_solution_model",
            """
SELECT
  ROUND(precision, 4) AS precision,
  ROUND(recall, 4) AS recall,
  ROUND(accuracy, 4) AS accuracy,
  ROUND(f1_score, 4) AS f1_score,
  ROUND(roc_auc, 4) AS roc_auc
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_credit_v1`,
  (
    SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, employment_years, loan_purpose, region, default_flag
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  )
)
""".strip(),
        ),
        (
            "export_solution_model_gcs",
            """
EXPORT MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_credit_v1`
OPTIONS (
  uri = 'gs://${GCS_BUCKET}/exported_models/solution_banking_credit_v1'
)
""".strip(),
        ),
    ]


FALLBACK_SOLUTION_TRAIN_SQL: str = """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_banking_credit_v1`
TRANSFORM (
  ML.ROBUST_SCALER(annual_income_usd) OVER () AS robust_income,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS scaled_dti,
  ML.MIN_MAX_SCALER(credit_score) OVER () AS scaled_credit_score,
  delinquencies_2y,
  employment_years,
  loan_purpose,
  region,
  default_flag
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['default_flag'],
  max_iterations = 15
) AS
SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, employment_years, loan_purpose, region, default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 08.2 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        print("=== Lesson 08.2 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_registry_export_steps(cfg), start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail violation in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_registry_export_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 08.2 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        est = dry_run_query(steps[0][1], cfg)
        print(f"Step 1 ({steps[0][0]}): bytes={est.total_bytes_processed:,} | est_usd=${est.estimated_usd:.6f}")
        return 0

    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import bigquery

    print(f"=== Lesson 08.2 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    model_fqn = f"{cfg.project_id}.{cfg.bq_dataset}.solution_banking_credit_v1"
    eval_rows: list[dict[str, object]] = []
    bqml_train_cap = max(cfg.max_bytes_billed, 1_073_741_824)
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        if step_name == "train_solution_banking_credit_v1":
            try:
                execute_query_guarded(raw_sql, cfg, max_bytes_billed=bqml_train_cap)
            except GoogleAPICallError as exc:
                print(f"Vertex Registry sync skipped ({type(exc).__name__}); using dataset-scoped BQML model.")
                execute_query_guarded(FALLBACK_SOLUTION_TRAIN_SQL, cfg, max_bytes_billed=bqml_train_cap)
            record_resource(
                "bq_model",
                model_fqn,
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.2", "scope": "solution"},
            )
            print(f"Step {idx} ({step_name}): created.")
            continue

        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "evaluate_solution_model":
            eval_rows = rows
        elif step_name == "export_solution_model_gcs":
            record_resource(
                "gcs_prefix",
                f"gs://{cfg.gcs_bucket}/exported_models/solution_banking_credit_v1",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.2", "scope": "solution"},
            )

    bq_client = bigquery.Client(**build_billing_project_kwargs(cfg))
    model_meta = bq_client.get_model(model_fqn)
    assert model_meta.labels.get("vertical") == "banking"
    assert len(eval_rows) == 1 and float(eval_rows[0]["roc_auc"]) > 0.5
    print(f"Solution verified: roc_auc={eval_rows[0]['roc_auc']} | labels={model_meta.labels}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
