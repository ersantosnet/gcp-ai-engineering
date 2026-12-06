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
"""Deterministic Lakehouse FinOps, Medallion amplification, and storage-physics formulas."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any, Literal

from lakehouse_lab.config import BIGQUERY_PER_TABLE_MIN_BYTES
from lakehouse_lab.pricing import (
    GIB_PER_TIB,
    estimate_query_cost,
    load_pricing,
    require_finite_float,
    require_strict_int,
)

MedallionPattern = Literal["physical", "copy_on_write", "logical", "hybrid"]
CompactionMode = Literal["cow", "mor", "v3_dv"]

_ORDERED_PATTERNS: tuple[MedallionPattern, ...] = (
    "physical",
    "copy_on_write",
    "logical",
    "hybrid",
)


def physical_vs_logical_breakeven(
    *,
    logical_tb: float,
    compression_ratio: float,
    time_travel_ratio: float,
    fail_safe_ratio: float = 0.0,
) -> dict[str, float | str]:
    """Formula #1: Compare BigQuery `LOGICAL` vs `PHYSICAL` active storage billing."""
    v_logical = require_finite_float(logical_tb, "logical_tb", min_value=0.0)
    v_comp = require_finite_float(
        compression_ratio, "compression_ratio", min_value=0.0, strict_min=True
    )
    v_tt = require_finite_float(time_travel_ratio, "time_travel_ratio", min_value=0.0)
    v_fs = require_finite_float(fail_safe_ratio, "fail_safe_ratio", min_value=0.0)

    bq = load_pricing()["bigquery"]
    logical_rate_tb = float(bq["logical_active_per_gib_month"]) * GIB_PER_TIB
    physical_rate_tb = float(bq["physical_active_per_gib_month"]) * GIB_PER_TIB

    retention_multiplier = 1.0 + v_tt + v_fs
    effective_physical_tb = (v_logical / v_comp) * retention_multiplier
    logical_monthly_usd = v_logical * logical_rate_tb
    physical_monthly_usd = effective_physical_tb * physical_rate_tb
    breakeven_ratio = (physical_rate_tb / logical_rate_tb) * retention_multiplier
    recommended = "PHYSICAL" if physical_monthly_usd < logical_monthly_usd else "LOGICAL"

    return {
        "logical_monthly_usd": round(logical_monthly_usd, 2),
        "physical_monthly_usd": round(physical_monthly_usd, 2),
        "effective_physical_tb": round(effective_physical_tb, 4),
        "breakeven_compression_ratio": round(breakeven_ratio, 4),
        "recommended_model": recommended,
    }


def medallion_storage_amplification(
    *,
    bronze_tb: float,
    pattern: MedallionPattern,
    tier_count: int = 3,
    daily_churn_pct: float = 5.0,
    retention_days: int = 30,
) -> dict[str, float | str]:
    """Formula #2: Estimate total effective TB and amplification factor across 4 Medallion styles."""
    v_bronze = require_finite_float(bronze_tb, "bronze_tb", min_value=0.0, strict_min=True)
    if pattern not in _ORDERED_PATTERNS:
        raise ValueError(f"Unsupported Medallion pattern: {pattern!r}.")
    v_tiers = require_strict_int(tier_count, "tier_count", min_value=1)
    v_churn_pct = require_finite_float(
        daily_churn_pct, "daily_churn_pct", min_value=0.0, max_value=100.0
    )
    v_retention = require_strict_int(retention_days, "retention_days", min_value=1)

    churn = v_churn_pct / 100.0
    extra_tiers = max(v_tiers - 1, 0)
    tt_window_days = min(v_retention, 7)

    if pattern == "logical":
        # Single physical Bronze store; Silver/Gold exposed as logical domains & authorized views
        amp = 1.0
    elif pattern == "copy_on_write":
        # Zero-copy CoW clones diverge only on mutated blocks within the retention horizon
        diverged_per_tier = min(1.0, churn * min(v_retention, 30) * 0.25)
        amp = 1.0 + extra_tiers * diverged_per_tier
    elif pattern == "hybrid":
        # Physical Bronze + logical Silver views + materialized Gold data products
        materialized_gold_tiers = max(v_tiers - 2, 1) if extra_tiers > 0 else 0
        gold_footprint = 0.55 * materialized_gold_tiers * (1.0 + churn * tt_window_days * 0.5)
        amp = 1.0 + gold_footprint
    else:
        # Pure physical copies at every tier plus snapshot/Time Travel churn on derived tiers
        amp = float(v_tiers) + extra_tiers * churn * tt_window_days

    effective_total_tb = v_bronze * amp
    gcs_rate_tb = float(load_pricing()["gcs"]["standard_per_gib_month"]) * GIB_PER_TIB
    monthly_usd = effective_total_tb * gcs_rate_tb

    return {
        "pattern": pattern,
        "bronze_tb": round(v_bronze, 4),
        "effective_total_tb": round(effective_total_tb, 4),
        "amplification_factor": round(amp, 4),
        "monthly_storage_usd": round(monthly_usd, 2),
    }


