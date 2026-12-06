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
"""Lesson 07.1 [LIVE-EXTERNAL] — Exercise Stub (Secret Affinity Guard & Borderless FinOps)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag  # noqa: E402

LESSON_ID = "07.1"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"


def validate_secret_region_match(catalog_region: str, secret_name: str) -> bool:
    """Return True iff `secret_name` is a regional secret residing in `catalog_region`.

    TODO:
    1. Reject global secrets (`projects/<p>/secrets/<s>`) with `ValueError`.
    2. Parse `projects/<p>/locations/<loc>/secrets/<s>` (optional `/versions/<v>`).
    3. Raise `ValueError` if `<loc>` differs from `catalog_region` (Break-It #12a).
    4. Return `True` when regional affinity holds.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement validate_secret_region_match() in 07.1/exercise.py "
        "(compare against 07.1/solution.py)."
    )


def recommend_borderless_plan(
    *,
    dataset_size_tb: float,
    monthly_scan_tb: float,
    cache_hit_rate: float,
    private_network_required: bool = False,
) -> dict[str, Any]:
    """Recommend strategy (`FEDERATE` vs `REPLICATE`) and transport (`CCI` vs `TLS`).

    TODO:
    1. Evaluate `lakehouse_lab.medallion_model.cross_cloud_egress_breakeven` for both
       `use_cci=False` and `use_cci=True`.
    2. Select `"CCI"` when `private_network_required` is True OR `monthly_scan_tb >= 25.0`,
       otherwise `"TLS"`.
    3. Return `{"transport": ..., "recommended_strategy": ..., "monthly_usd": ...,
       "breakeven_cache_hit_rate": ..., "recommend_mv_replica": ...}` where
       `recommend_mv_replica` is True when `monthly_scan_tb > dataset_size_tb * 3.0`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement recommend_borderless_plan() in 07.1/exercise.py."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO plan under `--print-plan`; raise `NotImplementedError` by default."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Exercise {LESSON_ID}")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Exercise {LESSON_ID} TODO Plan ===")
        print("  1. Implement validate_secret_region_match() preventing Break-It #12a.")
        print("  2. Implement recommend_borderless_plan() using Formula #4 (internet vs. CCI).")
        print("  3. Flag Cross-Cloud MV Replica when monthly_scan_tb > 3x dataset_size_tb.")
        return 0

    validate_secret_region_match(
        "us-central1",
        "projects/acme-lakehouse-prod/locations/us-central1/secrets/aws-glue-creds",
    )
    recommend_borderless_plan(dataset_size_tb=20.0, monthly_scan_tb=60.0, cache_hit_rate=0.75)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
