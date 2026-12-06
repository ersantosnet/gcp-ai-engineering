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
"""Lesson 10.1 Solution [LIVE-CORE]: Smoothed PSI drift scorer & snapshot-tagged FeatureView."""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent


def compute_psi_drift(
    baseline_shares: Sequence[float],
    serving_shares: Sequence[float],
    *,
    warn_threshold: float = 0.10,
    critical_threshold: float = 0.25,
    eps: float = 1e-6,
) -> dict[str, Any]:
    """Compute smoothed Population Stability Index (PSI) and operational drift classification."""
    if len(baseline_shares) != len(serving_shares) or not baseline_shares:
        raise ValueError("baseline_shares and serving_shares must have equal non-zero length.")
    if any(x < 0 for x in baseline_shares) or any(x < 0 for x in serving_shares):
        raise ValueError("Distribution shares must be non-negative.")
    sum_p = float(sum(baseline_shares))
    sum_q = float(sum(serving_shares))
    if sum_p <= 0.0 or sum_q <= 0.0:
        raise ValueError("Distribution share sums must be strictly positive.")

    psi = 0.0
    max_shift = 0.0
    for raw_p, raw_q in zip(baseline_shares, serving_shares, strict=True):
        p = max(raw_p / sum_p, eps)
        q = max(raw_q / sum_q, eps)
        psi += (p - q) * math.log(p / q)
        max_shift = max(max_shift, abs(p - q))

    if psi >= critical_threshold:
        status = "CRITICAL_RETRAIN"
    elif psi >= warn_threshold:
        status = "WARN_INVESTIGATE"
    else:
        status = "OK_STABLE"

    return {
        "psi": round(psi, 4),
        "l_inf_distance": round(max_shift, 4),
        "status": status,
        "retrain_required": psi >= critical_threshold,
    }


def build_feature_monitoring_bundle(
    cfg: LakehouseConfig,
    *,
    snapshot_id: int,
    release_tag: str,
    zone: str = "us-central1-a",
) -> dict[str, Any]:
    """Assemble snapshot-pinned Iceberg tag, GCS FUSE + Rapid Cache, FeatureView, & ModelMonitor."""
    if snapshot_id <= 0:
        raise ValueError("snapshot_id must be a positive integer.")
    clean_tag = release_tag.strip()
    if not clean_tag:
        raise ValueError("release_tag must be non-empty.")
    if not zone.startswith(cfg.region):
        raise ValueError(f"Rapid Cache zone {zone!r} must be inside region {cfg.region!r}.")

    parent = f"projects/{cfg.project_id}/locations/{cfg.region}"
    gold_uri = f"bq://{cfg.project_id}.lakehouse_gold.customer_demand_features_v"
    return {
        "snapshot_pin": {
            "table_fqn": f"{cfg.project_id}.{cfg.lakehouse_catalog}.{cfg.iceberg_namespace}.gold_orders",
            "snapshot_id": snapshot_id,
            "release_tag": clean_tag,
            "protects_against_5d_auto_gc": True,
        },
        "storage_mount": {
            "bucket": cfg.gcs_bucket,
            "hierarchical_namespace": True,
            "rapid_cache_zone": zone,
            "gcsfuse_metadata_ttl_secs": -1,
            "enable_parallel_downloads": True,
        },
        "feature_view": {
            "online_store": f"{parent}/featureOnlineStores/lakehouse_gold_fos",
            "feature_view_id": "customer_demand_fv",
            "source_uri": gold_uri,
            "entity_id_columns": ["entity_id"],
            "sync_cron": "TZ=UTC 0 * * * *",
        },
        "model_monitor": {
            "resource": f"{parent}/modelMonitors/demand_forecast_monitor",
            "training_source": {"kind": "ModelMonitoringBigQuerySource", "uri": gold_uri},
            "serving_source": {
                "kind": "ModelMonitoringBigQuerySource",
                "uri": f"bq://{cfg.project_id}.{cfg.bq_dataset}.vertex_endpoint_logs",
            },
            "psi_warn": 0.10,
            "psi_critical": 0.25,
        },
    }


def _run_live(cfg: LakehouseConfig) -> int:
    bundle = build_feature_monitoring_bundle(
        cfg,
        snapshot_id=8492017462910441201,
        release_tag="train_demand_2026_q4",
        zone=f"{cfg.region}-a",
    )
    drift = compute_psi_drift([0.30, 0.45, 0.25], [0.15, 0.40, 0.45])
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(
        json.dumps(
            {
                "project": cfg.masked_project,
                "release_tag": bundle["snapshot_pin"]["release_tag"],
                "python_psi": drift,
                "sql_rows": rows,
            },
            indent=2,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    steps = (
        ("Verify PSI Drift Scorer", "Compute smoothed PSI and L-infinity shift across quantile bins"),
        (
            "Build Snapshot-Tagged Bundle",
            "Bind Iceberg snapshot_id + tag, GCS FUSE + HNS + Rapid Cache, FeatureView, & ModelMonitor",
        ),
        ("Run Solution Drift SQL", "Execute guarded read-only feature PSI query in us-central1"),
    )
    return run_lesson_cli(
        lesson_id="10.1",
        title="Lakehouse MLOps Solution",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
