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
-- Lesson 08.4 Exercise: Governed Banking View & Safety Gate Audit Readiness
-- ============================================================================
-- TODO 1: Create `solution_banking_safe_summary_view` over
--         `${PROJECT_ID}.${BQ_DATASET}.banking_customer_narratives_pii` masking
--         `@example.com` emails and `555-01xx` phones and assigning a compliance
--         `triage_priority` (`'CRITICAL_BLOCK'` for `'prompt_injection'`, else `'STANDARD'`).
-- TODO 2: Summarize row counts by `triage_priority` and `segment`.

SELECT
  case_id,
  segment,
  prompt_risk_label
FROM `${PROJECT_ID}.${BQ_DATASET}.banking_customer_narratives_pii`
ORDER BY case_id
LIMIT 10;
