-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.2 Solution SQL: Storage Insights prefix audit flagging Managed Folders below
-- 50% of the 256 MiB coalesce compaction threshold (< 128 MiB) plus illustrative storage cost.

WITH inventory_snapshot AS (
  SELECT 'bronze/events' AS prefix, 512000 AS size_bytes UNION ALL
  SELECT 'bronze/events', 768000 UNION ALL
  SELECT 'silver/managed_iceberg_orders', 268435456 UNION ALL
  SELECT 'silver/managed_iceberg_orders', 241172480 UNION ALL
  SELECT 'gold/orders', 260046848
)
SELECT
  prefix,
  COUNT(*) AS file_count,
  ROUND(AVG(size_bytes) / 1048576.0, 2) AS avg_file_mib,
  ROUND(SUM(size_bytes) / 1073741824.0, 4) AS total_gib,
  ROUND((SUM(size_bytes) / 1073741824.0) * 0.02, 4) AS est_standard_monthly_usd,
  (COUNT(*) > 1 AND AVG(size_bytes) < 134217728) AS needs_compaction
FROM inventory_snapshot
GROUP BY prefix
ORDER BY needs_compaction DESC, avg_file_mib ASC;
