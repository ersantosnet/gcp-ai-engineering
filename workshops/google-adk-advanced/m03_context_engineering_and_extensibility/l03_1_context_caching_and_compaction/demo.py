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
"""6-stage demo runner for Lesson l03_1: Context Caching & Sliding-Window Events Compaction."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.usage import estimate_usage_cost
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import THELOOK_GOVERNANCE_HANDBOOK, app
else:
    from agent import THELOOK_GOVERNANCE_HANDBOOK, app

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l03_1_context_caching_and_compaction"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Apply warning-free env and return the caching + compaction ADK App."""
    cfg.apply_warning_free_env()
    return app


async def run_caching_and_compaction_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run 3 sequential TheLook turns, verify real compaction events, and inspect cached tokens."""
    runner = InMemoryRunner(app=target)
    await runner.session_service.create_session(
        app_name=target.name, user_id="analyst_01", session_id="ctx_s1"
    )
    effective_run_config = run_config.model_copy(
        update={"max_llm_calls": max(int(run_config.max_llm_calls or 0), 20)}
    )
    all_events: list[Any] = []
    cached_per_turn: list[int] = []
    prompt_per_turn: list[int] = []

    for idx, prompt in enumerate(prompts, start=1):
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        turn_cached = 0
        turn_prompt = 0
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id="ctx_s1",
            new_message=msg,
            run_config=effective_run_config,
        ):
            all_events.append(ev)
            usage = getattr(ev, "usage_metadata", None)
            if usage is not None:
                turn_cached += int(getattr(usage, "cached_content_token_count", 0) or 0)
                turn_prompt += int(getattr(usage, "prompt_token_count", 0) or 0)
        cached_per_turn.append(turn_cached)
        prompt_per_turn.append(turn_prompt)
        label = "[offline]" if offline else "[live]"
        print(f"{label} Turn {idx}: prompt_tokens={turn_prompt} | cached_tokens={turn_cached}")

    session = await runner.session_service.get_session(
        app_name=target.name, user_id="analyst_01", session_id="ctx_s1"
    )
    sess_events = list(getattr(session, "events", None) or [])
    compaction_events = [
        ev
        for ev in sess_events
        if getattr(getattr(ev, "actions", None), "compaction", None) is not None
    ]
    assert len(compaction_events) >= 1, (
        f"Expected >= 1 EventsCompactionConfig compaction event after 3 turns; got {len(compaction_events)}."
    )

    if offline:
        assert all(c == 0 for c in cached_per_turn), (
            f"Offline ScriptedLlm must report 0 cached tokens (zero fabrication); got {cached_per_turn}"
        )
        print(
            "[offline] Context cache hit measurement requires live Vertex AI; "
            "offline reports 0 cached tokens (zero fabrication)."
        )
        print(f"[offline] Verified real EventsCompactionConfig compaction events={len(compaction_events)}.")
    else:
        total_prompt = sum(prompt_per_turn)
        total_cached = sum(cached_per_turn)
        uncached_rep = estimate_usage_cost(
            cfg.gemini_model, prompt_tokens=total_prompt, candidate_tokens=200, cached_tokens=0
        )
        cached_rep = estimate_usage_cost(
            cfg.gemini_model,
            prompt_tokens=total_prompt,
            candidate_tokens=200,
            cached_tokens=total_cached,
        )
        print(
            f"[live] Measured cached_tokens={total_cached}/{total_prompt} across {len(prompts)} turns | "
            f"compaction_events={len(compaction_events)} | "
            f"est_usd_cached=${cached_rep.estimated_usd:.6f} vs uncached=${uncached_rep.estimated_usd:.6f}"
        )

    final_events = [ev for ev in all_events if ev.is_final_response()]
    assert final_events, "Expected final text response events."
    return {
        "events": all_events,
        "state": dict(getattr(session, "state", None) or {}),
        "extra": {
            "compaction_events": len(compaction_events),
            "cached_per_turn": cached_per_turn,
        },
    }


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate why dynamic timestamps in system prefixes invalidate Vertex AI context caches."""
    approx_handbook_tokens = len(THELOOK_GOVERNANCE_HANDBOOK.split()) * 4 // 3
    min_tokens = int(app.context_cache_config.min_tokens if app.context_cache_config else 4_096)
    prefix_turn1 = f"Timestamp: 2026-11-25T01:00:01Z\n{THELOOK_GOVERNANCE_HANDBOOK[:120]}"
    prefix_turn2 = f"Timestamp: 2026-11-25T01:00:09Z\n{THELOOK_GOVERNANCE_HANDBOOK[:120]}"
    prefixes_identical = prefix_turn1 == prefix_turn2
    assert not prefixes_identical
    assert approx_handbook_tokens >= min_tokens, (
        f"Expected handbook (~{approx_handbook_tokens} tokens) >= min_tokens={min_tokens}."
    )
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified cache prefix stability & min_tokens floor:\n"
        f"  1. Dynamic timestamp prefix match across turns: {prefixes_identical} (0% cache reuse -> full input billing).\n"
        f"  2. Static handbook estimate (~{approx_handbook_tokens:,} tokens) exceeds `min_tokens={min_tokens}`.\n"
        "  Fix: keep static handbooks/schemas byte-identical at the start of system_instruction and pass\n"
        "  dynamic timestamps or request IDs in the user turn or session state."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Summarize Policy Rule TL-001 on completed revenue filtering and Outerwear & Coats margin target.",
            "What return SLA window and Jeans margin benchmark does the TheLook Handbook mandate?",
            "How does Policy Rule TL-200 require handling customer PII before analyst escalation?",
        ],
        runner_fn=run_caching_and_compaction_demo,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
