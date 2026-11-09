"""Lesson 07.1 (`solution.py`) — Reference Solution for `transformWithState` & `FeatureOnlineStore`."""

from __future__ import annotations

import argparse
import importlib.util
import os
from contextlib import suppress
from pathlib import Path
from typing import Any

from pyspark.sql.streaming import StatefulProcessor, StatefulProcessorHandle
from spark_ml_lab import (
    LabConfig,
    get_spark_session,
    list_resources,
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

_DEMO_PATH = Path(__file__).resolve().parent / "demo.py"
_DEMO_SPEC = importlib.util.spec_from_file_location("lesson_07_1_demo", _DEMO_PATH)
assert _DEMO_SPEC is not None and _DEMO_SPEC.loader is not None
_DEMO_MOD = importlib.util.module_from_spec(_DEMO_SPEC)
_DEMO_SPEC.loader.exec_module(_DEMO_MOD)

TaxiZoneRollingStatefulProcessor = _DEMO_MOD.TaxiZoneRollingStatefulProcessor
build_streaming_feature_sync_config = _DEMO_MOD.build_streaming_feature_sync_config
simulate_stateful_microbatch_and_parity = _DEMO_MOD.simulate_stateful_microbatch_and_parity

OWNER_TAG = "07_1_solution"

__all__ = [
    "FeatureGroup",
    "FeatureOnlineStore",
    "FeatureView",
    "FeatureViewBigQuerySource",
    "StatefulProcessor",
    "StatefulProcessorHandle",
    "TaxiZoneRollingStatefulProcessor",
    "build_streaming_feature_sync_config",
    "simulate_stateful_microbatch_and_parity",
]


def main() -> None:
    """Run Lesson 07.1 reference solution verifying `StatefulProcessor` & `FeatureOnlineStore` parity."""
    parser = argparse.ArgumentParser(description="Lesson 07.1 Stateful Streaming & Feature Store Solution")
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

    sync_cfg: dict[str, Any] = build_streaming_feature_sync_config(
        cfg,
        watermark_delay="10 minutes",
        state_ttl_ms=900_000,
    )
    assert sync_cfg["streaming_module"] == "pyspark.sql.streaming"
    assert sync_cfg["operator"] == "transformWithState"
    assert sync_cfg["trigger"] == {"availableNow": True}
    assert sync_cfg["online_store_class"] == "FeatureOnlineStore"

    spark = None
    if not dry_run:
        try:
            spark = get_spark_session(
                "lesson-07-1-transformwithstate-solution",
                session_key="m07-l07-1-sol",
                runtime_version="3.0",
                owner_tag=OWNER_TAG,
                ttl_seconds=3600,
                config=cfg,
            )
        except Exception:
            dry_run = True

    online_store_id = (
        f"projects/{cfg.project_id}/locations/{cfg.location}/"
        f"featureOnlineStores/{sync_cfg['online_store_name']}"
    )
    try:
        record_resource(
            kind="feature_online_store",
            resource_id=online_store_id,
            owner_tag=OWNER_TAG,
            metadata={"project_id": cfg.project_id, "location": cfg.location},
        )
        parity = simulate_stateful_microbatch_and_parity(state_ttl_ms=sync_cfg["state_ttl_ms"])
        assert parity["rows_emitted"] == 3
        assert parity["online_entities_synced"] == 3
        assert parity["max_abs_skew"] <= 1e-6
        assert parity["psi_score"] < 0.10

        clean_table = sanitize_text(sync_cfg["gold_iceberg_table"], project_id=cfg.project_id)
        print(
            f"[Lesson 07.1 Solution] Verified {sync_cfg['processor_class']} "
            f"(withWatermark={sync_cfg['watermark_delay']!r}, availableNow=True) -> "
            f"{clean_table} -> {sync_cfg['online_store_class']} "
            f"| max_abs_skew={parity['max_abs_skew']:.2e} | psi={parity['psi_score']:.5f}"
        )
    finally:
        if spark is not None:
            with suppress(Exception):
                spark.stop()
        teardown_owner(OWNER_TAG, config=cfg, dry_run=dry_run)
        if dry_run:
            teardown_owner(OWNER_TAG, config=LabConfig(project_id="my-project-id"), dry_run=False)
        assert list_resources(owner_tag=OWNER_TAG, active_only=True) == []


if __name__ == "__main__":
    main()
