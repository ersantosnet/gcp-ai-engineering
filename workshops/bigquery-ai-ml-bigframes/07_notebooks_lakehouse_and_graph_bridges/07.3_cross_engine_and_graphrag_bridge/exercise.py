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
"""Lesson 07.3 Exercise: Cross-Engine Selector & Hybrid Vector + ISO GQL GraphRAG.

Complete the TODO functions below, then compare against `solution.py`.
Run `--print-plan` to inspect the exercise scaffold offline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def recommend_compute_engine(workload_kind: str) -> str:
    """Return the recommended engine (`bigquery_ai_sql`, `bigframes`, `managed_spark`, or `bigquery_graph`).

    TODO:
      Map workload kinds cleanly, noting that multi-hop GraphRAG (`bigquery_graph`)
      must run through the BigQuery client or `%%bigquery --graph` rather than Managed MCP.
    """
    del workload_kind
    raise NotImplementedError(
        "TODO (Lesson 07.3): Implement recommend_compute_engine(workload_kind) "
        "and build_graphrag_steps(cfg). See exercise.sql and solution.py."
    )


def build_graphrag_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL/GQL steps creating `solution_logistics_graph` and running `VECTOR_SEARCH` + `GRAPH_TABLE`.

    TODO:
      1. Create `solution_graph_carriers` (with `AI.EMBED`), `solution_graph_hubs`,
         `solution_graph_edges`, and `CREATE OR REPLACE PROPERTY GRAPH solution_logistics_graph`.
      2. Join `VECTOR_SEARCH` (`top_k => 2`) with `GRAPH_TABLE(... MATCH ... COLUMNS (...))`
         using `FILTER EXISTS` or outer SQL joins rather than correlated `EXISTS`
         subqueries inside a GQL `WHERE` clause.
    """
    del cfg
    raise NotImplementedError(
        "TODO (Lesson 07.3): Implement build_graphrag_steps(cfg) to create "
        "`solution_logistics_graph` and query 2-hop shared-destination hubs."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 07.3 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 07.3 Exercise Plan ===")
        print(
            "Reminder: Managed BigQuery MCP execute_sql_readonly does NOT support GQL; "
            "execute GRAPH_TABLE via google-cloud-bigquery or %%bigquery --graph."
        )
        print(render_sql_template(sql_text, cfg))
        return 0

    build_graphrag_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
