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
"""Lesson l03_1: Vertex AI ContextCacheConfig (>4,096 tokens) and EventsCompactionConfig."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.apps.app import App, ContextCacheConfig, EventsCompactionConfig

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"

THELOOK_GOVERNANCE_HANDBOOK = "\n".join(
    [
        f"Policy Rule TL-{idx:03d}: For TheLook e-commerce analytics over "
        f"`bigquery-public-data.thelook_ecommerce` partition slice {idx}, completed revenue "
        f"must filter `status = 'Complete'`, cap scan volume via `maximum_bytes_billed`, "
        f"mask customer email/PII before escalation, and benchmark category gross margin "
        f"against Outerwear & Coats (target 46.5%) and Jeans (target 41.0%) within 30-day return SLAs."
        for idx in range(1, 240)
    ]
)

root_agent = LlmAgent(
    name="thelook_handbook_advisor",
    model=MODEL_ID,
    description="Answers TheLook merchandising governance questions using a cached >4,096-token handbook.",
    instruction=(
        "Answer concisely in 2 sentences grounded exclusively in the TheLook Analytics "
        f"Governance Handbook below:\n\n{THELOOK_GOVERNANCE_HANDBOOK}"
    ),
)

app = App(
    name="thelook_context_engineering_app",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(
        cache_intervals=5,
        ttl_seconds=600,
        min_tokens=4_096,
    ),
    events_compaction_config=EventsCompactionConfig(
        compaction_interval=3,
        overlap_size=1,
    ),
)
