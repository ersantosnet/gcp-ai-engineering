# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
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
"""Unit tests for `adk_lab.pricing.json`, `adk_lab.usage`, and `adk_lab.events`."""

from __future__ import annotations

import warnings
from datetime import date, timedelta
from types import SimpleNamespace

from adk_lab.events import format_event_table, is_final_event
from adk_lab.usage import (
    check_pricing_staleness,
    compute_pt_burndown_tokens,
    estimate_agent_platform_cost,
    estimate_usage_cost,
    load_pricing,
)


def test_pricing_json_schema_citations_and_platform_rates() -> None:
    data = load_pricing()
    assert data["default_max_age_days"] == 90

    for model_name, entry in data["models"].items():
        assert entry["source_url"].startswith("https://"), f"{model_name} missing official URL"
        parsed = date.fromisoformat(entry["retrieved_date"])
        assert parsed.year >= 2026

    platform = data["agent_platform"]
    assert platform["compute_vcpu_hour_usd"] == 0.085
    assert platform["memory_gib_hour_usd"] == 0.009
    assert platform["storage_gib_month_usd"] == 0.30
    assert platform["source_url"].startswith("https://")
    assert date.fromisoformat(platform["retrieved_date"]).year >= 2026


def test_pricing_staleness_warning_threshold_90_vs_91_days() -> None:
    entry = {
        "retrieved_date": "2026-11-24",
        "source_url": "https://cloud.google.com/vertex-ai/generative-ai/pricing",
    }
    day_90 = date(2026, 11, 24) + timedelta(days=90)
    day_91 = date(2026, 11, 24) + timedelta(days=91)

    with warnings.catch_warnings(record=True) as caught_ok:
        warnings.simplefilter("always")
        msg_90 = check_pricing_staleness(entry, entry_name="gemini-3.8-flash", today=day_90)
    assert msg_90 is None
    assert caught_ok == []

    with warnings.catch_warnings(record=True) as caught_stale:
        warnings.simplefilter("always")
        msg_91 = check_pricing_staleness(entry, entry_name="gemini-3.8-flash", today=day_91)
    assert msg_91 is not None
    assert "91 days old" in msg_91
    assert len(caught_stale) == 1
    assert issubclass(caught_stale[0].category, UserWarning)


def test_usage_cost_flex_discount_and_pt_burndown_ratios() -> None:
    fresh_day = date(2026, 11, 25)
    std = estimate_usage_cost(
        "gemini-3.8-flash",
        prompt_tokens=1_000_000,
        candidate_tokens=1_000_000,
        cached_tokens=0,
        tier="standard",
        today=fresh_day,
    )
    flex = estimate_usage_cost(
        "gemini-3.8-flash",
        prompt_tokens=1_000_000,
        candidate_tokens=1_000_000,
        cached_tokens=0,
        tier="flex",
        today=fresh_day,
    )
    assert std.estimated_usd == 4.5
    assert flex.estimated_usd == 2.25
    assert std.stale_warnings == ()

    # Gemini 4 Argon does NOT support Flex PayGo discount
    argon_std = estimate_usage_cost(
        "gemini-4-argon",
        prompt_tokens=1_000_000,
        candidate_tokens=0,
        tier="standard",
        today=fresh_day,
    )
    argon_flex = estimate_usage_cost(
        "gemini-4-argon",
        prompt_tokens=1_000_000,
        candidate_tokens=0,
        tier="flex",
        today=fresh_day,
    )
    assert argon_std.estimated_usd == 4.0
    assert argon_flex.estimated_usd == 4.0

    # PT cached-token burndown: 10:1 (0.1) on Gemini 3.x, 20:1 (0.05) on Gemini 4
    assert (
        compute_pt_burndown_tokens(
            "gemini-3.8-flash",
            uncached_input_tokens=1000,
            cached_input_tokens=1000,
        )
        == 1100.0
    )
    assert (
        compute_pt_burndown_tokens(
            "gemini-4-argon",
            uncached_input_tokens=1000,
            cached_input_tokens=1000,
        )
        == 1050.0
    )

    plat = estimate_agent_platform_cost(
        vcpu_hours=1.0,
        memory_gib_hours=1.0,
        storage_gib_months=1.0,
        today=fresh_day,
    )
    assert plat["total_usd"] == 0.394


def test_events_calls_is_final_response_as_method_and_sanitizes_table() -> None:
    class _NonFinalEvent:
        author = "analyst"
        content = SimpleNamespace(parts=[SimpleNamespace(text="Working on acme-live-demo-01", thought=False)])

        def is_final_response(self) -> bool:
            return False

    class _FinalEvent:
        author = "analyst"
        content = SimpleNamespace(parts=[SimpleNamespace(text="Done for acme-live-demo-01", thought=False)])

        def is_final_response(self) -> bool:
            return True

    # Crucial regression check: reading method object without () would falsely evaluate True!
    assert is_final_event(_NonFinalEvent()) is False
    assert is_final_event(_FinalEvent()) is True

    table = format_event_table(
        [_NonFinalEvent(), _FinalEvent()],
        sanitize_project_id="acme-live-demo-01",
    )
    assert "acme-live-demo-01" not in table
    assert "acm***01" in table
    assert "| 1 | analyst | no |" in table
    assert "| 2 | analyst | yes |" in table

    # Regression check (R1 Finding 5): sanitize BEFORE truncation when secret straddles max_preview_chars
    tok_prefix = "ya" + "29."
    straddling_event = SimpleNamespace(
        author="analyst",
        content=SimpleNamespace(
            parts=[
                SimpleNamespace(
                    text=("x" * 60) + tok_prefix + "a0AfH6SMBxVerySecretTokenValue123456",
                    thought=False,
                )
            ]
        ),
        is_final_response=lambda: True,
    )
    straddling_table = format_event_table([straddling_event], max_preview_chars=72)
    assert tok_prefix not in straddling_table
    assert "[REDACTED" in straddling_table
