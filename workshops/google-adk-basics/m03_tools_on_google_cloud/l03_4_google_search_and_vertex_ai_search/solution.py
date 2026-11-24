#!/usr/bin/env python3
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
"""Reference solution for Lesson l03_4: Google Search and Vertex AI Search Grounding."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path

from adk_lab.events import collect_tool_calls
from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools import VertexAiSearchTool
from google.genai import types

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent


def build_datastore_resource_path(project_id: str, location: str, data_store_id: str) -> str:
    """Build the canonical Discovery Engine data store resource path."""
    proj = project_id.strip()
    loc = location.strip()
    ds = data_store_id.strip()
    if not proj or not loc or not ds:
        raise ValueError("project_id, location, and data_store_id must all be non-empty.")
    return f"projects/{proj}/locations/{loc}/collections/default_collection/dataStores/{ds}"


def build_policy_search_tool(data_store_path: str, max_results: int = 5) -> VertexAiSearchTool:
    """Validate `data_store_path` and `max_results` (1..20), returning `VertexAiSearchTool`."""
    if not data_store_path.startswith("projects/") or "/dataStores/" not in data_store_path:
        raise ValueError(f"Invalid Vertex AI Search data_store_path: {data_store_path!r}")
    if not 1 <= max_results <= 20:
        raise ValueError(f"max_results must be between 1 and 20, got {max_results}.")
    return VertexAiSearchTool(data_store_id=data_store_path, max_results=max_results)


async def _run_offline_grounding_check() -> tuple[list[str], str]:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    with offline_mode_context(True):
        target = lesson_agent.root_agent.model_copy(deep=True)
        patch_agent_models(target, ScriptedLlm(script_data=script))
        runner = InMemoryRunner(agent=target, app_name="l03_4_solution")
        await runner.session_service.create_session(
            app_name="l03_4_solution",
            user_id="learner_01",
            session_id="session_01",
        )
        msg = types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text="Compare industry return rates against TheLook return policy."
                )
            ],
        )
        events = []
        final_text = ""
        async for event in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=8),
        ):
            events.append(event)
            if event.is_final_response() and event.content and event.content.parts:
                final_text = "".join(p.text or "" for p in event.content.parts)
        return [c["name"] for c in collect_tool_calls(events)], final_text


def run_checks() -> None:
    try:
        VertexAiSearchTool()
        raise AssertionError("Expected ValueError for VertexAiSearchTool() with no datastore ID.")
    except ValueError:
        pass

    path = build_datastore_resource_path("my-project-id", "global", "thelook-policies-ds")
    assert path == "projects/my-project-id/locations/global/collections/default_collection/dataStores/thelook-policies-ds"
    tool = build_policy_search_tool(path, max_results=5)
    assert tool.data_store_id == path
    assert tool.max_results == 5

    called, reply = asyncio.run(_run_offline_grounding_check())
    assert "thelook_web_researcher" in called and "thelook_policy_researcher" in called
    assert "30-day" in reply and "$500" in reply and "15-20%" in reply
    print("[offline] [OK] Lesson l03_4 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l03_4 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
