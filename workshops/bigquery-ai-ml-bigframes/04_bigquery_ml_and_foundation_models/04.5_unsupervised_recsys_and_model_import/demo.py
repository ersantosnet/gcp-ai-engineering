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
"""Lesson 04.5 Demo Runner: Unsupervised Learning, RecSys & External Model Import.

Executes `KMEANS`, `ML.CENTROIDS`, `ML.DISTANCE`, `PCA`, `ML.TRAINING_INFO`, and
`bigquery.Client.list_models()` live on BigQuery while dry-run validating `AUTOENCODER`
(multi-minute TF spin-up) and `MATRIX_FACTORIZATION` (reservation-gated) by default,
and surfacing verified DDL templates for `ONNX`, `TENSORFLOW`, `TENSORFLOW_LITE`, and
`XGBOOST` model imports.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import MIN_BYTES_BILLED, BqAiConfig  # noqa: E402
from bq_ai_lab.datasets import build_billing_project_kwargs  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import dry_run_query, execute_query_guarded, render_sql_template  # noqa: E402

SQL_FILE = LESSON_DIR / "demo.sql"
LESSON_ID = "04.5"
BQML_MAX_BYTES_BILLED = 4_294_967_296  # 4 GiB — clears BQML's ~1.49 GiB internal billing floor
FAST_LIVE_MODELS: tuple[str, ...] = (
    "demo_credit_segments_kmeans",
    "demo_credit_features_pca",
)
DRY_RUN_GATED_MARKERS: tuple[str, ...] = (
    "demo_credit_anomaly_autoencoder",
    "demo_media_mf_explicit",
    "demo_media_mf_implicit",
)


def build_external_import_templates(cfg: BqAiConfig) -> dict[str, str]:
    """Return rendered GCS external model import DDL templates (ONNX, TF, TFLite, XGBoost)."""
    templates = {
        "onnx_pytorch_sklearn": (
            "CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_onnx`\n"
            "OPTIONS (model_type = 'ONNX', model_path = 'gs://${GCS_BUCKET}/models/credit_pipeline.onnx')"
        ),
        "tensorflow_savedmodel": (
            "CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_tf`\n"
            "OPTIONS (model_type = 'TENSORFLOW', model_path = 'gs://${GCS_BUCKET}/models/tf_saved_model/*')"
        ),
        "tensorflow_lite": (
            "CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_tflite`\n"
            "OPTIONS (model_type = 'TENSORFLOW_LITE', model_path = 'gs://${GCS_BUCKET}/models/credit_edge.tflite')"
        ),
        "xgboost_booster": (
            "CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_xgboost`\n"
            "OPTIONS (model_type = 'XGBOOST', model_path = 'gs://${GCS_BUCKET}/models/xgb_booster/*')"
        ),
    }
    return {k: render_sql_template(v, cfg) for k, v in templates.items()}


def _split_sql_statements(sql_text: str) -> list[str]:
    stmts: list[str] = []
    buf: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        buf.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(buf).strip().rstrip(";").strip()
            if stmt:
                stmts.append(stmt)
            buf = []
    tail = "\n".join(buf).strip().rstrip(";").strip()
    if tail:
        stmts.append(tail)
    return stmts


def build_plan(cfg: BqAiConfig) -> dict[str, Any]:
    statements = _split_sql_statements(SQL_FILE.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = []
    for idx, stmt in enumerate(statements, start=1):
        rendered = render_sql_template(stmt, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Statement #{idx} failed sql_guard: {'; '.join(guard.errors)}")
        gated = any(m in rendered for m in DRY_RUN_GATED_MARKERS)
        items.append(
            {
                "step": idx,
                "execution_tier": "dry_run_default" if gated else "live_fast",
                "preview": rendered.splitlines()[0][:100],
                "sql": rendered,
            }
        )
    return {
        "lesson": LESSON_ID,
        "role": "demo",
        "vertical": "digital_media_and_fintech",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "fast_live_models": list(FAST_LIVE_MODELS),
        "gated_reservation_or_tf_models": list(DRY_RUN_GATED_MARKERS),
        "external_import_ddl_templates": build_external_import_templates(cfg),
        "statement_count": len(items),
        "statements": items,
    }


def run_dry_run(cfg: BqAiConfig) -> list[dict[str, Any]]:
    plan = build_plan(cfg)
    known = set(FAST_LIVE_MODELS) | set(DRY_RUN_GATED_MARKERS)
    estimates: list[dict[str, Any]] = []
    for item in plan["statements"]:
        try:
            est = dry_run_query(item["sql"], cfg, render_placeholders=False)
            estimates.append(
                {
                    "step": item["step"],
                    "status": "ok",
                    "total_bytes_processed": est.total_bytes_processed,
                    "estimated_usd": est.estimated_usd,
                }
            )
        except Exception as exc:
            if "404" in str(exc) and any(m in str(exc) for m in known):
                estimates.append({"step": item["step"], "status": "skipped_ddl_dependency"})
            else:
                raise
    return estimates


def run_live(
    cfg: BqAiConfig,
    *,
    max_bytes_billed: int,
    include_reservation_models: bool = False,
) -> dict[str, Any]:
    plan = build_plan(cfg)
    steps: list[dict[str, Any]] = []
    known_gated = set(DRY_RUN_GATED_MARKERS)

    for item in plan["statements"]:
        if item["execution_tier"] == "dry_run_default" and not include_reservation_models:
            try:
                est = dry_run_query(item["sql"], cfg, render_placeholders=False)
                steps.append(
                    {
                        "step": item["step"],
                        "mode": "dry_run_validated",
                        "total_bytes_processed": est.total_bytes_processed,
                    }
                )
            except Exception as exc:
                if "404" in str(exc) and any(m in str(exc) for m in known_gated):
                    steps.append({"step": item["step"], "mode": "dry_run_skipped_ddl_dependency"})
                else:
                    raise
            continue

        res = execute_query_guarded(
            item["sql"],
            cfg,
            max_bytes_billed=max_bytes_billed,
            render_placeholders=False,
        )
        rows = [dict(r) for r in list(res)[:10]] if res is not None else []
        steps.append(
            {
                "step": item["step"],
                "mode": "live_executed",
                "row_count": len(rows),
                "sample": rows[:2],
            }
        )

    for model_name in FAST_LIVE_MODELS:
        record_resource(
            "bq_model",
            f"{cfg.project_id}.{cfg.bq_dataset}.{model_name}",
            owner_tag=cfg.owner_tag,
            metadata={"lesson": LESSON_ID, "role": "demo"},
        )

    from google.cloud import bigquery

    bq_client = bigquery.Client(**build_billing_project_kwargs(cfg))
    dataset_models = [
        {"model_id": m.model_id, "model_type": m.model_type}
        for m in bq_client.list_models(f"{cfg.project_id}.{cfg.bq_dataset}", max_results=15)
    ]

    return {
        "lesson": LESSON_ID,
        "status": "ok",
        "models_recorded": list(FAST_LIVE_MODELS),
        "dataset_models_inventory": dataset_models,
        "external_import_formats_documented": sorted(build_external_import_templates(cfg)),
        "steps": steps,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 04.5 Demo: Unsupervised Learning, RecSys & Model Import"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    parser.add_argument("--max-bytes-billed", type=int, default=None)
    parser.add_argument(
        "--include-reservation-models",
        action="store_true",
        help="Also train AUTOENCODER and MATRIX_FACTORIZATION live (requires reservation for MF).",
    )
    args = parser.parse_args(argv)

    if args.print_plan:
        print(json.dumps(build_plan(BqAiConfig.from_env()), indent=2, default=str))
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    cap = (
        args.max_bytes_billed
        if args.max_bytes_billed is not None
        else max(cfg.max_bytes_billed, BQML_MAX_BYTES_BILLED)
    )
    if cap < MIN_BYTES_BILLED:
        raise ValueError(f"max_bytes_billed ({cap}) must be >= {MIN_BYTES_BILLED} (50 MiB).")

    if args.sql_dry_run:
        print(json.dumps({"lesson": LESSON_ID, "estimates": run_dry_run(cfg)}, indent=2))
        return 0

    report = run_live(
        cfg,
        max_bytes_billed=cap,
        include_reservation_models=args.include_reservation_models,
    )
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
