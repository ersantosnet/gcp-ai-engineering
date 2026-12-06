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
"""Lesson 10.4 Capstone Exercise [LIVE-CORE]: Implement the 100-point Lakehouse Platform."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.config import LakehouseConfig  # noqa: E402

EXEC_TAG = "LIVE-CORE"

CAPSTONE_SQL_TEMPLATES: dict[str, str] = {}


def build_readonly_mcp_toolset() -> Any:
    """Return a read-only `McpToolset` pointing to `https://bigquery.googleapis.com/mcp`.

    TODO: Include `execute_sql_readonly` in `tool_filter` and exclude mutating `execute_sql`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement build_readonly_mcp_toolset() for Capstone 10.4."
    )


def build_capstone_tools(
    cfg: LakehouseConfig,
    *,
    bq_client: Any | None = None,
    catalog_client: Any | None = None,
) -> list[Any]:
    """Return typed `FunctionTool`s for guarded SQL, FQN-safe catalog lookup, and Medallion TCO.

    TODO:
      1. `execute_readonly_lakehouse_sql(sql: str) -> dict` with `sql_guard` + cross-location + >= 50 MiB cap.
      2. `lookup_governed_catalog_entry(entry_fqn: str) -> dict` calling `validate_dataplex_fqn` first.
      3. `compute_medallion_tco_summary(bronze_tb: float, daily_churn_pct: float, retention_days: int) -> dict`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement build_capstone_tools() for Capstone 10.4."
    )


def screen_capstone_turn(
    prompt: str,
    tool_output: Any,
    cfg: LakehouseConfig,
    *,
    dlp_client: Any | None = None,
    armor_client: Any | None = None,
) -> Any:
    """Enforce Cloud DLP v2 strictly BEFORE Regional Model Armor on prompt and tool output.

    TODO: Call `lakehouse_lab.safety.screen_text_dlp_then_model_armor()` failing closed on prompt block.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement screen_capstone_turn() for Capstone 10.4."
    )


def build_capstone_workflow(
    cfg: LakehouseConfig,
    *,
    dlp_client: Any | None = None,
    armor_client: Any | None = None,
    bq_client: Any | None = None,
    catalog_client: Any | None = None,
    llm: Any | None = None,
    tools: list[Any] | None = None,
) -> Any:
    """Compile an ADK 2.15 `Workflow` (`START`, `Edge`, `FunctionNode`, `LlmAgent`).

    TODO: Wire input safety gate -> evidence tools -> LlmAgent synthesizer -> output safety gate.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement build_capstone_workflow() for Capstone 10.4."
    )


def run_capstone(
    cfg: LakehouseConfig,
    query: str,
    *,
    dlp_client: Any | None = None,
    armor_client: Any | None = None,
    bq_client: Any | None = None,
    catalog_client: Any | None = None,
    llm: Any | None = None,
    ledger_path: Path | None = None,
    owner_tag: str = "capstone_10_4",
) -> Any:
    """Execute the compiled `Workflow` via `InMemoryRunner`, clean up ledger, return Pydantic model.

    TODO: Record temporary resource in ledger, tear down via `teardown_owner()`, return `CapstoneResult`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement run_capstone() for Capstone 10.4."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 10.4 Capstone Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 10.4 Capstone Exercise Plan (5 x 20 = 100 pts) ===")
        print("  R1 (20 pts): Zero anti-fake/legacy/retired models; build ADK 2.15 Workflow + Pydantic result.")
        print("  R2 (20 pts): 4-part P.C.N.T read-only SQL, >= 50 MiB cap, cross-location guard, Medallion TCO.")
        print("  R3 (20 pts): Fail-closed INFORMATION_SCHEMA FQN guard + Knowledge Catalog nonce propagation.")
        print("  R4 (20 pts): Cloud DLP v2 strictly before Regional Model Armor + @functools.wraps tool schemas.")
        print("  R5 (20 pts): Real InMemoryRunner execution, agent_events, Studio :8092, ledger remaining_active=0.")
        print("  Verify with: python grade.py --offline --target exercise")
        return 0

    run_capstone(LakehouseConfig.from_env(), "Summarize completed Gold Iceberg orders")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
