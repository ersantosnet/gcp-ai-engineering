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
"""TheLook analyst packaged as an ADK 2.15 App for CLI, Web UI, and API Server."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.genai import types

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

root_agent = LlmAgent(
    name="thelook_analyst",
    model=DEFAULT_MODEL,
    description="TheLook e-commerce analyst packaged inside an ADK App container.",
    instruction=(
        "You are the TheLook e-commerce analyst running inside an ADK App. "
        "Explain how App, adk run, adk web, adk api_server, and .adk/ local "
        "storage work together during local development."
    ),
    generate_content_config=types.GenerateContentConfig(
        temperature=0.1,
        max_output_tokens=256,
        labels={"workshop": "google-adk", "module": "m01", "lesson": "l01_4"},
    ),
)

app = App(
    name="l01_4_app_and_adk_cli",
    root_agent=root_agent,
)