def compare_medallion_patterns(
    *,
    bronze_tb: float,
    daily_churn_pct: float = 5.0,
    retention_days: int = 30,
    tier_count: int = 3,
) -> list[dict[str, Any]]:
    """Compare all 4 Medallion patterns ordered `physical`, `copy_on_write`, `logical`, `hybrid`."""
    return [
        medallion_storage_amplification(
            bronze_tb=bronze_tb,
            pattern=pat,
            tier_count=tier_count,
            daily_churn_pct=daily_churn_pct,
            retention_days=retention_days,
        )
        for pat in _ORDERED_PATTERNS
    ]


def iceberg_compaction_cost(
    *,
    table_size_gb: float,
    update_fraction: float,
    file_size_mb: float = 256.0,
    mode: CompactionMode = "v3_dv",
) -> dict[str, float | str]:
    """Formula #3: Compare Iceberg CoW, v2 MoR, and v3 binary Deletion-Vector compaction costs."""
    v_size = require_finite_float(table_size_gb, "table_size_gb", min_value=0.0)
    v_upd = require_finite_float(
        update_fraction, "update_fraction", min_value=0.0, max_value=1.0
    )
    v_file_mb = require_finite_float(
        file_size_mb, "file_size_mb", min_value=0.0, strict_min=True
    )
    if mode not in {"cow", "mor", "v3_dv"}:
        raise ValueError(f"Unsupported compaction mode: {mode!r}.")

    rate_per_gb = float(load_pricing()["compute"]["iceberg_compaction_per_gb"])
    small_file_factor = min(4.0, 1.0 + 0.1 * max(0.0, (256.0 / v_file_mb) - 1.0))

    if mode == "cow":
        # Random updates touch a larger share of coarser Parquet files and rewrite them wholly
        touched_fraction = min(1.0, v_upd * max(1.0, v_file_mb / 64.0))
        rewrite_gb = v_size * touched_fraction
        delete_file_gb = 0.0
        read_overhead = 1.0
    elif mode == "mor":
        # v2 Merge-on-Read emits positional/equality delete files merged at scan time
        rewrite_gb = v_size * v_upd
        delete_file_gb = v_size * v_upd * 0.15
        read_overhead = 1.0 + v_upd * 0.65
    else:
        # Iceberg v3 Roaring-bitmap `.puffin` binary deletion vectors minimize delete size & merge cost
        rewrite_gb = v_size * v_upd
        delete_file_gb = v_size * v_upd * 0.015
        read_overhead = 1.0 + v_upd * 0.15

    compaction_usd = (rewrite_gb + delete_file_gb) * rate_per_gb * small_file_factor
    return {
        "mode": mode,
        "rewrite_gb": round(rewrite_gb, 4),
        "delete_file_gb": round(delete_file_gb, 4),
        "compaction_usd": round(compaction_usd, 4),
        "read_overhead_factor": round(read_overhead, 4),
    }


