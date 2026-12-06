-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.3 Solution SQL: Self-contained regional RANGE<DATE> SCD Type 2 overlap query
-- computing exact active days inside an audit window without off-by-one boundary errors.

WITH scd2_tiers AS (
  SELECT
    'CUST-00001' AS customer_id,
    'PLUS' AS tier,
    RANGE(DATE '2025-01-01', DATE '2026-01-01') AS valid_period
  UNION ALL
  SELECT
    'CUST-00001',
    'ENTERPRISE',
    RANGE(DATE '2026-01-01', DATE '2026-12-31')
  UNION ALL
  SELECT
    'CUST-00002',
    'STANDARD',
    RANGE(DATE '2025-01-01', DATE '2026-01-01')
  UNION ALL
  SELECT
    'CUST-00002',
    'PLUS',
    RANGE(DATE '2026-01-01', DATE '2026-12-31')
),
audit_window AS (
  SELECT RANGE(DATE '2025-12-01', DATE '2026-03-01') AS period
),
overlaps AS (
  SELECT
    s.customer_id,
    s.tier,
    RANGE_INTERSECT(s.valid_period, a.period) AS overlap_range
  FROM scd2_tiers AS s
  INNER JOIN audit_window AS a
    ON RANGE_OVERLAPS(s.valid_period, a.period)
)
SELECT
  customer_id,
  tier,
  RANGE_START(overlap_range) AS overlap_start,
  RANGE_END(overlap_range) AS overlap_end,
  DATE_DIFF(RANGE_END(overlap_range), RANGE_START(overlap_range), DAY) AS overlap_days
FROM overlaps
ORDER BY customer_id, overlap_start;
