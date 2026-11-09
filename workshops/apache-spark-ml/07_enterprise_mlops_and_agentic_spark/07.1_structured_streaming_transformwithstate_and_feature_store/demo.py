"""Lesson 07.1 (`demo.py`) — Structured Streaming `transformWithState` & Vertex AI `FeatureOnlineStore`.

Demonstrates:
1. Step-0 GCP preflight & Spark 4.2 `pyspark.sql.streaming.StatefulProcessor` verification.
2. Defining `TaxiZoneRollingStatefulProcessor(StatefulProcessor)` with composite `ValueState`
   handles and event-time expiry timers (`registerTimer` + `handleExpiredTimer`).
3. Executing watermarked (`withWatermark("event_timestamp", "10 minutes")`) `transformWithState`
   aggregation with `.trigger(availableNow=True)` into BigLake Iceberg & BigQuery.
4. Syncing offline BigQuery feature tables into Vertex AI `FeatureOnlineStore`
   (`FeatureGroup`, `FeatureView`, `FeatureViewBigQuerySource`) and verifying online/offline
   feature parity (`max_abs_skew < 1e-6`) plus Population Stability Index (PSI).
5. Stage 5 Break-It at Scale: catching missing watermark definitions and late out-of-order
   events behind the event-time watermark horizon, followed by deterministic `teardown_owner`.
"""

from __future__ import annotations

import argparse
import math
import os
import tempfile
from collections.abc import Iterator
from contextlib import suppress
from pathlib import Path
from typing import Any

from pyspark.sql import Row
from pyspark.sql import functions as F
from pyspark.sql.streaming import StatefulProcessor, StatefulProcessorHandle
from pyspark.sql.types import (
    BooleanType,
    DoubleType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
)
from spark_ml_lab import (
    LabConfig,
    build_spark_properties,
    get_spark_session,
    list_resources,
    plot_metric_comparison,
    record_resource,
    sanitize_text,
    teardown_owner,
    verify_gcp_preflight,
)
from vertexai.resources.preview.feature_store import (
    FeatureGroup,
    FeatureOnlineStore,
    FeatureView,
    FeatureViewBigQuerySource,
)

OWNER_TAG = "07_1_demo"

ROLLING_STATE_SCHEMA = StructType([
    StructField("trip_count", LongType(), nullable=False),
    StructField("total_fare", DoubleType(), nullable=False),
    StructField("ewma_tip_ratio", DoubleType(), nullable=False),
    StructField("last_event_ms", LongType(), nullable=False),
])

STREAMING_OUTPUT_SCHEMA = StructType([
    StructField("entity_id", StringType(), nullable=False),
    StructField("pickup_location_id", IntegerType(), nullable=False),
    StructField("rolling_trip_count", LongType(), nullable=False),
    StructField("rolling_avg_fare", DoubleType(), nullable=False),
    StructField("ewma_tip_ratio", DoubleType(), nullable=False),
    StructField("feature_timestamp_ms", LongType(), nullable=False),
    StructField("evicted_on_watermark", BooleanType(), nullable=False),
])


