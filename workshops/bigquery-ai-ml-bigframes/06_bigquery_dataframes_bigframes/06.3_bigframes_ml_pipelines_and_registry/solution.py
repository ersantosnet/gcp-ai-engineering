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
"""Lesson 06.3 Solution: Governed LogisticRegression Pipeline & Registry Round-Trip."""

from __future__ import annotations

import argparse
import sys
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

NUMERIC_FEATURES: list[str] = [
    "tenure_months",
    "dropped_call_rate",
    "support_tickets_90d",
    "monthly_charges_usd",
]
CATEGORICAL_FEATURES: list[str] = ["plan_tier", "primary_tower_id"]
ALL_FEATURES: list[str] = NUMERIC_FEATURES + CATEGORICAL_FEATURES

ALTER_SOLUTION_MODEL_SQL = """
ALTER MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_06_3_telecom_churn_logreg`
SET OPTIONS (
  description = 'Governed BigFrames LogisticRegression telecom churn baseline',
  labels = [('vertical', 'telecom'), ('lesson', '06_3'), ('scope', 'solution')]
)
""".strip()

DRY_RUN_SPLIT_SQL = """
SELECT
  IF(subscriber_id <= 'SUB-00080', 'TRAIN', 'TEST') AS split_name,
  COUNT(*) AS rows_count,
  SUM(churned) AS churned_count
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
GROUP BY split_name
ORDER BY split_name
""".strip()


def train_and_register_churn_pipeline(cfg: BqAiConfig) -> dict[str, Any]:
    """Fit, persist, reload, and govern `solution_06_3_telecom_churn_logreg`."""
    import bigframes
    import bigframes.pandas as bpd
    from bigframes import BigQueryOptions
    from bigframes.ml.compose import ColumnTransformer
    from bigframes.ml.linear_model import LogisticRegression
    from bigframes.ml.pipeline import Pipeline
    from bigframes.ml.preprocessing import OneHotEncoder, StandardScaler

    bqml_cap = max(cfg.max_bytes_billed, 1_073_741_824)  # 1 GiB cap covers BQML's ~508 MiB floor
    bpd.options.display.repr_mode = "deferred"
    bpd.options.compute.maximum_bytes_billed = bqml_cap
    session = bigframes.connect(
        BigQueryOptions(
            project=cfg.project_id,
            location=cfg.bq_location,
            ordering_mode="partial",
        )
    )
    model_id = f"{cfg.project_id}.{cfg.bq_dataset}.solution_06_3_telecom_churn_logreg"
    try:
        df = session.read_gbq(
            f"{cfg.project_id}.{cfg.bq_dataset}.telecom_churn_events",
            max_results=120,
        )
        train_df = df[df["subscriber_id"] <= "SUB-00080"]
        test_df = df[df["subscriber_id"] > "SUB-00080"]

        pre = ColumnTransformer(
            [
                ("num", StandardScaler(), NUMERIC_FEATURES),
                ("cat", OneHotEncoder(), CATEGORICAL_FEATURES),
            ]
        )
        pipe = Pipeline(
            [
                ("prep", pre),
                ("clf", LogisticRegression(class_weight="balanced", max_iterations=5)),
            ]
        )
        pipe.fit(train_df[ALL_FEATURES], train_df[["churned"]])
        metrics_pdf = pipe.score(test_df[ALL_FEATURES], test_df[["churned"]]).to_pandas()
        pipe.to_gbq(model_id, replace=True)
        record_resource(
            "bq_model",
            model_id,
            owner_tag=cfg.owner_tag,
            metadata={"lesson": "06.3", "scope": "solution", "estimator": "LogisticRegression"},
        )

        reloaded = session.read_gbq_model(model_id)
        preds = reloaded.predict(test_df[ALL_FEATURES]).peek(n=10)
        assert len(preds) > 0, "Expected non-empty round-trip predictions."
    finally:
        session.close()

    execute_query_guarded(ALTER_SOLUTION_MODEL_SQL, cfg, max_bytes_billed=bqml_cap)
    return {
        "model_id": model_id,
        "metrics": metrics_pdf,
        "prediction_rows": len(preds),
        "predictions_preview": preds,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 06.3 Reference Solution.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        from bigframes.ml.compose import ColumnTransformer
        from bigframes.ml.linear_model import LogisticRegression
        from bigframes.ml.pipeline import Pipeline
        from bigframes.ml.preprocessing import OneHotEncoder, StandardScaler

        cfg = BqAiConfig.from_env()
        pipe = Pipeline(
            [
                (
                    "prep",
                    ColumnTransformer(
                        [
                            ("num", StandardScaler(), NUMERIC_FEATURES),
                            ("cat", OneHotEncoder(), CATEGORICAL_FEATURES),
                        ]
                    ),
                ),
                ("clf", LogisticRegression(class_weight="balanced", max_iterations=5)),
            ]
        )
        rendered_alter = render_sql_template(ALTER_SOLUTION_MODEL_SQL, cfg)
        guard = validate_sql_guardrails(rendered_alter, location=cfg.bq_location)
        assert guard.ok, f"Guardrail failure: {guard.errors}"
        print("=== Lesson 06.3 Solution Plan [guard=OK] ===")
        print("Pipeline:", pipe)
        print(rendered_alter)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        est = dry_run_query(DRY_RUN_SPLIT_SQL, cfg, readonly_only=True)
        print(
            f"Lesson 06.3 Solution dry-run · project={mask_identifier(cfg.project_id)} · "
            f"bytes={est.total_bytes_processed:,} · est_usd=${est.estimated_usd:.6f}"
        )
        return 0

    outcome = train_and_register_churn_pipeline(cfg)
    print(f"Lesson 06.3 Solution OK · model={outcome['model_id']} · preds={outcome['prediction_rows']}")
    print(outcome["metrics"])
    print(outcome["predictions_preview"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
