-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.3 Exercise SQL:
-- TODO: Replace this starter query to join a customer RANGE<DATE> SCD2 CTE with a target
-- audit window RANGE(DATE '2025-12-01', DATE '2026-03-01') using RANGE_OVERLAPS and return
-- overlap_start, overlap_end, and DATE_DIFF(overlap_end, overlap_start, DAY) AS overlap_days.

SELECT
  'TODO_IMPLEMENT_RANGE_INTERSECT_SCD2' AS status,
  DATE '2025-12-01' AS audit_start,
  DATE '2026-03-01' AS audit_end;
