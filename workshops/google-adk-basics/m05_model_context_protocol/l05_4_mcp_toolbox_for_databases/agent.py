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
"""TheLook analyst loading DBA-approved SQL templates via ADK ToolboxToolset."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools.toolbox_toolset import ToolboxToolset

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
TOOLBOX_URL = os.getenv("MCP_TOOLBOX_URL", "http://127.0.0.1:5000")

toolbox_toolset = ToolboxToolset(
    server_url=TOOLBOX_URL,
    toolset_name="thelook_analytics",
)

root_agent = LlmAgent(
    name="thelook_toolbox_analyst",
    model=DEFAULT_MODEL,
    description="TheLook SQL-template analyst using MCP Toolbox for Databases.",
    instruction=(
        "You are the TheLook SQL-template analyst.\n"
        "Invoke the pre-approved MCP Toolbox tools from toolset `thelook_analytics` "
        "using typed parameters only (never write raw SQL yourself)."
    ),
    tools=[toolbox_toolset],
)
