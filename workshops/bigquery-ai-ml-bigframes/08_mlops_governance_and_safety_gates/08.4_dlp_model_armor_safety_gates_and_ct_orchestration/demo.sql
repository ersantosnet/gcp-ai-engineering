-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Licensed under the Apache License, Version 2.0 (the "License");
-- you may not use this file except in compliance with the License.
-- You may obtain a copy of the License at
--
--     https://www.apache.org/licenses/LICENSE-2.0
--
-- Unless required by applicable law or agreed to in writing, software
-- distributed under the License is distributed on an "AS IS" BASIS,
-- WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
-- See the License for the specific language governing permissions and
-- limitations under the License.
--
-- ============================================================================
-- Lesson 08.4 Demo: DLP-Before-Model-Armor Safety Gates, Lineage & CT Governance
-- Vertical: Regulated Banking (`banking_customer_narratives_pii`)
-- Synthetic PII uses strictly RFC 2606 `@example.com` emails & `555-01xx` phones.
-- ============================================================================

-- 1. Build a governed SQL view masking synthetic email & phone literals for general analysts
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.demo_banking_governed_narratives` AS
SELECT
  case_id,
  segment,
  prompt_risk_label,
  REGEXP_REPLACE(
    REGEXP_REPLACE(
      customer_narrative,
      r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
      '[EMAIL_ADDRESS]'
    ),
    r'\b555-01[0-9]{2}\b',
    '[PHONE_NUMBER]'
  ) AS sql_masked_narrative
FROM `${PROJECT_ID}.${BQ_DATASET}.banking_customer_narratives_pii`;

-- 2. Inspect isolated benign-with-PII vs. prompt-injection-with-PII cohorts
SELECT
  prompt_risk_label,
  segment,
  COUNT(*) AS case_count
FROM `${PROJECT_ID}.${BQ_DATASET}.banking_customer_narratives_pii`
GROUP BY prompt_risk_label, segment
ORDER BY prompt_risk_label, segment;

-- 3. Preview masked narratives safe for non-privileged BI dashboards
SELECT
  case_id,
  segment,
  prompt_risk_label,
  sql_masked_narrative
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_banking_governed_narratives`
ORDER BY case_id
LIMIT 10;

-- 4. Audit table options & lineage readiness in INFORMATION_SCHEMA.TABLES
SELECT
  table_name,
  table_type,
  creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name IN ('banking_customer_narratives_pii', 'demo_banking_governed_narratives')
ORDER BY table_name;

-- Reference DDL for production RLS & Cloud KMS-backed BigQuery DLP deterministic encryption
-- (Requires a provisioned Cloud KMS key & wrapped keyset):
-- CREATE OR REPLACE ROW ACCESS POLICY banking_retail_only
-- ON `${PROJECT_ID}.${BQ_DATASET}.banking_customer_narratives_pii`
-- GRANT TO ('group:retail-analysts@example.com')
-- FILTER USING (segment = 'Retail_Banking');
