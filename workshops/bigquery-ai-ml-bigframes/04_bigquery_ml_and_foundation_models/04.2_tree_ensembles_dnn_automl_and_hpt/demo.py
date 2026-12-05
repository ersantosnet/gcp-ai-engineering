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
"""Lesson 04.2 Demo Runner: Tree Ensembles, DNN, Wide-and-Deep, AutoML & Vizier HPT.

Executes fast tree ensembles (`BOOSTED_TREE_CLASSIFIER`, `RANDOM_FOREST_CLASSIFIER`)
and compact Vizier HPT (`NUM_TRIALS = 2`) live on BigQuery while validating heavy
TensorFlow/AutoML DDL (`DNN_CLASSIFIER`, `DNN_LINEAR_COMBINED_CLASSIFIER`,
`AUTOML_CLASSIFIER`) via free live `dry_run_query()` unless `--include-heavy` is set.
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
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import dry_run_query, execute_query_guarded, render_sql_template  # noqa: E402

SQL_FILE = LESSON_DIR / "demo.sql"
LESSON_ID = "04.2"
BQML_MAX_BYTES_BILLED = 34_359_738_368  # 32 GiB — clears 2-trial Vizier HPT's ~20.46 GiB internal billing floor
FAST_LIVE_MODELS: tuple[str, ...] = (
    "demo_credit_boosted_tree",
    "demo_credit_random_forest",
    "demo_readmission_xgb_hpt",
)
HEAVY_DDL_MARKERS: tuple[str, ...] = (
    "demo_credit_dnn_clf",
    "demo_credit_wide_and_deep",
    "demo_credit_automl_clf",
)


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
    """Render and guardrail-check all SQL statements for Lesson 04.2 offline."""
    statements = _split_sql_statements(SQL_FILE.read_text(encoding="utf-8"))
    rendered: list[dict[str, Any]] = []
    for idx, stmt in enumerate(statements, start=1):
        sql = render_sql_template(stmt, cfg)
        guard = validate_sql_guardrails(sql, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Statement #{idx} failed sql_guard: {'; '.join(guard.errors)}")
        is_heavy = any(marker in sql for marker in HEAVY_DDL_MARKERS)
        rendered.append(
            {
                "step": idx,
                "execution_tier": "dry_run_default" if is_heavy else "live_fast",
                "preview": sql.splitlines()[0][:100],
                "sql": sql,
            }
        )
    return {
        "lesson": LESSON_ID,
        "role": "demo",
        "vertical": "fintech_and_healthcare",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "dataset": cfg.bq_dataset,
        "max_bytes_billed": cfg.max_bytes_billed,
        "fast_live_models": list(FAST_LIVE_MODELS),
        "heavy_ddl_dry_run_models": list(HEAVY_DDL_MARKERS),
        "statement_count": len(rendered),
        "statements": rendered,
    }


def run_dry_run(cfg: BqAiConfig) -> list[dict[str, Any]]:
    """Run live BigQuery dry-run checks across all statements."""
    plan = build_plan(cfg)
    known_models = set(FAST_LIVE_MODELS) | set(HEAVY_DDL_MARKERS)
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
            if "404" in str(exc) and any(m in str(exc) for m in known_models):
                estimates.append({"step": item["step"], "status": "skipped_ddl_dependency"})
            else:
                raise
    return estimates


def run_live(
    cfg: BqAiConfig,
    *,
    max_bytes_billed: int,
    include_heavy: bool = False,
) -> dict[str, Any]:
    """Execute Lesson 04.2 live on BigQuery with cost-safe gating for AutoML/DNN DDL."""
    plan = build_plan(cfg)
    results: list[dict[str, Any]] = []
    created_models: list[str] = []

    for item in plan["statements"]:
        if item["execution_tier"] == "dry_run_default" and not include_heavy:
            est = dry_run_query(item["sql"], cfg, render_placeholders=False)
            results.append(
                {
                    "step": item["step"],
                    "mode": "dry_run_validated",
                    "preview": item["preview"],
                    "total_bytes_processed": est.total_bytes_processed,
                }
            )
            continue

        res = execute_query_guarded(
            item["sql"],
            cfg,
            max_bytes_billed=max_bytes_billed,
            render_placeholders=False,
        )
        rows = [dict(r) for r in list(res)[:10]] if res is not None else []
        results.append(
            {
                "step": item["step"],
                "mode": "live_executed",
                "preview": item["preview"],
                "row_count": len(rows),
                "sample": rows[:3],
            }
        )

    for model_name in FAST_LIVE_MODELS:
        created_models.append(model_name)
        record_resource(
            "bq_model",
            f"{cfg.project_id}.{cfg.bq_dataset}.{model_name}",
            owner_tag=cfg.owner_tag,
            metadata={"lesson": LESSON_ID, "role": "demo"},
        )
    if include_heavy:
        for model_name in HEAVY_DDL_MARKERS:
            created_models.append(model_name)
            record_resource(
                "bq_model",
                f"{cfg.project_id}.{cfg.bq_dataset}.{model_name}",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": LESSON_ID, "role": "demo_heavy"},
            )

    return {
        "lesson": LESSON_ID,
        "status": "ok",
        "project_masked": cfg.masked_project_id,
        "models_recorded": created_models,
        "steps": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.2 Demo: Trees, DNN, AutoML & HPT")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    parser.add_argument("--max-bytes-billed", type=int, default=None)
    parser.add_argument(
        "--include-heavy",
        action="store_true",
        help="Also train DNN, Wide-and-Deep, and AutoML models live (1h+ compute budget).",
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

    report = run_live(cfg, max_bytes_billed=cap, include_heavy=args.include_heavy)
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
