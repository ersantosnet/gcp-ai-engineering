-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.3 [LIVE-EXTERNAL] — Exercise SQL Stub (Break-It #14 Deletion Circuit Breaker).
-- TODO:
-- 1. Count total GCS sink objects vs. sink-only phantom objects missing from `sts_source_manifest`.
-- 2. Compute `delete_ratio = SAFE_DIVIDE(phantom_count, sink_count)` and emit
--    `circuit_breaker_status = 'HALT_OPERATOR_REVIEW'` when `delete_ratio > 0.05`, else
--    `'SAFE_TO_PRUNE'` (see `solution.sql`).

SELECT
  COUNT(*) AS sink_object_count,
  SUM(size_bytes) AS sink_total_bytes
FROM `${PROJECT_ID}.${BQ_DATASET}.sts_gcs_sink_manifest`
WHERE run_id = 'reconcile-2026-06-10';