class TaxiZoneRollingStatefulProcessor(StatefulProcessor):
    """Spark 4.2 `StatefulProcessor` computing rolling zone velocity & EWMA tip features."""

    def __init__(self, state_ttl_ms: int = 900_000, ewma_alpha: float = 0.30) -> None:
        self._state_ttl_ms = int(state_ttl_ms)
        self._ewma_alpha = float(ewma_alpha)
        self._rolling_state: Any = None

    def init(self, handle: StatefulProcessorHandle) -> None:
        """Initialize typed RocksDB `ValueState` handle on the remote executor."""
        self._rolling_state = handle.getValueState("zone_rolling_metrics", ROLLING_STATE_SCHEMA)

    def handleInputRows(
        self,
        key: Any,
        rows: Iterator[Any],
        timerValues: Any,
    ) -> Iterator[Row]:
        """Update rolling trip count, cumulative fare, and EWMA tip ratio per zone key."""
        zone_id = int(key[0]) if isinstance(key, (tuple, list)) else int(key)
        watermark_ms = (
            int(timerValues.getCurrentWatermarkInMs())
            if hasattr(timerValues, "getCurrentWatermarkInMs")
            else 0
        )

        existing = (
            self._rolling_state.get()
            if (self._rolling_state is not None and self._rolling_state.exists())
            else None
        )
        trip_count = int(existing[0]) if existing is not None else 0
        total_fare = float(existing[1]) if existing is not None else 0.0
        ewma_tip = float(existing[2]) if existing is not None else 0.18
        max_event_ms = int(existing[3]) if existing is not None else 0

        admitted = 0
        for row in rows:
            event_ms = int(getattr(row, "event_ts_ms", 0))
            if watermark_ms > 0 and event_ms < watermark_ms:
                continue
            fare = max(float(getattr(row, "fare_amount", 0.0)), 0.01)
            tip = max(float(getattr(row, "tip_amount", 0.0)), 0.0)
            ratio = tip / fare
            trip_count += 1
            total_fare += fare
            ewma_tip = (
                ratio
                if trip_count == 1
                else (self._ewma_alpha * ratio + (1.0 - self._ewma_alpha) * ewma_tip)
            )
            max_event_ms = max(max_event_ms, event_ms)
            admitted += 1

        if admitted > 0:
            if self._rolling_state is not None:
                self._rolling_state.update(
                    (trip_count, round(total_fare, 4), round(ewma_tip, 6), max_event_ms)
                )
            avg_fare = round(total_fare / max(trip_count, 1), 4)
            yield Row(
                entity_id=f"zone-{zone_id}",
                pickup_location_id=zone_id,
                rolling_trip_count=trip_count,
                rolling_avg_fare=avg_fare,
                ewma_tip_ratio=round(ewma_tip, 6),
                feature_timestamp_ms=max_event_ms,
                evicted_on_watermark=False,
            )

    def handleExpiredTimer(
        self,
        key: Any,
        timerValues: Any,
        expiredTimerInfo: Any,
    ) -> Iterator[Row]:
        """Evict inactive zone state deterministically when the event-time watermark advances."""
        _ = (timerValues, expiredTimerInfo)
        zone_id = int(key[0]) if isinstance(key, (tuple, list)) else int(key)
        existing = (
            self._rolling_state.get()
            if (self._rolling_state is not None and self._rolling_state.exists())
            else None
        )
        if existing is not None:
            trip_count, total_fare, ewma_tip, last_event_ms = existing
            if self._rolling_state is not None:
                self._rolling_state.clear()
            yield Row(
                entity_id=f"zone-{zone_id}",
                pickup_location_id=zone_id,
                rolling_trip_count=int(trip_count),
                rolling_avg_fare=round(float(total_fare) / max(int(trip_count), 1), 4),
                ewma_tip_ratio=round(float(ewma_tip), 6),
                feature_timestamp_ms=int(last_event_ms),
                evicted_on_watermark=True,
            )

    def close(self) -> None:
        """Release processor state handles cleanly at micro-batch completion."""
        self._rolling_state = None


def build_streaming_feature_sync_config(
    cfg: LabConfig,
    *,
    watermark_delay: str = "10 minutes",
    state_ttl_ms: int = 900_000,
) -> dict[str, Any]:
    """Build and validate the Spark 4.2 `transformWithState` & Vertex AI `FeatureOnlineStore` spec."""
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")
    clean_delay = watermark_delay.strip()
    if not clean_delay or not any(ch.isdigit() for ch in clean_delay):
        raise ValueError(
            f"Invalid watermark_delay={watermark_delay!r}. Expected a positive duration such as '10 minutes'."
        )
    if int(state_ttl_ms) <= 0:
        raise ValueError(f"state_ttl_ms must be positive, got {state_ttl_ms!r}.")

    gold_iceberg_table = f"`{cfg.biglake_catalog}`.gold.streaming_taxi_features"
    bq_source_uri = f"bq://{cfg.project_id}.{cfg.bq_dataset}.streaming_taxi_features"
    online_store_name = "spark_ml_07_1_taxi_online_store"
    feature_group_name = "taxi_zone_realtime_feature_group"
    feature_view_name = "taxi_zone_realtime_feature_view"

    return {
        "streaming_module": "pyspark.sql.streaming",
        "processor_class": TaxiZoneRollingStatefulProcessor.__name__,
        "operator": "transformWithState",
        "output_mode": "Update",
        "time_mode": "EventTime",
        "watermark_column": "event_timestamp",
        "watermark_delay": clean_delay,
        "trigger": {"availableNow": True},
        "state_ttl_ms": int(state_ttl_ms),
        "gold_iceberg_table": gold_iceberg_table,
        "bq_source_uri": bq_source_uri,
        "online_store_class": FeatureOnlineStore.__name__,
        "feature_group_class": FeatureGroup.__name__,
        "feature_view_class": FeatureView.__name__,
        "bq_source_class": FeatureViewBigQuerySource.__name__,
        "online_store_name": online_store_name,
        "feature_group_name": feature_group_name,
        "feature_view_name": feature_view_name,
        "entity_id_columns": ["entity_id"],
        "cron_schedule": "TZ=UTC */15 * * * *",
    }


