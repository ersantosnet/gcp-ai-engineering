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
"""TheLook analyst demonstrating session, user:, app:, and temp: state scopes with {key?}."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"


def set_analyst_preferences(
    category: str,
    currency: str,
    tool_context: ToolContext,
) -> dict[str, str]:
    """Persist TheLook focus category and currency across ADK state scopes."""
    tool_context.state["preferred_category"] = category
    tool_context.state["user:preferred_category"] = category
    tool_context.state["user:currency"] = currency
    tool_context.state["app:thelook_dataset"] = THELOOK_DATASET
    tool_context.state["temp:last_filter_category"] = category
    return {
        "status": "updated",
        "category": category,
        "currency": currency,
        "scopes": "session,user,app,temp",
    }


root_agent = LlmAgent(
    name="thelook_stateful_analyst",
    model=DEFAULT_MODEL,
    description="TheLook analyst tracking preferences across session, user:, app:, and temp: scopes.",
    instruction=(
        "You are the TheLook e-commerce analyst assisting {user_name?}.\n"
        "Active category focus: {preferred_category?}.\n"
        "Preferred currency: {user:currency?}.\n"
        "When the analyst updates their focus category or currency, call "
        "`set_analyst_preferences` and confirm the updated scopes concisely."
    ),
    tools=[set_analyst_preferences],
)