def cross_cloud_egress_breakeven(
    *,
    dataset_size_tb: float,
    monthly_scan_tb: float,
    cache_hit_rate: float,
    use_cci: bool = False,
) -> dict[str, float | str]:
    """Formula #4: Evaluate Borderless Lakehouse federation vs GCS replication break-even."""
    v_ds = require_finite_float(dataset_size_tb, "dataset_size_tb", min_value=0.0)
    v_scan = require_finite_float(monthly_scan_tb, "monthly_scan_tb", min_value=0.0)
    v_hit = require_finite_float(
        cache_hit_rate, "cache_hit_rate", min_value=0.0, max_value=1.0
    )
    if not isinstance(use_cci, bool):
        raise ValueError(f"`use_cci` must be a bool, got {type(use_cci).__name__}.")

    pricing = load_pricing()
    net = pricing["network"]
    gcs = pricing["gcs"]
    egress_gib = float(
        net["cross_cloud_egress_cci_per_gib"]
        if use_cci
        else net["cross_cloud_egress_internet_per_gib"]
    )
    egress_rate_tb = egress_gib * GIB_PER_TIB
    gcs_rate_tb = float(gcs["standard_per_gib_month"]) * GIB_PER_TIB
    cache_rate_tb = float(gcs["rapid_cache_per_gib_month"]) * GIB_PER_TIB

    uncached_egress_tb = v_scan * (1.0 - v_hit)
    federated_monthly_usd = (uncached_egress_tb * egress_rate_tb) + (
        v_ds * v_hit * cache_rate_tb * 0.25
    )
    # Replicated baseline assumes 100% GCS Standard footprint + 10% monthly incremental CDC transfer
    replicated_monthly_usd = (v_ds * gcs_rate_tb) + (v_ds * 0.10 * egress_rate_tb)

    gross_egress_usd = v_scan * egress_rate_tb
    if gross_egress_usd <= 0.0:
        breakeven_hit_rate = 0.0
    else:
        breakeven_hit_rate = max(0.0, min(1.0, 1.0 - (replicated_monthly_usd / gross_egress_usd)))

    strategy = "FEDERATE" if federated_monthly_usd <= replicated_monthly_usd else "REPLICATE"
    return {
        "federated_monthly_usd": round(federated_monthly_usd, 2),
        "replicated_monthly_usd": round(replicated_monthly_usd, 2),
        "uncached_egress_tb": round(uncached_egress_tb, 4),
        "breakeven_cache_hit_rate": round(breakeven_hit_rate, 4),
        "recommended_strategy": strategy,
    }


def bigquery_join_billing_floor(*, table_actual_bytes: Sequence[int]) -> dict[str, int | float]:
    """Formula #5: Compute the BigQuery `10 MiB`/referenced-table minimum join billing floor."""
    cleaned: list[int] = [
        require_strict_int(raw, "table_actual_bytes[]", min_value=0) for raw in table_actual_bytes
    ]

    tables_ref = len(cleaned)
    actual_bytes = sum(cleaned)
    billed_bytes = sum(max(b, BIGQUERY_PER_TABLE_MIN_BYTES) for b in cleaned)
    overhead = billed_bytes - actual_bytes
    est = estimate_query_cost(billed_bytes, tables_referenced=tables_ref)
    return {
        "tables_referenced": tables_ref,
        "actual_bytes": actual_bytes,
        "billed_bytes": billed_bytes,
        "floor_overhead_bytes": overhead,
        "estimated_usd": est.estimated_usd,
    }


def small_file_planning_curve(
    file_counts: Sequence[int] = (1, 10, 64, 100, 1_000, 10_000, 100_000),
    *,
    target_file_mb: float = 256.0,
    total_gb: float = 256.0,
) -> list[dict[str, float | int | bool]]:
    """Compute the analytical small-file metadata planning curve up to `100,000` files."""
    v_target = require_finite_float(
        target_file_mb, "target_file_mb", min_value=0.0, strict_min=True
    )
    v_total = require_finite_float(total_gb, "total_gb", min_value=0.0, strict_min=True)

    total_mb = v_total * 1024.0
    points: list[dict[str, float | int | bool]] = []
    for raw_count in file_counts:
        count = require_strict_int(raw_count, "file_counts[]", min_value=1)
        avg_mb = total_mb / count
        planning_ms = 12.0 + (0.18 * count) + (2.5 * math.log1p(count))
        needs_compaction = bool(count > 1 and avg_mb < (v_target * 0.5))
        points.append(
            {
                "file_count": count,
                "avg_file_mb": round(avg_mb, 4),
                "planning_overhead_ms": round(planning_ms, 2),
                "needs_compaction": needs_compaction,
            }
        )
    return points


__all__ = [
    "CompactionMode",
    "MedallionPattern",
    "bigquery_join_billing_floor",
    "compare_medallion_patterns",
    "cross_cloud_egress_breakeven",
    "iceberg_compaction_cost",
    "medallion_storage_amplification",
    "physical_vs_logical_breakeven",
    "small_file_planning_curve",
]
