-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.3 Exercise [LIVE-OPT-IN]: Filter Gemini Enterprise documents strictly to rows
-- authorized by Workforce Identity `acl_info` user_id or group_id membership.
--
-- TODO:
--   1. Return only rows where `caller_user` is in `reader_users` OR any group in `caller_groups`
--      intersects `reader_groups`.
--   2. Exclude any document that has BOTH empty `reader_users` and empty `reader_groups` (fail-closed).
--   3. Return `doc_id`, `region`, and `matched_via` (`'user_id'` or `'group_id'`).

WITH caller AS (
  SELECT
    'finance.analyst@acme.example.com' AS caller_user,
    ['region-us-central1-analysts@acme.example.com'] AS caller_groups
),
corpus AS (
  SELECT 'DOC-10' AS doc_id, 'us-central1' AS region, ['region-us-central1-analysts@acme.example.com'] AS reader_groups, CAST([] AS ARRAY<STRING>) AS reader_users
  UNION ALL
  SELECT 'DOC-11', 'europe-west4', ['region-europe-west4-analysts@acme.example.com'], CAST([] AS ARRAY<STRING>)
  UNION ALL
  SELECT 'DOC-12', 'us-west1', CAST([] AS ARRAY<STRING>), ['finance.analyst@acme.example.com']
  UNION ALL
  SELECT 'DOC-13', 'us-central1', CAST([] AS ARRAY<STRING>), CAST([] AS ARRAY<STRING>)
)
SELECT
  doc_id,
  region
FROM corpus
ORDER BY doc_id ASC
LIMIT 25;
