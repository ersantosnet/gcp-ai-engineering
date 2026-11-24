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
"""Lesson l04_4 Reference Solution — App-Attached SaveFilesAsArtifactsPlugin and Versioning."""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Sequence
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.artifacts import InMemoryArtifactService
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.tools import load_artifacts
from google.genai import types


def create_artifact_app(agent: LlmAgent) -> App:
    """Wrap `agent` inside an ADK `App` carrying `SaveFilesAsArtifactsPlugin`."""
    return App(
        name="thelook_artifact_exercise",
        root_agent=agent,
        plugins=[SaveFilesAsArtifactsPlugin()],
    )


def stage_and_list_artifacts() -> dict[str, Any]:
    """Save two versions (`v0` and `v1`) of `kpi_notes.txt` and verify version history."""

    async def _run() -> dict[str, Any]:
        svc = InMemoryArtifactService()
        v0 = await svc.save_artifact(
            app_name="thelook_artifact_exercise",
            user_id="u1",
            session_id="s1",
            filename="kpi_notes.txt",
            artifact=types.Part.from_bytes(data=b"Draft Q4 target: 41.0%", mime_type="text/plain"),
        )
        v1 = await svc.save_artifact(
            app_name="thelook_artifact_exercise",
            user_id="u1",
            session_id="s1",
            filename="kpi_notes.txt",
            artifact=types.Part.from_bytes(data=b"Final Q4 target: 42.5%", mime_type="text/plain"),
        )
        versions = await svc.list_versions(
            app_name="thelook_artifact_exercise",
            user_id="u1",
            session_id="s1",
            filename="kpi_notes.txt",
        )
        latest = await svc.load_artifact(
            app_name="thelook_artifact_exercise",
            user_id="u1",
            session_id="s1",
            filename="kpi_notes.txt",
        )
        latest_text = (
            latest.inline_data.data.decode("utf-8")
            if latest and latest.inline_data and latest.inline_data.data
            else ""
        )
        keys = await svc.list_artifact_keys(
            app_name="thelook_artifact_exercise",
            user_id="u1",
            session_id="s1",
        )
        return {
            "v0": v0,
            "v1": v1,
            "versions": versions,
            "latest_text": latest_text,
            "keys": keys,
        }

    return asyncio.run(_run())


def run_checks() -> None:
    """Verify App plugin attachment and artifact versioning."""
    sample_agent = LlmAgent(
        name="thelook_artifact_check",
        model="gemini-3.8-flash",
        description="Artifact versioning verifier.",
        instruction="Call load_artifacts.",
        tools=[load_artifacts],
    )
    app = create_artifact_app(sample_agent)
    assert any(isinstance(p, SaveFilesAsArtifactsPlugin) for p in app.plugins)
    res = stage_and_list_artifacts()
    assert res["versions"] == [0, 1]
    assert "42.5%" in res["latest_text"]
    assert "kpi_notes.txt" in res["keys"]
    print("[offline] l04_4 solution checks passed:", res)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l04_4 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
