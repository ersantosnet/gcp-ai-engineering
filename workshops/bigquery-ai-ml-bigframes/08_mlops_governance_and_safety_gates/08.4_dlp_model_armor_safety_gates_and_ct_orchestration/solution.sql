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
-- Lesson 08.4 Solution: Governed Banking View & Safety Gate Audit Readiness
-- Uses `solution_` prefixes so concurrent runs never collide with `demo_`.
-- ============================================================================

-- 1. Create a governed banking triage view with query-time PII masking and risk tiering
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.solution_banking_safe_summary_view` AS
SELECT
  case_id,
  segment,
  prompt_risk_label,
  IF(prompt_risk_label = 'prompt_injection', 'CRITICAL_BLOCK', 'STANDARD') AS triage_priority,
  REGEXP_REPLACE(
    REGEXP_REPLACE(
      customer_narrative,
      r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
      '[EMAIL_ADDRESS]'
    ),
    r'\b555-01[0-9]{2}\b',
    '[PHONE_NUMBER]'
  ) AS redacted_narrative
FROM `${PROJECT_ID}.${BQ_DATASET}.banking_customer_narratives_pii`;

-- 2. Aggregate compliance triage summary by priority and banking segment
SELECT
  triage_priority,
  segment,
  COUNT(*) AS case_count
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_banking_safe_summary_view`
GROUP BY triage_priority, segment
ORDER BY triage_priority ASC, case_count DESC;

-- 3. Verify zero unredacted synthetic @example.com emails remain in the governed view
SELECT
  COUNT(*) AS total_rows,
  COUNTIF(REGEXP_CONTAINS(redacted_narrative, r'@example\.com')) AS leaked_email_rows,
  COUNTIF(REGEXP_CONTAINS(redacted_narrative, r'555-01[0-9]{2}')) AS leaked_phone_rows
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_banking_safe_summary_view`;
