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
"""Lesson 09.3 Capstone Exercise Scaffold: Multimodal Enterprise Intelligence Agent.

Complete all four required exports below so `grade.py --offline --target exercise`
reaches `SCORE: 100/100`, then compare against `solution.py`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from google.adk.tools import FunctionTool
from google.adk.workflow import Workflow

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import DEFAULT_STUDIO_PORT, MIN_BYTES_BILLED, BqAiConfig  # noqa: E402
from bq_ai_lab.safety import SafetyVerdict  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_capstone_tools(
    cfg: BqAiConfig,
    *,
    bq_client: Any = None,
) -> list[FunctionTool]:
    """Return typed ADK `FunctionTool` instances for multimodal RAG, ML, and read-only SQL.

    TODO:
      1. Build `search_and_rerank_filings(query: str, top_k: int = 50, rerank_top_n: int = 5)`.
      2. Build `run_foundation_ml_insight(scenario: str = "timesfm3_multivariate", horizon: int = 6)`.
      3. Build `execute_readonly_analytics_sql(sql: str)` validating `bq_ai_lab.sql_guard`
         (`readonly_only=True`) and enforcing `maximum_bytes_billed >= 50 MiB`.
    """
    del cfg, bq_client
    raise NotImplementedError(
        "TODO (Lesson 09.3): Implement build_capstone_tools(cfg, bq_client=...) returning "
        "schema-preserving FunctionTool instances. See solution.py for guidance."
    )


def screen_capstone_turn(
    prompt: str,
    tool_output: Any,
    cfg: BqAiConfig,
    *,
    dlp_client: Any = None,
    ma_client: Any = None,
) -> SafetyVerdict:
    """Enforce Cloud DLP v2 strictly BEFORE Regional Model Armor on prompt and tool output.

    TODO:
      Call `bq_ai_lab.safety.screen_text_dlp_then_model_armor` on `prompt` (`direction="prompt"`),
      fail closed if blocked, and screen `tool_output` (`direction="response"`) including non-dict
      Pydantic models or lists.
    """
    del prompt, tool_output, cfg, dlp_client, ma_client
    raise NotImplementedError(
        "TODO (Lesson 09.3): Implement screen_capstone_turn(...) enforcing Cloud DLP v2 "
        "strictly before Regional Model Armor. See solution.py for guidance."
    )


def build_capstone_workflow(
    cfg: BqAiConfig,
    *,
    dlp_client: Any = None,
    ma_client: Any = None,
    bq_client: Any = None,
) -> Workflow:
    """Compile an ADK 2.15.0 graph-based `Workflow` (`START`, `Edge`, `FunctionNode`).

    TODO:
      Wire explicit `FunctionNode` stages for inbound safety screening, guarded BigQuery AI
      tool execution, and outbound safety screening inside a `google.adk.workflow.Workflow`.
    """
    del cfg, dlp_client, ma_client, bq_client
    raise NotImplementedError(
        "TODO (Lesson 09.3): Implement build_capstone_workflow(...) returning a compiled "
        "ADK 2.15.0 Workflow graph. See solution.py for guidance."
    )


def run_capstone(
    prompt: str,
    cfg: BqAiConfig,
    *,
    dlp_client: Any = None,
    ma_client: Any = None,
    bq_client: Any = None,
) -> dict[str, Any]:
    """Run the compiled ADK 2.15.0 `Workflow` via `InMemoryRunner` and emit `agent_events`.

    TODO:
      Execute `build_capstone_workflow(...)` with `google.adk.runners.InMemoryRunner`,
      collect structured `agent_events`, link `http://127.0.0.1:8091`, and ensure clean
      ledger teardown (`remaining_active == 0`).
    """
    del prompt, cfg, dlp_client, ma_client, bq_client
    raise NotImplementedError(
        "TODO (Lesson 09.3): Implement run_capstone(...) driving the compiled Workflow "
        "through InMemoryRunner with clean teardown. See solution.py for guidance."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 09.3 Capstone Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print capstone exercise checklist and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 09.3 Capstone Exercise Plan ===")
        print(
            f"Safety floor: >= {MIN_BYTES_BILLED:,} B | "
            f"Showcase Studio: http://127.0.0.1:{DEFAULT_STUDIO_PORT}"
        )
        print(render_sql_template(sql_text, cfg))
        return 0

    run_capstone("Summarize ACME Q4 margin drivers.", cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
