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
"""Lesson 02.4 Exercise [LIVE-CORE]: Budget circuit breaker & Managed DR snapshot selector."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from lakehouse_lab.cli import run_lesson_cli

LESSON_DIR = Path(__file__).resolve().parent
EXERCISE_SQL_PATH = LESSON_DIR / "exercise.sql"


def evaluate_budget_circuit_breaker(
    pubsub_payload: Mapping[str, Any],
    *,
    is_production: bool = True,
    email_notification_enabled: bool = True,
) -> dict[str, Any]:
    """Map a Cloud Billing Budget Pub/Sub payload to a non-destructive FinOps action.

    TODO:
    1. If `not email_notification_enabled`, note that Cloud Billing does not populate
       `alertThresholdExceeded` / `forecastThresholdExceeded` — return `action="MISCONFIGURED_ENABLE_EMAIL"`.
    2. Read `threshold = float(pubsub_payload.get("alertThresholdExceeded") or 0.0)`.
    3. For `threshold >= 1.0`: return `"CAP_RESERVATION_AUTOSCALE_AND_PAGE"` when `is_production=True`
       (never unlink production billing!) or `"PAUSE_SANDBOX_WORKLOADS"` when `is_production=False`.
    4. For `threshold >= 0.8`: return `"WARN_APP_HUB_OWNER_AND_THROTTLE_ADHOC"`.
    5. For `threshold >= 0.5`: return `"NOTIFY_SLACK_FINOPS"`.
    6. Otherwise: return `"NO_ACTION"`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: implement evaluate_budget_circuit_breaker() in 02.4/exercise.py"
    )


def select_safe_dr_snapshot(
    snapshots: Sequence[tuple[str, datetime]],
    *,
    gcs_replication_watermark: datetime,
) -> str | None:
    """Pick the newest Iceberg snapshot ID whose commit time <= `gcs_replication_watermark`.

    TODO:
    Prevent Break-It #4b `404 FileNotFoundException` by returning the snapshot ID with the latest
    timestamp `<= gcs_replication_watermark`, or `None` if every snapshot is newer than GCS.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: implement select_safe_dr_snapshot() in 02.4/exercise.py"
    )


def main(argv: Sequence[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if "--print-plan" in argv or "--dry-run" in argv:
        return run_lesson_cli(
            lesson_id="02.4",
            title="Exercise — Budget Circuit Breaker & Safe DR Snapshot Selector",
            exec_tag="LIVE-CORE",
            steps=(
                ("TODO 1", "Implement evaluate_budget_circuit_breaker() without unlinking prod billing."),
                ("TODO 2", "Implement select_safe_dr_snapshot() bounded by GCS replication watermark."),
                ("TODO 3", "Complete the FOCUS reporting view and reservation rollup in exercise.sql."),
            ),
            argv=argv,
            sql_path=EXERCISE_SQL_PATH,
        )
    evaluate_budget_circuit_breaker({"alertThresholdExceeded": 1.0})
    select_safe_dr_snapshot(
        [], gcs_replication_watermark=datetime.fromisoformat("2026-12-01T12:00:00+00:00")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
