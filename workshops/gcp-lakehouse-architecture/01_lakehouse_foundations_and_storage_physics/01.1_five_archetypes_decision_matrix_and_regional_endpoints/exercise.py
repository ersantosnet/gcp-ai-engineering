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
"""Lesson 01.1 exercise: Implement workload-driven Lakehouse archetype & endpoint selection."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))


def recommend_archetype(
    *,
    requires_oss_writes: bool,
    requires_customer_gcs_bucket: bool,
    requires_credential_vending: bool,
    is_unstructured_media: bool = False,
    target_region: str = "us-central1",
) -> dict[str, str]:
    """Return recommended archetype name, namespace shape, and regional REST endpoint.

    TODO:
    1. Route unstructured media (`is_unstructured_media=True`) to `"biglake_object_table"`.
    2. Route multi-engine write or credential-vending workloads to `"lakehouse_iceberg_rest"`
       with `"Project.Catalog.Namespace.Table"` and `build_regional_rest_endpoint(target_region)`.
    3. Route single-writer BigQuery workloads needing customer-owned GCS Parquet to
       `"bq_managed_iceberg"` (`"Project.Dataset.Table"`).
    4. Default remaining BigQuery-only workloads to `"bigquery_native"` (`"Project.Dataset.Table"`).
    5. Verify `target_region` is normalized (never `"global"`) and raise `ValueError` if invalid.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement recommend_archetype() in Lesson 01.1 (see solution.py)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.1 exercise CLI (`--print-plan` prints TODO guide; default runs stub)."""
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 01.1 Exercise")
    parser.add_argument(
        "--print-plan",
        "--dry-run",
        dest="print_plan",
        action="store_true",
        help="Display exercise objectives without calling the unimplemented stub.",
    )
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Exercise 01.1: Archetype & Regional Endpoint Selector ===")
        print("  TODO 1: Implement recommend_archetype() handling all 5 GCP Lakehouse cases.")
        print("  TODO 2: Validate single-region endpoint via build_regional_rest_endpoint().")
        print("  TODO 3: Complete the 4-part P.C.N.T SELECT query in exercise.sql.")
        return 0

    result = recommend_archetype(
        requires_oss_writes=True,
        requires_customer_gcs_bucket=True,
        requires_credential_vending=True,
        target_region="us-central1",
    )
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
