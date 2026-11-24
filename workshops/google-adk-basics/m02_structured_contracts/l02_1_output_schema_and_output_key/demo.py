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
"""Lesson l02_1 6-stage CLI runner for output_schema + output_key + tools."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from pydantic import ValidationError

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Reject an out-of-range KPI row with Pydantic before BigQuery ingestion."""
    _ = cfg
    prefix = "[offline] " if offline else ""
    lines: list[str] = []

    bad_row = {
        "category": "Outerwear & Coats",
        "orders": -5,
        "revenue_usd": 184250.0,
        "return_rate_pct": 145.0,
        "risk_flag": "WATCH_RETURNS",
    }
    try:
        lesson_agent.TheLookCategoryKpiRow.model_validate(bad_row)
    except ValidationError as exc:
        lines.append(
            f"{prefix}Caught invalid BigQuery KPI row (ValidationError, {exc.error_count()} field error(s)): "
            "orders=-5 (< 0) and return_rate_pct=145.0 (> 100.0) were rejected before write."
        )

    lines.append(
        f"{prefix}ADK 2.15 tool+schema note: live Gemini combines output_schema with tools via "
        "injected `set_model_response`, while ScriptedLlm sets response_schema directly."
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    summary = run_lesson_demo(
        lesson_name="l02_1_output_schema_and_output_key",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Produce the BigQuery KPI row for Outerwear & Coats."],
        owner_tag="basics:l02_1",
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    saved = summary.get("state", {}).get("thelook_kpi_row")
    if saved is not None:
        validated = lesson_agent.TheLookCategoryKpiRow.model_validate(saved)
        print(f"Validated session.state['thelook_kpi_row']: {validated.model_dump()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
