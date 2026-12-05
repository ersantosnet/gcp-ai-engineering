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
"""Lesson 04.3 Demo Runner: Zero-Shot TabFM 1.1 vs. Boosted Tree Benchmark.

Enforces TabFM 1.1 hard caps (<= 128 cols, <= 80,000 rows, <= 10 classes, 1..32
ensembles), estimates token + compute cost via `bq_ai_lab.pricing`, and executes
live `AI.PREDICT` / `AI.EVALUATE` alongside GA `BOOSTED_TREE_CLASSIFIER` with
a clean GA fallback whenever Preview allowlists or quotas trigger.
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
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import (  # noqa: E402
    TABFM_MAX_CLASSES,
    TABFM_MAX_COLUMNS,
    TABFM_MAX_ENSEMBLING,
    TABFM_MAX_ROWS,
    validate_sql_guardrails,
)
from bq_ai_lab.sql_runner import dry_run_query, execute_query_guarded, render_sql_template  # noqa: E402

SQL_FILE = LESSON_DIR / "demo.sql"
LESSON_ID = "04.3"
BQML_MAX_BYTES_BILLED = 16_106_127_360  # 15 GiB — wide safety headroom for TabFM + Boosted Tree training
DEMO_XGB_MODEL = "demo_tabfm_bench_xgb"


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
    """Render SQL, check TabFM 1.1 capacity guardrails, and estimate cost offline."""
    statements = _split_sql_statements(SQL_FILE.read_text(encoding="utf-8"))
    rendered_items: list[dict[str, Any]] = []
    for idx, stmt in enumerate(statements, start=1):
        rendered = render_sql_template(stmt, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Statement #{idx} failed sql_guard: {'; '.join(guard.errors)}")
        rendered_items.append(
            {
                "step": idx,
                "is_preview_tabfm": ("AI.PREDICT" in rendered or "AI.EVALUATE" in rendered),
                "preview": rendered.splitlines()[0][:100],
                "sql": rendered,
            }
        )
    cost = estimate_workload_cost(bytes_scanned=10_485_760, tables_referenced=1, tabfm_rows=120)
    return {
        "lesson": LESSON_ID,
        "role": "demo",
        "vertical": "fintech_credit_underwriting",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "tabfm_limits": {
            "max_columns": TABFM_MAX_COLUMNS,
            "max_training_rows": TABFM_MAX_ROWS,
            "max_classes": TABFM_MAX_CLASSES,
            "max_ensembles": TABFM_MAX_ENSEMBLING,
            "default_ensembles": 4,
        },
        "estimated_tabfm_usd": cost.tabfm_usd,
        "estimated_total_usd": cost.total_usd,
        "ga_fallback_model": f"{cfg.bq_dataset}.{DEMO_XGB_MODEL}",
        "statement_count": len(rendered_items),
        "statements": rendered_items,
    }


def run_dry_run(cfg: BqAiConfig) -> list[dict[str, Any]]:
    plan = build_plan(cfg)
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
            msg = str(exc)
            if "404" in msg and DEMO_XGB_MODEL in msg:
                estimates.append({"step": item["step"], "status": "skipped_ddl_dependency"})
            elif item["is_preview_tabfm"] and any(
                tok in msg.lower() for tok in ("allowlist", "quota", "preview", "not enabled", "403")
            ):
                estimates.append(
                    {
                        "step": item["step"],
                        "status": "preview_unavailable_ga_fallback_ready",
                    }
                )
            else:
                raise
    return estimates


def run_live(cfg: BqAiConfig, *, max_bytes_billed: int) -> dict[str, Any]:
    """Run TabFM 1.1 benchmark live with graceful GA BOOSTED_TREE_CLASSIFIER fallback."""
    plan = build_plan(cfg)
    tabfm_status = "live_ok"
    step_outputs: list[dict[str, Any]] = []

    for item in plan["statements"]:
        try:
            res = execute_query_guarded(
                item["sql"],
                cfg,
                max_bytes_billed=max_bytes_billed,
                render_placeholders=False,
            )
            rows = [dict(r) for r in list(res)[:10]] if res is not None else []
            step_outputs.append(
                {
                    "step": item["step"],
                    "status": "ok",
                    "row_count": len(rows),
                    "sample": rows[:3],
                }
            )
        except Exception as exc:
            if item["is_preview_tabfm"]:
                tabfm_status = "preview_fallback_to_ga_boosted_tree"
                step_outputs.append(
                    {
                        "step": item["step"],
                        "status": "preview_skipped_ga_fallback",
                        "reason": type(exc).__name__,
                    }
                )
            else:
                raise

    record_resource(
        "bq_model",
        f"{cfg.project_id}.{cfg.bq_dataset}.{DEMO_XGB_MODEL}",
        owner_tag=cfg.owner_tag,
        metadata={"lesson": LESSON_ID, "role": "demo", "tabfm_status": tabfm_status},
    )

    return {
        "lesson": LESSON_ID,
        "status": "ok",
        "tabfm_status": tabfm_status,
        "ga_model_recorded": DEMO_XGB_MODEL,
        "steps": step_outputs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.3 Demo: TabFM 1.1 vs. Boosted Trees")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    parser.add_argument("--max-bytes-billed", type=int, default=None)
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

    print(json.dumps(run_live(cfg, max_bytes_billed=cap), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
