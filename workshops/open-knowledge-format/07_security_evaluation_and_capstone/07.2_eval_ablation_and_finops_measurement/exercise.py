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
"""Lesson 07.2 learner exercise: 4-tier ablation, paired bootstrap CI, and FinOps staleness guards."""

from __future__ import annotations

import datetime
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def run_four_tier_ablation(golden_path: Path | None = None) -> dict[str, dict[str, float]]:
    """Aggregate `T0`..`T3` ablation metrics over `data/eval_golden_20.jsonl`.

    Expected outer keys: `T0_raw_prompt`, `T1_unfiltered_okf`, `T2_trust_filtered_okf`,
    `T3_attested_governed_okf`, each mapping to the dict returned by
    `okf_lab.pricing.compute_ablation_metrics`.
    """
    raise NotImplementedError(
        "TODO: Load golden cases via `load_eval_golden` and score all 4 tiers with `compute_ablation_metrics`."
    )


def compute_tier_lift_ci(
    baseline_tier: str = "T0_raw_prompt",
    treatment_tier: str = "T3_attested_governed_okf",
    *,
    n_resamples: int = 1000,
    seed: int = 42,
    golden_path: Path | None = None,
) -> dict[str, float]:
    """Compute a deterministic 95% paired bootstrap CI for `treatment_tier - baseline_tier` accuracy."""
    raise NotImplementedError(
        "TODO: Extract paired accuracy vectors and call `okf_lab.pricing.paired_bootstrap_ci`."
    )


def estimate_turn_finops(
    usage_record: Mapping[str, Any],
    *,
    bytes_billed: int,
    model: str = "gemini-3.8-flash",
    as_of: datetime.date | None = None,
) -> dict[str, Any]:
    """Combine Gemini `billableTokenUsage` (thoughts billed as output) with BigQuery scan cost and staleness check."""
    raise NotImplementedError(
        "TODO: Use `load_pricing`, `check_pricing_staleness`, `compute_billable_token_usage`, and `estimate_bq_scan_cost_usd`."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 07.2 learner exercise verification."""
    raise NotImplementedError("TODO: Implement Lesson 07.2 evaluation and FinOps functions.")


if __name__ == "__main__":
    raise SystemExit(main())