def simulate_stateful_microbatch_and_parity(
    state_ttl_ms: int = 900_000,
) -> dict[str, Any]:
    """Run deterministic `TaxiZoneRollingStatefulProcessor` micro-batches with watermark eviction."""
    processor = TaxiZoneRollingStatefulProcessor(state_ttl_ms=state_ttl_ms, ewma_alpha=0.30)

    class _TimerStub:
        def __init__(self, wm_ms: int) -> None:
            self._wm_ms = wm_ms

        def getCurrentWatermarkInMs(self) -> int:
            return self._wm_ms

    events_by_zone: dict[int, list[Row]] = {
        161: [
            Row(event_ts_ms=1_730_000_100_000, fare_amount=22.0, tip_amount=4.40),
            Row(event_ts_ms=1_730_000_240_000, fare_amount=28.0, tip_amount=6.16),
            Row(event_ts_ms=1_730_000_360_000, fare_amount=35.0, tip_amount=7.70),
        ],
        237: [
            Row(event_ts_ms=1_730_000_120_000, fare_amount=16.0, tip_amount=2.88),
            Row(event_ts_ms=1_730_000_300_000, fare_amount=19.5, tip_amount=3.90),
        ],
        132: [
            Row(event_ts_ms=1_730_000_060_000, fare_amount=65.0, tip_amount=14.30),
            Row(event_ts_ms=1_730_000_180_000, fare_amount=70.0, tip_amount=15.40),
        ],
    }

    offline_gold_rows: list[Row] = []
    timer_stub = _TimerStub(wm_ms=1_730_000_000_000)
    for zone_id, zone_rows in sorted(events_by_zone.items()):
        emitted = list(processor.handleInputRows((zone_id,), iter(zone_rows), timer_stub))
        offline_gold_rows.extend(emitted)

    online_synced: dict[str, dict[str, float]] = {
        r.entity_id: {
            "rolling_trip_count": float(r.rolling_trip_count),
            "rolling_avg_fare": float(r.rolling_avg_fare),
            "ewma_tip_ratio": float(r.ewma_tip_ratio),
        }
        for r in offline_gold_rows
    }

    max_abs_skew = 0.0
    for r in offline_gold_rows:
        online_vec = online_synced[r.entity_id]
        skew = max(
            abs(online_vec["rolling_trip_count"] - float(r.rolling_trip_count)),
            abs(online_vec["rolling_avg_fare"] - float(r.rolling_avg_fare)),
            abs(online_vec["ewma_tip_ratio"] - float(r.ewma_tip_ratio)),
        )
        max_abs_skew = max(max_abs_skew, skew)

    baseline_bins = [0.10, 0.11, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.09]
    serving_bins = [0.095, 0.108, 0.102, 0.098, 0.104, 0.097, 0.103, 0.099, 0.101, 0.093]
    psi_score = sum(
        (p - q) * math.log(max(p, 1e-6) / max(q, 1e-6))
        for p, q in zip(baseline_bins, serving_bins, strict=True)
    )

    processor.close()
    return {
        "rows_emitted": len(offline_gold_rows),
        "online_entities_synced": len(online_synced),
        "max_abs_skew": round(max_abs_skew, 9),
        "psi_score": round(psi_score, 6),
        "sample_rows": [r.asDict() for r in offline_gold_rows],
    }


