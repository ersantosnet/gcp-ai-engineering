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
"""Lesson 08.2 Demo: Vertex AI Model Registry, Promotion Aliases & Portable EXPORT MODEL.

Supports:
  --print-plan   Offline SQL rendering, guardrail validation, and serving-tier cost plan.
  --sql-dry-run  Live BigQuery dry-run byte estimation on training DDL (USD 0.00 billed).
  (default)      Guarded live training, Vertex registration, REST v2 metadata audit, and GCS export.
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
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "train_register_demo_banking_credit_v1",
        """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`
TRANSFORM (
  ML.STANDARD_SCALER(annual_income_usd) OVER () AS scaled_income,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS scaled_dti,
  ML.MIN_MAX_SCALER(credit_score) OVER () AS scaled_credit_score,
  delinquencies_2y,
  loan_purpose,
  region,
  default_flag
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['default_flag'],
  max_iterations = 15,
  model_registry = 'VERTEX_AI',
  vertex_ai_model_id = 'bq-ai-demo-banking-credit',
  vertex_ai_model_version_aliases = ['challenger']
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  delinquencies_2y,
  loan_purpose,
  region,
  default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip(),
    ),
    (
        "alter_model_governance_labels",
        """
ALTER MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`
SET OPTIONS (
  description = 'Regulated banking credit classifier with embedded /transform preprocessing registered in Vertex AI',
  labels = [('vertical', 'banking'), ('stage', 'challenger'), ('lesson', '08_2')]
)
""".strip(),
    ),
    (
        "evaluate_demo_banking_credit_v1",
        """
SELECT
  ROUND(precision, 4) AS precision,
  ROUND(recall, 4) AS recall,
  ROUND(accuracy, 4) AS accuracy,
  ROUND(f1_score, 4) AS f1_score,
  ROUND(roc_auc, 4) AS roc_auc
FROM ML.EVALUATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`,
  (
    SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region, default_flag
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  )
)
""".strip(),
    ),
    (
        "batch_predict_demo_banking_credit_v1",
        """
SELECT
  application_id,
  predicted_default_flag,
  ROUND((SELECT p.prob FROM UNNEST(predicted_default_flag_probs) AS p WHERE p.label = 1), 4) AS default_probability
FROM ML.PREDICT(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`,
  (
    SELECT application_id, annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    LIMIT 10
  )
)
ORDER BY default_probability DESC
""".strip(),
    ),
    (
        "export_demo_banking_credit_v1_gcs",
        """
EXPORT MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`
OPTIONS (
  uri = 'gs://${GCS_BUCKET}/exported_models/demo_banking_credit_v1'
)
""".strip(),
    ),
)

FALLBACK_TRAIN_SQL: str = """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_banking_credit_v1`
TRANSFORM (
  ML.STANDARD_SCALER(annual_income_usd) OVER () AS scaled_income,
  ML.STANDARD_SCALER(debt_to_income) OVER () AS scaled_dti,
  ML.MIN_MAX_SCALER(credit_score) OVER () AS scaled_credit_score,
  delinquencies_2y,
  loan_purpose,
  region,
  default_flag
)
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['default_flag'],
  max_iterations = 15
) AS
SELECT annual_income_usd, debt_to_income, credit_score, delinquencies_2y, loan_purpose, region, default_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 08.2 Demo: Vertex AI Model Registry, Aliases & EXPORT MODEL."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run free BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 08.2 Demo Plan (Offline Render & Guardrail Audit) ===")
    print(
        f"Project: {cfg.masked_project_id or 'my-project-id'} | Dataset: {cfg.bq_dataset} | "
        f"Export URI: gs://{cfg.gcs_bucket}/exported_models/demo_banking_credit_v1"
    )
    print(
        "Online Endpoint Serving Patterns: ScaleToZeroSpec (spiky APIs) | "
        "DeploymentResourcePool (co-located multi-model banking endpoints)"
    )
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)

    finops = estimate_workload_cost(bytes_scanned=10_485_760, tables_referenced=1)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 08.2 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
    est = dry_run_query(DEMO_STEPS[0][1], cfg)
    print(
        f"Step 1 ({DEMO_STEPS[0][0]}): bytes={est.total_bytes_processed:,} | "
        f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
    )
    print("Remaining steps (ALTER/EVALUATE/PREDICT/EXPORT) depend on Step 1 live model creation.")
    return 0


def run_live(cfg: BqAiConfig) -> int:
    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import bigquery

    print(f"=== Lesson 08.2 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    model_fqn = f"{cfg.project_id}.{cfg.bq_dataset}.demo_banking_credit_v1"

    bqml_train_cap = max(cfg.max_bytes_billed, 1_073_741_824)
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        if step_name == "train_register_demo_banking_credit_v1":
            try:
                execute_query_guarded(raw_sql, cfg, max_bytes_billed=bqml_train_cap)
            except GoogleAPICallError as exc:
                print(
                    f"Vertex Registry sync skipped ({type(exc).__name__}); "
                    "falling back to dataset-scoped BQML model with embedded TRANSFORM."
                )
                execute_query_guarded(FALLBACK_TRAIN_SQL, cfg, max_bytes_billed=bqml_train_cap)
            record_resource(
                "bq_model",
                model_fqn,
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.2", "scope": "demo"},
            )
            print(f"Step {idx} ({step_name}): model created.")
            continue

        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): returned {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name == "export_demo_banking_credit_v1_gcs":
            record_resource(
                "gcs_prefix",
                f"gs://{cfg.gcs_bucket}/exported_models/demo_banking_credit_v1",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "08.2", "scope": "demo"},
            )

    # Exercise BigQuery ML REST v2 models.get & models.patch metadata governance
    bq_client = bigquery.Client(**build_billing_project_kwargs(cfg))
    model_obj = bq_client.get_model(model_fqn)
    model_obj.friendly_name = "Banking Credit Classifier v1 (Demo)"
    updated = bq_client.update_model(model_obj, ["friendly_name"])
    print(
        f"REST v2 models.get/patch verified · model_id={updated.model_id} · "
        f"type={updated.model_type} · labels={updated.labels}"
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
