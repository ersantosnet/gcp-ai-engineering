-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.3 [LIVE-EXTERNAL] — Reference Solution SQL (Break-It #14 Deletion Circuit Breaker).
-- Gates `delete_objects_unique_in_sink` reconciliation sweeps behind a 5% blast-radius breaker.

WITH src AS (
  SELECT relative_path, etag
  FROM `${PROJECT_ID}.${BQ_DATASET}.sts_source_manifest`
  WHERE run_id = 'reconcile-2026-06-10'
),
sink AS (
  SELECT relative_path, size_bytes, etag
  FROM `${PROJECT_ID}.${BQ_DATASET}.sts_gcs_sink_manifest`
  WHERE run_id = 'reconcile-2026-06-10'
),
classified AS (
  SELECT
    k.relative_path,
    k.size_bytes,
    s.relative_path IS NULL AS is_phantom_delete,
    (s.relative_path IS NOT NULL AND s.etag != k.etag) AS is_stale_overwrite
  FROM sink AS k
  LEFT JOIN src AS s
    ON k.relative_path = s.relative_path
),
agg AS (
  SELECT
    COUNT(*) AS sink_objects,
    COUNTIF(is_phantom_delete) AS phantom_delete_objects,
    COALESCE(SUM(IF(is_phantom_delete, size_bytes, 0)), 0) AS phantom_delete_bytes,
    COUNTIF(is_stale_overwrite) AS stale_overwrite_objects,
    COALESCE(SAFE_DIVIDE(COUNTIF(is_phantom_delete), COUNT(*)), 0.0) AS delete_ratio
  FROM classified
)
SELECT
  sink_objects,
  phantom_delete_objects,
  phantom_delete_bytes,
  stale_overwrite_objects,
  ROUND(delete_ratio, 4) AS delete_ratio,
  CASE
    WHEN phantom_delete_objects = 0 THEN 'CLEAN_NO_OP'
    WHEN delete_ratio > 0.05 THEN 'HALT_OPERATOR_REVIEW'
    ELSE 'SAFE_TO_PRUNE'
  END AS circuit_breaker_status
FROM agg;
