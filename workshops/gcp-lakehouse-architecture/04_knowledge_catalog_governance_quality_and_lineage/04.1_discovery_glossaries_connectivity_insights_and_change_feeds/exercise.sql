-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.1 Exercise [LIVE-CORE]: Audit undocumented columns in `us-central1`
-- so you can target `DataDocumentationSpec` scans only at tables with < 100% coverage.
--
-- TODO:
--   1. Filter out already-documented columns (keep rows where description IS NULL or empty).
--   2. Include data_type and column_name in the SELECT projection.
--   3. Aggregate or rank tables by count of missing descriptions descending.

SELECT
  table_name,
  field_path AS column_name,
  data_type,
  description
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`
WHERE table_name IS NOT NULL
ORDER BY table_name, field_path
LIMIT 25;
