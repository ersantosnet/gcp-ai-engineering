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
"""Lesson 07.2 reference solution: 4-tier ablation, paired bootstrap CI, and FinOps staleness guards."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections.abc import Mapping, Sequence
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


def run_four_tier_ablation(golden_path: Path | None = None) -> dict[str, dict[str, float]]:
    """Aggregate `T0`..`T3` ablation metrics over `data/eval_golden_20.jsonl`."""
    golden = load_eval_golden(golden_path)
    return {
        tier: compute_ablation_metrics([row["tier_scores"][tier] for row in golden])
        for tier in TIERS
    }


def compute_tier_lift_ci(
    baseline_tier: str = "T0_raw_prompt",
    treatment_tier: str = "T3_attested_governed_okf",
    *,
    n_resamples: int = 1000,
    seed: int = 42,
    golden_path: Path | None = None,
) -> dict[str, float]:
    """Compute a deterministic 95% paired bootstrap CI for `treatment_tier - baseline_tier` accuracy."""
    golden = load_eval_golden(golden_path)
    base_vec = [float(row["tier_scores"][baseline_tier]["correct"]) for row in golden]
    treat_vec = [float(row["tier_scores"][treatment_tier]["correct"]) for row in golden]
    return paired_bootstrap_ci(
        base_vec,
        treat_vec,
        n_resamples=n_resamples,
        alpha=0.05,
        seed=seed,
    )


def estimate_turn_finops(
    usage_record: Mapping[str, Any],
    *,
    bytes_billed: int,
    model: str = DEFAULT_GEMINI_MODEL,
    as_of: datetime.date | None = None,
) -> dict[str, Any]:
    """Combine Gemini `billableTokenUsage` (thoughts billed as output) with BigQuery scan cost and staleness check."""
    pricing = load_pricing()
    staleness_warning = check_pricing_staleness(pricing, as_of=as_of)
    token_usage = compute_billable_token_usage(usage_record, model=model, pricing=pricing)
    bq_cost_usd = estimate_bq_scan_cost_usd(bytes_billed, pricing=pricing)
    total_usd = round(float(token_usage["estimated_usd"]) + bq_cost_usd, 6)
    return {
        "model": model,
        "pricing_retrieved_date": pricing["retrieved_date"],
        "staleness_warning": staleness_warning,
        "token_usage": token_usage,
        "bq_bytes_billed": max(0, int(bytes_billed)),
        "bq_cost_usd": bq_cost_usd,
        "total_turn_usd": total_usd,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline check.")
    parser.parse_args(list(argv) if argv is not None else None)

    tiers = run_four_tier_ablation()
    ci = compute_tier_lift_ci()
    pricing = load_pricing()
    retrieved = datetime.date.fromisoformat(str(pricing["retrieved_date"]))

    fresh_finops = estimate_turn_finops(
        {"promptTokenCount": 1320, "candidatesTokenCount": 240, "thoughtsTokenCount": 640},
        bytes_billed=MIN_BYTES_BILLED,
        as_of=retrieved + datetime.timedelta(days=15),
    )
    stale_finops = estimate_turn_finops(
        {"promptTokenCount": 1320, "candidatesTokenCount": 240, "thoughtsTokenCount": 640},
        bytes_billed=MIN_BYTES_BILLED,
        as_of=retrieved + datetime.timedelta(days=120),
    )

    assert tiers["T3_attested_governed_okf"]["accuracy"] > tiers["T0_raw_prompt"]["accuracy"]
    assert tiers["T3_attested_governed_okf"]["unattested_claim_rate"] == 0.0
    assert tiers["T3_attested_governed_okf"]["stale_citation_rate"] == 0.0
    assert ci["ci_low"] > 0.0
    assert fresh_finops["staleness_warning"] is None
    assert isinstance(stale_finops["staleness_warning"], str)

    print(
        json.dumps(
            {
                "lesson": "07.2",
                "status": "verified",
                "tiers": tiers,
                "t3_vs_t0_ci": ci,
                "fresh_turn_finops": fresh_finops,
                "stale_warning_triggered": stale_finops["staleness_warning"] is not None,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
