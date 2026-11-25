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
"""6-stage demo runner for Lesson l03_5: Consumption Tiers & Model Routing (`trafficType`)."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.usage import estimate_usage_cost, load_pricing
from google.adk.agents import RunConfig
from google.adk.agents.run_config import ServiceTier, StreamingMode
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import ValidationError

if __package__:
    from .agent import TIER_HEADERS, root_agent
else:
    from agent import TIER_HEADERS, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l03_5_consumption_tiers_and_model_routing"

EXPECTED_TRAFFIC_TYPE: dict[str, str] = {
    "standard": types.TrafficType.ON_DEMAND.value,
    "flex": types.TrafficType.ON_DEMAND_FLEX.value,
    "priority": types.TrafficType.ON_DEMAND_PRIORITY.value,
}


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Apply warning-free env and return the PayGo tier-routing analyst agent."""
    cfg.apply_warning_free_env()
    return root_agent


def _check_flex_eligibility(model: str, location: str) -> None:
    """Enforce Vertex AI Flex PayGo rules: strictly `global` endpoint + `flex_supported=True`."""
    pricing = load_pricing()
    entry = pricing.get("models", {}).get(model, {})
    if not bool(entry.get("flex_supported", False)):
        raise ValueError(
            f"Flex PayGo is NOT supported for model `{model}` (`flex_supported=False` in pricing.json)."
        )
    if location.strip().lower() != "global":
        raise ValueError(
            f"Flex PayGo strictly requires the `global` endpoint; regional `{location}` is unsupported."
        )


async def run_consumption_tiers_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run Standard, Flex (global), and Priority workloads, inspecting headers & trafficType."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    effective_run_config = run_config.model_copy(
        update={"max_llm_calls": max(int(run_config.max_llm_calls or 0), 20)}
    )
    tiers = ("standard", "flex", "priority")
    workloads = list(zip(tiers, prompts, strict=False))
    all_events: list[Any] = []
    last_state: dict[str, Any] = {}
    observed_tiers: dict[str, dict[str, Any]] = {}

    # Contrast RunConfig(service_tier=...) [interactions API only] vs http_options [generate_content]
    interactions_cfg = RunConfig(service_tier=ServiceTier.FLEX)
    assert interactions_cfg.service_tier == ServiceTier.FLEX

    for tier, prompt in workloads:
        if tier == "flex":
            _check_flex_eligibility(cfg.gemini_model, cfg.model_location(cfg.gemini_model))
        sid = f"paygo_{tier}"
        await runner.session_service.create_session(
            app_name=LESSON_NAME,
            user_id="analyst_01",
            session_id=sid,
            state={"paygo_tier": tier},
        )
        tier_run_cfg = effective_run_config.model_copy(
            update={"http_options": types.HttpOptions(headers=dict(TIER_HEADERS[tier]))}
        )
        tier_events: list[Any] = []
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id=sid,
            new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompt)]),
            run_config=tier_run_cfg,
        ):
            tier_events.append(ev)
            all_events.append(ev)

        sess = await runner.session_service.get_session(
            app_name=LESSON_NAME, user_id="analyst_01", session_id=sid
        )
        last_state = dict(getattr(sess, "state", None) or {})
        applied = dict(last_state.get("applied_headers") or {})
        for h_key, h_val in TIER_HEADERS[tier].items():
            assert applied.get(h_key) == h_val, (
                f"Expected header {h_key}={h_val!r} for tier={tier!r}, got {applied!r}"
            )

        live_traffic_types = [
            str(getattr(getattr(ev, "usage_metadata", None), "traffic_type", "") or "")
            for ev in tier_events
            if getattr(getattr(ev, "usage_metadata", None), "traffic_type", None) is not None
        ]
        if offline:
            print(
                f"[offline] tier={tier:<8} | headers={applied} "
                f"| expected_live_trafficType={EXPECTED_TRAFFIC_TYPE[tier]}"
            )
            observed_tiers[tier] = {"headers": applied, "traffic_type": "offline"}
        else:
            observed_tt = live_traffic_types[-1] if live_traffic_types else "UNSPECIFIED"
            downgraded = observed_tt != EXPECTED_TRAFFIC_TYPE[tier]
            note = " (downgraded/fallback)" if downgraded else " (exact match)"
            print(
                f"[live] tier={tier:<8} | location={cfg.model_location(cfg.gemini_model)} "
                f"| headers={applied} | observed_trafficType={observed_tt}{note}"
            )
            observed_tiers[tier] = {"headers": applied, "traffic_type": observed_tt}

    std_cost = estimate_usage_cost(
        cfg.gemini_model, prompt_tokens=1_000_000, candidate_tokens=200_000, tier="standard"
    )
    flex_cost = estimate_usage_cost(
        cfg.gemini_model, prompt_tokens=1_000_000, candidate_tokens=200_000, tier="flex"
    )
    prefix = "[offline] " if offline else "[live] "
    print(
        f"{prefix}1M in / 200K out benchmark ({cfg.gemini_model}): "
        f"standard=${std_cost.estimated_usd:.4f} vs flex=${flex_cost.estimated_usd:.4f} (50% discount)"
    )

    final_events = [ev for ev in all_events if ev.is_final_response()]
    assert len(final_events) >= 3, f"Expected >= 3 final responses across tiers, got {len(final_events)}"
    return {
        "events": all_events,
        "state": last_state,
        "extra": {"observed_tiers": observed_tiers},
    }


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Validate 3 invalid PayGo / RunConfig combinations: Flex on Argon, regional Flex, Deferred+SSE."""
    argon_err = ""
    try:
        _check_flex_eligibility("gemini-4-argon", "global")
    except ValueError as exc:
        argon_err = str(exc)
    assert "gemini-4-argon" in argon_err

    regional_err = ""
    try:
        _check_flex_eligibility("gemini-3.8-flash", "us-central1")
    except ValueError as exc:
        regional_err = str(exc)
    assert "global" in regional_err.lower()

    sse_err = ""
    try:
        RunConfig(service_tier=ServiceTier.DEFERRED, streaming_mode=StreamingMode.SSE)
    except ValidationError as exc:
        sse_err = f"{type(exc).__name__}: {exc.errors()[0]['msg']}"
    assert sse_err, "Expected ValidationError for ServiceTier.DEFERRED + StreamingMode.SSE."

    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified Vertex AI PayGo & RunConfig guardrails:\n"
        f"  1. Flex on `gemini-4-argon` rejected -> {argon_err}\n"
        f"  2. Flex on regional `us-central1` rejected -> {regional_err}\n"
        f"  3. `RunConfig(service_tier='deferred', streaming_mode=SSE)` raised -> {sse_err}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Standard PayGo: Summarize today's TheLook Outerwear & Coats sales volume.",
            "Flex PayGo (nightly batch): Summarize Q1-Q4 TheLook return trends at 50% batch discount.",
            "Priority PayGo (executive Q&A): Give an instant gross margin flash check for TheLook Jeans.",
        ],
        runner_fn=run_consumption_tiers_demo,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
