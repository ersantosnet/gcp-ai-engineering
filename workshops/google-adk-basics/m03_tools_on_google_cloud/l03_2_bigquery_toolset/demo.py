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
"""Lesson l03_2 6-stage CLI runner for ADK 2.15 BigQueryToolset and Knowledge Catalog."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from pydantic import ValidationError

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    if not offline:
        return lesson_agent.root_agent

    from adk_lab.fakes import FakeBigQueryClient, FakeKnowledgeCatalogClient

    project = cfg.project_id or "my-project-id"
    bq = FakeBigQueryClient(project=project)
    catalog = FakeKnowledgeCatalogClient(project=project)

    def list_table_ids(dataset_id: str = "thelook_ecommerce") -> dict[str, Any]:
        """Offline stand-in for BigQueryToolset.list_table_ids."""
        return {"status": "ok", "dataset_id": dataset_id, "tables": sorted(bq.tables.keys())}

    def get_table_info(table_id: str = "orders") -> dict[str, Any]:
        """Offline stand-in for BigQueryToolset.get_table_info."""
        rows = bq.tables.get(table_id, [])
        return {
            "status": "ok",
            "table_id": table_id,
            "columns": sorted(rows[0].keys()) if rows else [],
        }

    def execute_sql(query: str) -> dict[str, Any]:
        """Offline stand-in for BigQueryToolset.execute_sql under WriteMode.BLOCKED."""
        rows = bq.query(query, maximum_bytes_billed=lesson_agent.bq_tool_config.maximum_bytes_billed)
        return {"status": "ok", "write_mode": "BLOCKED", "rows": rows}

    def search_catalog(prompt: str) -> dict[str, Any]:
        """Offline stand-in for BigQueryToolset.search_catalog (Knowledge Catalog)."""
        return {"status": "ok", "entries": catalog.search_entries(prompt)}

    return lesson_agent.root_agent.model_copy(
        update={"tools": [list_table_ids, get_table_info, execute_sql, search_catalog]}
    )


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove BigQueryToolConfig 10 MiB minimum validation and WriteMode.BLOCKED DML rejection."""
    prefix = "[offline] " if offline else ""
    lines: list[str] = []

    sub_floor_bytes = 5_000_000
    try:
        BigQueryToolConfig(
            write_mode=WriteMode.BLOCKED,
            maximum_bytes_billed=sub_floor_bytes,
        )
        raise AssertionError("Expected ValidationError for maximum_bytes_billed < 10_485_760.")
    except (ValidationError, ValueError) as exc:
        lines.append(
            f"{prefix}Caught BigQueryToolConfig 10 MiB floor error ({type(exc).__name__}): "
            f"sub-floor cap ({sub_floor_bytes:_} bytes) is rejected because BigQueryToolConfig requires >= 10_485_760 (10 MiB)."
        )

    mutating_sql = "DELETE FROM orders WHERE order_id = 1001"
    if offline:
        from adk_lab.fakes import FakeBigQueryClient

        bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
        try:
            bq.query(mutating_sql)
            raise AssertionError("Expected PermissionError for mutating SQL under WriteMode.BLOCKED.")
        except PermissionError as exc:
            lines.append(f"{prefix}WriteMode.BLOCKED rejected mutating SQL (PermissionError): {exc}")
    else:
        lines.append(
            f"[live] WriteMode.BLOCKED inspects BigQuery dry-run statement_type and rejects `{mutating_sql}` "
            "before execution (only SELECT statements are permitted)."
        )

    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name="l03_2_bigquery_toolset",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "List tables in bigquery-public-data.thelook_ecommerce, search the catalog "
            "for orders metadata, and run a read-only SELECT for top category revenue."
        ],
        owner_tag="basics:l03_2",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
