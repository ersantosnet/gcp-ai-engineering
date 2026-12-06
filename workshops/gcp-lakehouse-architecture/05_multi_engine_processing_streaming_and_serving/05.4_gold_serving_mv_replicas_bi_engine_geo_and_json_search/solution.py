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
"""Lesson 05.4 [LIVE-CORE] — Reference Solution (Gold Serving Accelerator Recommender)."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import cross_cloud_egress_breakeven  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

LESSON_ID = "05.4"
LESSON_TITLE = "Reference Solution — Gold Serving Accelerator Recommender & Search/Geo SQL"
EXEC_TAG: ExecTag = "LIVE-CORE"

_PROMO_SQL = """
SELECT
  region,
  JSON_VALUE(payload_json, '$.promo') AS promo_code,
  COUNT(*) AS matching_orders,
  ROUND(CAST(SUM(total_usd) AS FLOAT64), 2) AS promo_revenue_usd
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
WHERE SEARCH(payload_json, '`CAMP-1`')
GROUP BY region, promo_code
ORDER BY promo_revenue_usd DESC
LIMIT 25
""".strip()


def recommend_gold_serving_stack(
    *,
    is_cross_cloud_s3: bool,
    dataset_size_tb: float,
    monthly_scan_tb: float,
    cache_hit_rate: float,
    sub_second_bi: bool,
    has_json_token_lookups: bool,
    has_spatial_predicates: bool,
    use_cci: bool = False,
) -> dict[str, Any]:
    """Recommend Gold serving accelerators grounded in Formula #4 egress economics."""
    accelerators: list[str] = []
    egress_summary: dict[str, float | str] | None = None

    if is_cross_cloud_s3:
        egress_summary = cross_cloud_egress_breakeven(
            dataset_size_tb=dataset_size_tb,
            monthly_scan_tb=monthly_scan_tb,
            cache_hit_rate=cache_hit_rate,
            use_cci=use_cci,
        )
        if egress_summary["recommended_strategy"] == "REPLICATE":
            accelerators.append("cross_cloud_mv_replica")
        else:
            accelerators.append("federated_with_lakehouse_cache")
    else:
        accelerators.append("materialized_view_smart_tuning")

    if sub_second_bi:
        accelerators.append("bi_engine")
    if has_json_token_lookups:
        accelerators.append("json_search_index")
    if has_spatial_predicates:
        accelerators.append("geography_s2_clustering")

    return {
        "accelerators": accelerators,
        "egress_analysis": egress_summary,
        "semantic_layer": "looker_lookml_or_dbt_metricflow",
    }


def _run_live(cfg: LakehouseConfig) -> int:
    s3_hot = recommend_gold_serving_stack(
        is_cross_cloud_s3=True,
        dataset_size_tb=10.0,
        monthly_scan_tb=80.0,
        cache_hit_rate=0.20,
        sub_second_bi=True,
        has_json_token_lookups=True,
        has_spatial_predicates=True,
    )
    local_bi = recommend_gold_serving_stack(
        is_cross_cloud_s3=False,
        dataset_size_tb=5.0,
        monthly_scan_tb=20.0,
        cache_hit_rate=0.50,
        sub_second_bi=True,
        has_json_token_lookups=False,
        has_spatial_predicates=True,
    )
    assert "cross_cloud_mv_replica" in s3_hot["accelerators"]
    assert "bi_engine" in s3_hot["accelerators"]
    assert "json_search_index" in s3_hot["accelerators"]
    assert "geography_s2_clustering" in s3_hot["accelerators"]
    assert "materialized_view_smart_tuning" in local_bi["accelerators"]

    promo_rows = execute_query_guarded(_PROMO_SQL, cfg, readonly=True, location=cfg.bq_location)
    print(
        json.dumps(
            {
                "s3_hot_stack": s3_hot,
                "local_bi_stack": local_bi,
                "promo_search_rows": promo_rows,
            },
            indent=2,
            default=str,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for Lesson 05.4 reference solution."""
    steps = (
        ("Evaluate S3 Hot BI Stack", "Recommend Cross-Cloud MV Replica + BI Engine + SEARCH INDEX + GEOGRAPHY."),
        ("Evaluate Regional Stack", "Recommend Materialized View Smart Tuning + BI Engine + GEOGRAPHY."),
        ("Execute Promo Search SQL", "Run guarded `SEARCH(payload_json, 'CAMP-1')` rollup in `us-central1`."),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
