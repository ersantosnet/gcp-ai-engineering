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
"""Lesson 03.1 Solution [LIVE-CORE]: Formula #2 Multi-Tier Audit & Iceberg WAP Auto-GC Gate."""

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
TITLE = "Solution — Physical Medallion, Zero-Copy CoW Clones & WAP Auto-GC Gate"


def audit_wap_and_amplification(
    *,
    bronze_tb: float,
    daily_churn_pct: float,
    retention_days: int,
    tier_count: int = 4,
    active_branches: Sequence[str] = (),
    active_tags: Sequence[str] = (),
    table_fqn: str = "lakehouse_catalog.medallion.gold_orders",
) -> dict[str, Any]:
    """Compute deterministic 4-pattern amplification, validated table-options, and WAP GC status."""
    comparison = compare_medallion_patterns(
        bronze_tb=bronze_tb,
        daily_churn_pct=daily_churn_pct,
        retention_days=retention_days,
        tier_count=tier_count,
    )
    by_pat = {row["pattern"]: row for row in comparison}
    phys_tb = float(by_pat["physical"]["effective_total_tb"])
    cow_tb = float(by_pat["copy_on_write"]["effective_total_tb"])
    savings_pct = round(((phys_tb - cow_tb) / phys_tb) * 100.0, 2) if phys_tb > 0 else 0.0

    table_options = build_table_options_payload(
        enable_table_management=True,
        enable_bigquery_dml=True,
        max_snapshot_age_days=5,
        min_snapshots_to_keep=1,
        compression="zstd",
    )
    clean_branches = [b.strip() for b in active_branches if b.strip()]
    clean_tags = [t.strip() for t in active_tags if t.strip()]
    drop_commands = [
        f"ALTER TABLE {table_fqn} DROP BRANCH {branch};" for branch in clean_branches
    ] + [f"ALTER TABLE {table_fqn} DROP TAG {tag};" for tag in clean_tags]

    return {
        "comparison": comparison,
        "table_options": table_options,
        "auto_gc_eligible": len(drop_commands) == 0,
        "drop_commands": drop_commands,
        "savings_vs_physical_pct": savings_pct,
    }


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    managed_resources = (
        ("bq_table", f"{cfg.project_id}.{cfg.bq_dataset}.l031_ex_qa_clone"),
        ("bq_table", f"{cfg.project_id}.{cfg.bq_dataset}.l031_ex_audit_snap"),
    )
    try:
        rows = execute_query_guarded(sql_text, cfg, readonly=False)
    finally:
        for kind, resource_id in managed_resources:
            record_resource(kind, resource_id, owner_tag="lesson_03_1_solution")
    print(f"[LIVE-CORE] Executed solution.sql in {cfg.bq_location}; delta rows={len(rows)}")
    for row in rows:
        print(f"  - {row}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 03.1 reference solution CLI."""
    audit = audit_wap_and_amplification(
        bronze_tb=25.0,
        daily_churn_pct=8.0,
        retention_days=30,
        tier_count=4,
        active_branches=("audit_2026_06_03",),
        active_tags=(),
    )
    steps = [
        (
            "4-Tier Deterministic Savings (25 TiB, 8% churn, 30d)",
            f"CoW reduces effective storage by {audit['savings_vs_physical_pct']:.2f}% vs. physical.",
        ),
        (
            "Validated Lakehouse Iceberg Table Options",
            f"table-management={audit['table_options']['gcp.biglake.table-management.enabled']}, "
            f"max-snapshot-age-ms={audit['table_options']['history.expire.max-snapshot-age-ms']}.",
        ),
        (
            "WAP Branch Auto-GC Readiness Gate",
            f"auto_gc_eligible={audit['auto_gc_eligible']} | "
            f"cleanup={'; '.join(audit['drop_commands']) or 'none'}",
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
