# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l04_1_agent_lifecycle_callbacks."""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.agents.callback_context import CallbackContext
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations
from adk_lab.events import extract_final_text
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight


def build_audit_callbacks(
    sink: Callable[[dict[str, Any]], None],
) -> tuple[Callable[..., Any], Callable[..., Any]]:
    """Return `(before_cb, after_cb)` enforcing `read_only_lock` and logging latency."""

    def before_cb(callback_context: CallbackContext) -> types.Content | None:
        callback_context.state["turn_start_time"] = time.time()
        if callback_context.state.get("read_only_lock"):
            sink(
                {
                    "event": "read_only_short_circuit",
                    "severity": "WARNING",
                    "agent": callback_context.agent_name,
                }
            )
            return types.Content(
                role="model",
                parts=[
                    types.Part.from_text(
                        text="TheLook analytics agent is locked in read-only audit mode."
                    )
                ],
            )
        sink(
            {
                "event": "agent_start",
                "severity": "INFO",
                "agent": callback_context.agent_name,
            }
        )
        return None

    def after_cb(callback_context: CallbackContext) -> types.Content | None:
        start_ts = float(callback_context.state.get("turn_start_time", time.time()))
        duration_sec = round(max(0.0, time.time() - start_ts), 4)
        callback_context.state["last_run_duration_sec"] = duration_sec
        sink(
            {
                "event": "agent_end",
                "severity": "INFO",
                "agent": callback_context.agent_name,
                "duration_sec": duration_sec,
            }
        )
        return None

    return before_cb, after_cb


async def _verify_solution(offline: bool, cfg: AdkLabConfig | None = None) -> None:
    cfg = cfg or AdkLabConfig.from_env(workshop_root=Path(__file__).resolve().parents[2])
    cfg.apply_warning_free_env()
    records: list[dict[str, Any]] = []
    before_cb, after_cb = build_audit_callbacks(records.append)
    agent = LlmAgent(
        name="thelook_solution_lifecycle_agent",
        model=cfg.gemini_model,
        instruction="ROLE:SOL_LIFECYCLE Answer in one concise sentence.",
        before_agent_callback=before_cb,
        after_agent_callback=after_cb,
    )
    if offline:
        patch_agent_models(
            agent,
            ScriptedLlm(
                script_data={
                    "turns": [{"text": "[offline] Return rate reduced gross margin by 1.8%."}]
                }
            ),
        )
    else:
        bind_live_model_locations(agent, cfg)

    runner = InMemoryRunner(agent=agent, app_name="l04_1_solution")
    await runner.session_service.create_session(
        app_name="l04_1_solution", user_id="u1", session_id="s_normal"
    )
    events = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id="s_normal",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Report return rate impact.")]
            ),
            run_config=RunConfig(max_llm_calls=4),
        )
    ]
    normal_text = extract_final_text(events)
    sess = await runner.session_service.get_session(
        app_name="l04_1_solution", user_id="u1", session_id="s_normal"
    )
    assert sess is not None and "last_run_duration_sec" in sess.state
    assert any(r["event"] == "agent_start" for r in records)
    assert any(r["event"] == "agent_end" for r in records)
    assert normal_text

    # Verify read_only_lock short-circuit
    await runner.session_service.create_session(
        app_name="l04_1_solution",
        user_id="u1",
        session_id="s_locked",
        state={"read_only_lock": True},
    )
    locked_events = [
        ev
        async for ev in runner.run_async(
            user_id="u1",
            session_id="s_locked",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text="Attempt write query.")]
            ),
            run_config=RunConfig(max_llm_calls=1),
        )
    ]
    locked_text = extract_final_text(locked_events)
    assert "read-only" in locked_text.lower()
    assert any(r["event"] == "read_only_short_circuit" for r in records)
    prefix = "[offline] " if offline else "[live] "
    print(f"{prefix}l04_1 solution checks passed ({len(records)} structured audit logs).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l04_1 solution.")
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
