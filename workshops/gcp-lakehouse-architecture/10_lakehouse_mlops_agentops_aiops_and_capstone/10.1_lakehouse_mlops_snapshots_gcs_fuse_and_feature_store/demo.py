#!/usr/bin/env python3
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
"""Lesson 10.1 [LIVE-CORE]: Iceberg Snapshot MLOps, GCS FUSE + HNS + Rapid Cache, Feature Store."""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import build_table_options_payload  # noqa: E402
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig, resolve_model_location  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent


def build_snapshot_training_manifest(
    cfg: LakehouseConfig,
    *,
    table_name: str = "gold_orders",
    snapshot_id: int = 8492017462910441201,
    release_tag: str = "train_demand_2026_q4",
    as_of_iso: str = "2026-11-26T00:00:00Z",
    auto_gc_days: int = 5,
) -> dict[str, Any]:
    """Build a reproducible Apache Iceberg snapshot-pinned training manifest."""
    if snapshot_id <= 0:
        raise ValueError("snapshot_id must be a positive 64-bit integer.")
    if not release_tag.strip():
        raise ValueError("release_tag must be non-empty to protect snapshot from auto-GC.")
    fqn = f"{cfg.project_id}.{cfg.lakehouse_catalog}.{cfg.iceberg_namespace}.{table_name}"
    table_opts = build_table_options_payload(
        enable_table_management=True,
        enable_bigquery_dml=True,
        max_snapshot_age_days=auto_gc_days,
    )
    return {
        "table_fqn": fqn,
        "region": cfg.region,
        "iceberg_rest_endpoint": cfg.regional_rest_endpoint,
        "snapshot_id": snapshot_id,
        "iceberg_release_tag": release_tag.strip(),
        "bigquery_as_of_clause": f"FOR SYSTEM_TIME AS OF TIMESTAMP '{as_of_iso}'",
        "auto_gc_default_days": auto_gc_days,
        "auto_gc_protected_by_tag": True,
        "table_options": table_opts,
        "feedback_enrichment_model": cfg.gemini_model,
        "feedback_enrichment_location": resolve_model_location(cfg.gemini_model),
        "embedding_model": cfg.embedding_model,
        "embedding_location": resolve_model_location(cfg.embedding_model),
    }


def build_gcs_fuse_training_config(
    cfg: LakehouseConfig,
    *,
    zone: str = "us-central1-a",
    prefix: str = "gold/demand_training_snapshots",
    cache_dir: str = "/mnt/local-nvme/gcsfuse-cache",
    pinned_immutable: bool = True,
) -> dict[str, Any]:
    """Generate a Cloud Storage FUSE + HNS + zonal Rapid Cache mount specification."""
    return {
        "bucket": cfg.gcs_bucket,
        "only_dir": prefix.strip("/"),
        "hierarchical_namespace_enabled": True,
        "uniform_bucket_level_access": True,
        "rapid_cache": {
            "enabled": True,
            "zone": zone,
            "admission_policy": "admit-on-first-miss",
            "ttl_seconds": 86_400,
        },
        "gcsfuse_config": {
            "implicit-dirs": True,
            "file-cache": {
                "max-size-mb": -1,
                "cache-file-for-range-read": True,
                "enable-parallel-downloads": True,
                "parallel-downloads-per-file": 16,
            },
            "metadata-cache": {
                "ttl-secs": -1 if pinned_immutable else 60,
                "stat-cache-max-size-mb": 64,
                "type-cache-max-size-mb": 16,
            },
            "cache-dir": cache_dir,
        },
    }


def estimate_rapid_cache_latency_ms(
    hit_rate: float,
    *,
    cache_latency_ms: float = 2.0,
    gcs_latency_ms: float = 28.0,
) -> dict[str, float]:
    """Compute effective POSIX read latency and speedup factor for Rapid Cache."""
    if not (0.0 <= hit_rate <= 1.0):
        raise ValueError(f"hit_rate must lie in [0.0, 1.0], got {hit_rate!r}.")
    eff = hit_rate * cache_latency_ms + (1.0 - hit_rate) * gcs_latency_ms
    return {
        "hit_rate": round(hit_rate, 4),
        "effective_latency_ms": round(eff, 3),
        "speedup_vs_cold_gcs": round(gcs_latency_ms / eff, 2) if eff > 0 else 1.0,
    }


