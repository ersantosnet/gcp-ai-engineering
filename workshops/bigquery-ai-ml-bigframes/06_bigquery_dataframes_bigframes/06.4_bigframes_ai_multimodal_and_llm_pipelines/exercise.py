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
"""Lesson 06.4 Exercise: Multimodal Telecom Tower Enrichment with bbq.obj & bbq.ai."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def run_multimodal_tower_enrichment(cfg: BqAiConfig) -> dict[str, Any]:
    """Enrich telecom tower churn metrics with verified `bigframes==2.54.0` `bbq.obj` & `bbq.ai`.

    TODO:
      1. Seed `${PROJECT_ID}.${BQ_DATASET}.solution_06_4_tower_enriched` joining tower churn
         KPIs with `OBJ.MAKE_REF(asset_uri, ...)` (using alias `object_ref`, never `AS ref`).
      2. Connect a partial-ordering BigFrames session via `from bigframes import BigQueryOptions`.
      3. Enrich `object_ref` with `bbq.obj.fetch_metadata` and `bbq.obj.get_access_url(..., mode="r")`.
      4. Classify dispatch urgency with `bbq.ai.classify` (`gemini-3.5-flash-lite`) and embed
         inspection summaries with `bbq.ai.embed` (`gemini-embedding-2`) — NEVER calling `.blob`.
      5. Record the table in `bq_ai_lab.ledger`, close the session in `finally:`, and return
         a bounded `.peek(5)` summary dictionary.
    """
    raise NotImplementedError(
        "TODO (Lesson 06.4): Implement run_multimodal_tower_enrichment(cfg) using "
        "bbq.obj + bbq.ai (without legacy Series.blob). See exercise.sql and solution.py."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 06.4 Exercise Scaffold.")
    parser.add_argument("--print-plan", action="store_true", help="Print exercise plan offline.")
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 06.4 Exercise Plan ===")
        print(render_sql_template(sql_text, cfg))
        return 0

    run_multimodal_tower_enrichment(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
