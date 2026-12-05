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
"""Lesson 05.2 Solution: Multi-Category TimesFM 3.0 Forecast with Past & Future Covariates."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def build_multivariate_forecast_sql(cfg: BqAiConfig) -> str:
    """Return the unified NULL-future-target TimesFM 3.0 multivariate forecast SQL."""
    _ = cfg
    return """
WITH unified_sales AS (
  SELECT
    category_name,
    sale_date,
    total_sales_usd,
    CAST(total_bottles AS FLOAT64) AS total_bottles,
    SAFE_DIVIDE(total_sales_usd, NULLIF(CAST(total_bottles AS FLOAT64), 0.0)) AS usd_per_bottle,
    CAST(IF(EXTRACT(DAYOFWEEK FROM sale_date) IN (1, 7), 1, 0) AS FLOAT64) AS is_weekend,
    CAST(IF(EXTRACT(DAYOFWEEK FROM sale_date) = 6, 1, 0) AS FLOAT64) AS is_friday
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
  WHERE sale_date <= DATE('2024-06-15')
  UNION ALL
  SELECT
    c.category_name,
    f_date AS sale_date,
    CAST(NULL AS FLOAT64) AS total_sales_usd,
    CAST(NULL AS FLOAT64) AS total_bottles,
    CAST(NULL AS FLOAT64) AS usd_per_bottle,
    CAST(IF(EXTRACT(DAYOFWEEK FROM f_date) IN (1, 7), 1, 0) AS FLOAT64) AS is_weekend,
    CAST(IF(EXTRACT(DAYOFWEEK FROM f_date) = 6, 1, 0) AS FLOAT64) AS is_friday
  FROM (
    SELECT DISTINCT category_name
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
  ) AS c
  CROSS JOIN UNNEST(
    GENERATE_DATE_ARRAY(DATE('2024-06-16'), DATE('2024-06-22'), INTERVAL 1 DAY)
  ) AS f_date
)
SELECT
  category_name,
  sale_date,
  ROUND(total_sales_usd.value, 2) AS forecast_sales_usd,
  ROUND(total_sales_usd.prediction_interval_lower_bound, 2) AS sales_lower_90,
  ROUND(total_sales_usd.prediction_interval_upper_bound, 2) AS sales_upper_90,
  ROUND(total_bottles.value, 1) AS forecast_bottles,
  time_series_type,
  ai_forecast_status
FROM AI.FORECAST(
  (SELECT * FROM unified_sales),
  model => 'TimesFM 3.0',
  timestamp_col => 'sale_date',
  target_cols => ['total_sales_usd', 'total_bottles'],
  past_covariate_cols => ['usd_per_bottle'],
  future_covariate_cols => ['is_weekend', 'is_friday'],
  id_cols => ['category_name'],
  horizon => 7,
  confidence_level => 0.90
)
ORDER BY category_name, sale_date
""".strip()


SOLUTION_XREG_FALLBACK_TRAIN = """
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_2_xreg_fallback`
OPTIONS (
  model_type = 'ARIMA_PLUS_XREG',
  time_series_timestamp_col = 'sale_date',
  time_series_data_col = 'total_sales_usd',
  time_series_id_col = 'category_name',
  holiday_region = 'US',
  auto_arima_max_order = 2
) AS
SELECT
  sale_date,
  category_name,
  total_sales_usd,
  CAST(IF(EXTRACT(DAYOFWEEK FROM sale_date) IN (1, 7), 1, 0) AS FLOAT64) AS is_weekend,
  CAST(IF(EXTRACT(DAYOFWEEK FROM sale_date) = 6, 1, 0) AS FLOAT64) AS is_friday
FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
WHERE sale_date <= DATE('2024-06-15')
""".strip()

SOLUTION_XREG_FALLBACK_FORECAST = """
SELECT
  category_name,
  forecast_timestamp,
  ROUND(forecast_value, 2) AS forecast_sales_usd
FROM ML.FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_05_2_xreg_fallback`,
  STRUCT(7 AS horizon, 0.90 AS confidence_level),
  (
    SELECT
      c.category_name,
      f_date AS sale_date,
      CAST(IF(EXTRACT(DAYOFWEEK FROM f_date) IN (1, 7), 1, 0) AS FLOAT64) AS is_weekend,
      CAST(IF(EXTRACT(DAYOFWEEK FROM f_date) = 6, 1, 0) AS FLOAT64) AS is_friday
    FROM (
      SELECT DISTINCT category_name
      FROM `${PROJECT_ID}.${BQ_DATASET}.v_daily_category_sales`
    ) AS c
    CROSS JOIN UNNEST(
      GENERATE_DATE_ARRAY(DATE('2024-06-16'), DATE('2024-06-22'), INTERVAL 1 DAY)
    ) AS f_date
  )
)
ORDER BY category_name, forecast_timestamp
""".strip()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 05.2 Reference Solution.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live $0 BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        rendered = render_sql_template(build_multivariate_forecast_sql(cfg), cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        assert guard.ok, f"Guardrail failed: {guard.errors}"
        assert "TimesFM 3.0" in rendered and "GENERATE_DATE_ARRAY" in rendered
        print("=== Lesson 05.2 Solution Plan [guard=OK] ===")
        print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    sql = build_multivariate_forecast_sql(cfg)
    if args.sql_dry_run:
        est = dry_run_query(sql, cfg)
        print(
            f"Lesson 05.2 Solution dry-run · project={mask_identifier(cfg.project_id)} · "
            f"bytes={est.total_bytes_processed:,} · est_usd=${est.estimated_usd:.6f}"
        )
        return 0

    bqml_cap = max(cfg.max_bytes_billed, 1_073_741_824)  # 1 GiB cap covers BQML's ~508 MiB floor
    try:
        rows = [
            dict(r) for r in execute_query_guarded(sql, cfg, max_bytes_billed=bqml_cap)
        ]
        assert len(rows) > 0, "Expected non-empty TimesFM 3.0 forecast rows."
        print(f"Lesson 05.2 Solution returned {len(rows)} multivariate forecast row(s):")
        for row in rows[:6]:
            print(" ", row)
    except Exception as exc:
        print(f"[Preview fallback -> GA ARIMA_PLUS_XREG] {type(exc).__name__}: {exc}")
        execute_query_guarded(
            SOLUTION_XREG_FALLBACK_TRAIN, cfg, max_bytes_billed=bqml_cap
        )
        record_resource(
            "bq_model",
            f"{cfg.project_id}.{cfg.bq_dataset}.solution_05_2_xreg_fallback",
            owner_tag=cfg.owner_tag,
            metadata={"lesson": "05.2", "scope": "solution"},
        )
        fb_rows = [
            dict(r)
            for r in execute_query_guarded(
                SOLUTION_XREG_FALLBACK_FORECAST, cfg, max_bytes_billed=bqml_cap
            )
        ]
        assert len(fb_rows) > 0
        print(f"GA ARIMA_PLUS_XREG fallback returned {len(fb_rows)} row(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
