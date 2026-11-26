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
"""Reference solution for Lesson l03_2: BigQueryToolset and Knowledge Catalog."""

from __future__ import annotations

import argparse
import asyncio
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.events import collect_tool_calls
from adk_lab.fakes import FakeBigQueryClient, FakeKnowledgeCatalogClient
from adk_lab.offline import ScriptedLlm, offline_mode_context, patch_agent_models
from google.adk.agents import LlmAgent, RunConfig
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import ValidationError

LESSON_DIR = Path(__file__).resolve().parent
READONLY_TOOL_FILTER: list[str] = [
    "list_table_ids",
    "get_table_info",
    "execute_sql",
    "search_catalog",
]


def build_readonly_bq_config(max_bytes_mb: int = 50, max_rows: int = 20) -> BigQueryToolConfig:
    """Create a read-only `BigQueryToolConfig` with a MiB cap and row limit."""
    if max_bytes_mb < 10:
        raise ValueError(f"max_bytes_mb must be >= 10 (10 MiB BigQuery floor), got {max_bytes_mb}.")
    return BigQueryToolConfig(
        write_mode=WriteMode.BLOCKED,
        maximum_bytes_billed=max_bytes_mb * 1024 * 1024,
        max_query_result_rows=max_rows,
        location="US",
        application_name="thelook_analyst_basics",
        job_labels={"workshop": "google-adk", "module": "m03", "lesson": "l03_2"},
    )


def build_filtered_bq_toolset(config: BigQueryToolConfig) -> BigQueryToolset:
    """Wrap `config` in a `BigQueryToolset` exposing only read-only discovery and SQL tools."""
    return BigQueryToolset(
        bigquery_tool_config=config,
        tool_filter=list(READONLY_TOOL_FILTER),
    )


async def _run_offline_smoke() -> tuple[list[str], str]:
    script = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
    with offline_mode_context(True):
        bq = FakeBigQueryClient(project="my-project-id")
        catalog = FakeKnowledgeCatalogClient(project="my-project-id")

        def search_catalog(prompt: str) -> dict[str, Any]:
            return {"status": "ok", "entries": catalog.search_entries(prompt)}

        def execute_sql(query: str) -> dict[str, Any]:
            return {"status": "ok", "rows": bq.query(query, maximum_bytes_billed=52_428_800)}

        agent = LlmAgent(
            name="thelook_bigquery_toolset_agent",
            model="gemini-3.8-flash",
            instruction="Use search_catalog and execute_sql to inspect TheLook revenue.",
            tools=[search_catalog, execute_sql],
        )
        patch_agent_models(agent, ScriptedLlm(script_data=script))
        runner = InMemoryRunner(agent=agent, app_name="l03_2_solution")
        await runner.session_service.create_session(
            app_name="l03_2_solution",
            user_id="learner_01",
            session_id="session_01",
        )
        msg = types.Content(
            role="user",
            parts=[types.Part.from_text(text="Search catalog and run read-only top category SQL.")],
        )
        events = []
        final_text = ""
        async for event in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=6),
        ):
            events.append(event)
            if event.is_final_response() and event.content and event.content.parts:
                final_text = "".join(p.text or "" for p in event.content.parts)
        return [c["name"] for c in collect_tool_calls(events)], final_text


def run_checks() -> None:
    cfg = build_readonly_bq_config(max_bytes_mb=50, max_rows=20)
    assert cfg.write_mode == WriteMode.BLOCKED
    assert cfg.maximum_bytes_billed == 50 * 1024 * 1024
    assert cfg.max_query_result_rows == 20

    sub_floor_bytes = 5_000_000
    try:
        BigQueryToolConfig(write_mode=WriteMode.BLOCKED, maximum_bytes_billed=sub_floor_bytes)
        raise AssertionError("Expected ValidationError for maximum_bytes_billed < 10_485_760.")
    except (ValidationError, ValueError):
        pass

    toolset = build_filtered_bq_toolset(cfg)
    assert toolset.tool_filter == READONLY_TOOL_FILTER
    assert "forecast" not in READONLY_TOOL_FILTER

    called, reply = asyncio.run(_run_offline_smoke())
    assert "search_catalog" in called and "execute_sql" in called
    assert "WriteMode.BLOCKED" in reply and "Outerwear & Coats" in reply
    print("[offline] [OK] Lesson l03_2 reference solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Lesson l03_2 reference solution checks.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline verification.")
    parser.parse_known_args(list(argv) if argv is not None else None)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
