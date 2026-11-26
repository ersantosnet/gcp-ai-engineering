# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for l04_3_model_callbacks_and_response_cache."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent, RunConfig
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations
from adk_lab.events import extract_final_text
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight


def build_local_cache_callback(
    cache: Mapping[str, str], *, max_chars: int = 1000
) -> Callable[..., Any]:
    """Build a `before_model_callback` enforcing character cap and local exact caching."""
    normalized_cache = {k.strip().lower(): v for k, v in cache.items()}

    def before_model_cb(
        callback_context: CallbackContext, llm_request: LlmRequest
    ) -> LlmResponse | None:
        text = ""
        for content in reversed(llm_request.contents or []):
            if content.role != "user":
                continue
            parts = [str(p.text) for p in (content.parts or []) if getattr(p, "text", None)]
            if parts:
                text = " ".join(parts).strip()
                break
        if len(text) > max_chars:
            callback_context.state["prompt_blocked"] = True
            return LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[types.Part.from_text(text=f"Blocked: exceeds {max_chars} chars.")],
                )
            )
        key = text.lower()
        if key in normalized_cache:
            callback_context.state["local_cache_hits"] = (
                int(callback_context.state.get("local_cache_hits", 0)) + 1
            )
            return LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[types.Part.from_text(text=normalized_cache[key])],
                )
            )
        callback_context.state["local_cache_misses"] = (
            int(callback_context.state.get("local_cache_misses", 0)) + 1
        )
        return None

    return before_model_cb


async def _verify_solution(offline: bool, cfg: AdkLabConfig | None = None) -> None:
    cfg = cfg or AdkLabConfig.from_env(workshop_root=Path(__file__).resolve().parents[2])
    cfg.apply_warning_free_env()
    cb = build_local_cache_callback({"thelook sla": "Max 100 MB per query."}, max_chars=200)
    agent = LlmAgent(
        name="thelook_solution_cache_agent",
        model=cfg.gemini_model,
        instruction="ROLE:SOL_CACHE Answer concisely.",
        before_model_callback=cb,
    )
    if offline:
        patch_agent_models(
            agent,
            ScriptedLlm(script_data={"turns": [{"text": "[offline] Jeans ranked #2 in revenue."}]}),
        )
    else:
        bind_live_model_locations(agent, cfg)
    runner = InMemoryRunner(agent=agent, app_name="l04_3_solution")
    await runner.session_service.create_session(
        app_name="l04_3_solution", user_id="u1", session_id="s1"
    )
    for prompt in ("thelook sla", "What ranked #2?", "x" * 250):
        events = [
            ev
            async for ev in runner.run_async(
                user_id="u1",
                session_id="s1",
                new_message=types.Content(
                    role="user", parts=[types.Part.from_text(text=prompt)]
                ),
                run_config=RunConfig(max_llm_calls=4),
            )
        ]
        assert extract_final_text(events)
    sess = await runner.session_service.get_session(
        app_name="l04_3_solution", user_id="u1", session_id="s1"
    )
    assert sess is not None
    assert sess.state["local_cache_hits"] == 1
    assert sess.state["local_cache_misses"] == 1
    assert sess.state["prompt_blocked"] is True
    prefix = "[offline] " if offline else "[live] "
    print(f"{prefix}l04_3 solution checks passed (hits=1, misses=1, prompt_blocked=True).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l04_3 solution.")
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
