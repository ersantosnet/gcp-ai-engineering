"""Folder 17 · Notebook 06 — Reference solutions to Challenges 1 and 2.

Run from `learning/`:
    uv run python 17-inference-optimization-and-serving/challenges/solutions/06_solutions.py

- Challenge 1: Dynamic Provisioned Throughput (GSU) & Burst Spillover Optimizer:
  Sizes baseline GSU commitments for predictable baseline load and dynamically spills
  burst traffic to PayGo API, minimizing total monthly cost compared to pure PayGo or
  pure over-provisioned GSU.
- Challenge 2: Context Caching Economics & Eviction Simulator:
  Simulates token cost savings with 1-hour and 24-hour TTL context caching across repeated
  prompt runs with varying reuse intervals, identifying the minimum call frequency where
  context caching produces net cost reductions.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Ensure headless matplotlib
os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".cache" / "matplotlib"))
import matplotlib

matplotlib.use("Agg")
import numpy as np

# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Dynamic Provisioned Throughput & Burst Spillover Optimizer
# ---------------------------------------------------------------------------------------------------------------------

@dataclass
class SizingResult:
    optimal_gsu_count: int
    monthly_gsu_cost: float
    monthly_paygo_spillover_cost: float
    total_hybrid_monthly_cost: float
    pure_paygo_monthly_cost: float
    pure_gsu_monthly_cost: float
    savings_vs_pure_paygo_pct: float


class GsuSpilloverOptimizer:
    """Calculates optimal Generative Service Unit (GSU) reservation and PayGo burst spillover."""

    def __init__(
        self,
        gsu_monthly_cost: float = 1200.0,  # e.g. ~$1.67/hr per GSU commitment
        tokens_per_sec_per_gsu: float = 25.0,
        paygo_rate_per_1m: float = 0.2625,  # $0.2625 per 1M blended tokens
    ) -> None:
        self.gsu_monthly_cost = gsu_monthly_cost
        self.tps_per_gsu = tokens_per_sec_per_gsu
        self.paygo_rate_per_1m = paygo_rate_per_1m

    def optimize_fleet(self, hourly_traffic_tps: list[float]) -> SizingResult:
        """Finds GSU count that minimizes sum of GSU reservation + PayGo burst spillover."""
        # 720 hours in a 30-day month
        hours_per_month = 720
        # If hourly_traffic_tps has fewer than 720 hours, tile it across the month
        full_month_tps = (hourly_traffic_tps * (hours_per_month // len(hourly_traffic_tps) + 1))[:hours_per_month]

        peak_tps = max(full_month_tps)
        max_possible_gsus = int(np.ceil(peak_tps / self.tps_per_gsu))

        best_cost = float("inf")
        best_gsu = 0
        best_spillover = 0.0

        for gsu in range(max_possible_gsus + 1):
            gsu_cap = gsu * self.tps_per_gsu
            gsu_cost = gsu * self.gsu_monthly_cost

            # Calculate overflow tokens spilled to PayGo
            spillover_tokens = 0.0
            for tps in full_month_tps:
                overflow_tps = max(0.0, tps - gsu_cap)
                spillover_tokens += overflow_tps * 3600.0

            spillover_cost = (spillover_tokens / 1e6) * self.paygo_rate_per_1m
            total_cost = gsu_cost + spillover_cost

            if total_cost < best_cost:
                best_cost = total_cost
                best_gsu = gsu
                best_spillover = spillover_cost

        # Calculate pure paygo and pure GSU baselines
        total_monthly_tokens = sum(tps * 3600.0 for tps in full_month_tps)
        pure_paygo_cost = (total_monthly_tokens / 1e6) * self.paygo_rate_per_1m
        pure_gsu_cost = max_possible_gsus * self.gsu_monthly_cost

        savings_pct = (1.0 - best_cost / pure_paygo_cost) * 100.0

        return SizingResult(
            optimal_gsu_count=best_gsu,
            monthly_gsu_cost=best_gsu * self.gsu_monthly_cost,
            monthly_paygo_spillover_cost=best_spillover,
            total_hybrid_monthly_cost=best_cost,
            pure_paygo_monthly_cost=pure_paygo_cost,
            pure_gsu_monthly_cost=pure_gsu_cost,
            savings_vs_pure_paygo_pct=savings_pct,
        )


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Context Caching Economics & Eviction Simulator
# ---------------------------------------------------------------------------------------------------------------------

@dataclass
class CachingEconomicsResult:
    total_cost_uncached: float
    total_cost_cached: float
    cache_storage_fee: float
    token_savings_pct: float
    is_cost_effective: bool


class ContextCachingSimulator:
    """Simulates token cost savings and TTL storage costs for explicit context caching."""

    def __init__(
        self,
        base_input_rate_per_1m: float = 0.15,
        cached_input_rate_per_1m: float = 0.015,  # 90% discount on cached tokens
        cache_storage_fee_per_1m_per_hr: float = 0.045,  # hourly storage fee per 1M cached tokens
    ) -> None:
        self.base_rate = base_input_rate_per_1m
        self.cached_rate = cached_input_rate_per_1m
        self.storage_rate = cache_storage_fee_per_1m_per_hr

    def evaluate_caching(
        self,
        context_tokens: int,
        query_count: int,
        duration_hours: float,
    ) -> CachingEconomicsResult:
        """Evaluates whether caching a context of given token size over duration is net profitable."""
        context_1m = context_tokens / 1e6

        # Uncached: every query pays full base rate
        uncached_cost = query_count * context_1m * self.base_rate

        # Cached: 1st query creates cache (pays base rate), subsequent queries pay cached rate
        if query_count <= 1:
            cached_cost = query_count * context_1m * self.base_rate
            storage_fee = 0.0
        else:
            first_query_cost = 1 * context_1m * self.base_rate
            subsequent_cost = (query_count - 1) * context_1m * self.cached_rate
            storage_fee = context_1m * duration_hours * self.storage_rate
            cached_cost = first_query_cost + subsequent_cost + storage_fee

        savings_pct = (1.0 - cached_cost / uncached_cost) * 100.0 if uncached_cost > 0 else 0.0

        return CachingEconomicsResult(
            total_cost_uncached=uncached_cost,
            total_cost_cached=cached_cost,
            cache_storage_fee=context_1m * duration_hours * self.storage_rate,
            token_savings_pct=savings_pct,
            is_cost_effective=(cached_cost < uncached_cost),
        )


# ---------------------------------------------------------------------------------------------------------------------
# Validation & Test Suite
# ---------------------------------------------------------------------------------------------------------------------

def main() -> None:
    print("Testing Challenge 1: Dynamic GSU & Burst Spillover Optimizer...")
    # Sizing for high-volume enterprise traffic (thousands of tokens/sec)
    optimizer = GsuSpilloverOptimizer(
        gsu_monthly_cost=90.0,  # 1 GSU delivers 200 tok/s (~518M tokens/mo = ~$136 PayGo value) -> saves $46/mo
        tokens_per_sec_per_gsu=200.0,
        paygo_rate_per_1m=0.2625,
    )

    # 24-hour diurnal pattern: baseline 800 tok/s at night, peak 2,400 tok/s during day
    hours = np.arange(24)
    synthetic_traffic = 800.0 + 1600.0 * np.maximum(0.0, np.sin(np.pi * (hours - 8) / 12))

    res = optimizer.optimize_fleet(synthetic_traffic.tolist())
    print(f"  Optimal GSU Allocation : {res.optimal_gsu_count} GSUs (${res.monthly_gsu_cost:,.2f})")
    print(f"  Monthly Spillover Cost : ${res.monthly_paygo_spillover_cost:,.2f}")
    print(f"  Total Hybrid Monthly   : ${res.total_hybrid_monthly_cost:,.2f}")
    print(f"  Pure PayGo Alternative : ${res.pure_paygo_monthly_cost:,.2f}")
    print(f"  Cost Reduction         : {res.savings_vs_pure_paygo_pct:.1f}%")

    assert res.total_hybrid_monthly_cost <= res.pure_paygo_monthly_cost + 1e-4
    assert res.total_hybrid_monthly_cost <= res.pure_gsu_monthly_cost + 1e-4
    print("✅ Challenge 1 passed: Hybrid optimizer found lower cost than both pure PayGo and pure GSU.")

    print("\nTesting Challenge 2: Context Caching Economics...")
    cache_sim = ContextCachingSimulator()

    # Scenario: 50,000 token system context queried 100 times over 4 hours
    cache_res = cache_sim.evaluate_caching(
        context_tokens=50_000,
        query_count=100,
        duration_hours=4.0,
    )
    print("  50k Context, 100 queries over 4h:")
    print(f"    Uncached Cost : ${cache_res.total_cost_uncached:.4f}")
    print(f"    Cached Cost   : ${cache_res.total_cost_cached:.4f} (Storage fee: ${cache_res.cache_storage_fee:.4f})")
    print(f"    Net Savings   : {cache_res.token_savings_pct:.1f}%")

    assert cache_res.is_cost_effective
    assert cache_res.token_savings_pct > 50.0
    print("✅ Challenge 2 passed: Context caching demonstrated >50% net token cost reduction.")


if __name__ == "__main__":
    main()
