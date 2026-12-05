-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Licensed under the Apache License, Version 2.0 (the "License");
-- you may not use this file except in compliance with the License.
-- You may obtain a copy of the License at
--
--     https://www.apache.org/licenses/LICENSE-2.0
--
-- Unless required by applicable law or agreed to in writing, software
-- distributed under the License is distributed on an "AS IS" BASIS,
-- WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
-- See the License for the specific language governing permissions and
-- limitations under the License.
--
-- ============================================================================
-- Lesson 05.4 Demo: Decomposition, Structural Change Points & ML vs. AI Anomalies
-- Vertical: Energy IoT Grid Telemetry (`energy_iot_grid_telemetry`)
-- ============================================================================

-- 1. Zero-DDL secular trend extraction via ML.TREND (verified data_col / timestamp_col signature)
SELECT *
FROM ML.TREND(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`,
  data_col => 'load_mw',
  timestamp_col => 'ts',
  id_cols => ['substation_id']
)
ORDER BY substation_id, ts
LIMIT 20;

-- 2. Zero-DDL periodic seasonality extraction via ML.SEASONALITY
SELECT *
FROM ML.SEASONALITY(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`,
  data_col => 'load_mw',
  timestamp_col => 'ts',
  id_cols => ['substation_id']
)
ORDER BY substation_id, ts
LIMIT 20;

-- 3. Structural regime-shift detection via empirically verified ML.DETECT_CHANGE_POINTS
--    Uses `data_col` and `timestamp_col` (NEVER `time_series_timestamp_col`).
WITH regime_shift_grid AS (
  SELECT
    ts,
    substation_id,
    load_mw + IF(substation_id = 'SUB-SOUTH-02' AND ts >= TIMESTAMP('2026-01-03 12:00:00+00'), 35.0, 0.0) AS load_mw_shifted
  FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
)
SELECT *
FROM ML.DETECT_CHANGE_POINTS(
  (SELECT ts, substation_id, load_mw_shifted FROM regime_shift_grid),
  data_col => 'load_mw_shifted',
  timestamp_col => 'ts',
  id_cols => ['substation_id']
)
ORDER BY substation_id, begin_timestamp
LIMIT 20;

-- 4. Train GA ARIMA_PLUS model with decompose_time_series = TRUE for ML.EXPLAIN_FORECAST & ML.DETECT_ANOMALIES
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_4_grid_arima`
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'ts',
  time_series_data_col = 'load_mw',
  time_series_id_col = 'substation_id',
  auto_arima_max_order = 2,
  decompose_time_series = TRUE
) AS
SELECT ts, substation_id, load_mw
FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`;

-- 5. Full additive component decomposition via ML.EXPLAIN_FORECAST
SELECT
  substation_id,
  time_series_timestamp,
  time_series_type,
  ROUND(time_series_data, 2) AS load_mw,
  ROUND(trend, 2) AS trend_component,
  ROUND(seasonal_period_daily, 2) AS daily_seasonality,
  ROUND(spikes_and_dips, 2) AS spikes_and_dips,
  ROUND(step_changes, 2) AS step_changes
FROM ML.EXPLAIN_FORECAST(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_4_grid_arima`,
  STRUCT(12 AS horizon, 0.95 AS confidence_level)
)
WHERE substation_id = 'SUB-NORTH-01'
ORDER BY time_series_timestamp DESC
LIMIT 20;

-- 6. Model-based statistical point anomalies via ML.DETECT_ANOMALIES (GA)
SELECT
  substation_id,
  ts,
  ROUND(load_mw, 2) AS observed_load_mw,
  ROUND(lower_bound, 2) AS expected_lower_mw,
  ROUND(upper_bound, 2) AS expected_upper_mw,
  is_anomaly,
  ROUND(anomaly_probability, 4) AS anomaly_probability
FROM ML.DETECT_ANOMALIES(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_05_4_grid_arima`,
  STRUCT(0.95 AS anomaly_prob_threshold)
)
WHERE is_anomaly = TRUE
ORDER BY anomaly_probability DESC, ts;

-- 7. Zero-shot foundation point anomalies via AI.DETECT_ANOMALIES (TimesFM 3.0)
SELECT
  substation_id,
  time_series_timestamp,
  ROUND(time_series_data, 2) AS observed_load_mw,
  ROUND(lower_bound, 2) AS expected_lower_mw,
  ROUND(upper_bound, 2) AS expected_upper_mw,
  is_anomaly,
  ROUND(anomaly_probability, 4) AS anomaly_probability
FROM AI.DETECT_ANOMALIES(
  (
    SELECT ts, substation_id, load_mw
    FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
    WHERE ts < TIMESTAMP('2026-01-03 00:00:00+00')
  ),
  (
    SELECT ts, substation_id, load_mw
    FROM `${PROJECT_ID}.${BQ_DATASET}.energy_iot_grid_telemetry`
    WHERE ts >= TIMESTAMP('2026-01-03 00:00:00+00')
  ),
  data_col => 'load_mw',
  timestamp_col => 'ts',
  model => 'TimesFM 3.0',
  id_cols => ['substation_id'],
  anomaly_prob_threshold => 0.95
)
WHERE is_anomaly = TRUE
ORDER BY anomaly_probability DESC, time_series_timestamp;
