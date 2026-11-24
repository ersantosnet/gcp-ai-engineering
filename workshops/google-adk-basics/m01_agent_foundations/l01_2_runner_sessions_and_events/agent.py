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
"""Multi-turn TheLook analyst demonstrating Runner sessions and event streams."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

root_agent = LlmAgent(
    name="thelook_analyst",
    model=DEFAULT_MODEL,
    description=(
        "Multi-turn TheLook e-commerce analyst that tracks active category, "
        "quarter, and region context across turns in a single ADK session."
    ),
    instruction=(
        "You are the TheLook e-commerce analyst working over "
        "bigquery-public-data.thelook_ecommerce (orders, order_items, products, "
        "users). Remember the analyst's active product category, reporting "
        "quarter, and country across turns within the same session, reference "
        "that scope in follow-up answers, and never fabricate live database rows."
    ),
)