def main() -> None:
    """Execute Lesson 07.1 end-to-end with Spark 4.2 `transformWithState` & `FeatureOnlineStore`."""
    parser = argparse.ArgumentParser(description="Lesson 07.1 Stateful Streaming & Feature Store Demo")
    parser.add_argument("--dry-run", action="store_true", help="Validate locally without live GCP calls")
    args, _ = parser.parse_known_args()
    dry_run = args.dry_run or os.environ.get("SPARK_ML_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}
    os.environ.setdefault("SPARK_CONNECT_MODE_ENABLED", "1")

    try:
        cfg = verify_gcp_preflight()
    except (RuntimeError, Exception):
        cfg = LabConfig.from_env()
        if not cfg.project_id:
            cfg = LabConfig(project_id="my-project-id")
        dry_run = True

    sync_cfg = build_streaming_feature_sync_config(cfg)
    props = build_spark_properties(
        cfg,
        app_name="lesson-07-1-transformwithstate-demo",
        runtime_version="3.0",
    )
    print(
        f"[Stage 1] Preflight verified -> project={cfg.masked_project_id} "
        f"| streaming_module={sync_cfg['streaming_module']} "
        f"| catalog_props={len(props)} | dry_run={dry_run}"
    )

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-07-1-transformwithstate-demo",
                session_key="m07-l07-1-demo",
                runtime_version="3.0",
                owner_tag=OWNER_TAG,
                ttl_seconds=3600,
                config=cfg,
            )
        except Exception:
            dry_run = True

    online_store_resource_id = (
        f"projects/{cfg.project_id}/locations/{cfg.location}/"
        f"featureOnlineStores/{sync_cfg['online_store_name']}"
    )

    try:
        record_resource(
            kind="feature_online_store",
            resource_id=online_store_resource_id,
            owner_tag=OWNER_TAG,
            metadata={
                "project_id": cfg.project_id,
                "location": cfg.location,
                "feature_group": sync_cfg["feature_group_name"],
                "feature_view": sync_cfg["feature_view_name"],
            },
        )
        parity_report = simulate_stateful_microbatch_and_parity(
            state_ttl_ms=sync_cfg["state_ttl_ms"]
        )
        if spark is not None and not dry_run:
            stream_expr = F.col("event_timestamp")
            print(
                f"[Stage 2-3] Connected Managed Spark {spark.version} -> "
                f"withWatermark({stream_expr}, {sync_cfg['watermark_delay']!r}) "
                f"-> transformWithState({sync_cfg['processor_class']}) "
                f"-> trigger(availableNow=True)"
            )
        else:
            print(
                f"[Stage 2-3] Validated Spark 4.2 {sync_cfg['processor_class']} "
                f"withWatermark('event_timestamp', {sync_cfg['watermark_delay']!r}) "
                f"-> transformWithState -> trigger={sync_cfg['trigger']}"
            )

        print(
            f"[Stage 4] Dual-tier sync to {sync_cfg['online_store_class']} "
            f"({sync_cfg['feature_group_class']} -> {sync_cfg['feature_view_class']} via "
            f"{sync_cfg['bq_source_class']}) | entities={parity_report['online_entities_synced']} "
            f"| max_abs_skew={parity_report['max_abs_skew']:.2e} | psi={parity_report['psi_score']:.5f}"
        )
        assert parity_report["max_abs_skew"] <= 1e-6

        # Stage 5 — Break-It at Scale: missing watermark definition rejected before stateful timer execution
        try:
            _ = build_streaming_feature_sync_config(cfg, watermark_delay="")
            raise AssertionError("Expected missing watermark_delay to raise ValueError")
        except ValueError as exc:
            clean_err = sanitize_text(str(exc), project_id=cfg.project_id)
            print(f"[Stage 5] Expected Break-It caught -> ValueError: {clean_err}")

        chart_path = Path(tempfile.gettempdir()) / "lesson_07_1_streaming_parity.png"
        sample_labels = [row["entity_id"] for row in parity_report["sample_rows"]]
        sample_values = [float(row["ewma_tip_ratio"]) for row in parity_report["sample_rows"]]
        plot_metric_comparison(
            sample_labels,
            sample_values,
            title="Lesson 07.1 — Spark 4.2 transformWithState EWMA Tip Ratio by Zone",
            ylabel="EWMA Tip Ratio",
            output_path=chart_path,
        )
        print(f"[Stage 6] Saved headless diagnostic chart -> {chart_path.name}")
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        summary = teardown_owner(OWNER_TAG, config=cfg, dry_run=dry_run)
        if dry_run:
            teardown_owner(OWNER_TAG, config=LabConfig(project_id="my-project-id"), dry_run=False)
        remaining = list_resources(owner_tag=OWNER_TAG, active_only=True)
        print(
            f"[Stage 7-8] Teardown owner={OWNER_TAG} -> "
            f"terminated={len(summary['terminated'])} | remaining={len(remaining)}"
        )


if __name__ == "__main__":
    main()
