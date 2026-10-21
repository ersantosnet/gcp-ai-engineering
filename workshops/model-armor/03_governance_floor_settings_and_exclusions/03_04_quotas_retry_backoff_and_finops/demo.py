#!/usr/bin/env python3
"""Lesson 03.4 Demo — Quotas, Retry Backoff & Token FinOps Calculator."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.api_core.exceptions import ResourceExhausted
from ma_lab.retry import call_with_backoff


def calculate_monthly_cost_usd(total_tokens: int) -> float:
    billable = max(0, total_tokens - 2_000_000)
    return round((billable / 1_000_000) * 0.10, 4)


def main() -> int:
    print("=== 💰 Model Armor Monthly Token FinOps Table (First 2M Free, then $0.10 / 1M) ===")
    for tokens in (1_500_000, 2_000_000, 12_000_000, 102_000_000):
        cost = calculate_monthly_cost_usd(tokens)
        print(f"  Tokens/mo: {tokens:>12,d} -> Monthly Cost: ${cost:>6.2f}")

    assert calculate_monthly_cost_usd(1_500_000) == 0.0
    assert calculate_monthly_cost_usd(12_000_000) == 1.00

    # Test exponential backoff with jitter on 2 transient 429s
    state = {"calls": 0}

    def flaky_sanitize() -> str:
        state["calls"] += 1
        if state["calls"] <= 2:
            raise ResourceExhausted("429 Quota exceeded; retry with backoff")
        return "SUCCESS_ON_ATTEMPT_3"

    val, attempts = call_with_backoff(flaky_sanitize, max_retries=4, base_delay_sec=0.01)
    print(f"\n[RETRY BACKOFF] Result={val} after {attempts} attempts.")
    assert val == "SUCCESS_ON_ATTEMPT_3" and attempts == 3

    print("\n[PASS] Lesson 03.4 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
