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
"""Lesson 07.2 demo: 4-tier OKF ablation over eval_golden_20.jsonl, bootstrap CI, and dated FinOps."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.config import DEFAULT_GEMINI_MODEL, MIN_BYTES_BILLED  # noqa: E402
from okf_lab.pricing import (  # noqa: E402
    check_pricing_staleness,
    compute_ablation_metrics,
    compute_billable_token_usage,
    estimate_bq_scan_cost_usd,
    estimate_gemini_cost_usd,
    load_eval_golden,
    load_pricing,
    paired_bootstrap_ci,
)

TIERS: tuple[str, ...] = (
    "T0_raw_prompt",
    "T1_unfiltered_okf",
    "T2_trust_filtered_okf",
    "T3_attested_governed_okf",
)


def evaluate_all_tiers() -> dict[str, Any]:
    """Compute aggregate metrics, per-category breakdown, and T3-vs-T0 paired bootstrap CI."""
    golden = load_eval_golden()
    tier_summary: dict[str, dict[str, float]] = {}
    for tier in TIERS:
        records = [row["tier_scores"][tier] for row in golden]
        tier_summary[tier] = compute_ablation_metrics(records)

    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in golden:
        by_category[str(row["category"])].append(row)

    category_accuracy: dict[str, dict[str, float]] = {}
    for cat, rows in sorted(by_category.items()):
        category_accuracy[cat] = {
            "T0_accuracy": compute_ablation_metrics(
                [r["tier_scores"]["T0_raw_prompt"] for r in rows]
            )["accuracy"],
            "T3_accuracy": compute_ablation_metrics(
                [r["tier_scores"]["T3_attested_governed_okf"] for r in rows]
            )["accuracy"],
        }

    t0_correct = [float(row["tier_scores"]["T0_raw_prompt"]["correct"]) for row in golden]
    t3_correct = [float(row["tier_scores"]["T3_attested_governed_okf"]["correct"]) for row in golden]
    lift_ci = paired_bootstrap_ci(t0_correct, t3_correct, n_resamples=1000, alpha=0.05, seed=42)

    t0_tokens = tier_summary["T0_raw_prompt"]["avg_prompt_tokens"]
    t3_tokens = tier_summary["T3_attested_governed_okf"]["avg_prompt_tokens"]
    token_reduction_pct = round(((t0_tokens - t3_tokens) / max(t0_tokens, 1.0)) * 100.0, 2)

    return {
        "case_count": len(golden),
        "tiers": tier_summary,
        "category_accuracy": category_accuracy,
        "paired_bootstrap_t3_vs_t0": lift_ci,
        "prompt_token_reduction_pct": token_reduction_pct,
    }


def evaluate_finops_and_break_it() -> dict[str, Any]:
    """Model per-1k-turn Gemini + BigQuery unit economics and run the three FinOps Break-It probes."""
    pricing = load_pricing()
    retrieved = datetime.date.fromisoformat(str(pricing["retrieved_date"]))

    fresh_check = check_pricing_staleness(pricing, as_of=retrieved + datetime.timedelta(days=30))
    stale_check = check_pricing_staleness(pricing, as_of=retrieved + datetime.timedelta(days=91))

    # Break-It #2: Ignoring thoughtsTokenCount dramatically understates reasoning-turn output cost.
    usage_with_thoughts = compute_billable_token_usage(
        {"promptTokenCount": 1320, "candidatesTokenCount": 240, "thoughtsTokenCount": 1920},
        model=DEFAULT_GEMINI_MODEL,
        pricing=pricing,
    )
    naive_cost_without_thoughts = estimate_gemini_cost_usd(
        DEFAULT_GEMINI_MODEL,
        input_tokens=1320,
        output_tokens=240,
        thoughts_tokens=0,
        pricing=pricing,
    )
    thoughts_cost_ratio = round(
        float(usage_with_thoughts["estimated_usd"]) / max(naive_cost_without_thoughts, 1e-9),
        2,
    )

    # Per-1,000-query T0 vs T3 prompt token cost comparison + 50 MiB BigQuery scan floor cost.
    golden = load_eval_golden()
    t0_avg = compute_ablation_metrics([r["tier_scores"]["T0_raw_prompt"] for r in golden])[
        "avg_prompt_tokens"
    ]
    t3_avg = compute_ablation_metrics(
        [r["tier_scores"]["T3_attested_governed_okf"] for r in golden]
    )["avg_prompt_tokens"]
    t0_1k_usd = estimate_gemini_cost_usd(
        DEFAULT_GEMINI_MODEL,
        input_tokens=int(t0_avg * 1000),
        output_tokens=250_000,
        thoughts_tokens=0,
        pricing=pricing,
    )
    t3_1k_usd = estimate_gemini_cost_usd(
        DEFAULT_GEMINI_MODEL,
        input_tokens=int(t3_avg * 1000),
        output_tokens=250_000,
        thoughts_tokens=0,
        pricing=pricing,
    )
    bq_floor_cost_usd = estimate_bq_scan_cost_usd(MIN_BYTES_BILLED, pricing=pricing)

    # Break-It #3: No-lift noisy comparison must NOT show ci_low > 0.
    noisy_ci = paired_bootstrap_ci(
        [1.0, 0.0] * 10,
        [1.0, 0.0] * 10,
        n_resamples=500,
        seed=42,
    )

    return {
        "pricing_retrieved_date": pricing["retrieved_date"],
        "fresh_within_30d_warning": fresh_check,
        "stale_after_91d_warning": stale_check,
        "usage_with_thoughts": usage_with_thoughts,
        "naive_cost_without_thoughts_usd": naive_cost_without_thoughts,
        "thoughts_cost_multiplier": thoughts_cost_ratio,
        "per_1k_turns_t0_usd": t0_1k_usd,
        "per_1k_turns_t3_usd": t3_1k_usd,
        "bq_50mib_floor_scan_usd": bq_floor_cost_usd,
        "noisy_control_ci": noisy_ci,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run deterministic offline 4-tier ablation and FinOps demo (default).",
    )
    parser.parse_args(list(argv) if argv is not None else None)

    ablation = evaluate_all_tiers()
    finops = evaluate_finops_and_break_it()

    assert ablation["case_count"] == 20
    assert ablation["paired_bootstrap_t3_vs_t0"]["ci_low"] > 0.0
    assert ablation["tiers"]["T3_attested_governed_okf"]["unattested_claim_rate"] == 0.0
    assert ablation["tiers"]["T3_attested_governed_okf"]["stale_citation_rate"] == 0.0
    assert finops["fresh_within_30d_warning"] is None
    assert isinstance(finops["stale_after_91d_warning"], str)
    assert finops["noisy_control_ci"]["ci_low"] <= 0.0

    print(json.dumps({"lesson": "07.2", "ablation": ablation, "finops": finops}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
