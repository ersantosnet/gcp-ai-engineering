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
-- Lesson 01.3 Solution: Pipe-Syntax Escalation Triage Over Support Tickets
-- ============================================================================

FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
|> WHERE arr_usd >= 25000.0
|> EXTEND AI.CLASSIFY(
     ticket_text,
     categories => [
       'Vector & Search',
       'Forecasting',
       'BigFrames & Memory',
       'FinOps & Governance'
     ],
     endpoint => 'gemini-3.5-flash-lite'
   ) AS routing_queue
|> EXTEND AI.SCORE(
     ('Score SLA breach risk from 1.0 (low) to 10.0 (critical outage):', ticket_text),
     endpoint => 'gemini-3.5-flash-lite'
   ) AS sla_risk_score
|> WHERE AI.IF(
     ('Does this support ticket require engineering remediation or architectural guidance?', ticket_text),
     endpoint => 'gemini-3.5-flash-lite'
   )
|> AGGREGATE
     COUNT(*) AS ticket_count,
     ROUND(SUM(arr_usd), 2) AS total_arr_usd,
     ROUND(AVG(sla_risk_score), 2) AS avg_sla_risk,
     AI.AGG(
       ticket_text,
       'Provide a 2-sentence engineering escalation brief for the on-call lead.',
       endpoint => 'gemini-3.8-flash'
     ) AS escalation_brief
   GROUP BY routing_queue
|> ORDER BY total_arr_usd DESC
|> LIMIT 10;
