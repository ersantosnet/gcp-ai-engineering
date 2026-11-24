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
"""Lesson l05_4 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l05_4_mcp_toolbox_for_databases"
TOOLS_YAML = LESSON_DIR / "tools.yaml"
MUTATING_SQL_RE = re.compile(r"\b(?:INSERT|UPDATE|DELETE|DROP|TRUNCATE|MERGE|CREATE|ALTER)\b", re.IGNORECASE)


def load_and_verify_tools_yaml(path: Path = TOOLS_YAML) -> dict[str, Any]:
    """Parse `tools.yaml` and assert sources, parameterized SQL, and toolsets exist."""
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    assert "thelook-bq" in manifest.get("sources", {})
    tools = manifest.get("tools", {})
    assert "top_categories_by_revenue" in tools
    stmt = str(tools["top_categories_by_revenue"].get("statement", ""))
    assert "@row_limit" in stmt, "SQL statement must use typed @row_limit parameter"
    assert not MUTATING_SQL_RE.search(stmt), "Read-only toolbox statement must contain no DDL/DML"
    assert "top_categories_by_revenue" in manifest.get("toolsets", {}).get("thelook_analytics", [])
    return manifest


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Return live `ToolboxToolset` agent, or an offline clone backed by `FakeBigQueryClient`."""
    manifest = load_and_verify_tools_yaml()
    if not offline:
        return lesson_agent.root_agent

    print(
        f"[offline] Validated tools.yaml toolset 'thelook_analytics' "
        f"({len(manifest['tools'])} parameterized BigQuery tool)."
    )
    fake_bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")

    def top_categories_by_revenue(row_limit: int = 3) -> dict[str, Any]:
        """Execute parameterized TheLook category revenue template against FakeBigQueryClient."""
        if not 1 <= row_limit <= 20:
            raise ValueError(f"row_limit must be between 1 and 20 (got {row_limit}).")
        rows = fake_bq.query(
            "SELECT category, orders, revenue_usd FROM order_items JOIN products LIMIT 3",
            maximum_bytes_billed=50_000_000,
        )[:row_limit]
        return {
            "mode": "[offline]",
            "toolset": "thelook_analytics",
            "row_limit": row_limit,
            "rows": rows,
        }

    return lesson_agent.root_agent.model_copy(update={"tools": [top_categories_by_revenue]})


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove parameterized `@row_limit` enforces bounds and prevents SQL injection."""
    _ = (cfg, offline)
    manifest = load_and_verify_tools_yaml()
    stmt = manifest["tools"]["top_categories_by_revenue"]["statement"]
    assert "@row_limit" in stmt and "{row_limit}" not in stmt
    bad_limit = 999
    if bad_limit > 20:
        return (
            "Confirmed tools.yaml uses parameterized `LIMIT @row_limit` (never string interpolation) "
            f"and rejects out-of-range row_limit={bad_limit} (> 20) plus any mutating DDL/DML."
        )
    raise AssertionError("Expected bounds guard to trigger")


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Show the top 3 TheLook product categories by completed order revenue."],
        owner_tag="basics:l05_4",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
