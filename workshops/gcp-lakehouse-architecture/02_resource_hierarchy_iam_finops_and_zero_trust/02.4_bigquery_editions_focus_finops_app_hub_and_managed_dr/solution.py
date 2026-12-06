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
"""Lesson 02.4 Solution [LIVE-CORE]: Budget circuit breaker & safe Managed DR snapshot selector."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from lakehouse_lab.cli import run_lesson_cli
from lakehouse_lab.config import LakehouseConfig
from lakehouse_lab.medallion_model import bigquery_join_billing_floor
from lakehouse_lab.sql_runner import execute_query_guarded

LESSON_DIR = Path(__file__).resolve().parent
SOLUTION_SQL_PATH = LESSON_DIR / "solution.sql"


def evaluate_budget_circuit_breaker(
    pubsub_payload: Mapping[str, Any],
    *,
    is_production: bool = True,
    email_notification_enabled: bool = True,
) -> dict[str, Any]:
    """Translate a Cloud Billing Budget Pub/Sub event into a safe, idempotent response."""
    if not email_notification_enabled:
        return {
            "action": "MISCONFIGURED_ENABLE_EMAIL",
            "unlink_billing": False,
            "reason": (
                "Cloud Billing populates alertThresholdExceeded and forecastThresholdExceeded "
                "only when at least one threshold rule and one email notification option are enabled."
            ),
        }

    threshold = float(pubsub_payload.get("alertThresholdExceeded") or 0.0)
    forecast = float(pubsub_payload.get("forecastThresholdExceeded") or 0.0)
    effective = max(threshold, forecast)

    if effective >= 1.0:
        action = (
            "CAP_RESERVATION_AUTOSCALE_AND_PAGE" if is_production else "PAUSE_SANDBOX_WORKLOADS"
        )
    elif effective >= 0.8:
        action = "WARN_APP_HUB_OWNER_AND_THROTTLE_ADHOC"
    elif effective >= 0.5:
        action = "NOTIFY_SLACK_FINOPS"
    else:
        action = "NO_ACTION"

    return {
        "action": action,
        "effective_threshold": effective,
        "unlink_billing": False,  # Never disable billing automatically on active Lakehouse projects.
        "budget_display_name": str(pubsub_payload.get("budgetDisplayName", "unnamed-budget")),
    }


def select_safe_dr_snapshot(
    snapshots: Sequence[tuple[str, datetime]],
    *,
    gcs_replication_watermark: datetime,
) -> str | None:
    """Return the latest Iceberg snapshot ID fully covered by `gcs_replication_watermark`."""
    if gcs_replication_watermark.tzinfo is None:
        raise ValueError("gcs_replication_watermark must be timezone-aware.")
    eligible = [
        (snap_id, ts)
        for snap_id, ts in snapshots
        if ts.tzinfo is not None and ts <= gcs_replication_watermark
    ]
    if not eligible:
        return None
    eligible.sort(key=lambda item: item[1])
    return eligible[-1][0]


def recommended_max_bytes_billed_for_join(table_actual_bytes: Sequence[int]) -> int:
    """Compute a safe `maximum_bytes_billed` respecting Formula #5 and the 50 MiB workshop floor."""
    floor = bigquery_join_billing_floor(table_actual_bytes=table_actual_bytes)
    return max(52_428_800, int(floor["billed_bytes"]))


def _run_solution(cfg: LakehouseConfig) -> int:
    b_mis = evaluate_budget_circuit_breaker({"alertThresholdExceeded": 1.0}, email_notification_enabled=False)
    b_prod = evaluate_budget_circuit_breaker(
        {"budgetDisplayName": "lakehouse-prod-monthly", "alertThresholdExceeded": 1.0},
        is_production=True,
    )
    b_warn = evaluate_budget_circuit_breaker(
        {"budgetDisplayName": "lakehouse-prod-monthly", "forecastThresholdExceeded": 0.85},
        is_production=True,
    )
    assert b_mis["action"] == "MISCONFIGURED_ENABLE_EMAIL"
    assert b_prod["action"] == "CAP_RESERVATION_AUTOSCALE_AND_PAGE" and b_prod["unlink_billing"] is False
    assert b_warn["action"] == "WARN_APP_HUB_OWNER_AND_THROTTLE_ADHOC"
    print(f"[PASS] Budget circuit breakers: prod={b_prod['action']} | forecast={b_warn['action']}")

    snaps = [
        ("snap-101", datetime.fromisoformat("2026-12-01T12:00:00+00:00")),
        ("snap-102", datetime.fromisoformat("2026-12-01T12:02:45+00:00")),
        ("snap-103", datetime.fromisoformat("2026-12-01T12:05:00+00:00")),
    ]
    chosen = select_safe_dr_snapshot(
        snaps, gcs_replication_watermark=datetime.fromisoformat("2026-12-01T12:03:10+00:00")
    )
    assert chosen == "snap-102"
    print(f"[PASS] Break-It #4b safe DR snapshot selected: {chosen} (skipped ahead-of-GCS snap-103)")

    safe_cap = recommended_max_bytes_billed_for_join([51_200] * 6)  # 6 x 50 KiB -> 60 MiB billed
    assert safe_cap == 6 * 10_485_760
    print(f"[PASS] 6-table lookup join safe maximum_bytes_billed: {safe_cap:,} bytes (60 MiB)")

    rows = execute_query_guarded(
        "SELECT 1 AS finops_probe_ok", cfg, readonly=True, location=cfg.bq_location
    )
    print(f"[LIVE BQ PROBE] {rows}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    return run_lesson_cli(
        lesson_id="02.4",
        title="Solution — Budget Circuit Breaker, Safe DR Snapshot & Formula #5 Guard",
        exec_tag="LIVE-CORE",
        steps=(
            ("Validate Pub/Sub budget circuit breaker", "Enforce email-threshold rule and non-destructive caps."),
            ("Select safe Managed DR Iceberg snapshot", "Skip metadata snapshots ahead of GCS replication."),
            ("Compute 6-table lookup safe bytes cap", "Scale maximum_bytes_billed to 60 MiB via Formula #5."),
            ("Run guarded live BigQuery probe (live mode)", "Verify caller-billed read query in us-central1."),
        ),
        argv=argv,
        live_runner=_run_solution,
        sql_path=SOLUTION_SQL_PATH,
    )


if __name__ == "__main__":
    sys.exit(main())
