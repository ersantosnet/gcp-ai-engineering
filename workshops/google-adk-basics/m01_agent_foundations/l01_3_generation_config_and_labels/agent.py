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
"""TheLook analyst configured with deterministic GenerateContentConfig and billing labels."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.genai import types

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

ANALYST_GEN_CONFIG = types.GenerateContentConfig(
    temperature=0.1,
    top_p=0.9,
    max_output_tokens=256,
    thinking_config=types.ThinkingConfig(thinking_budget=0),
    safety_settings=[
        types.SafetySetting(
            category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
            threshold=types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
        ),
    ],
    labels={
        "workshop": "google-adk",
        "module": "m01",
        "lesson": "l01_3",
        "scenario": "thelook_analyst",
    },
)

root_agent = LlmAgent(
    name="thelook_analyst",
    model=DEFAULT_MODEL,
    description=(
        "Deterministic TheLook e-commerce analyst configured with low-temperature "
        "sampling, thinking budget controls, safety settings, and Vertex AI billing labels."
    ),
    instruction=(
        "You are the TheLook e-commerce analyst. Give concise, factual executive "
        "answers in at most two sentences with deterministic terminology."
    ),
    generate_content_config=ANALYST_GEN_CONFIG,
)
