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
"""Lesson 05.3 [LIVE-CORE] — Reference Solution (Zero-ETL Isolation & Reverse ETL Router)."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

LESSON_ID = "05.3"
LESSON_TITLE = "Reference Solution — Zero-ETL OLTP Isolation & Reverse ETL Customer Profile"
EXEC_TAG: ExecTag = "LIVE-CORE"

_ISOLATION_MAP: dict[str, str] = {
    "spanner": "Spanner Data Boost (isolated serverless compute)",
    "alloydb": "AlloyDB read pool with columnar engine",
    "cloud_sql": "Cloud SQL dedicated read replica",
    "bigtable": "Bigtable low-priority batch App Profile",
}


def choose_operational_integration(
    *,
    source_db: str,
    monthly_queries: int,
    gb_per_query: float,
    monthly_cdc_gb: float,
    targets_primary_writer: bool,
) -> dict[str, Any]:
    """Select Zero-ETL Federation vs. CDC while blocking analytical reads on primary OLTP writers."""
    db_key = source_db.strip().lower()
    if db_key not in _ISOLATION_MAP:
        raise ValueError(f"Unsupported source_db {source_db!r}; choose from {sorted(_ISOLATION_MAP)}.")
    if monthly_queries < 0 or gb_per_query < 0.0 or monthly_cdc_gb < 0.0:
        raise ValueError("Query counts and GB metrics must be non-negative.")

    federated_gb = round(monthly_queries * gb_per_query, 4)
    if targets_primary_writer:
        return {
            "allowed": False,
            "strategy": "BLOCKED_PRIMARY_WRITER",
            "isolation_control": _ISOLATION_MAP[db_key],
            "reason": (
                f"Analytical federation against {db_key} primary writer is prohibited; "
                f"route through {_ISOLATION_MAP[db_key]}."
            ),
            "federated_gb_month": federated_gb,
        }

    strategy = "ZERO_ETL_FEDERATION" if federated_gb < monthly_cdc_gb else "CDC_REPLICATION"
    return {
        "allowed": True,
        "strategy": strategy,
        "isolation_control": _ISOLATION_MAP[db_key],
        "reason": (
            f"Monthly federated scan ({federated_gb} GB) vs CDC ({monthly_cdc_gb} GB) selects {strategy}."
        ),
        "federated_gb_month": federated_gb,
    }


def _run_live(cfg: LakehouseConfig) -> int:
    blocked = choose_operational_integration(
        source_db="cloud_sql",
        monthly_queries=50,
        gb_per_query=0.05,
        monthly_cdc_gb=40.0,
        targets_primary_writer=True,
    )
    federated = choose_operational_integration(
        source_db="spanner",
        monthly_queries=200,
        gb_per_query=0.01,
        monthly_cdc_gb=50.0,
        targets_primary_writer=False,
    )
    cdc = choose_operational_integration(
        source_db="alloydb",
        monthly_queries=4_000,
        gb_per_query=1.5,
        monthly_cdc_gb=120.0,
        targets_primary_writer=False,
    )
    assert blocked["allowed"] is False
    assert federated["strategy"] == "ZERO_ETL_FEDERATION"
    assert cdc["strategy"] == "CDC_REPLICATION"

    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True, location=cfg.bq_location)
    print(
        json.dumps(
            {
                "routing_checks": {"blocked": blocked, "federated": federated, "cdc": cdc},
                "reverse_etl_profiles_count": len(rows),
                "sample_profiles": rows[:3],
            },
            indent=2,
            default=str,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for Lesson 05.3 reference solution."""
    steps = (
        ("Block Primary Writer Scans", "Confirm targets_primary_writer=True returns allowed=False."),
        ("Route Spanner & AlloyDB", "Verify Data Boost federation for small lookups and CDC for heavy BI."),
        ("Execute Reverse ETL SQL", "Run PII-minimized `solution.sql` in `us-central1` (`>= 50 MiB` cap)."),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
