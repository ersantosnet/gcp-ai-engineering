# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise 5.4: Aggregate Detailed & Preview FOCUS billing exports and estimate monthly turn cost."""

from __future__ import annotations

from typing import Any


def aggregate_agent_spend(
    detailed_rows: list[dict[str, Any]],
    focus_rows: list[dict[str, Any]],
) -> dict[str, dict[str, float]]:
    """Aggregate net Detailed USD and Effective FOCUS USD per `agent` label (preserving `unattributed`).

    Requirements:
      1. For each row in `detailed_rows`, extract `agent` from `labels` (`[{"key": ..., "value": ...}]`);
         when absent or empty, bucket under `"unattributed"` (LEFT JOIN semantics).
         Compute `net_cost = float(row["cost"]) + sum(float(c["amount"]) for c in row.get("credits", []))`.
      2. For each row in `focus_rows`, extract `agent` from `x_Labels` (`"key=val;..."` or dict);
         when absent or empty, bucket under `"unattributed"`. Sum `float(row["EffectiveCost"])`.
      3. Return `{agent_name: {"detailed_net_usd": ..., "focus_effective_usd": ...}}`.
    """
    raise NotImplementedError(
        "Implement aggregate_agent_spend() in exercise.py (see solution.py for reference)."
    )


def estimate_monthly_turn_cost(
    turns: int,
    avg_in_tokens: int,
    avg_out_tokens: int,
    *,
    model: str = "gemini-3.8-flash",
    cache_hit_ratio: float = 0.5,
    flex_paygo: bool = False,
    endpoint_location: str = "global",
) -> float:
    """Estimate monthly token USD spend using `adk_lab.usage.estimate_usage_cost` and `pricing.json`.

    Must reject `flex_paygo=True` when `endpoint_location != "global"` or when the model
    in `pricing.json` sets `flex_supported=False` (e.g. `gemini-4-argon`).
    """
    raise NotImplementedError(
        "Implement estimate_monthly_turn_cost() in exercise.py (see solution.py for reference)."
    )


def run_checks() -> None:
    """Verify FinOps aggregation and Flex PayGo cost estimator contracts."""
    out = aggregate_agent_spend(
        [{"cost": 1.0, "credits": [{"amount": -0.25}], "labels": []}],
        [{"EffectiveCost": "0.75", "x_Labels": ""}],
    )
    assert out["unattributed"]["detailed_net_usd"] == 0.75
    assert estimate_monthly_turn_cost(1000, 1000, 200, model="gemini-3.8-flash") > 0


if __name__ == "__main__":
    run_checks()
