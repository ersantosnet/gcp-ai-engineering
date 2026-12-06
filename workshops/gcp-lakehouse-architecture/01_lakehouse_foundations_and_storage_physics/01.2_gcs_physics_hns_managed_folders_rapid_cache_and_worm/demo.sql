-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.2 Demo SQL: Model a Storage Insights inventory audit inside BigQuery (`${BQ_REGION}`)
-- to surface uncompacted small-file hotspots (< 128 MiB) and cold-tier transition candidates
-- without issuing expensive recursive Cloud Storage objects.list calls.

WITH storage_insights_sample AS (
  SELECT
    'bronze/events' AS managed_folder,
    'bronze/events/part-0001.parquet' AS object_name,
    'STANDARD' AS storage_class,
    262144 AS size_bytes,
    TIMESTAMP '2026-11-25 00:00:00+00' AS updated_ts,
    TRUE AS referenced_by_catalog
  UNION ALL
  SELECT
    'bronze/events',
    'bronze/events/aborted-tmp-0099.parquet',
    'STANDARD',
    131072,
    TIMESTAMP '2026-10-01 00:00:00+00',
    FALSE
  UNION ALL
  SELECT
    'silver/orders',
    'silver/orders/data/00000-0-zstd.parquet',
    'STANDARD',
    268435456,
    TIMESTAMP '2026-11-24 12:00:00+00',
    TRUE
  UNION ALL
  SELECT
    'gold/orders',
    'gold/orders/data/00001-0-zstd.parquet',
    'STANDARD',
    251658240,
    TIMESTAMP '2026-11-24 18:00:00+00',
    TRUE
)
SELECT
  managed_folder,
  storage_class,
  COUNT(*) AS object_count,
  ROUND(SUM(size_bytes) / 1048576.0, 2) AS total_mib,
  ROUND(AVG(size_bytes) / 1048576.0, 2) AS avg_object_mib,
  COUNTIF(size_bytes < 134217728) AS small_files_under_128_mib,
  COUNTIF(NOT referenced_by_catalog AND updated_ts < TIMESTAMP '2026-11-18 00:00:00+00') AS orphan_cleanup_candidates
FROM storage_insights_sample
GROUP BY managed_folder, storage_class
ORDER BY small_files_under_128_mib DESC, managed_folder;
