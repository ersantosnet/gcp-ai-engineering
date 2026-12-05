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
"""Lesson 04.1 Demo Runner: BQML Foundations, ML.DESCRIBE_DATA & Inline TRANSFORM.

Supports three cloud-native execution modes:
- `--print-plan`: Offline SQL template rendering and `sql_guard` verification ($0).
- `--sql-dry-run`: Live BigQuery dry-run byte/cost estimation ($0).
- Default (live): Guarded BigQuery execution (`maximum_bytes_billed >= 50 MiB`)
  training `demo_credit_feature_pipeline` (`TRANSFORM_ONLY`) and
  `demo_credit_logistic_glm` (`LOGISTIC_REG` + `ML.ADVANCED_WEIGHTS`).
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
LESSON_ID = "04.1"
BQML_MAX_BYTES_BILLED = 8_589_934_592  # 8 GiB — generous headroom above BQML's internal billing floor
DEMO_MODELS: tuple[str, ...] = (
    "demo_credit_feature_pipeline",
    "demo_credit_logistic_glm",
)


def _split_sql_statements(sql_text: str) -> list[str]:
    """Split top-level semicolon-terminated GoogleSQL statements from `demo.sql`."""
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
    """Render and validate all SQL statements for Lesson 04.1 without network calls."""
    raw_sql = SQL_FILE.read_text(encoding="utf-8")
    statements = _split_sql_statements(raw_sql)
    rendered_statements: list[dict[str, Any]] = []
    for idx, stmt in enumerate(statements, start=1):
        rendered = render_sql_template(stmt, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Statement #{idx} failed sql_guard: {'; '.join(guard.errors)}")
        rendered_statements.append(
            {
                "step": idx,
                "preview": rendered.splitlines()[0][:100],
                "warnings": list(guard.warnings),
                "sql": rendered,
            }
        )
    return {
        "lesson": LESSON_ID,
        "role": "demo",
        "vertical": "fintech_credit_underwriting",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "dataset": cfg.bq_dataset,
        "location": cfg.bq_location,
        "max_bytes_billed": cfg.max_bytes_billed,
        "planned_models": [f"{cfg.bq_dataset}.{m}" for m in DEMO_MODELS],
        "statement_count": len(rendered_statements),
        "statements": rendered_statements,
    }


def run_dry_run(cfg: BqAiConfig) -> list[dict[str, Any]]:
    """Run live free BigQuery dry-runs (`dry_run=True`) for each statement."""
    plan = build_plan(cfg)
    estimates: list[dict[str, Any]] = []
    created_names = set(DEMO_MODELS)
    for item in plan["statements"]:
        try:
            est = dry_run_query(item["sql"], cfg, render_placeholders=False)
            estimates.append(
                {
                    "step": item["step"],
                    "status": "ok",
                    "total_bytes_processed": est.total_bytes_processed,
                    "billed_bytes_floor": est.billed_bytes_floor,
                    "estimated_usd": est.estimated_usd,
                }
            )
        except Exception as exc:
            msg = str(exc)
            if "404" in msg and any(name in msg for name in created_names):
                estimates.append(
                    {
                        "step": item["step"],
                        "status": "skipped_ddl_dependency",
                        "detail": "Model created by earlier DDL statement in this script.",
                    }
                )
            else:
                raise
    return estimates


def run_live(cfg: BqAiConfig, *, max_bytes_billed: int) -> dict[str, Any]:
    """Execute Lesson 04.1 live on BigQuery and register created models in the ledger."""
    plan = build_plan(cfg)
    step_summaries: list[dict[str, Any]] = []
    for item in plan["statements"]:
        result = execute_query_guarded(
            item["sql"],
            cfg,
            max_bytes_billed=max_bytes_billed,
            render_placeholders=False,
        )
        rows = [dict(r) for r in list(result)[:10]] if result is not None else []
        step_summaries.append(
            {
                "step": item["step"],
                "preview": item["preview"],
                "sample_row_count": len(rows),
                "sample_rows": rows[:3],
            }
        )

    for model_name in DEMO_MODELS:
        record_resource(
            "bq_model",
            f"{cfg.project_id}.{cfg.bq_dataset}.{model_name}",
            owner_tag=cfg.owner_tag,
            metadata={"lesson": LESSON_ID, "role": "demo"},
        )

    return {
        "lesson": LESSON_ID,
        "status": "ok",
        "project_masked": cfg.masked_project_id,
        "models_recorded": list(DEMO_MODELS),
        "steps": step_summaries,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 04.1 Demo: BQML Foundations & TRANSFORM")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--print-plan",
        action="store_true",
        help="Render SQL and verify guardrails offline without GCP calls.",
    )
    mode.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Run free live BigQuery dry-run byte and cost estimation.",
    )
    parser.add_argument(
        "--max-bytes-billed",
        type=int,
        default=None,
        help=f"Per-query billing cap in bytes (must be >= {MIN_BYTES_BILLED}).",
    )
    parser.add_argument(
        "--owner-tag",
        type=str,
        default=None,
        help="Optional ledger owner tag for resource tracking.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        plan = build_plan(cfg)
        print(json.dumps(plan, indent=2, default=str))
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    cap = (
        args.max_bytes_billed
        if args.max_bytes_billed is not None
        else max(cfg.max_bytes_billed, BQML_MAX_BYTES_BILLED)
    )
    if cap < MIN_BYTES_BILLED:
        raise ValueError(f"max_bytes_billed ({cap}) must be >= {MIN_BYTES_BILLED} (50 MiB).")
    if args.owner_tag:
        cfg = BqAiConfig(
            project_id=cfg.project_id,
            location=cfg.location,
            resource_region=cfg.resource_region,
            bq_location=cfg.bq_location,
            bq_dataset=cfg.bq_dataset,
            bq_connection=cfg.bq_connection,
            gcs_bucket=cfg.gcs_bucket,
            max_bytes_billed=cap,
            owner_tag=args.owner_tag,
        )

    if args.sql_dry_run:
        estimates = run_dry_run(cfg)
        print(json.dumps({"lesson": LESSON_ID, "mode": "sql_dry_run", "estimates": estimates}, indent=2))
        return 0

    report = run_live(cfg, max_bytes_billed=cap)
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
