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
"""Lesson 10.1 Exercise [LIVE-CORE]: Implement PSI drift scorer & snapshot-tagged FeatureView."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.config import LakehouseConfig  # noqa: E402

EXEC_TAG = "LIVE-CORE"


def compute_psi_drift(
    baseline_shares: Sequence[float],
    serving_shares: Sequence[float],
    *,
    warn_threshold: float = 0.10,
    critical_threshold: float = 0.25,
) -> dict[str, Any]:
    """Compute smoothed Population Stability Index (PSI) and emit an operational status.

    TODO:
      1. Validate both sequences have equal non-zero length and positive sums.
      2. Normalize each vector to probabilities, clamp at `1e-6`, and sum `(p - q) * ln(p / q)`.
      3. Return `{"psi": round(val, 4), "status": "OK_STABLE" | "WARN_INVESTIGATE" | "CRITICAL_RETRAIN", "retrain_required": bool}`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement compute_psi_drift() for Lesson 10.1."
    )


def build_feature_monitoring_bundle(
    cfg: LakehouseConfig,
    *,
    snapshot_id: int,
    release_tag: str,
    zone: str = "us-central1-a",
) -> dict[str, Any]:
    """Assemble snapshot tag, GCS FUSE + HNS + Rapid Cache, FeatureView, and ModelMonitor config.

    TODO:
      1. Reject non-positive `snapshot_id` or blank `release_tag`.
      2. Ensure GCS FUSE enables HNS, Rapid Cache in `zone`, and `ttl-secs: -1` for pinned snapshots.
      3. Wire Gold FeatureView and `ModelMonitoringBigQuerySource` co-located in `cfg.region`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement build_feature_monitoring_bundle() for Lesson 10.1."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 10.1 Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 10.1 Exercise Plan ===")
        print("  1. TODO: Implement compute_psi_drift() with epsilon smoothing and 0.10/0.25 bands.")
        print("  2. TODO: Implement build_feature_monitoring_bundle() with Iceberg release tags.")
        print("  3. TODO: Complete exercise.sql computing feature-level PSI and L-infinity distance.")
        return 0

    compute_psi_drift([0.25, 0.25, 0.25, 0.25], [0.10, 0.20, 0.30, 0.40])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
