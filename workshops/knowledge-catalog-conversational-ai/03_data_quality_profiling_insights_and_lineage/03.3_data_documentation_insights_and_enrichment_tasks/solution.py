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
"""Lesson 03.3 reference solution: Enrichment Task partitioning, batching & maturity graduation."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from typing import Any


def partition_enrichment_resources(
    resources: Sequence[str],
    *,
    max_per_task: int = 500,
) -> list[list[str]]:
    """Split target catalog resources into task chunks bounded by `max_per_task` (`<= 500`)."""
    if not (1 <= max_per_task <= 500):
        raise ValueError(f"`max_per_task` must be in [1, 500], got {max_per_task}.")
    cleaned = [r.strip() for r in resources if r.strip()]
    return [cleaned[i : i + max_per_task] for i in range(0, len(cleaned), max_per_task)]


def chunk_proposal_batches(
    proposals: Sequence[dict[str, Any]],
    *,
    max_per_batch: int = 250,
) -> list[list[dict[str, Any]]]:
    """Slice steward review proposals into batches of at most `250` items."""
    if not (1 <= max_per_batch <= 250):
        raise ValueError(f"`max_per_batch` must be in [1, 250], got {max_per_batch}.")
    items = list(proposals)
    return [items[i : i + max_per_batch] for i in range(0, len(items), max_per_batch)]


def recommend_maturity_tier(
    *,
    has_external_sops: bool,
    consecutive_passing_audits: int,
    proposal_confidence: float,
    human_accuracy: float,
    auto_accuracy: float,
    has_feedback_loop: bool = False,
) -> str:
    """Return `'Basic'`, `'Grounded'`, `'Automated'`, or `'Self-learning'` using guarded rules."""
    if not has_external_sops:
        return "Basic"
    accuracy_drop = human_accuracy - auto_accuracy
    guard_ok = (
        consecutive_passing_audits >= 2
        and proposal_confidence >= 0.85
        and accuracy_drop <= 0.05 + 1e-9
    )
    if not guard_ok:
        return "Grounded"
    return "Self-learning" if has_feedback_loop else "Automated"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 03.3 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Verify solution offline and exit.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        print("[03.3][solution][plan]")
        print("  1. Partition 1,120 resources into <= 500-resource tasks (expect 3 tasks)")
        print("  2. Chunk 610 proposals into <= 250-proposal batches (expect 3 batches)")
        print("  3. Verify all 4 Enrichment Task maturity tiers including >5pp fallback to Grounded")
        if not args.dry_run:
            return 0

    tasks = partition_enrichment_resources([f"tbl_{i}" for i in range(1120)])
    batches = chunk_proposal_batches([{"id": i} for i in range(610)])
    assert [len(t) for t in tasks] == [500, 500, 120]
    assert [len(b) for b in batches] == [250, 250, 110]

    tier_checks = {
        "no_sops": recommend_maturity_tier(
            has_external_sops=False,
            consecutive_passing_audits=3,
            proposal_confidence=0.95,
            human_accuracy=0.95,
            auto_accuracy=0.94,
        ),
        "drift_gt_5pp": recommend_maturity_tier(
            has_external_sops=True,
            consecutive_passing_audits=3,
            proposal_confidence=0.92,
            human_accuracy=0.96,
            auto_accuracy=0.89,
        ),
        "passing_automated": recommend_maturity_tier(
            has_external_sops=True,
            consecutive_passing_audits=2,
            proposal_confidence=0.88,
            human_accuracy=0.95,
            auto_accuracy=0.91,
        ),
        "passing_self_learning": recommend_maturity_tier(
            has_external_sops=True,
            consecutive_passing_audits=4,
            proposal_confidence=0.91,
            human_accuracy=0.95,
            auto_accuracy=0.93,
            has_feedback_loop=True,
        ),
    }
    assert tier_checks == {
        "no_sops": "Basic",
        "drift_gt_5pp": "Grounded",
        "passing_automated": "Automated",
        "passing_self_learning": "Self-learning",
    }
    print(
        json.dumps(
            {
                "status": "ok",
                "task_sizes": [len(t) for t in tasks],
                "batch_sizes": [len(b) for b in batches],
                "tier_checks": tier_checks,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