def build_feature_store_and_monitoring_spec(
    cfg: LakehouseConfig,
    *,
    serving_mode: Literal["optimized", "bigtable"] = "optimized",
    sync_cron: str = "TZ=UTC 0 * * * *",
    psi_warn: float = 0.10,
    psi_critical: float = 0.25,
) -> dict[str, Any]:
    """Build Vertex AI FeatureOnlineStore/FeatureView and ModelMonitoringService payloads."""
    feature_source_uri = (
        f"bq://{cfg.project_id}.lakehouse_gold.customer_demand_features_v"
    )
    endpoint_logs_uri = f"bq://{cfg.project_id}.{cfg.bq_dataset}.vertex_endpoint_logs"
    online_store_parent = f"projects/{cfg.project_id}/locations/{cfg.region}"
    return {
        "feature_online_store": {
            "name": f"{online_store_parent}/featureOnlineStores/lakehouse_gold_fos",
            "serving_mode": serving_mode,
            "supported_rpcs": (
                ["FetchFeatureValues", "StreamingFetchFeatureValues", "SearchNearestEntities"]
                if serving_mode == "optimized"
                else ["FetchFeatureValues", "StreamingFetchFeatureValues", "FeatureViewDirectWrite"]
            ),
        },
        "feature_view": {
            "id": "customer_demand_fv",
            "big_query_source": {
                "uri": feature_source_uri,
                "entity_id_columns": ["entity_id"],
            },
            "sync_config": {"cron": sync_cron},
        },
        "model_monitor": {
            "service": "ModelMonitoringService",
            "name": f"{online_store_parent}/modelMonitors/demand_forecast_monitor",
            "training_dataset": {
                "type": "ModelMonitoringBigQuerySource",
                "table_uri": feature_source_uri,
            },
            "target_dataset": {
                "type": "ModelMonitoringBigQuerySource",
                "table_uri": endpoint_logs_uri,
                "timestamp_column": "logging_time",
            },
            "thresholds": {
                "psi_warn": psi_warn,
                "psi_critical": psi_critical,
                "skew_default_threshold": psi_warn,
                "drift_default_threshold": psi_warn,
            },
        },
    }


def compute_psi(
    baseline_shares: Sequence[float],
    serving_shares: Sequence[float],
    *,
    eps: float = 1e-6,
) -> dict[str, Any]:
    """Compute smoothed Population Stability Index (PSI) across matching quantile bins."""
    if len(baseline_shares) != len(serving_shares) or not baseline_shares:
        raise ValueError("baseline_shares and serving_shares must have equal non-zero length.")
    total_p = sum(baseline_shares)
    total_q = sum(serving_shares)
    if total_p <= 0 or total_q <= 0:
        raise ValueError("Distribution share sums must be strictly positive.")
    psi_val = 0.0
    for raw_p, raw_q in zip(baseline_shares, serving_shares, strict=True):
        p = max(raw_p / total_p, eps)
        q = max(raw_q / total_q, eps)
        psi_val += (p - q) * math.log(p / q)
    status = (
        "CRITICAL_RETRAIN"
        if psi_val >= 0.25
        else ("WARN_INVESTIGATE" if psi_val >= 0.10 else "OK_STABLE")
    )
    return {"psi": round(psi_val, 4), "status": status, "bins": len(baseline_shares)}


def _run_live(cfg: LakehouseConfig) -> int:
    """Execute read-only PSI & Gold demand feature check under the 50 MiB billing floor."""
    manifest = build_snapshot_training_manifest(cfg)
    fuse_cfg = build_gcs_fuse_training_config(cfg)
    fs_spec = build_feature_store_and_monitoring_spec(cfg)
    cache_stats = estimate_rapid_cache_latency_ms(0.92)
    psi_stats = compute_psi([0.25, 0.25, 0.25, 0.25], [0.12, 0.22, 0.28, 0.38])

    sql = (
        "SELECT region, COUNT(*) AS order_count, "
        "ROUND(AVG(CAST(total_usd AS FLOAT64)), 2) AS avg_basket_usd "
        "FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw` "
        "WHERE status = 'COMPLETED' GROUP BY region ORDER BY region ASC LIMIT 20"
    )
    rows = execute_query_guarded(sql, cfg, readonly=True)
    print(
        json.dumps(
            {
                "project": cfg.masked_project,
                "snapshot_tag": manifest["iceberg_release_tag"],
                "rapid_cache_speedup": cache_stats["speedup_vs_cold_gcs"],
                "gcs_fuse_hns": fuse_cfg["hierarchical_namespace_enabled"],
                "feature_view": fs_spec["feature_view"]["id"],
                "psi_check": psi_stats,
                "live_feature_rows": len(rows),
            },
            indent=2,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    steps = (
        (
            "Iceberg Snapshot Manifest",
            "Pin 64-bit snapshot_id + named release tag (protects beyond 5-day auto-GC) + FOR SYSTEM_TIME AS OF",
        ),
        (
            "GCS FUSE + HNS + Rapid Cache",
            "Mount us-central1 HNS bucket with zonal SSD Rapid Cache, parallel downloads, & immutable stat TTL=-1",
        ),
        (
            "Vertex AI FeatureOnlineStore",
            "Sync Gold BigQuery/Iceberg FeatureView for FetchFeatureValues & SearchNearestEntities",
        ),
        (
            "ModelMonitoringService & PSI",
            "Compare ModelMonitoringBigQuerySource baseline vs. VertexEndpointLogs (0.10 warn, 0.25 critical)",
        ),
    )
    return run_lesson_cli(
        lesson_id="10.1",
        title="Lakehouse MLOps: Snapshots, GCS FUSE, Feature Store & Model Monitoring",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
