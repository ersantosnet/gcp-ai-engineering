#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 04.5 Exercise Stub: Digital Media User Segmentation (KMEANS + PCA) & Import."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402

SQL_FILE = LESSON_DIR / "exercise.sql"
LESSON_ID = "04.5"


def build_media_unsupervised_sql(cfg: BqAiConfig) -> str:
    """Return rendered SQL for KMEANS + PCA over aggregated `media_user_ratings`."""
    raise NotImplementedError(
        "TODO(04.5): Implement standardized KMEANS (num_clusters=3, KMEANS++), "
        "ML.EVALUATE, ML.CENTROIDS, and scaled PCA (num_principal_components=2) "
        "with ML.PRINCIPAL_COMPONENT_INFO."
    )


def run_exercise(cfg: BqAiConfig) -> dict[str, Any]:
    """Execute digital media KMEANS and PCA segmentation and assert explained variance."""
    _ = build_media_unsupervised_sql(cfg)
    raise NotImplementedError(
        "TODO(04.5): Execute the SQL via execute_query_guarded() and assert "
        "Davies-Bouldin Index > 0 and PCA explained_variance_ratio sums cleanly."
    )


def build_offline_plan(cfg: BqAiConfig) -> dict[str, Any]:
    return {
        "lesson": LESSON_ID,
        "role": "exercise",
        "status": "todo_stub",
        "project_masked": cfg.masked_project_id or "my-project-id",
        "dataset": cfg.bq_dataset,
        "tasks": [
            "Aggregate media_user_ratings per user_id (count, watch_minutes, avg rating, genres).",
            "Train standardized KMEANS++ (num_clusters=3) and inspect Davies-Bouldin + ML.CENTROIDS.",
            "Train scaled PCA (num_principal_components=2) and inspect ML.PRINCIPAL_COMPONENT_INFO.",
            "Draft ONNX / TensorFlow import DDL for gs://<bucket>/models/ artifacts.",
        ],
        "starter_sql_preview": render_sql_template(SQL_FILE.read_text(encoding="utf-8"), cfg)[:450],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.5 Exercise: KMEANS, PCA & Model Import")
    parser.add_argument("--print-plan", action="store_true", help="Print exercise plan offline.")
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        print(json.dumps(build_offline_plan(cfg), indent=2))
        return 0
    run_exercise(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
