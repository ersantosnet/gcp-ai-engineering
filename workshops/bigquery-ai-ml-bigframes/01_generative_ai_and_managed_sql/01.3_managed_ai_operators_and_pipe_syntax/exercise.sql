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
-- Lesson 01.3 Exercise: Pipe-Syntax Escalation Triage Over Support Tickets
-- ============================================================================
-- TODO 1: Extend the pipe query below with:
--         - `|> EXTEND AI.CLASSIFY(ticket_text, categories => ['Vector & Search', 'Forecasting', 'BigFrames & Memory', 'FinOps & Governance']) AS routing_queue`
--         - `|> EXTEND AI.SCORE(('Score SLA breach risk from 1 to 10:', ticket_text)) AS risk_score`
--         - `|> WHERE AI.IF(('Does this ticket require immediate engineering action?', ticket_text))`
-- TODO 2: Aggregate by `routing_queue` using `AI.AGG` with an explicit `LIMIT 10`.

FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
|> WHERE arr_usd >= 25000.0
|> SELECT ticket_id, customer_tier, product_area, arr_usd, ticket_text
|> ORDER BY arr_usd DESC
|> LIMIT 10;
