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
"""Lesson 02.4 Demo [LIVE-CORE]: BigQuery Editions, FOCUS FinOps, App Hub & Managed DR."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from lakehouse_lab.cli import run_lesson_cli
from lakehouse_lab.config import MIN_BYTES_BILLED, LakehouseConfig
from lakehouse_lab.medallion_model import bigquery_join_billing_floor
from lakehouse_lab.pricing import check_pricing_staleness, load_pricing
from lakehouse_lab.sql_runner import execute_query_guarded

LESSON_DIR = Path(__file__).resolve().parent
DEMO_SQL_PATH = LESSON_DIR / "demo.sql"

FailoverMode = Literal["SOFT", "HARD"]


@dataclass(frozen=True, slots=True)
class DrFailoverDecision:
    """Result of guarding Lakehouse Managed DR failover against metadata-ahead-of-GCS skew."""

    mode: FailoverMode
    allowed: bool
    metadata_watermark_iso: str
    gcs_object_watermark_iso: str
    skew_seconds: float
    conditional_failover_replication_time: str
    reason: str


def check_managed_dr_skew(
    *,
    mode: FailoverMode,
    primary_reachable: bool,
    metadata_replicated_at: datetime,
    gcs_objects_replicated_at: datetime,
    required_min_replication_time: datetime | None = None,
) -> DrFailoverDecision:
    """Evaluate Break-It #4b: block unsafe Hard Failover when metadata leads GCS replication."""
    if metadata_replicated_at.tzinfo is None or gcs_objects_replicated_at.tzinfo is None:
        raise ValueError("Replication timestamps must be timezone-aware UTC datetimes.")

    skew_sec = (metadata_replicated_at - gcs_objects_replicated_at).total_seconds()
    safe_watermark = min(metadata_replicated_at, gcs_objects_replicated_at)
    cond_iso = safe_watermark.isoformat()

    if mode == "SOFT":
        if not primary_reachable:
            return DrFailoverDecision(
                mode=mode,
                allowed=False,
                metadata_watermark_iso=metadata_replicated_at.isoformat(),
                gcs_object_watermark_iso=gcs_objects_replicated_at.isoformat(),
                skew_seconds=skew_sec,
                conditional_failover_replication_time=cond_iso,
                reason="SOFT failover requires a reachable primary to quiesce writes and drain backlog.",
            )
        return DrFailoverDecision(
            mode=mode,
            allowed=True,
            metadata_watermark_iso=metadata_replicated_at.isoformat(),
            gcs_object_watermark_iso=gcs_objects_replicated_at.isoformat(),
            skew_seconds=skew_sec,
            conditional_failover_replication_time=cond_iso,
            reason="SOFT failover approved: primary drains final metadata and storage deltas (RPO=0).",
        )

    # HARD failover path
    if skew_sec > 0:
        return DrFailoverDecision(
            mode=mode,
            allowed=False,
            metadata_watermark_iso=metadata_replicated_at.isoformat(),
            gcs_object_watermark_iso=gcs_objects_replicated_at.isoformat(),
            skew_seconds=skew_sec,
            conditional_failover_replication_time=cond_iso,
            reason=(
                f"BLOCKED (Break-It #4b): Catalog metadata is {skew_sec:.0f}s ahead of GCS object "
                "replication; promoting now would cause 404 FileNotFoundException on missing Parquet "
                "files. Wait for GCS replication catch-up or roll back to snapshot <= GCS watermark."
            ),
        )
    if required_min_replication_time is not None and metadata_replicated_at < required_min_replication_time:
        return DrFailoverDecision(
            mode=mode,
            allowed=False,
            metadata_watermark_iso=metadata_replicated_at.isoformat(),
            gcs_object_watermark_iso=gcs_objects_replicated_at.isoformat(),
            skew_seconds=skew_sec,
            conditional_failover_replication_time=required_min_replication_time.isoformat(),
            reason="BLOCKED: Secondary metadata has not reached conditionalFailoverReplicationTime.",
        )
    return DrFailoverDecision(
        mode=mode,
        allowed=True,
        metadata_watermark_iso=metadata_replicated_at.isoformat(),
        gcs_object_watermark_iso=gcs_objects_replicated_at.isoformat(),
        skew_seconds=skew_sec,
        conditional_failover_replication_time=cond_iso,
        reason="HARD failover approved: GCS object replication covers latest secondary metadata.",
    )


