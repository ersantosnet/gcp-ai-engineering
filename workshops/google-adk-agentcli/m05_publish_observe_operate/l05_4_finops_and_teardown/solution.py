# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson 5.4: FinOps Billing Exports, Unit Economics & Teardown Hygiene."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.offline import activate_offline_mode, is_offline_mode
from adk_lab.usage import estimate_usage_cost, load_pricing

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
DATA_DIR = WORKSHOP_DIR / "data"
SQL_PATH = LESSON_DIR / "finops_billing_queries.sql"


def _parse_focus_labels(raw_labels: Any) -> dict[str, str]:
    if isinstance(raw_labels, dict):
        return {str(k).strip(): str(v).strip() for k, v in raw_labels.items()}
    parsed: dict[str, str] = {}
    for token in str(raw_labels or "").split(";"):
        part = token.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        if k.strip():
            parsed[k.strip()] = v.strip()
    return parsed


def aggregate_agent_spend(
    detailed_rows: list[dict[str, Any]],
    focus_rows: list[dict[str, Any]],
) -> dict[str, dict[str, float]]:
    """Aggregate net Detailed USD and Effective FOCUS USD per agent, preserving `unattributed`."""
    totals: dict[str, dict[str, float]] = {}

    for row in detailed_rows:
        labels = {
            str(lbl.get("key", "")).strip(): str(lbl.get("value", "")).strip()
            for lbl in (row.get("labels") or [])
            if isinstance(lbl, dict)
        }
        agent = labels.get("agent") or "unattributed"
        gross = float(row.get("cost", 0.0))
        credits_sum = sum(
            float(c.get("amount", 0.0))
            for c in (row.get("credits") or [])
            if isinstance(c, dict)
        )
        bucket = totals.setdefault(agent, {"detailed_net_usd": 0.0, "focus_effective_usd": 0.0})
        bucket["detailed_net_usd"] = round(bucket["detailed_net_usd"] + gross + credits_sum, 6)

    for row in focus_rows:
        labels = _parse_focus_labels(row.get("x_Labels", ""))
        agent = labels.get("agent") or "unattributed"
        effective = float(row.get("EffectiveCost", 0.0))
        bucket = totals.setdefault(agent, {"detailed_net_usd": 0.0, "focus_effective_usd": 0.0})
        bucket["focus_effective_usd"] = round(bucket["focus_effective_usd"] + effective, 6)

    return dict(sorted(totals.items()))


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
    """Estimate monthly token USD cost from `adk_lab/pricing.json`, enforcing Flex PayGo rules."""
    if turns < 0 or avg_in_tokens < 0 or avg_out_tokens < 0:
        raise ValueError("turns and token counts must be non-negative.")
    if not (0.0 <= cache_hit_ratio <= 1.0):
        raise ValueError("cache_hit_ratio must be within [0.0, 1.0].")

    pricing = load_pricing()
    model_entry = pricing["models"].get(model)
    if model_entry is None:
        raise ValueError(f"Unknown model {model!r} in adk_lab/pricing.json.")

    if flex_paygo:
        if endpoint_location.strip().lower() != "global":
            raise ValueError(
                f"Flex PayGo is supported ONLY on the 'global' endpoint (got {endpoint_location!r})."
            )
        if not bool(model_entry.get("flex_supported", False)):
            raise ValueError(f"Model {model!r} does not support Flex PayGo.")

    total_prompt = int(turns) * int(avg_in_tokens)
    cached_tokens = round(total_prompt * float(cache_hit_ratio))
    total_output = int(turns) * int(avg_out_tokens)

    report = estimate_usage_cost(
        model,
        prompt_tokens=total_prompt,
        candidate_tokens=total_output,
        cached_tokens=cached_tokens,
        tier="flex" if flex_paygo else "standard",
        pricing_data=pricing,
    )
    return round(float(report.estimated_usd), 6)


def build_budget_alert_config(project_id: str, *, monthly_cap_usd: float = 25.0) -> dict[str, Any]:
    """Build a standard 50% / 80% / 100% Cloud Billing budget configuration."""
    return {
        "display_name": f"ADK AgentCLI Workshop Budget ({project_id})",
        "amount_usd": round(float(monthly_cap_usd), 2),
        "threshold_rules": [
            {"threshold_percent": 0.5, "spend_basis": "CURRENT_SPEND"},
            {"threshold_percent": 0.8, "spend_basis": "CURRENT_SPEND"},
            {"threshold_percent": 1.0, "spend_basis": "FORECASTED_SPEND"},
        ],
    }


def run_checks(*, offline: bool = True) -> None:
    """Verify synthetic billing aggregation, Flex PayGo guards, and FinOps SQL hygiene."""
    if offline:
        activate_offline_mode(True)

    detailed = json.loads((DATA_DIR / "synthetic_billing_export_detailed.json").read_text(encoding="utf-8"))
    with (DATA_DIR / "synthetic_billing_export_focus.csv").open("r", encoding="utf-8", newline="") as fh:
        focus = list(csv.DictReader(fh))

    rolled = aggregate_agent_spend(detailed, focus)
    assert "thelook-analyst" in rolled
    assert "unattributed" in rolled
    assert rolled["unattributed"]["detailed_net_usd"] == 1.12
    assert rolled["unattributed"]["focus_effective_usd"] == 1.12
    assert rolled["thelook-eval-runner"]["detailed_net_usd"] == 0.80
    assert rolled["thelook-eval-runner"]["focus_effective_usd"] == 0.80

    std_cost = estimate_monthly_turn_cost(10_000, 1200, 300, model="gemini-3.8-flash", cache_hit_ratio=0.5, flex_paygo=False)
    flex_cost = estimate_monthly_turn_cost(10_000, 1200, 300, model="gemini-3.8-flash", cache_hit_ratio=0.5, flex_paygo=True, endpoint_location="global")
    assert flex_cost < std_cost

    # Negative guards: Flex PayGo unsupported on gemini-4-argon and regional endpoints
    for bad_model, bad_loc in (("gemini-4-argon", "global"), ("gemini-3.8-flash", "us-central1")):
        try:
            estimate_monthly_turn_cost(1000, 1000, 200, model=bad_model, flex_paygo=True, endpoint_location=bad_loc)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError for flex_paygo on ({bad_model!r}, {bad_loc!r})")

    sql_text = SQL_PATH.read_text(encoding="utf-8")
    assert "LEFT JOIN UNNEST(b.labels)" in sql_text
    assert "LEFT JOIN UNNEST(f.x_Labels)" in sql_text
    assert "unattributed" in sql_text

    print("[PASS] l05_4_finops_and_teardown solution checks verified.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify lesson reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
