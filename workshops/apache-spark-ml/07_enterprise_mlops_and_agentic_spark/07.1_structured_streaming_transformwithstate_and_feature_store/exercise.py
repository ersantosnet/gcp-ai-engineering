"""Lesson 07.1 (`exercise.py`) — Structured Streaming `transformWithState` & Vertex AI `FeatureOnlineStore`.

Implement `build_streaming_feature_sync_config` to configure a watermarked Spark 4.2
`transformWithState` (`StatefulProcessor`) topology with `.trigger(availableNow=True)`
and a dual-tier Vertex AI `FeatureOnlineStore` (`FeatureGroup` + `FeatureView`) sync contract.
"""

from __future__ import annotations

from typing import Any

from spark_ml_lab import LabConfig


def build_streaming_feature_sync_config(
    cfg: LabConfig,
    *,
    watermark_delay: str = "10 minutes",
    state_ttl_ms: int = 900_000,
) -> dict[str, Any]:
    """Construct the watermarked `transformWithState` and Vertex AI `FeatureOnlineStore` sync contract.

    Requirements:
    1. Validate that `watermark_delay` is non-empty and `state_ttl_ms > 0`.
    2. Configure `pyspark.sql.streaming.StatefulProcessor` with `transformWithState`,
       `withWatermark("event_timestamp", watermark_delay)`, and `trigger={"availableNow": True}`.
    3. Map the BigLake Iceberg / BigQuery gold table to a Vertex AI `FeatureOnlineStore`,
       `FeatureGroup`, and `FeatureView` (`FeatureViewBigQuerySource`) with cron schedule.
    """
    _ = (cfg, watermark_delay, state_ttl_ms)
    raise NotImplementedError(
        "TODO (Lesson 07.1): Implement build_streaming_feature_sync_config() with "
        "pyspark.sql.streaming.StatefulProcessor (transformWithState + withWatermark + availableNow) "
        "and Vertex AI FeatureOnlineStore sync configuration."
    )


def main() -> None:
    """Validate learner streaming & FeatureOnlineStore sync configuration."""
    cfg = LabConfig(project_id="my-project-id")
    spec = build_streaming_feature_sync_config(cfg)
    print(f"Configured streaming FeatureOnlineStore sync spec: {spec['online_store_name']}")


if __name__ == "__main__":
    main()
