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
"""Lesson 06.3 Demo: bigframes.ml Pipelines, to_gbq() Registry & Model Lifecycle Governance."""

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

BQML_MIN_BYTES_BILLED: int = 1_073_741_824  # 1 GiB cap covers BQML's ~508 MiB internal floor

NUMERIC_FEATURES: list[str] = [
    "tenure_months",
    "dropped_call_rate",
    "support_tickets_90d",
    "monthly_charges_usd",
]
CATEGORICAL_FEATURES: list[str] = ["plan_tier", "primary_tower_id"]
ALL_FEATURES: list[str] = NUMERIC_FEATURES + CATEGORICAL_FEATURES

ALTER_MODEL_SQL = """
ALTER MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_06_3_telecom_churn_bf`
SET OPTIONS (
  description = 'BigFrames ML Pipeline (ColumnTransformer + LogisticRegression) for telecom churn',
  labels = [('vertical', 'telecom'), ('lesson', '06_3'), ('scope', 'demo')]
)
""".strip()

TRAINING_INFO_SQL = """
SELECT
  training_run,
  iteration,
  ROUND(loss, 4) AS train_loss,
  ROUND(eval_loss, 4) AS eval_loss,
  learning_rate,
  duration_ms
FROM ML.TRAINING_INFO(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_06_3_telecom_churn_bf`)
ORDER BY training_run, iteration
""".strip()

INSPECT_TABLES_SQL = """
SELECT
  table_name,
  table_type,
  creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name = 'telecom_churn_events'
""".strip()

