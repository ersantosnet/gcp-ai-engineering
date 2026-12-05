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
"""Lesson 04.5 Reference Solution: Digital Media KMEANS + PCA Segmentation."""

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

SQL_FILE = LESSON_DIR / "solution.sql"
LESSON_ID = "04.5"
BQML_MAX_BYTES_BILLED = 4_294_967_296  # 4 GiB — clears BQML's ~1.49 GiB internal billing floor
SOLUTION_MODELS: tuple[str, ...] = (
    "solution_media_users_kmeans",
    "solution_media_users_pca",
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
    statements = _split_sql_statements(SQL_FILE.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = []
    for idx, stmt in enumerate(statements, start=1):
        rendered = render_sql_template(stmt, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Solution statement #{idx} failed sql_guard: {'; '.join(guard.errors)}")
        items.append({"step": idx, "preview": rendered.splitlines()[0][:100], "sql": rendered})
    return {
        "lesson": LESSON_ID,
        "role": "solution",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "models": [f"{cfg.bq_dataset}.{m}" for m in SOLUTION_MODELS],
        "statement_count": len(items),
        "statements": items,
    }


def run_dry_run(cfg: BqAiConfig) -> list[dict[str, Any]]:
    plan = build_plan(cfg)
    known = set(SOLUTION_MODELS)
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


def run_solution(cfg: BqAiConfig, *, max_bytes_billed: int) -> dict[str, Any]:
    plan = build_plan(cfg)
    outputs: list[list[dict[str, Any]]] = []
    for item in plan["statements"]:
        res = execute_query_guarded(
            item["sql"],
            cfg,
            max_bytes_billed=max_bytes_billed,
            render_placeholders=False,
        )
        outputs.append([dict(r) for r in list(res)[:15]] if res is not None else [])

    for model_name in SOLUTION_MODELS:
        record_resource(
            "bq_model",
            f"{cfg.project_id}.{cfg.bq_dataset}.{model_name}",
            owner_tag=cfg.owner_tag,
            metadata={"lesson": LESSON_ID, "role": "solution"},
        )

    kmeans_eval = outputs[1] if len(outputs) > 1 else []
    centroids = outputs[2] if len(outputs) > 2 else []
    pca_info = outputs[4] if len(outputs) > 4 else []
    assert len(kmeans_eval) == 1, "Expected 1 KMEANS evaluation row."
    assert len(centroids) >= 3, "Expected >= 3 centroid feature rows."
    assert len(pca_info) == 2, f"Expected 2 PCA components, got {len(pca_info)}"
    total_var = sum(float(r["explained_variance_ratio"]) for r in pca_info)
    assert 0.0 < total_var <= 1.0001, f"Unexpected PCA explained variance sum: {total_var}"

    return {
        "lesson": LESSON_ID,
        "role": "solution",
        "status": "passed",
        "models": list(SOLUTION_MODELS),
        "kmeans_eval": kmeans_eval[0],
        "pca_explained_variance_sum": round(total_var, 4),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.5 Solution: Media KMEANS + PCA")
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

    print(json.dumps(run_solution(cfg, max_bytes_billed=cap), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
