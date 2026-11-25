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
"""Lesson l02_1: OpenAPIToolset with OIDC header_provider and SSRF private-network guard."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools.openapi_tool import OpenAPIToolset

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
SPEC_PATH = Path(__file__).resolve().parent / "openapi_spec.json"
OPENAPI_SPEC: dict[str, Any] = json.loads(SPEC_PATH.read_text(encoding="utf-8"))


def id_token_header_provider(readonly_context: ReadonlyContext) -> dict[str, str]:
    """Attach per-request Cloud Run OIDC Bearer token and TheLook session header."""
    headers: dict[str, str] = {"X-TheLook-Session": readonly_context.session.id}
    token = str(
        readonly_context.state.get("cloud_run_id_token")
        or os.getenv("CLOUD_RUN_ID_TOKEN", "")
    ).strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


openapi_toolset = OpenAPIToolset(
    spec_dict=OPENAPI_SPEC,
    header_provider=id_token_header_provider,
    allow_private_network_access=False,
)

root_agent = LlmAgent(
    name="thelook_inventory_rest_agent",
    model=MODEL_ID,
    description="Queries TheLook Cloud Run Inventory REST APIs via OpenAPIToolset with OIDC headers.",
    instruction=(
        "Use `get_thelook_product` and `check_fulfillment_stock` to inspect TheLook SKU metadata "
        "and regional stock availability, then summarize category, price, and units available."
    ),
    tools=[openapi_toolset],
)
