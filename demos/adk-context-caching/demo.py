"""Google ADK Context Caching CLI Benchmark (`demo.py`).

Demonstrates and compares:
1. Pattern 1 — Implicit Caching (`Enabled by default` | 90% discount on cached tokens):
   Places the ~7,450-token synthetic Enterprise Reference Manual at the start of
   the prompt and runs consecutive queries without manual cache management.
2. Pattern 2A — Explicit Caching via ADK `App(..., context_cache_config=ContextCacheConfig(ttl_seconds=3600))`:
   Demonstrates Turn 1 prefix fingerprinting and Turn 2–3 automatic `CachedContent`
   creation and reuse (`TTL=3600s` / 60 min default).
3. Pattern 2B — Cross-Session API-Managed Explicit Cache (`client.caches.create` / `update` / `delete`):
   Creates a `CachedContent` resource once (`TTL=3600s`), reuses it immediately on
   **Turn 1 across multiple independent ADK sessions** via `before_model_callback`,
   updates the TTL (`7200s`), and deletes the cache on cleanup.
"""

from __future__ import annotations

import asyncio
import logging
import warnings

from dotenv import load_dotenv

logging.getLogger("google_adk").setLevel(logging.CRITICAL)
logging.getLogger("google_genai").setLevel(logging.CRITICAL)

from caching import (
    CacheTurnMetrics,
    run_adk_app_context_cache_demo,
    run_cross_session_explicit_cache_demo,
    run_implicit_cache_demo,
)
from data.synthetic_knowledge_base import (
    BENCHMARK_QUERIES,
    build_full_static_prefix,
    estimate_token_count,
)

warnings.filterwarnings("ignore", message=".*EXPERIMENTAL.*")
load_dotenv()


def _print_banner() -> None:
    prefix_text = build_full_static_prefix()
    est_tokens = estimate_token_count(prefix_text)
    print("=" * 108)
    print(
        "⚡ GOOGLE ADK CONTEXT CACHING BENCHMARK — IMPLICIT (90% DISCOUNT) vs. EXPLICIT (60-MIN DEFAULT TTL)"
    )
    print("=" * 108)
    print(
        f"• Synthetic Enterprise Corpus : {len(prefix_text):,} chars (~{est_tokens:,} tokens | >2,048-token Gemini 2.5 floor)"
    )
    print(
        "• Pricing Reference (Flash)   : Standard Input = $0.150 / 1M tokens | Cached Input = $0.015 / 1M tokens (90% OFF)"
    )
    print("-" * 108)


def _print_metrics_table(title: str, rows: list[CacheTurnMetrics]) -> None:
    print(f"\n📊 {title}")
    print("-" * 108)
    header = (
        f"{'Turn/Session':<22} | {'Prompt Tok':>10} | {'Cached Tok':>10} | "
        f"{'Hit %':>6} | {'Std $/1k':>9} | {'Cached $/1k':>11} | {'Saved %':>7} | {'Latency':>8}"
    )
    print(header)
    print("-" * 108)
    for r in rows:
        label = f"Turn {r.turn_number} ({r.query_id})"
        print(
            f"{label:<22} | {r.prompt_tokens:>10,} | {r.cached_tokens:>10,} | "
            f"{r.cache_hit_ratio_pct:>5.1f}% | ${r.standard_input_cost_usd_per_1k_calls:>8.4f} | "
            f"${r.actual_input_cost_usd_per_1k_calls:>10.4f} | {r.cost_savings_pct:>6.1f}% | "
            f"{r.latency_ms:>6.0f}ms"
        )
        cache_tag = (
            r.cache_name.split("/")[-1]
            if r.cache_name and "/" in r.cache_name
            else r.cache_name
        )
        print(
            f"   ↳ Cache Resource: {cache_tag} (invocations_used={r.cache_invocations_used}, TTL={r.cache_ttl_seconds}s)"
        )
        print(f"   ↳ Answer Preview: {r.answer_preview[:135]}...")
    print("-" * 108)


async def main() -> None:
    _print_banner()

    # 1. Implicit Caching Demo
    print(
        "\n[1/3] Running Pattern 1: Implicit Caching (Enabled by Default, Prefix @ Start of Prompt)..."
    )
    implicit_rows = await run_implicit_cache_demo(queries=BENCHMARK_QUERIES[:2])
    _print_metrics_table(
        "PATTERN 1: IMPLICIT CACHING (Automatic In-Memory Prefix Matching, 90% Discount on Cached Tokens)",
        implicit_rows,
    )

    # 2. Explicit Caching via ADK App ContextCacheConfig
    print(
        "\n[2/3] Running Pattern 2A: Explicit Caching via ADK App `ContextCacheConfig(ttl_seconds=3600)`..."
    )
    adk_explicit_rows = await run_adk_app_context_cache_demo(
        queries=BENCHMARK_QUERIES[:3],
        ttl_seconds=3600,
    )
    _print_metrics_table(
        "PATTERN 2A: ADK NATIVE `ContextCacheConfig` (Turn 1 Fingerprints -> Turn 2+ Creates & Reuses 60-Min Cache)",
        adk_explicit_rows,
    )

    # 3. Cross-Session Explicit Caching via Gemini API (create / update / delete)
    print(
        "\n[3/3] Running Pattern 2B: Cross-Session API-Managed Explicit Cache (`client.caches.create/update/delete`)..."
    )
    lifecycle = await run_cross_session_explicit_cache_demo(
        queries=BENCHMARK_QUERIES[:2],
        initial_ttl_seconds=3600,
        updated_ttl_seconds=7200,
    )
    _print_metrics_table(
        "PATTERN 2B: CROSS-SESSION EXPLICIT CACHE (90% Cache Hit on Turn 1 Across Independent User Sessions)",
        lifecycle["turns"],
    )

    print("\n🛠️  EXPLICIT CACHE LIFECYCLE AUDIT (API-Managed Cache):")
    print(f"   • Created Resource Name : {lifecycle['cache_name']}")
    print(f"   • Cached Token Count    : {lifecycle['cached_resource_tokens']:,} tokens")
    print(f"   • Initial Default TTL   : {lifecycle['initial_ttl_seconds']}s (60 minutes)")
    print(
        f"   • Updated TTL (`update`): {lifecycle['updated_ttl_seconds']}s (120 minutes) | Success={lifecycle['ttl_updated']}"
    )
    print(
        f"   • Cleanup (`delete`)    : Deleted={lifecycle['deleted']} (Zero ongoing token-hour storage charges)"
    )
    print("=" * 108)


if __name__ == "__main__":
    asyncio.run(main())
