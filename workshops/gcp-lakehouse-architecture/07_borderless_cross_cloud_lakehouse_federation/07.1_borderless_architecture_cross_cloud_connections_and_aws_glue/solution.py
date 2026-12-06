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
"""Lesson 07.1 [LIVE-EXTERNAL] — Reference Solution (Secret Affinity & Borderless FinOps)."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import cross_cloud_egress_breakeven  # noqa: E402

LESSON_ID = "07.1"
LESSON_TITLE = "Solution: Regional Secret Affinity & Borderless Transport FinOps"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
PREREQUISITE_NOTE = (
    "Reference solution runs real local affinity and Formula #4 contracts without external AWS "
    "credentials; live AWS Glue queries require opt-in `enable_cross_cloud_federation = true`."
)

_REGIONAL_RE = re.compile(
    r"^projects/[a-z][a-z0-9-]{4,29}/locations/(?P<loc>[a-z0-9-]+)/secrets/[A-Za-z0-9_-]{1,255}"
    r"(?:/versions/(?:latest|\d+))?$"
)
_GLOBAL_RE = re.compile(
    r"^projects/[a-z][a-z0-9-]{4,29}/secrets/[A-Za-z0-9_-]{1,255}(?:/versions/(?:latest|\d+))?$"
)


def validate_secret_region_match(catalog_region: str, secret_name: str) -> bool:
    """Return True iff `secret_name` is a regional secret co-located in `catalog_region`."""
    expected = catalog_region.strip().lower()
    if not expected or expected == "global":
        raise ValueError("catalog_region must be a single GCP region such as 'us-central1'.")
    cleaned = secret_name.strip()
    if _GLOBAL_RE.match(cleaned):
        raise ValueError(
            f"Global secret {cleaned!r} rejected: federated catalog in {expected!r} "
            "requires a regional Secret Manager secret."
        )
    match = _REGIONAL_RE.match(cleaned)
    if not match:
        raise ValueError(f"Malformed regional secret name: {cleaned!r}.")
    actual = match.group("loc").lower()
    if actual != expected:
        raise ValueError(
            f"Secret region {actual!r} does not match catalog region {expected!r} (Break-It #12a)."
        )
    return True


def recommend_borderless_plan(
    *,
    dataset_size_tb: float,
    monthly_scan_tb: float,
    cache_hit_rate: float,
    private_network_required: bool = False,
) -> dict[str, Any]:
    """Recommend borderless strategy (`FEDERATE` vs `REPLICATE`), transport, and MV replica."""
    use_cci = bool(private_network_required or monthly_scan_tb >= 25.0)
    internet_eval = cross_cloud_egress_breakeven(
        dataset_size_tb=dataset_size_tb,
        monthly_scan_tb=monthly_scan_tb,
        cache_hit_rate=cache_hit_rate,
        use_cci=False,
    )
    cci_eval = cross_cloud_egress_breakeven(
        dataset_size_tb=dataset_size_tb,
        monthly_scan_tb=monthly_scan_tb,
        cache_hit_rate=cache_hit_rate,
        use_cci=True,
    )
    chosen = cci_eval if use_cci else internet_eval
    strategy = str(chosen["recommended_strategy"])
    monthly_usd = (
        float(chosen["federated_monthly_usd"])
        if strategy == "FEDERATE"
        else float(chosen["replicated_monthly_usd"])
    )
    return {
        "transport": "CCI" if use_cci else "TLS",
        "recommended_strategy": strategy,
        "monthly_usd": monthly_usd,
        "breakeven_cache_hit_rate": float(chosen["breakeven_cache_hit_rate"]),
        "recommend_mv_replica": bool(monthly_scan_tb > dataset_size_tb * 3.0),
        "cci_monthly_savings_usd": round(
            float(internet_eval["federated_monthly_usd"])
            - float(cci_eval["federated_monthly_usd"]),
            2,
        ),
    }


def run_solution_checks(cfg: LakehouseConfig) -> int:
    """Verify affinity guards (positive + negative) and Formula #4 transport recommendations."""
    good_secret = f"projects/{cfg.project_id}/locations/{cfg.region}/secrets/aws-glue-creds"
    assert validate_secret_region_match(cfg.region, good_secret) is True
    for bad in (
        f"projects/{cfg.project_id}/secrets/aws-glue-creds",
        f"projects/{cfg.project_id}/locations/europe-west1/secrets/aws-glue-creds",
    ):
        try:
            validate_secret_region_match(cfg.region, bad)
            raise AssertionError(f"Expected ValueError for {bad}")
        except ValueError:
            pass
    plan = recommend_borderless_plan(
        dataset_size_tb=20.0,
        monthly_scan_tb=80.0,
        cache_hit_rate=0.75,
        private_network_required=False,
    )
    print("[PASS] Secret regional affinity guard verified (co-located allowed; global/cross-region blocked).")
    print("[PASS] Recommended borderless plan:", json.dumps(plan, indent=2))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan`, `--sql-dry-run`, and local validation."""
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=(
            ("Secret Affinity Guard", "Enforce secret region == catalog primary_location (us-central1)."),
            ("Formula #4 Transport Selector", "Compare public TLS vs. CCI and flag MV Replica candidacy."),
        ),
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=run_solution_checks,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
