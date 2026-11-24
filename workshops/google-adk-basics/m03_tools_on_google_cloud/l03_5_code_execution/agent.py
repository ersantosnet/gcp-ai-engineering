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
"""Exact TheLook e-commerce unit-economics calculations via BuiltInCodeExecutor."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.code_executors import BuiltInCodeExecutor
from google.genai import types

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

root_agent = LlmAgent(
    name="thelook_code_execution_analyst",
    model=DEFAULT_MODEL,
    description="Computes exact TheLook revenue, return-adjusted margin, and AOV using Python execution.",
    instruction=(
        "You are a quantitative TheLook e-commerce analyst. For every arithmetic, "
        "margin, or cohort calculation, ALWAYS write and execute Python code with "
        "BuiltInCodeExecutor instead of estimating mentally. Report exact values to "
        "two decimal places."
    ),
    code_executor=BuiltInCodeExecutor(),
    generate_content_config=types.GenerateContentConfig(
        temperature=0.1,
        max_output_tokens=512,
        labels={"workshop": "google-adk", "module": "m03", "lesson": "l03_5"},
    ),
)
