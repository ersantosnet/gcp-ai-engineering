-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.2 Exercise SQL:
-- TODO: Extend the query to flag every Managed Folder prefix whose average Parquet object size
-- falls below 50% of the 256 MiB Iceberg coalesce compaction target (< 128 MiB) as
-- needs_compaction = TRUE, and estimate monthly Standard storage cost using USD 0.02/GiB-mo.

SELECT
  'TODO_IMPLEMENT_STORAGE_INSIGHTS_AUDIT' AS status,
  128.0 AS coalesce_threshold_mib;
