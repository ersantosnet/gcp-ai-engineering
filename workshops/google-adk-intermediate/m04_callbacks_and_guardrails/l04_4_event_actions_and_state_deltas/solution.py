# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l04_4_event_actions_and_state_deltas."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools.tool_context import ToolContext
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight


def export_category_json(category: str, tool_context: ToolContext) -> dict[str, Any]:
    """Emit raw JSON without a second LLM call while recording atomic state deltas."""
    tool_context.actions.skip_summarization = True
    tool_context.state["exported_category"] = category
    tool_context.state["export_count"] = int(tool_context.state.get("export_count", 0)) + 1
    return {
        "category": category,
        "status": "EXPORTED",
        "skip_summarization": True,
    }


async def _verify_solution(offline: bool, cfg: AdkLabConfig | None = None) -> None:
    cfg = cfg or AdkLabConfig.from_env(workshop_root=Path(__file__).resolve().parents[2])
    cfg.apply_warning_free_env()
    agent = LlmAgent(
        name="thelook_solution_actions_agent",
        model=cfg.gemini_model,
        instruction="ROLE:SOL_ACTIONS Call export_category_json for the requested category.",
        tools=[export_category_json],
    )
    llm: ScriptedLlm | None = None
    if offline:
        llm = ScriptedLlm(
            script_data={
                "turns": [
                    {
                        "function_call": {
                            "name": "export_category_json",
                            "args": {"category": "Jeans"},
                        }
                    }
                ]
            }
        )
        patch_agent_models(agent, llm)
    else:
        bind_live_model_locations(agent, cfg)
    runner = InMemoryRunner(agent=agent, app_name="l04_4_solution")
    await runner.session_service.create_session(
        app_name="l04_4_solution", user_id="u1", session_id="s1"
    )
    events = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id="s1",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Export Jeans KPI JSON.")]
            ),
            run_config=RunConfig(max_llm_calls=4),
        )
    ]
    sess = await runner.session_service.get_session(
        app_name="l04_4_solution", user_id="u1", session_id="s1"
    )
    assert sess is not None
    assert sess.state["exported_category"] == "Jeans"
    assert sess.state["export_count"] == 1
    assert any(bool(getattr(getattr(e, "actions", None), "skip_summarization", False)) for e in events)
    assert any(
        "exported_category" in (getattr(getattr(e, "actions", None), "state_delta", None) or {})
        for e in events
    )
    if llm is not None:
        assert llm.turn_counter == 1, f"Expected 1 LLM call on skip_summarization, got {llm.turn_counter}"
    prefix = "[offline] " if offline else "[live] "
    print(f"{prefix}l04_4 solution checks passed (skip_summarization=True, 1 LLM turn, state_delta verified).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l04_4 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    cfg: AdkLabConfig | None = None
    if not offline:
        try:
            cfg = verify_gcp_preflight(
                required_apis=("aiplatform.googleapis.com",),
                workshop_root=Path(__file__).resolve().parents[2],
            )
        except AdkPreflightError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            if exc.hint:
                print(exc.hint, file=sys.stderr)
            return exc.exit_code
    with offline_mode_context(offline):
        asyncio.run(_verify_solution(offline=offline, cfg=cfg))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
