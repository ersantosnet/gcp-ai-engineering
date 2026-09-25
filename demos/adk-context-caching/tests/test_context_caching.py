"""Automated Unit & Integration Test Suite for Google ADK Context Caching Demo."""

from __future__ import annotations

import os
import pytest

from adk_cache_agent.agent import app, root_agent
from caching.explicit_cache_runner import (
    run_adk_app_context_cache_demo,
    run_cross_session_explicit_cache_demo,
)
from caching.metrics import (
    GEMINI_2_5_FLASH_CACHED_USD_PER_1M,
    GEMINI_2_5_FLASH_INPUT_USD_PER_1M,
    calculate_cost_breakdown,
)
from data.synthetic_knowledge_base import (
    BENCHMARK_QUERIES,
    build_full_static_prefix,
    estimate_token_count,
)


def test_synthetic_corpus_exceeds_gemini_cache_floors() -> None:
    """Verifies the synthetic reference manual safely exceeds 2,048 and 4,096 token floors."""
    prefix = build_full_static_prefix()
    estimated_tokens = estimate_token_count(prefix)
    assert len(prefix) >= 18000
    assert "{" not in prefix and "}" not in prefix
    assert estimated_tokens >= 4200, (
        f"Expected >= 4,200 tokens to exceed Gemini 2.5 (2,048) and Gemini 3 (4,096) floors, "
        f"got {estimated_tokens}"
    )
    assert len(BENCHMARK_QUERIES) == 3


def test_ninety_percent_discount_cost_calculation() -> None:
    """Verifies the 90% token discount math on cached tokens ($0.15/1M -> $0.015/1M)."""
    assert GEMINI_2_5_FLASH_CACHED_USD_PER_1M == pytest.approx(
        GEMINI_2_5_FLASH_INPUT_USD_PER_1M * 0.10
    )

    # If 100% of 5,000 prompt tokens are served from cache, cost savings must be 90.0%
    full_hit = calculate_cost_breakdown(prompt_tokens=5000, cached_tokens=5000)
    assert full_hit["cache_hit_ratio_pct"] == 100.0
    assert full_hit["cost_savings_pct"] == 90.0
    assert full_hit["uncached_prompt_tokens"] == 0

    # If 0 tokens are cached, cost savings must be 0.0%
    no_hit = calculate_cost_breakdown(prompt_tokens=5000, cached_tokens=0)
    assert no_hit["cache_hit_ratio_pct"] == 0.0
    assert no_hit["cost_savings_pct"] == 0.0
    assert no_hit["uncached_prompt_tokens"] == 5000


def test_adk_app_context_cache_config_initialization() -> None:
    """Verifies ADK App and ContextCacheConfig (60-minute default TTL) wiring."""
    assert app.name == "adk_cache_agent"
    assert app.root_agent == root_agent
    assert app.context_cache_config is not None
    assert app.context_cache_config.ttl_seconds == 3600  # 60 minutes default TTL
    assert app.context_cache_config.min_tokens == 2048
    assert app.context_cache_config.cache_intervals == 10
    assert app.context_cache_config.ttl_string == "3600s"


@pytest.mark.asyncio
async def test_live_cross_session_explicit_cache_lifecycle() -> None:
    """Integration test: create, reuse across sessions (Turn 1 hit), update TTL, and delete."""
    if not os.getenv("GOOGLE_CLOUD_PROJECT") and not os.getenv("GEMINI_API_KEY"):
        pytest.skip("Skipping live Vertex AI integration test: no GCP project configured")

    try:
        lifecycle = await run_cross_session_explicit_cache_demo(
            queries=BENCHMARK_QUERIES[:2],
            initial_ttl_seconds=3600,
            updated_ttl_seconds=7200,
        )
    except Exception as exc:
        if "Reauthentication is needed" in str(exc) or "DefaultCredentialsError" in str(exc):
            pytest.skip(f"ADC reauthentication needed for live Vertex AI call: {exc}")
        raise

    assert "cachedContents/" in lifecycle["cache_name"]
    assert lifecycle["cached_resource_tokens"] >= 2048
    assert lifecycle["ttl_updated"] is True
    assert lifecycle["deleted"] is True

    turns = lifecycle["turns"]
    assert len(turns) == 2
    for turn in turns:
        assert turn.cached_tokens >= 2048
        assert turn.cache_hit_ratio_pct > 80.0
        assert turn.cost_savings_pct > 70.0


@pytest.mark.asyncio
async def test_live_adk_app_context_cache_config_multi_turn() -> None:
    """Integration test: ADK App ContextCacheConfig fingerprints Turn 1 and caches Turn 2."""
    if not os.getenv("GOOGLE_CLOUD_PROJECT") and not os.getenv("GEMINI_API_KEY"):
        pytest.skip("Skipping live Vertex AI integration test: no GCP project configured")

    try:
        rows = await run_adk_app_context_cache_demo(
            queries=BENCHMARK_QUERIES[:2],
            ttl_seconds=3600,
        )
    except Exception as exc:
        if "Reauthentication is needed" in str(exc) or "DefaultCredentialsError" in str(exc):
            pytest.skip(f"ADC reauthentication needed for live Vertex AI call: {exc}")
        raise

    assert len(rows) == 2
    assert rows[0].turn_number == 1
    assert rows[1].turn_number == 2
    assert "cachedContents/" in (rows[1].cache_name or "")
    assert rows[1].cached_tokens >= 2048
    assert rows[1].cost_savings_pct > 70.0
