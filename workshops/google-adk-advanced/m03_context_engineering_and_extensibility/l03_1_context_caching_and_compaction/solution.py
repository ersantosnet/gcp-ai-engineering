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
"""Reference solution for Lesson l03_1: Context Cache Savings & PT Burndown Estimator."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.offline import (
    ScriptedLlm,
    is_offline_mode,
    offline_mode_context,
    patch_agent_models,
)
from adk_lab.usage import compute_pt_burndown_tokens, estimate_usage_cost
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import app
else:
    from agent import app


def estimate_context_cache_savings(
    prompt_tokens: int,
    cached_tokens: int,
    turns: int,
    model: str = "gemini-3.8-flash",
) -> dict[str, Any]:
    """Compute multi-turn PayGo USD savings and model-specific PT burndown tokens."""
    if turns < 1:
        raise ValueError("turns must be >= 1")
    uncached_turn = estimate_usage_cost(
        model, prompt_tokens=prompt_tokens, candidate_tokens=200, cached_tokens=0
    )
    cached_hit_turn = estimate_usage_cost(
        model, prompt_tokens=prompt_tokens, candidate_tokens=200, cached_tokens=cached_tokens
    )
    uncached_usd = round(uncached_turn.estimated_usd * turns, 8)
    cached_usd = round(
        uncached_turn.estimated_usd + cached_hit_turn.estimated_usd * max(0, turns - 1), 8
    )
    savings_pct = round(((1.0 - (cached_usd / uncached_usd)) * 100.0) if uncached_usd > 0 else 0.0, 2)
    pt_hit_tokens = compute_pt_burndown_tokens(
        model,
        uncached_input_tokens=max(0, prompt_tokens - cached_tokens),
        cached_input_tokens=cached_tokens,
        output_tokens=0,
    )
    return {
        "model": model,
        "uncached_usd": uncached_usd,
        "cached_usd": cached_usd,
        "savings_pct": savings_pct,
        "pt_effective_input_tokens_per_hit": pt_hit_tokens,
    }


async def run_checks() -> None:
    """Assert 90% PayGo discount, 10:1 vs 20:1 PT burndown, zero offline cache fabrication, and compaction."""
    cfg = AdkLabConfig.from_env()
    cfg.apply_warning_free_env()

    flash_est = estimate_context_cache_savings(10_000, 8_000, turns=10, model="gemini-3.8-flash")
    argon_est = estimate_context_cache_savings(10_000, 8_000, turns=10, model="gemini-4-argon")
    assert flash_est["savings_pct"] > 50.0, f"Expected >50% savings, got {flash_est}"
    assert flash_est["pt_effective_input_tokens_per_hit"] == 2800.0  # 2000 + 8000 * 0.1
    assert argon_est["pt_effective_input_tokens_per_hit"] == 2400.0  # 2000 + 8000 * 0.05

    patch_agent_models(
        app,
        ScriptedLlm(
            script_data={
                "turns": [
                    {"text": "[offline] TheLook Turn 1 policy confirmed."},
                    {"text": "[offline] TheLook Turn 2 SLA confirmed."},
                    {"text": "[offline] TheLook Turn 3 PII rule confirmed."},
                    {"text": "[offline] Compacted summary of TheLook Turns 1-3."},
                ]
            }
        ),
    )
    runner = InMemoryRunner(app=app)
    await runner.session_service.create_session(app_name=app.name, user_id="u1", session_id="s1")
    for idx in range(1, 4):
        async for ev in runner.run_async(
            user_id="u1",
            session_id="s1",
            new_message=types.Content(
                role="user", parts=[types.Part.from_text(text=f"Check TheLook policy {idx}.")]
            ),
            run_config=RunConfig(max_llm_calls=12),
        ):
            usage = getattr(ev, "usage_metadata", None)
            if usage is not None:
                assert int(getattr(usage, "cached_content_token_count", 0) or 0) == 0

    sess = await runner.session_service.get_session(app_name=app.name, user_id="u1", session_id="s1")
    compactions = [
        ev
        for ev in (getattr(sess, "events", None) or [])
        if getattr(getattr(ev, "actions", None), "compaction", None) is not None
    ]
    assert len(compactions) >= 1, "Expected compaction event after 3 turns."
    print(
        "[offline] l03_1 solution checks passed "
        f"(Flash PT={flash_est['pt_effective_input_tokens_per_hit']:.0f}, "
        f"Argon PT={argon_est['pt_effective_input_tokens_per_hit']:.0f}, "
        f"compaction_events={len(compactions)})."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l03_1 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        asyncio.run(run_checks())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
