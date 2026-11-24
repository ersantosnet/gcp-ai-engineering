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
"""TheLook document analyst using load_artifacts and SaveFilesAsArtifactsPlugin on App."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.tools import load_artifacts

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

root_agent = LlmAgent(
    name="thelook_artifact_analyst",
    model=DEFAULT_MODEL,
    description="TheLook analyst loading versioned GCS briefs via load_artifacts and App plugins.",
    instruction=(
        "You are the TheLook document analyst.\n"
        "Always call `load_artifacts` to inspect staged quarterly briefs or user-uploaded "
        "attachments before answering target-margin, shipping, or SLA questions.\n"
        "Quote exact percentages and dollar thresholds verbatim from the loaded artifact."
    ),
    tools=[load_artifacts],
)

app = App(
    name="l04_4_artifacts_on_cloud_storage",
    root_agent=root_agent,
    plugins=[SaveFilesAsArtifactsPlugin()],
)
