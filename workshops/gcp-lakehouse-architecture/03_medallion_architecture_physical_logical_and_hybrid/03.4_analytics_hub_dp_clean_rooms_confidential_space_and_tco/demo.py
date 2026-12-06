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
"""Lesson 03.4 [LIVE-CORE]: Analytics Hub, DP Clean Rooms, Confidential Space & TCO."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import dataclass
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
from lakehouse_lab.ledger import record_resource  # noqa: E402
from lakehouse_lab.medallion_model import compare_medallion_patterns  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_ID = "03.4"
TITLE = "Analytics Hub, DP Clean Rooms, Confidential Space, TCO & Break-It #6"

CUSTOM_CONSTRAINT_YAML = """\
name: organizations/ORGANIZATION_ID/customConstraints/custom.denyPublicDataExchanges
resourceTypes:
- analyticshub.googleapis.com/DataExchange
methodTypes:
- CREATE
- UPDATE
condition: "resource.discoveryType == 'DISCOVERY_TYPE_PUBLIC'"
actionType: DENY
displayName: Reject public Analytics Hub DataExchanges
description: Enforce private-only DataExchange resources across the organization.
"""


@dataclass
class CleanRoomBudgetAccountant:
    """Tracks cumulative Data Clean Room `(epsilon_budget, delta_budget)` with upfront deduction."""

    max_epsilon_per_query: float
    epsilon_budget: float
    delta_per_query: float
    delta_budget: float
    epsilon_used: float = 0.0
    delta_used: float = 0.0

    def reserve_and_run(
        self,
        *,
        epsilon: float,
        delta: float,
        query_succeeded: bool = True,
    ) -> dict[str, Any]:
        """Deduct budget upfront, reject exhaustion, and refund failed or cancelled queries."""
        if epsilon <= 0 or epsilon > self.max_epsilon_per_query:
            return {
                "allowed": False,
                "reason": (
                    f"epsilon={epsilon} violates (0, max_epsilon_per_query="
                    f"{self.max_epsilon_per_query}]."
                ),
                "epsilon_remaining": round(self.epsilon_budget - self.epsilon_used, 6),
            }
        if delta <= 0 or delta > self.delta_per_query:
            return {
                "allowed": False,
                "reason": f"delta={delta} violates (0, delta_per_query={self.delta_per_query}].",
                "epsilon_remaining": round(self.epsilon_budget - self.epsilon_used, 6),
            }
        if self.epsilon_used + epsilon > self.epsilon_budget + 1e-12:
            return {
                "allowed": False,
                "reason": (
                    "epsilon_budget exhausted; contributor must run ALTER VIEW or recreate view."
                ),
                "epsilon_remaining": round(self.epsilon_budget - self.epsilon_used, 6),
            }
        if self.delta_used + delta > self.delta_budget + 1e-15:
            return {
                "allowed": False,
                "reason": "delta_budget exhausted; contributor must run ALTER VIEW.",
                "epsilon_remaining": round(self.epsilon_budget - self.epsilon_used, 6),
            }

        # Upfront deduction while query is in flight
        self.epsilon_used += epsilon
        self.delta_used += delta
        if not query_succeeded:
            # Failed or cancelled Clean Room queries refund reserved privacy budget
            self.epsilon_used -= epsilon
            self.delta_used -= delta
            return {
                "allowed": True,
                "refunded": True,
                "reason": "Query failed/cancelled; reserved privacy budget refunded.",
                "epsilon_remaining": round(self.epsilon_budget - self.epsilon_used, 6),
            }
        return {
            "allowed": True,
            "refunded": False,
            "reason": "Query executed under differential privacy policy.",
            "epsilon_remaining": round(self.epsilon_budget - self.epsilon_used, 6),
        }


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "demo.sql").read_text(encoding="utf-8")
    managed_resources = (
        ("bq_table", f"{cfg.project_id}.lakehouse_gold.l034_partner_transactions"),
        ("bq_view", f"{cfg.project_id}.lakehouse_gold.l034_dcr_campaign_dp_v"),
    )
    try:
        rows = execute_query_guarded(sql_text, cfg, readonly=False)
    finally:
        for kind, resource_id in managed_resources:
            record_resource(kind, resource_id, owner_tag="lesson_03_4")
    print(f"[LIVE-CORE] Executed Lesson 03.4 demo.sql in {cfg.bq_location}; DP rows={len(rows)}")
    for row in rows:
        print(f"  - {row}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 03.4 CLI (`--print-plan`, `--sql-dry-run`, or live GCP execution)."""
    acct = CleanRoomBudgetAccountant(
        max_epsilon_per_query=2.0,
        epsilon_budget=6.0,
        delta_per_query=1e-4,
        delta_budget=5e-4,
    )
    outcomes = [
        acct.reserve_and_run(epsilon=2.0, delta=1e-4, query_succeeded=True),
        acct.reserve_and_run(epsilon=2.0, delta=1e-4, query_succeeded=False),  # refunded!
        acct.reserve_and_run(epsilon=2.0, delta=1e-4, query_succeeded=True),
        acct.reserve_and_run(epsilon=2.0, delta=1e-4, query_succeeded=True),
        acct.reserve_and_run(epsilon=2.0, delta=1e-4, query_succeeded=True),  # rejected!
    ]
    tco_rows = compare_medallion_patterns(
        bronze_tb=100.0, daily_churn_pct=5.0, retention_days=30, tier_count=3
    )
    tco_summary = ", ".join(
        f"{r['pattern']}=USD {r['monthly_storage_usd']:,.2f}/mo ({r['amplification_factor']:.2f}x)"
        for r in tco_rows
    )
    steps = [
        (
            "Analytics Hub & Custom Org Policy CEL",
            "Linked Datasets, Pub/Sub Stream Sharing, Marketplace, Delta Sharing; "
            "CEL denies DISCOVERY_TYPE_PUBLIC on CREATE/UPDATE (dry-run skips existing DCR).",
        ),
        (
            "Break-It #6: Cross-Org RLS -> DP Clean Room Budget",
            f"5 queries (1 failed/refunded): allowed={sum(o['allowed'] for o in outcomes)}, "
            f"exhausted_blocked={not outcomes[-1]['allowed']}, "
            f"remaining_eps={outcomes[-1]['epsilon_remaining']}.",
        ),
        (
            "Confidential Space TEE vs. DP Clean Room",
            "AMD SEV / Intel TDX + NVIDIA Confidential Computing with WIF remote attestation "
            "for multi-party ML (optional STET tooling pending empirical probe).",
        ),
        (
            "Deterministic 4-Pattern TCO Model (100 TiB, 3 tiers, 5% churn, 30d)",
            f"[Analytical Reference Rates] {tco_summary}",
        ),
    ]
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=LESSON_DIR / "demo.sql",
        live_runner=_run_live,
    )


if __name__ == "__main__":
    raise SystemExit(main())
