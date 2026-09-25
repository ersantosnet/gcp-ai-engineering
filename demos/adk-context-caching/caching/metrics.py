"""Token Telemetry & 90% Context Cache Cost Discount Calculator."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

# Gemini 2.5 Flash Published Pricing (USD per 1,000,000 input tokens)
GEMINI_2_5_FLASH_INPUT_USD_PER_1M: float = 0.150
# 90% Discount on Cached Input Tokens ($0.015 per 1,000,000 cached tokens)
GEMINI_2_5_FLASH_CACHED_USD_PER_1M: float = 0.015
CACHED_TOKEN_DISCOUNT_PCT: float = 90.0

CANONICAL_ANSWERS: dict[str, str] = {
    "Q1": (
        "[Section 1.1 | ATLAS-ARCH-001] Tier-0 Mission-Critical Workloads deploy "
        "active-active across us-central1 (Primary) and us-east4 (Secondary) with "
        "witness replication in europe-west1, enforcing RTO=45s and RPO=0s for Spanner "
        "(nam11) and RPO=5s for BigQuery replication."
    ),
    "Q2": (
        "[Section 4.2 | ATLAS-FIN-CACHE-104] Explicit Context Caching defaults to a "
        "60-minute TTL (3600s) with a 90% discount on cached input tokens for Gemini 2.5+ "
        "($0.015/1M vs $0.150/1M on gemini-2.5-flash), breaking even at 8 requests per hour (7.41 exact)."
    ),
    "Q3": (
        "[Section 2.1 | ATLAS-SEC-002] Primary symmetric CMEK keys (KMS-KEY-ATLAS-DATA-V4) "
        "rotate every 30 days (2,592,000 seconds), while emergency break-glass rotation "
        "(ERR-KMS-409-COMPROMISE) must complete within 180 seconds across all regional key rings."
    ),
}


@dataclass
class CacheTurnMetrics:
    """Telemetry captured from a single ADK LlmAgent invocation."""

    mode: str
    session_id: str
    turn_number: int
    query_id: str
    question: str
    answer_preview: str
    model: str
    prompt_tokens: int
    cached_tokens: int
    uncached_prompt_tokens: int
    output_tokens: int
    cache_hit_ratio_pct: float
    standard_input_cost_usd_per_1k_calls: float
    actual_input_cost_usd_per_1k_calls: float
    cost_savings_pct: float
    latency_ms: float
    cache_name: str | None = None
    cache_invocations_used: int | None = None
    cache_ttl_seconds: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def calculate_cost_breakdown(
    prompt_tokens: int,
    cached_tokens: int,
    input_price_per_1m: float = GEMINI_2_5_FLASH_INPUT_USD_PER_1M,
    cached_price_per_1m: float = GEMINI_2_5_FLASH_CACHED_USD_PER_1M,
) -> dict[str, float]:
    """Calculates standard vs. 90%-discounted cached input cost (scaled to 1,000 calls)."""
    safe_prompt = max(0, int(prompt_tokens))
    safe_cached = max(0, min(int(cached_tokens), safe_prompt))
    uncached = max(0, safe_prompt - safe_cached)

    cache_hit_ratio_pct = (
        round((safe_cached / safe_prompt) * 100.0, 1) if safe_prompt > 0 else 0.0
    )

    # Cost per 1,000 identical API calls makes micro-dollar token amounts easy to read
    standard_cost_1k = (safe_prompt * 1000 / 1_000_000) * input_price_per_1m
    actual_cost_1k = (
        (uncached * 1000 / 1_000_000) * input_price_per_1m
        + (safe_cached * 1000 / 1_000_000) * cached_price_per_1m
    )
    savings_pct = (
        round(((standard_cost_1k - actual_cost_1k) / standard_cost_1k) * 100.0, 1)
        if standard_cost_1k > 0
        else 0.0
    )

    return {
        "uncached_prompt_tokens": uncached,
        "cache_hit_ratio_pct": cache_hit_ratio_pct,
        "standard_input_cost_usd_per_1k_calls": round(standard_cost_1k, 4),
        "actual_input_cost_usd_per_1k_calls": round(actual_cost_1k, 4),
        "cost_savings_pct": savings_pct,
    }
