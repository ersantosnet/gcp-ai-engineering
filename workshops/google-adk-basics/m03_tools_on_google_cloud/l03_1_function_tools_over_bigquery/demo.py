#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson l03_1 6-stage CLI runner for typed Python function tools over BigQuery."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    if not offline:
        return lesson_agent.root_agent

    from adk_lab.fakes import FakeBigQueryClient

    bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")

    def query_thelook_category_revenue(
        limit: int = 5,
        max_bytes_billed: int = lesson_agent.DEFAULT_MAX_BYTES_BILLED,
    ) -> dict[str, Any]:
        """Offline BigQuery tool querying seeded TheLook revenue rows with byte cap."""
        if not 1 <= limit <= 20:
            return {"status": "error", "error": "limit must be between 1 and 20."}
        if max_bytes_billed < lesson_agent.MIN_BYTES_BILLED:
            return {
                "status": "error",
                "error": f"max_bytes_billed must be >= {lesson_agent.MIN_BYTES_BILLED}.",
            }
        rows = bq.query(
            "SELECT category, orders, revenue_usd FROM order_items JOIN products LIMIT 5",
            maximum_bytes_billed=max_bytes_billed,
        )
        return {
            "status": "ok",
            "mode": "[offline]",
            "dataset": lesson_agent.THELOOK_DATASET,
            "rows": rows[:limit],
        }

    def get_thelook_table_schema(table_name: str = "orders") -> dict[str, Any]:
        """Offline allowlisted schema lookup for TheLook tables."""
        cleaned = table_name.strip().lower()
        if cleaned not in lesson_agent.ALLOWED_TABLES:
            return {
                "status": "error",
                "error": f"Table '{table_name}' is not allowlisted.",
                "allowed": sorted(lesson_agent.ALLOWED_TABLES),
            }
        sample_rows = bq.tables.get(cleaned, [])
        cols = [{"name": k, "type": type(v).__name__} for k, v in (sample_rows[0].items() if sample_rows else ())]
        return {
            "status": "ok",
            "mode": "[offline]",
            "table": f"{lesson_agent.THELOOK_DATASET}.{cleaned}",
            "columns": cols,
        }

    return lesson_agent.root_agent.model_copy(
        update={"tools": [query_thelook_category_revenue, get_thelook_table_schema]}
    )


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove byte-floor rejection, table allowlist rejection, and runaway cross-join byte cap."""
    prefix = "[offline] " if offline else ""
    lines: list[str] = []

    sub_floor = lesson_agent.query_thelook_category_revenue(limit=5, max_bytes_billed=1000)
    assert sub_floor["status"] == "error"
    lines.append(f"{prefix}Sub-10 MiB guardrail rejected cleanly before BigQuery call: {sub_floor}")

    bad_table = lesson_agent.get_thelook_table_schema("secret_payroll")
    assert bad_table["status"] == "error"
    lines.append(f"{prefix}Table allowlist rejected non-public table cleanly: {bad_table}")

    if offline:
        from adk_lab.fakes import FakeBigQueryClient

        bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
        try:
            bq.query("SELECT * FROM order_items CROSS JOIN products", maximum_bytes_billed=50_000_000)
            raise AssertionError("Expected ValueError for runaway CROSS JOIN exceeding 50 MB cap.")
        except ValueError as exc:
            lines.append(f"{prefix}Runaway CROSS JOIN blocked by maximum_bytes_billed: {exc}")
    else:
        lines.append(
            "[live] On BigQuery, setting QueryJobConfig(maximum_bytes_billed=50*1024*1024) causes "
            "BigQuery to abort any query whose dry-run estimate exceeds 50 MiB with HTTP 400 (0 bytes billed)."
        )

    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name="l03_1_function_tools_over_bigquery",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["What are the top 3 product categories by completed revenue in TheLook?"],
        owner_tag="basics:l03_1",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
