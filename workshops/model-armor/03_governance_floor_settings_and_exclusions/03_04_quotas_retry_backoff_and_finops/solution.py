#!/usr/bin/env python3
"""Lesson 03.4 Solution — FinOps Cost Calculator & Retry Backoff Verification."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.api_core.exceptions import ResourceExhausted
from ma_lab.retry import call_with_backoff


def estimate_finops_and_verify_retry(monthly_tokens: int = 22_000_000) -> Dict[str, object]:
    billable = max(0, monthly_tokens - 2_000_000)
    cost_usd = round((billable / 1_000_000) * 0.10, 2)

    counter = {"n": 0}

    def transient_op() -> str:
        counter["n"] += 1
        if counter["n"] <= 2:
            raise ResourceExhausted("Transient 429")
        return "RECOVERED"

    res, attempts = call_with_backoff(transient_op, max_retries=4, base_delay_sec=0.005)
    return {
        "monthly_tokens": monthly_tokens,
        "cost_usd": cost_usd,
        "retry_status": res,
        "attempts": attempts,
    }


def main() -> int:
    out = estimate_finops_and_verify_retry(22_000_000)
    print("Solution Output:", out)
    assert out["cost_usd"] == 2.00
    assert out["retry_status"] == "RECOVERED"
    assert out["attempts"] == 3
    print("[PASS] Lesson 03.4 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
