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
"""Lesson 03.3 Solution [LIVE-CORE]: DataProduct Contract Validator & changeRequests Planner."""

from __future__ import annotations

import hashlib
import math
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.ledger import record_resource  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_ID = "03.3"
TITLE = "Solution — Hybrid Medallion, DataProduct Validator & ApprovalWorkflowService"

MAX_ASSETS = 50
MAX_ACCESS_GROUPS = 3
MAX_BATCH_OPS = 250
TTL_DAYS = 90
WARNING_AGE_DAYS = 60


def plan_data_product_and_change_requests(
    *,
    product_location: str,
    assets: Sequence[Mapping[str, str]],
    access_groups: Sequence[str],
    metadata_operations: Sequence[Mapping[str, Any]],
    pending_age_days: int,
) -> dict[str, Any]:
    """Validate DataProduct limits, chunk <= 250-op metadata batches, and evaluate 90-day TTL."""
    violations: list[str] = []
    if len(assets) > MAX_ASSETS:
        violations.append(f"Asset count {len(assets)} exceeds DataProduct limit of {MAX_ASSETS}.")
    mismatched = [
        a.get("id", "<unnamed>")
        for a in assets
        if (a.get("location") or "").strip().lower() != product_location.strip().lower()
    ]
    if mismatched:
        violations.append(
            f"Assets outside DataProduct location '{product_location}': {', '.join(mismatched)}."
        )
    if len(access_groups) > MAX_ACCESS_GROUPS:
        violations.append(
            f"AccessGroup count {len(access_groups)} exceeds limit of {MAX_ACCESS_GROUPS}."
        )

    total_ops = len(metadata_operations)
    num_chunks = math.ceil(total_ops / MAX_BATCH_OPS) if total_ops else 0
    batches: list[dict[str, Any]] = []
    for idx in range(num_chunks):
        slice_ops = list(metadata_operations[idx * MAX_BATCH_OPS : (idx + 1) * MAX_BATCH_OPS])
        digest = hashlib.sha256(f"{product_location}:{idx}:{len(slice_ops)}".encode()).hexdigest()[
            :12
        ]
        batches.append(
            {
                "batch_number": idx + 1,
                "idempotency_key": f"cr-batch-{idx + 1}-{digest}",
                "op_count": len(slice_ops),
                "transactional_rollback": False,
                "ttl_days": TTL_DAYS,
            }
        )

    if pending_age_days >= TTL_DAYS:
        request_status = "EXPIRED"
    elif pending_age_days >= WARNING_AGE_DAYS:
        request_status = "EXPIRING_SOON"
    else:
        request_status = "NEW"

    return {
        "valid": len(violations) == 0,
        "violations": violations,
        "batch_count": len(batches),
        "batches": batches,
        "transactional_rollback": False,
        "request_status": request_status,
        "days_until_expiry": max(0, TTL_DAYS - pending_age_days),
    }


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    try:
        rows = execute_query_guarded(sql_text, cfg, readonly=False)
    finally:
        record_resource(
            "bq_view",
            f"{cfg.project_id}.lakehouse_silver.l033_sales_asof_tier_v",
            owner_tag="lesson_03_3_solution",
        )
    print(f"[LIVE-CORE] Executed Lesson 03.3 solution.sql in {cfg.bq_location}; rows={len(rows)}")
    for row in rows:
        print(f"  - {row}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 03.3 reference solution CLI."""
    plan = plan_data_product_and_change_requests(
        product_location="us-central1",
        assets=[{"id": "l033_obt_customer_sales", "location": "us-central1"}],
        access_groups=("analyst", "steward", "ml_reader"),
        metadata_operations=[{"op": "UPSERT", "idx": i} for i in range(510)],
        pending_age_days=65,
    )
    steps = [
        (
            "DataProduct Validation",
            f"valid={plan['valid']}, violations={len(plan['violations'])} "
            "(<= 50 same-location assets, <= 3 AccessGroups).",
        ),
        (
            "Idempotent Batch Metadata Plan",
            f"510 ops -> {plan['batch_count']} chunks (<= 250 ops, "
            f"rollback={plan['transactional_rollback']}).",
        ),
        (
            "90-Day TTL Lifecycle Status",
            f"age=65d -> status={plan['request_status']} "
            f"({plan['days_until_expiry']} days remaining before auto-EXPIRED).",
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
