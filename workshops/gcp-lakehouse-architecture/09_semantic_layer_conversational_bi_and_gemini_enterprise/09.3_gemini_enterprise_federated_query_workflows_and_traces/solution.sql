-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.3 Solution [LIVE-OPT-IN]: Fail-closed Workforce Identity `acl_info` document filter.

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
),
evaluated AS (
  SELECT
    d.doc_id,
    d.region,
    (c.caller_user IN UNNEST(d.reader_users)) AS user_match,
    EXISTS(
      SELECT 1
      FROM UNNEST(d.reader_groups) AS g
      WHERE g IN UNNEST(c.caller_groups)
    ) AS group_match
  FROM corpus AS d
  CROSS JOIN caller AS c
  WHERE ARRAY_LENGTH(d.reader_users) > 0
     OR ARRAY_LENGTH(d.reader_groups) > 0
)
SELECT
  doc_id,
  region,
  IF(user_match, 'user_id', 'group_id') AS matched_via
FROM evaluated
WHERE user_match OR group_match
ORDER BY doc_id ASC
LIMIT 25;
