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
"""Lesson l04_4 Exercise — App-Attached SaveFilesAsArtifactsPlugin and Artifact Versioning."""

from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App


def create_artifact_app(agent: LlmAgent) -> App:
    """TODO 1: Wrap `agent` inside an ADK `App` with `SaveFilesAsArtifactsPlugin()`.

    Requirements:
      - Use `name="thelook_artifact_exercise"`.
      - Register `SaveFilesAsArtifactsPlugin()` in `App(plugins=[...])`.
      - Never pass `plugins=` to `Runner(...)`.
    """
    raise NotImplementedError("TODO 1: Implement create_artifact_app(agent).")


def stage_and_list_artifacts() -> dict[str, Any]:
    """TODO 2: Save two versions (`v0` and `v1`) of `kpi_notes.txt` and verify version history.

    Requirements:
      - Use `InMemoryArtifactService`.
      - Save `v0` then `v1` under the same `filename="kpi_notes.txt"`.
      - Verify `list_versions(...) == [0, 1]` and loading latest returns `v1` payload.
    """
    raise NotImplementedError("TODO 2: Implement stage_and_list_artifacts().")


def run_checks() -> None:
    """Run exercise assertions (raises NotImplementedError until implemented)."""
    res = stage_and_list_artifacts()
    assert res["versions"] == [0, 1]


if __name__ == "__main__":
    run_checks()
