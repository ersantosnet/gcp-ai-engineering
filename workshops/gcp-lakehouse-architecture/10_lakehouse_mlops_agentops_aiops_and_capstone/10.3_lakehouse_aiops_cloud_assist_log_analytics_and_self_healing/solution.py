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
"""Lesson 10.3 Solution [LIVE-CORE]: Self-healing controller & Gemini FinOps calculator."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import validate_dataplex_fqn  # noqa: E402
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
CostMode = Literal["standard", "flex", "batch", "batch_with_implicit_cache"]


def decide_self_healing_action(
    table_fqn: str,
    *,
    dq_passed: bool,
    file_count: int,
    avg_file_mb: float,
    retry_count: int = 0,
) -> dict[str, Any]:
    """Select the bounded AIOps self-healing action after validating `table_fqn` fail-closed."""
    allowed, reason = validate_dataplex_fqn(table_fqn)
    if not allowed:
        raise ValueError(f"Blocked self-healing evaluation for {table_fqn!r}: {reason}")
    if retry_count >= 2:
        action = "ESCALATE_CLOUD_ASSIST_INVESTIGATION"
    elif not dq_passed:
        action = "ROLLBACK_WAP_BRANCH"
    elif file_count > 1_000 and avg_file_mb < 32.0:
        action = "SCHEDULE_ICEBERG_COMPACTION"
    else:
        action = "NO_ACTION_HEALTHY"
    return {
        "table_fqn": table_fqn,
        "action": action,
        "retry_count": retry_count,
    }


def estimate_gemini_finops_savings(
    monthly_standard_usd: float,
    *,
    mode: CostMode,
    cached_input_fraction: float = 0.0,
) -> dict[str, float | str]:
    """Calculate effective monthly spend under Gemini 3+ PayGo, Flex, Batch & Implicit Cache."""
    if monthly_standard_usd < 0:
        raise ValueError("monthly_standard_usd must be non-negative.")
    if not (0.0 <= cached_input_fraction <= 1.0):
        raise ValueError("cached_input_fraction must lie in [0.0, 1.0].")

    if mode == "standard":
        optimized = monthly_standard_usd * (1.0 - 0.90 * cached_input_fraction)
    elif mode in {"flex", "batch"}:
        optimized = monthly_standard_usd * 0.50
    elif mode == "batch_with_implicit_cache":
        # Gemini 3+ stacks 50% batch discount with 90% implicit cache -> 95% off cached portion
        cached_cost = monthly_standard_usd * cached_input_fraction * 0.05
        uncached_cost = monthly_standard_usd * (1.0 - cached_input_fraction) * 0.50
        optimized = cached_cost + uncached_cost
    else:
        raise ValueError(f"Unsupported cost mode: {mode!r}.")

    savings = monthly_standard_usd - optimized
    return {
        "mode": mode,
        "standard_usd": round(monthly_standard_usd, 2),
        "optimized_usd": round(optimized, 2),
        "savings_usd": round(savings, 2),
        "effective_discount_pct": (
            round((savings / monthly_standard_usd) * 100.0, 1) if monthly_standard_usd > 0 else 0.0
        ),
    }


def _run_live(cfg: LakehouseConfig) -> int:
    decision = decide_self_healing_action(
        f"{cfg.project_id}.{cfg.lakehouse_catalog}.{cfg.iceberg_namespace}.gold_orders",
        dq_passed=False,
        file_count=50,
        avg_file_mb=200.0,
    )
    finops = estimate_gemini_finops_savings(
        4_000.0,
        mode="batch_with_implicit_cache",
        cached_input_fraction=0.70,
    )
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(
        json.dumps(
            {
                "project": cfg.masked_project,
                "self_healing": decision,
                "finops_estimate": finops,
                "soc_rows": rows,
            },
            indent=2,
            default=str,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    steps = (
        ("Verify Self-Healing Controller", "Guard FQN fail-closed; classify WAP rollback vs. compaction vs. escalation"),
        ("Verify Gemini 3+ FinOps Math", "Compute stacked 50% Batch + 90% Implicit Cache (95% total) discount"),
        ("Run Solution SecOps Correlation SQL", "Correlate GCP_CLOUDAUDIT volume with GCP_DLP_CONTEXT sensitivity"),
    )
    return run_lesson_cli(
        lesson_id="10.3",
        title="Lakehouse AIOps Solution",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
