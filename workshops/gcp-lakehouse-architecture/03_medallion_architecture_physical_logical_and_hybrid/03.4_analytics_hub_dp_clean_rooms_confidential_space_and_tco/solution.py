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
"""Lesson 03.4 Solution [LIVE-CORE]: Data Clean Room DP Budget Engine & CEL Policy Check."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import compare_medallion_patterns  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_ID = "03.4"
TITLE = "Solution — DP Clean Room Budget Session, CEL Guard & Deterministic TCO"


def evaluate_clean_room_session(
    *,
    max_epsilon_per_query: float,
    epsilon_budget: float,
    delta_per_query: float,
    delta_budget: float,
    query_requests: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Evaluate Data Clean Room DP queries enforcing per-query caps, refunds, and exhaustion."""
    eps_used = 0.0
    delta_used = 0.0
    exhausted_count = 0
    verdicts: list[dict[str, Any]] = []

    for req in query_requests:
        qid = str(req["query_id"])
        eps = float(req["epsilon"])
        dlt = float(req["delta"])
        ok = bool(req.get("succeeded", True))

        if eps <= 0 or eps > max_epsilon_per_query:
            verdicts.append({"query_id": qid, "status": "REJECTED_PER_QUERY_EPSILON"})
            continue
        if dlt <= 0 or dlt > delta_per_query:
            verdicts.append({"query_id": qid, "status": "REJECTED_PER_QUERY_DELTA"})
            continue
        if eps_used + eps > epsilon_budget + 1e-12 or delta_used + dlt > delta_budget + 1e-15:
            exhausted_count += 1
            verdicts.append({"query_id": qid, "status": "REJECTED_BUDGET_EXHAUSTED"})
            continue

        eps_used += eps
        delta_used += dlt
        if not ok:
            eps_used -= eps
            delta_used -= dlt
            verdicts.append({"query_id": qid, "status": "FAILED_REFUNDED"})
        else:
            verdicts.append({"query_id": qid, "status": "EXECUTED"})

    return {
        "verdicts": verdicts,
        "epsilon_used": round(eps_used, 6),
        "epsilon_remaining": round(max(0.0, epsilon_budget - eps_used), 6),
        "delta_used": round(delta_used, 12),
        "delta_remaining": round(max(0.0, delta_budget - delta_used), 12),
        "exhausted_count": exhausted_count,
    }


def validate_analytics_hub_exchange(exchange: Mapping[str, Any]) -> list[str]:
    """Enforce custom org-policy CEL invariants on a proposed Analytics Hub DataExchange."""
    violations: list[str] = []
    if exchange.get("discoveryType") == "DISCOVERY_TYPE_PUBLIC":
        violations.append("DENY: discoveryType cannot be DISCOVERY_TYPE_PUBLIC.")
    if not bool(exchange.get("logLinkedDatasetQueryUserEmail")):
        violations.append("DENY: logLinkedDatasetQueryUserEmail must be true for auditability.")
    if bool(exchange.get("contains_sensitive_entities")) and not exchange.get("dcrExchangeConfig"):
        violations.append("DENY: sensitive partner exchange requires dcrExchangeConfig.")
    for loc in exchange.get("replicaLocations", ()):
        if str(loc) != str(loc).lower():
            violations.append(f"DENY: replicaLocation '{loc}' must be lowercase for CEL matching.")
    return violations


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(f"[LIVE-CORE] Executed Lesson 03.4 solution.sql in {cfg.bq_location}; rows={len(rows)}")
    for row in rows:
        print(f"  - {row}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 03.4 reference solution CLI."""
    session = evaluate_clean_room_session(
        max_epsilon_per_query=2.0,
        epsilon_budget=5.0,
        delta_per_query=1e-4,
        delta_budget=5e-4,
        query_requests=[
            {"query_id": "q1", "epsilon": 2.0, "delta": 1e-4, "succeeded": True},
            {"query_id": "q2", "epsilon": 2.0, "delta": 1e-4, "succeeded": False},
            {"query_id": "q3", "epsilon": 2.0, "delta": 1e-4, "succeeded": True},
            {"query_id": "q4", "epsilon": 2.0, "delta": 1e-4, "succeeded": True},
        ],
    )
    cel_hits = validate_analytics_hub_exchange(
        {
            "discoveryType": "DISCOVERY_TYPE_PUBLIC",
            "logLinkedDatasetQueryUserEmail": False,
            "contains_sensitive_entities": True,
            "replicaLocations": ["US-CENTRAL1"],
        }
    )
    tco = compare_medallion_patterns(
        bronze_tb=100.0, daily_churn_pct=5.0, retention_days=30, tier_count=3
    )
    cheapest = min(tco, key=lambda r: float(r["monthly_storage_usd"]))

    steps = [
        (
            "DP Clean Room Session Evaluation (Break-It #6)",
            f"eps_used={session['epsilon_used']}/5.0, remaining={session['epsilon_remaining']}, "
            f"exhausted_blocked={session['exhausted_count']}, "
            f"statuses={[v['status'] for v in session['verdicts']]}.",
        ),
        (
            "Analytics Hub Custom CEL Policy Check",
            f"Caught {len(cel_hits)} disallowed public/unlogged/uppercase exchange property error(s).",
        ),
        (
            "Deterministic 4-Pattern TCO Ranking (100 TiB)",
            f"Lowest storage={cheapest['pattern']} (USD {cheapest['monthly_storage_usd']:,.2f}/mo; "
            "deterministic analytical reference model; weigh against BI recomputation).",
        ),
    ]
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=LESSON_DIR / "solution.sql",
        live_runner=_run_live,
    )


if __name__ == "__main__":
    raise SystemExit(main())
