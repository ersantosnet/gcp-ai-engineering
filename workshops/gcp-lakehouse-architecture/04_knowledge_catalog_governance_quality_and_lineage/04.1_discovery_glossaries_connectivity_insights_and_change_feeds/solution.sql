-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.1 Solution [LIVE-CORE]: Identify undocumented columns and prioritize
-- tables in `us-central1` for `DataDocumentationSpec` AI Insights generation.

WITH column_audit AS (
  SELECT
    table_name,
    field_path AS column_name,
    data_type,
    (description IS NULL OR TRIM(description) = '') AS is_undocumented
  FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`
  WHERE table_name IS NOT NULL
),
table_priority AS (
  SELECT
    table_name,
    COUNT(*) AS total_columns,
    COUNTIF(is_undocumented) AS undocumented_columns,
    ARRAY_AGG(IF(is_undocumented, column_name, NULL) IGNORE NULLS ORDER BY column_name LIMIT 10)
      AS sample_missing_columns
  FROM column_audit
  GROUP BY table_name
)
SELECT
  table_name,
  total_columns,
  undocumented_columns,
  ROUND(SAFE_DIVIDE(total_columns - undocumented_columns, total_columns) * 100.0, 1) AS coverage_pct,
  sample_missing_columns
FROM table_priority
WHERE undocumented_columns > 0
ORDER BY undocumented_columns DESC, table_name ASC
LIMIT 50;
