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
"""Lesson 05.4 [LIVE-CORE] — Exercise Stub (Gold Serving Accelerator Recommender)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag  # noqa: E402

LESSON_ID = "05.4"
EXEC_TAG: ExecTag = "LIVE-CORE"


def recommend_gold_serving_stack(
    *,
    is_cross_cloud_s3: bool,
    dataset_size_tb: float,
    monthly_scan_tb: float,
    cache_hit_rate: float,
    sub_second_bi: bool,
    has_json_token_lookups: bool,
    has_spatial_predicates: bool,
) -> dict[str, Any]:
    """Recommend Gold serving accelerators using Formula #4 for cross-cloud MV replicas.

    TODO:
    1. If `is_cross_cloud_s3` is True, call `cross_cloud_egress_breakeven(...)` and append
       `"cross_cloud_mv_replica"` when `recommended_strategy == "REPLICATE"`, else
       `"federated_with_lakehouse_cache"`; for local data append `"materialized_view_smart_tuning"`.
    2. Append `"bi_engine"` when `sub_second_bi` is True.
    3. Append `"json_search_index"` when `has_json_token_lookups` is True.
    4. Append `"geography_s2_clustering"` when `has_spatial_predicates` is True.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement recommend_gold_serving_stack() in 05.4/exercise.py "
        "(compare against 05.4/solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO scaffold under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan ===")
        print("  1. Use cross_cloud_egress_breakeven() to decide Cross-Cloud MV Replica vs cache.")
        print("  2. Layer BI Engine, JSON SEARCH INDEX, and S2 GEOGRAPHY clustering cleanly.")
        return 0

    recommend_gold_serving_stack(
        is_cross_cloud_s3=True,
        dataset_size_tb=10.0,
        monthly_scan_tb=80.0,
        cache_hit_rate=0.20,
        sub_second_bi=True,
        has_json_token_lookups=True,
        has_spatial_predicates=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