DROP_STAGING_SQL = """
DROP MODEL IF EXISTS `${PROJECT_ID}.${BQ_DATASET}.demo_06_3_retired_staging_model`
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 06.3 Demo: bigframes.ml Pipelines & Model Registry."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    from bigframes.ml.cluster import KMeans
    from bigframes.ml.compose import ColumnTransformer
    from bigframes.ml.linear_model import LogisticRegression
    from bigframes.ml.pipeline import Pipeline
    from bigframes.ml.preprocessing import OneHotEncoder, StandardScaler

    pre = ColumnTransformer(
        [
            ("num", StandardScaler(), NUMERIC_FEATURES),
            ("cat", OneHotEncoder(), CATEGORICAL_FEATURES),
        ]
    )
    pipe = Pipeline(
        [("prep", pre), ("clf", LogisticRegression(class_weight="balanced", max_iterations=5))]
    )
    clusterer = KMeans(n_clusters=3, max_iter=5)

    print("=== Lesson 06.3 Demo Plan (bigframes.ml Pipeline & Governance Offline Audit) ===")
    print("Pipeline:", pipe)
    print("Optional Unsupervised Clusterer:", clusterer)
    print(
        f"REST v2 models URI pattern (via bq_client.list_models): "
        f"https://bigquery.googleapis.com/bigquery/v2/projects/<project>/datasets/{cfg.bq_dataset}/models"
    )
    for label, sql in (
        ("alter_model_metadata", ALTER_MODEL_SQL),
        ("inspect_training_info", TRAINING_INFO_SQL),
        ("inspect_source_table", INSPECT_TABLES_SQL),
        ("drop_retired_staging_model", DROP_STAGING_SQL),
    ):
        rendered = render_sql_template(sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        assert guard.ok, f"Guardrail failure in {label}: {guard.errors}"
        print(f"\n--- {label} [guard=OK] ---")
        print(rendered)
    finops = estimate_workload_cost(bytes_scanned=10_485_760, tables_referenced=1)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 06.3 SQL Dry-Run · project={mask_identifier(cfg.project_id)} ===")
    est = dry_run_query(INSPECT_TABLES_SQL, cfg, readonly_only=True)
    print(
        f"INFORMATION_SCHEMA.TABLES dry-run: bytes={est.total_bytes_processed:,} | "
        f"est_usd=${est.estimated_usd:.6f}"
    )
    return 0


def run_live(cfg: BqAiConfig) -> int:
    import bigframes
    import bigframes.pandas as bpd
    from bigframes import BigQueryOptions
    from bigframes.ml.compose import ColumnTransformer
    from bigframes.ml.linear_model import LogisticRegression
    from bigframes.ml.pipeline import Pipeline
    from bigframes.ml.preprocessing import OneHotEncoder, StandardScaler
    from google.cloud import bigquery

    bqml_cap = max(cfg.max_bytes_billed, BQML_MIN_BYTES_BILLED)
    print(f"=== Lesson 06.3 Live bigframes.ml Run · project={mask_identifier(cfg.project_id)} ===")
    bpd.options.display.repr_mode = "deferred"
    bpd.options.compute.maximum_bytes_billed = bqml_cap
    session = bigframes.connect(
        BigQueryOptions(
            project=cfg.project_id,
            location=cfg.bq_location,
            ordering_mode="partial",
        )
    )
    try:
        df = session.read_gbq(
            f"{cfg.project_id}.{cfg.bq_dataset}.telecom_churn_events",
            max_results=120,
        )
        train_df = df[df["subscriber_id"] <= "SUB-00080"]
        test_df = df[df["subscriber_id"] > "SUB-00080"]

        # 1. Fast supervised Pipeline (ColumnTransformer + LogisticRegression, max_iterations=5)
        pre = ColumnTransformer(
            [
                ("num", StandardScaler(), NUMERIC_FEATURES),
                ("cat", OneHotEncoder(), CATEGORICAL_FEATURES),
            ]
        )
        pipe = Pipeline(
            [("prep", pre), ("clf", LogisticRegression(class_weight="balanced", max_iterations=5))]
        )
        pipe.fit(train_df[ALL_FEATURES], train_df[["churned"]])
        scores_pdf = pipe.score(test_df[ALL_FEATURES], test_df[["churned"]]).to_pandas()
        print("\nHeld-out Pipeline Evaluation Metrics:")
        print(scores_pdf)

        model_id = f"{cfg.project_id}.{cfg.bq_dataset}.demo_06_3_telecom_churn_bf"
        pipe.to_gbq(model_id, replace=True)
        record_resource(
            "bq_model",
            model_id,
            owner_tag=cfg.owner_tag,
            metadata={"lesson": "06.3", "scope": "demo", "estimator": "LogisticRegression"},
        )

        # Reload persisted model and verify predictions
        reloaded = session.read_gbq_model(model_id)
        preds = reloaded.predict(test_df[ALL_FEATURES])
        print("\nReloaded Model Predictions (.peek(5)):")
        print(preds.peek(n=5))
    finally:
        session.close()

    # 2. Govern persisted models via ALTER MODEL, ML.TRAINING_INFO, REST v2 list_models & DROP MODEL
    execute_query_guarded(ALTER_MODEL_SQL, cfg, max_bytes_billed=bqml_cap)
    execute_query_guarded(DROP_STAGING_SQL, cfg, max_bytes_billed=bqml_cap)
    training_rows = [
        dict(r)
        for r in execute_query_guarded(TRAINING_INFO_SQL, cfg, max_bytes_billed=bqml_cap)
    ]
    print(f"\nML.TRAINING_INFO iterations ({len(training_rows)} row(s)):")
    for row in training_rows[:5]:
        print(" ", row)

    bq_client = bigquery.Client(**build_billing_project_kwargs(cfg))
    listed_models = [
        {
            "model_id": m.model_id,
            "model_type": m.model_type,
            "created": str(m.created),
            "labels": dict(m.labels or {}),
        }
        for m in bq_client.list_models(f"{cfg.project_id}.{cfg.bq_dataset}")
        if m.model_id.startswith("demo_06_3_")
    ]
    print(f"\nREST v2 list_models inventory ({len(listed_models)} demo_06_3_* model(s)):")
    for item in listed_models[:5]:
        print(" ", item)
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