def compare_ondemand_vs_edition_breakeven(
    *,
    monthly_scan_tib: float,
    avg_active_slots: int = 100,
    active_hours_per_month: float = 200.0,
    edition: Literal["standard", "enterprise", "enterprise_plus"] = "enterprise",
) -> dict[str, float | str]:
    """Compare monthly On-Demand scan cost against BigQuery Edition autoscaling slot-hours."""
    bq = load_pricing()["bigquery"]
    ondemand_usd = round(monthly_scan_tib * float(bq["on_demand_per_tib"]), 2)
    slot_rate = float(bq[f"edition_{edition}_slot_hour"])
    edition_usd = round(avg_active_slots * active_hours_per_month * slot_rate, 2)
    return {
        "edition": edition,
        "ondemand_monthly_usd": ondemand_usd,
        "edition_monthly_usd": edition_usd,
        "recommended": "EDITION" if edition_usd < ondemand_usd else "ON_DEMAND",
    }


def _print_finops_and_dr_summary() -> None:
    is_stale, age_days = check_pricing_staleness()
    print(f"Pricing snapshot check: age_days={age_days} | stale={is_stale}")

    # Formula #5: 5 small tables join (~1.06 MiB actual -> 50 MiB billed)
    floor = bigquery_join_billing_floor(
        table_actual_bytes=[4_096, 8_192, 16_384, 32_768, 1_048_576]
    )
    amp = floor["billed_bytes"] / floor["actual_bytes"]
    print(
        f"Formula #5 (5-table join): actual={floor['actual_bytes']:,}B -> "
        f"billed={floor['billed_bytes']:,}B ({amp:.1f}x floor) | "
        f"min_safe_cap={MIN_BYTES_BILLED:,}B | est=${floor['estimated_usd']:.6f}"
    )

    ed = compare_ondemand_vs_edition_breakeven(monthly_scan_tib=300.0, avg_active_slots=100)
    print(
        f"Editions comparison (300 TiB/mo vs 100 slots x 200h): "
        f"On-Demand=${ed['ondemand_monthly_usd']:,.2f} vs "
        f"{ed['edition']}=${ed['edition_monthly_usd']:,.2f} -> {ed['recommended']}"
    )

    # Break-It #4b: metadata at 12:05:00Z ahead of GCS object watermark at 12:03:10Z
    skewed = check_managed_dr_skew(
        mode="HARD",
        primary_reachable=False,
        metadata_replicated_at=datetime.fromisoformat("2026-12-01T12:05:00+00:00"),
        gcs_objects_replicated_at=datetime.fromisoformat("2026-12-01T12:03:10+00:00"),
    )
    aligned = check_managed_dr_skew(
        mode="HARD",
        primary_reachable=False,
        metadata_replicated_at=datetime.fromisoformat("2026-12-01T12:05:00+00:00"),
        gcs_objects_replicated_at=datetime.fromisoformat("2026-12-01T12:05:15+00:00"),
    )
    print(f"Break-It #4b (skewed): allowed={skewed.allowed} | skew={skewed.skew_seconds:.0f}s")
    print(f"Break-It #4b (aligned): allowed={aligned.allowed} | skew={aligned.skew_seconds:.0f}s")


def _run_live(cfg: LakehouseConfig) -> int:
    _print_finops_and_dr_summary()
    probe_sql = (
        "SELECT "
        "COUNT(*) AS recent_jobs, "
        "COALESCE(SUM(total_bytes_billed), 0) AS total_bytes_billed, "
        "COALESCE(SUM(total_slot_ms), 0) AS total_slot_ms "
        "FROM `region-${BQ_REGION}`.INFORMATION_SCHEMA.JOBS_BY_PROJECT "
        "WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)"
    )
    rows = execute_query_guarded(probe_sql, cfg, readonly=True, location=cfg.bq_location)
    print(f"[LIVE BQ PROBE] 24h project job summary ({cfg.bq_location}): {rows}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    steps = (
        (
            "Verify Formula #5 (10 MiB/table join floor)",
            "Quantify 5-table small-lookup billing amplification and 50 MiB minimum cap.",
        ),
        (
            "Compare On-Demand vs. BigQuery Editions",
            "Evaluate slot-hour autoscaling break-even using dated lakehouse_lab/pricing.json.",
        ),
        (
            "Run Break-It #4b Managed DR skew check",
            "Block Hard Failover when catalog metadata leads GCS replication watermark.",
        ),
        (
            "Query 24h regional INFORMATION_SCHEMA.JOBS_BY_PROJECT (live mode)",
            "Enforce readonly SQL guard and maximum_bytes_billed >= 50 MiB in us-central1.",
        ),
    )
    return run_lesson_cli(
        lesson_id="02.4",
        title="BigQuery Editions, FOCUS FinOps, App Hub & Managed DR (Break-It #4b)",
        exec_tag="LIVE-CORE",
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=DEMO_SQL_PATH,
    )


if __name__ == "__main__":
    sys.exit(main())
