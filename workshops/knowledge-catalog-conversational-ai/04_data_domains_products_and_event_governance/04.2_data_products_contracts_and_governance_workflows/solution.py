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
"""Lesson 04.2 reference solution: DataProduct contract validator & workflow compliance check."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.datasets import RESTRICTED_TABLES, TRAP_TABLES  # noqa: E402

ALLOWED_CADENCES: frozenset[str] = frozenset({"HOURLY", "DAILY", "WEEKLY", "MONTHLY"})


def validate_data_product_bundle(
    *,
    asset_tables: Sequence[str],
    access_group_ids: Sequence[str],
    owner_emails: Sequence[str],
    refresh_cadence: str,
) -> list[str]:
    """Return a list of contract violations for a candidate `DataProduct` (empty if valid)."""
    issues: list[str] = []
    if not (1 <= len(asset_tables) <= 50):
        issues.append(f"asset_tables count {len(asset_tables)} must be in [1, 50].")
    if not (1 <= len(access_group_ids) <= 3):
        issues.append(f"access_group_ids count {len(access_group_ids)} must be in [1, 3].")
    if not [e for e in owner_emails if e.strip()]:
        issues.append("At least one group owner email is required.")
    if refresh_cadence.strip().upper() not in ALLOWED_CADENCES:
        issues.append(
            f"Unsupported refresh_cadence {refresh_cadence!r}; expected one of {sorted(ALLOWED_CADENCES)}."
        )
    blocked = [t for t in asset_tables if t in TRAP_TABLES or t in RESTRICTED_TABLES]
    if blocked:
        issues.append(f"Trap or restricted PII tables disallowed in general DataProduct: {blocked}.")
    return issues


def evaluate_workflow_eligibility(
    *,
    requires_cmek: bool,
    requires_vpc_sc: bool,
    age_days: int,
    ttl_days: int = 90,
) -> dict[str, Any]:
    """Route regulated projects to GitOps PRs when CMEK or VPC-SC is required."""
    reasons: list[str] = []
    if requires_cmek:
        reasons.append("Preview Governance Workflows do not support CMEK.")
    if requires_vpc_sc:
        reasons.append("Preview Governance Workflows do not support VPC-SC.")
    if reasons:
        return {"mode": "GITOPS_PR", "expired": False, "reasons": reasons}
    return {
        "mode": "GOVERNANCE_WORKFLOW",
        "expired": age_days > ttl_days,
        "days_remaining": max(0, ttl_days - age_days),
        "reasons": [],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.2 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Verify solution offline and exit.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        print("[04.2][solution][plan]")
        print("  1. Validate clean FinTech DataProduct bundle (expect 0 issues)")
        print("  2. Reject 51-asset / 4-group / PII-polluted bundle")
        print("  3. Verify CMEK/VPC-SC routes to GITOPS_PR and >90d marks EXPIRED")
        if not args.dry_run:
            return 0

    clean = validate_data_product_bundle(
        asset_tables=("fintech_loan_ledger", "fintech_acct_balances", "fintech_merchant_risk"),
        access_group_ids=("analysts", "ai-agents", "stewards"),
        owner_emails=("fintech-stewards@example.com",),
        refresh_cadence="DAILY",
    )
    bad = validate_data_product_bundle(
        asset_tables=[f"t_{i}" for i in range(50)] + ["tmp_retail_revenue_dump_v2"],
        access_group_ids=("g1", "g2", "g3", "g4"),
        owner_emails=(),
        refresh_cadence="YEARLY",
    )
    assert clean == []
    assert len(bad) == 5

    regulated = evaluate_workflow_eligibility(requires_cmek=True, requires_vpc_sc=True, age_days=5)
    expired = evaluate_workflow_eligibility(requires_cmek=False, requires_vpc_sc=False, age_days=95)
    active = evaluate_workflow_eligibility(requires_cmek=False, requires_vpc_sc=False, age_days=12)
    assert regulated["mode"] == "GITOPS_PR"
    assert expired["mode"] == "GOVERNANCE_WORKFLOW" and expired["expired"] is True
    assert active["days_remaining"] == 78

    print(
        json.dumps(
            {
                "status": "ok",
                "clean_issues": len(clean),
                "bad_issues_caught": len(bad),
                "regulated_mode": regulated["mode"],
                "active_days_remaining": active["days_remaining"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
