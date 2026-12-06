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
"""Lesson 03.1 [LIVE-CORE]: Pure Physical Medallion & Zero-Copy CoW Clones / Snapshots / WAP."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.catalog_ops import build_table_options_payload  # noqa: E402
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.ledger import record_resource  # noqa: E402
from lakehouse_lab.medallion_model import compare_medallion_patterns  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_ID = "03.1"
TITLE = "Pure Physical Medallion & Zero-Copy CoW Clones, Snapshots & Iceberg WAP"


def evaluate_wap_gc_readiness(
    active_branches: Sequence[str],
    active_tags: Sequence[str],
) -> dict[str, Any]:
    """Check whether Lakehouse auto table-management can run snapshot expiration/GC.

    Lakehouse skips automatic snapshot expiration whenever any branch or tag exists.
    """
    branches = [b.strip() for b in active_branches if b.strip()]
    tags = [t.strip() for t in active_tags if t.strip()]
    blockers = [f"branch:{b}" for b in branches] + [f"tag:{t}" for t in tags]
    return {
        "auto_gc_eligible": len(blockers) == 0,
        "blocker_count": len(blockers),
        "blockers": blockers,
        "remediation": (
            "Ready for automated 5-day snapshot expiration and 256 MB coalesce compaction."
            if not blockers
            else "Drop temporary WAP audit branches post-publish or run explicit manual expiry."
        ),
    }


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "demo.sql").read_text(encoding="utf-8")
    managed_resources = (
        ("bq_table", f"{cfg.project_id}.lakehouse_bronze.l031_orders_base"),
        ("bq_table", f"{cfg.project_id}.{cfg.bq_dataset}.l031_orders_qa_clone"),
        ("bq_table", f"{cfg.project_id}.{cfg.bq_dataset}.l031_orders_release_snap"),
    )
    try:
        rows = execute_query_guarded(sql_text, cfg, readonly=False)
    finally:
        # Always track managed objects so partial script failures never orphan live tables;
        # `lakehouse_lab.teardown` deletes idempotently on HTTP 404.
        for kind, resource_id in managed_resources:
            record_resource(kind, resource_id, owner_tag="lesson_03_1")
    print(f"[LIVE-CORE] Executed demo.sql in {cfg.bq_location}; returned {len(rows)} summary rows:")
    for row in rows:
        print(f"  - {row}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 03.1 CLI (`--print-plan`, `--sql-dry-run`, or live GCP execution)."""
    comparison = compare_medallion_patterns(
        bronze_tb=10.0,
        daily_churn_pct=5.0,
        retention_days=30,
        tier_count=3,
    )
    table_opts = build_table_options_payload(
        enable_table_management=True,
        enable_bigquery_dml=True,
        max_snapshot_age_days=5,
        min_snapshots_to_keep=1,
        compression="zstd",
    )
    wap_before = evaluate_wap_gc_readiness(["audit_2026_06_01"], ["release_q2"])
    wap_after = evaluate_wap_gc_readiness([], [])
    amp_summary = ", ".join(
        f"{r['pattern']}={r['amplification_factor']:.2f}x ({r['effective_total_tb']:.2f} TiB, "
        f"USD {r['monthly_storage_usd']:.2f}/mo)"
        for r in comparison
    )
    steps = [
        (
            "Pure Physical WORM Bronze Split",
            "lakehouse_bronze (LOGICAL billing) + GCS Bucket Lock WORM vs. lakehouse_gold (PHYSICAL).",
        ),
        (
            "Zero-Copy CoW Clones & Snapshots",
            "CREATE TABLE ... CLONE (writable 24h QA) + CREATE SNAPSHOT TABLE (immutable 7d).",
        ),
        (
            "Iceberg WAP & Auto-GC Gate",
            f"table-management={table_opts['gcp.biglake.table-management.enabled']}, "
            f"codec={table_opts['write.parquet.compression-codec']}, "
            f"gc_with_branch={wap_before['auto_gc_eligible']}, "
            f"gc_after_cleanup={wap_after['auto_gc_eligible']}.",
        ),
        (
            "Formula #2 Deterministic Model (10 TiB, 3 tiers, 5% churn, 30d)",
            amp_summary,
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
