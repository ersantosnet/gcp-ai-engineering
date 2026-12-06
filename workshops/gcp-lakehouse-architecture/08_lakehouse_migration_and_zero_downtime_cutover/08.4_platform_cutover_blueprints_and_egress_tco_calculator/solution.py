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
"""Lesson 08.4 [LIVE-CORE] — Reference Solution (Formula #4 + 6-Gate Cutover & Rollback Engine)."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import MIN_BYTES_BILLED, LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import cross_cloud_egress_breakeven  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

LESSON_ID = "08.4"
LESSON_TITLE = "Solution — Formula #4 TCO + 6-Gate Cutover & Rollback Decision Engine"
EXEC_TAG: ExecTag = "LIVE-CORE"
SQL_PATH = LESSON_DIR / "solution.sql"


def evaluate_cutover_readiness(
    *,
    dataset_size_tb: float,
    monthly_scan_tb: float,
    cache_hit_rate: float,
    use_cci: bool,
    decommissioning_source: bool,
    gates: Mapping[str, Any],
) -> dict[str, Any]:
    """Combine Formula #4 TCO with all 6 quantitative Go/No-Go migration cutover gates."""
    tco = cross_cloud_egress_breakeven(
        dataset_size_tb=dataset_size_tb,
        monthly_scan_tb=monthly_scan_tb,
        cache_hit_rate=cache_hit_rate,
        use_cci=use_cci,
    )
    strategy = (
        "FEDERATE"
        if (not decommissioning_source and tco["recommended_strategy"] == "FEDERATE")
        else "MIGRATE"
    )

    blocked: list[str] = []
    if int(gates.get("consecutive_green_parity_days", 0)) < 7:
        blocked.append("gate1_parity_burn_in_days")
    if abs(float(gates.get("financial_variance_usd", 1.0))) > 0.0:
        blocked.append("gate1_financial_variance")
    if float(gates.get("cdc_lag_minutes", 9999.0)) > float(gates.get("max_rpo_minutes", 0.0)):
        blocked.append("gate2_cdc_freshness")
    if float(gates.get("p95_latency_ratio", 99.0)) > 1.0:
        blocked.append("gate3_p95_latency")
    if abs(float(gates.get("cost_variance_pct", 99.0))) > 15.0:
        blocked.append("gate3_cost_variance")
    if gates.get("security_negative_tests_passed") is not True:
        blocked.append("gate4_security_negative_tests")
    if int(gates.get("sts_phantom_deletes", 1)) != 0:
        blocked.append("gate5_sts_delete_reconciliation")
    if (
        gates.get("rollback_snapshot_verified") is not True
        or gates.get("indirection_alias_ready") is not True
    ):
        blocked.append("gate6_rollback_readiness")

    return {
        "strategy": strategy,
        "tco": tco,
        "go_for_cutover": strategy == "MIGRATE" and len(blocked) == 0,
        "blocked_gates": blocked,
    }


def evaluate_hypercare_rollback(
    *,
    financial_variance_usd: float,
    p99_to_sla_ratio: float,
    breach_minutes: int,
    security_incidents: int,
) -> str:
    """Return immediate rollback trigger reason or `'STAY_ON_GCP'` during Hypercare."""
    if abs(financial_variance_usd) > 0.01:
        return "ROLLBACK_FINANCIAL_VARIANCE"
    if p99_to_sla_ratio > 3.0 and breach_minutes >= 15:
        return "ROLLBACK_P99_LATENCY_BREACH"
    if security_incidents > 0:
        return "ROLLBACK_SECURITY_INCIDENT"
    return "STAY_ON_GCP"


def _verify_self_checks() -> tuple[dict[str, Any], dict[str, Any]]:
    """Run deterministic Go, Blocked, Federate, and Rollback verification checks."""
    green_gates = {
        "consecutive_green_parity_days": 7,
        "financial_variance_usd": 0.0,
        "cdc_lag_minutes": 10.0,
        "max_rpo_minutes": 60.0,
        "p95_latency_ratio": 0.92,
        "cost_variance_pct": 4.5,
        "security_negative_tests_passed": True,
        "sts_phantom_deletes": 0,
        "rollback_snapshot_verified": True,
        "indirection_alias_ready": True,
    }
    go_res = evaluate_cutover_readiness(
        dataset_size_tb=20.0,
        monthly_scan_tb=120.0,
        cache_hit_rate=0.40,
        use_cci=False,
        decommissioning_source=False,
        gates=green_gates,
    )
    blocked_res = evaluate_cutover_readiness(
        dataset_size_tb=20.0,
        monthly_scan_tb=120.0,
        cache_hit_rate=0.40,
        use_cci=False,
        decommissioning_source=True,
        gates={**green_gates, "sts_phantom_deletes": 3, "financial_variance_usd": 0.25},
    )
    fed_res = evaluate_cutover_readiness(
        dataset_size_tb=50.0,
        monthly_scan_tb=25.0,
        cache_hit_rate=0.92,
        use_cci=True,
        decommissioning_source=False,
        gates=green_gates,
    )
    assert go_res["strategy"] == "MIGRATE" and go_res["go_for_cutover"] is True
    assert blocked_res["go_for_cutover"] is False
    assert "gate5_sts_delete_reconciliation" in blocked_res["blocked_gates"]
    assert fed_res["strategy"] == "FEDERATE"
    assert (
        evaluate_hypercare_rollback(
            financial_variance_usd=0.45,
            p99_to_sla_ratio=0.9,
            breach_minutes=0,
            security_incidents=0,
        )
        == "ROLLBACK_FINANCIAL_VARIANCE"
    )
    assert (
        evaluate_hypercare_rollback(
            financial_variance_usd=0.0,
            p99_to_sla_ratio=1.1,
            breach_minutes=0,
            security_incidents=0,
        )
        == "STAY_ON_GCP"
    )
    return go_res, blocked_res


def _run_live(cfg: LakehouseConfig) -> int:
    """Execute self-checks plus guarded live hypercare rollback SQL."""
    _verify_self_checks()
    first_stmt = [s.strip() for s in SQL_PATH.read_text(encoding="utf-8").split(";") if s.strip()][0]
    rows = execute_query_guarded(
        first_stmt,
        cfg,
        readonly=True,
        max_bytes_billed=max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        location=cfg.bq_location,
    )
    print(f"[LIVE SOLUTION 08.4] Evaluated {len(rows)} hypercare windows:")
    for row in rows:
        print(" ", row)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 08.4 solution CLI."""
    go_res, blocked_res = _verify_self_checks()
    steps = (
        (
            "Hot Internet Table (20 TiB, 120 TiB/mo, 40% hit)",
            f"strategy={go_res['strategy']} | go={go_res['go_for_cutover']} | "
            f"h*={go_res['tco']['breakeven_cache_hit_rate']:.2%}",
        ),
        (
            "Blocked Gate Scenario (phantom deletes + USD 0.25 variance)",
            f"go={blocked_res['go_for_cutover']} | blocked={','.join(blocked_res['blocked_gates'])}",
        ),
        (
            "Hypercare Rollback Trigger Check",
            "Verified immediate rollback on variance > USD 0.01, p99 > 3x for 15m, or security alert.",
        ),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=SQL_PATH,
        live_runner=_run_live,
    )


if __name__ == "__main__":
    raise SystemExit(main())
