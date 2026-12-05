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
"""Lesson 07.1 Exercise: Geospatial Hub Clustering & Parameterized Data App Query.

Complete the TODO function below, then compare against `solution.py`.
Run `--print-plan` to inspect the exercise scaffold offline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.preflight import is_colab_enterprise  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_geospatial_app_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Build SQL steps creating `solution_logistics_geo_clusters` and clustering Midtown CitiBike stations.

    TODO:
      1. Create a `solution_logistics_geo_clusters` view using `ST_GEOGPOINT(origin_lon, origin_lat)`
         (longitude first!) and compute `ST_DISTANCE` in km to Chicago O'Hare (`-87.9073, 41.9742`).
      2. Summarize delay rates by `carrier` and proximity band (`<= 1200 km` vs. long-haul).
      3. Filter `bigquery-public-data.new_york_citibike.citibike_stations` with `ST_DWITHIN`
         within `3000.0` meters of Times Square (`-73.9855, 40.7580`) and cluster via `ST_CLUSTERDBSCAN`.
    """
    del cfg
    raise NotImplementedError(
        "TODO (Lesson 07.1): Implement build_geospatial_app_steps(cfg) to create "
        "`solution_logistics_geo_clusters` and run `ST_DWITHIN` + `ST_CLUSTERDBSCAN`. "
        "See exercise.sql and solution.py for guidance."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 07.1 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 07.1 Exercise Plan ===")
        print(
            f"Colab Enterprise guard active: is_colab_enterprise={is_colab_enterprise()} | "
            f"dataset={cfg.bq_dataset}"
        )
        print(render_sql_template(sql_text, cfg))
        return 0

    build_geospatial_app_steps(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
