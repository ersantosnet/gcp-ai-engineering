-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.3 [LIVE-EXTERNAL] — Break-It #14 Storage Transfer Service Object Reconciliation SQL.
-- Writable region: ${BQ_REGION} (default: us-central1).
-- Detects sink-only phantom objects left behind because event-driven STS (AWS SQS /
-- Azure Event Grid) propagates object creations & updates only — never source deletions.

-- 1. Inventory snapshots populated from periodic source vs. GCS sink LIST manifests
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.sts_source_manifest` (
  run_id STRING NOT NULL,
  relative_path STRING NOT NULL,
  size_bytes INT64 NOT NULL,
  etag STRING NOT NULL,
  captured_ts TIMESTAMP NOT NULL
)
CLUSTER BY run_id, relative_path
OPTIONS (
  description = 'Periodic source object manifest (S3 / ADLS Gen2 / HDFS) for STS delete reconciliation'
);

CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.sts_gcs_sink_manifest` (
  run_id STRING NOT NULL,
  relative_path STRING NOT NULL,
  size_bytes INT64 NOT NULL,
  etag STRING NOT NULL,
  captured_ts TIMESTAMP NOT NULL
)
CLUSTER BY run_id, relative_path
OPTIONS (
  description = 'Co-located us-central1 GCS sink object manifest for Break-It #14 reconciliation'
);

-- 2. Identify phantom objects unique in GCS sink (deleted at source, retained by event-driven STS)
WITH latest_source AS (
  SELECT relative_path, size_bytes, etag
  FROM `${PROJECT_ID}.${BQ_DATASET}.sts_source_manifest`
  WHERE run_id = 'reconcile-2026-06-10'
),
latest_sink AS (
  SELECT relative_path, size_bytes, etag
  FROM `${PROJECT_ID}.${BQ_DATASET}.sts_gcs_sink_manifest`
  WHERE run_id = 'reconcile-2026-06-10'
)
SELECT
  k.relative_path AS phantom_gcs_object,
  k.size_bytes AS phantom_bytes,
  'DELETE_CANDIDATE_UNIQUE_IN_SINK' AS reconciliation_action
FROM latest_sink AS k
LEFT JOIN latest_source AS s
  ON k.relative_path = s.relative_path
WHERE s.relative_path IS NULL
ORDER BY k.relative_path;

-- 3. Row-Level Access Policy example translated from legacy Apache Ranger row filter
--    (Single-org only; never grant roles/bigquery.filteredDataViewer directly via IAM.)
CREATE OR REPLACE ROW ACCESS POLICY ranger_region_us_central
ON `${PROJECT_ID}.${BQ_DATASET}.gold_orders`
GRANT TO ('group:lakehouse-us-analysts@acme.example.com')
FILTER USING (region = 'us-central1');
