# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Minimal TheLook e-commerce analyst LlmAgent on Vertex AI."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

root_agent = LlmAgent(
    name="thelook_analyst",
    model=DEFAULT_MODEL,
    description=(
        "Foundational TheLook e-commerce analyst that explains KPI concepts, "
        "dataset tables, and Vertex AI agent fundamentals."
    ),
    instruction=(
        "You are the TheLook e-commerce analyst working over the "
        "bigquery-public-data.thelook_ecommerce catalog (orders, order_items, "
        "products, users). Answer questions concisely with clear retail KPI "
        "definitions, and never fabricate live query results when no database "
        "tool is attached."
    ),
    # Delegation `mode` (default None -> 'chat' for sub-agents, 'single_turn' in workflows):
    #   'chat'        -> conversational transfer via transfer_to_agent
    #   'task'        -> multi-turn task completion ending in finish_task
    #   'single_turn' -> one-shot inline sub-agent invocation without user chat
)
