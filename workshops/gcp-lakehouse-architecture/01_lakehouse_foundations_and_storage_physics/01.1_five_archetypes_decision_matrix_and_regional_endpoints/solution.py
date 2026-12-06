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
"""Lesson 01.1 solution: Workload-driven Lakehouse archetype & regional endpoint selector."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import probe_public_datasets  # noqa: E402
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import (  # noqa: E402
    DEFAULT_RESOURCE_REGION,
    REGIONAL_ICEBERG_REST_REGIONS,
    LakehouseConfig,
    build_regional_rest_endpoint,
)

LESSON_ID = "01.1"
LESSON_TITLE = "Five GCP Lakehouse Archetypes — Solution"
EXEC_TAG = "LIVE-CORE"
SQL_PATH = Path(__file__).resolve().parent / "solution.sql"


def recommend_archetype(
    *,
    requires_oss_writes: bool,
    requires_customer_gcs_bucket: bool,
    requires_credential_vending: bool,
    is_unstructured_media: bool = False,
    target_region: str = DEFAULT_RESOURCE_REGION,
) -> dict[str, str]:
    """Select the canonical GCP Lakehouse archetype, namespace form, and REST endpoint."""
    normalized_region = (target_region or "").strip().lower()
    if normalized_region in {"", "global"}:
        normalized_region = DEFAULT_RESOURCE_REGION
    endpoint = build_regional_rest_endpoint(normalized_region)
    verified_flag = "verified" if normalized_region in REGIONAL_ICEBERG_REST_REGIONS else "check_docs"

    if is_unstructured_media:
        return {
            "archetype": "biglake_object_table",
            "namespace": "Project.Dataset.Table",
            "region": normalized_region,
            "rest_endpoint": "",
            "region_status": verified_flag,
        }
    if requires_oss_writes or requires_credential_vending:
        return {
            "archetype": "lakehouse_iceberg_rest",
            "namespace": "Project.Catalog.Namespace.Table",
            "region": normalized_region,
            "rest_endpoint": endpoint,
            "region_status": verified_flag,
        }
    if requires_customer_gcs_bucket:
        return {
            "archetype": "bq_managed_iceberg",
            "namespace": "Project.Dataset.Table",
            "region": normalized_region,
            "rest_endpoint": "",
            "region_status": verified_flag,
        }
    return {
        "archetype": "bigquery_native",
        "namespace": "Project.Dataset.Table",
        "region": normalized_region,
        "rest_endpoint": "",
        "region_status": verified_flag,
    }


def verify_decision_cases() -> list[dict[str, str]]:
    """Run deterministic self-checks across four canonical workload profiles."""
    cases = [
        recommend_archetype(
            requires_oss_writes=True,
            requires_customer_gcs_bucket=True,
            requires_credential_vending=True,
            target_region="global",
        ),
        recommend_archetype(
            requires_oss_writes=False,
            requires_customer_gcs_bucket=True,
            requires_credential_vending=False,
            target_region="us-central1",
        ),
        recommend_archetype(
            requires_oss_writes=False,
            requires_customer_gcs_bucket=False,
            requires_credential_vending=False,
            target_region="us-central1",
        ),
        recommend_archetype(
            requires_oss_writes=False,
            requires_customer_gcs_bucket=True,
            requires_credential_vending=False,
            is_unstructured_media=True,
            target_region="europe-west4",
        ),
    ]
    assert cases[0]["archetype"] == "lakehouse_iceberg_rest"
    assert cases[0]["region"] == "us-central1"
    assert cases[1]["archetype"] == "bq_managed_iceberg"
    assert cases[2]["archetype"] == "bigquery_native"
    assert cases[3]["archetype"] == "biglake_object_table"
    return cases


def run_live(cfg: LakehouseConfig) -> int:
    """Validate archetype selector logic and execute live read-only public REST probe."""
    cases = verify_decision_cases()
    for row in cases:
        print(f"  [VERIFIED] {row['archetype']} ({row['namespace']}) -> region={row['region']}")
    probes = probe_public_datasets(cfg)
    for res in probes:
        print(f"  [PUBLIC REST] {res.warehouse} -> HTTP {res.status_code} ok={res.ok}")
    return 0 if any(r.ok for r in probes) else 1


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.1 solution CLI."""
    cases = verify_decision_cases()
    steps = (
        ("Verify Multi-Engine Open Default", f"{cases[0]['archetype']} -> {cases[0]['rest_endpoint']}"),
        ("Verify Single-Writer GCS Parquet", f"{cases[1]['archetype']} ({cases[1]['namespace']})"),
        ("Verify Peak BI Serving Default", f"{cases[2]['archetype']} ({cases[2]['namespace']})"),
        ("Verify Unstructured Media Index", f"{cases[3]['archetype']} ({cases[3]['region']})"),
        ("Validate 4-Part Solution SQL", "Static guardrail check on solution.sql"),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=run_live,
        sql_path=SQL_PATH,
    )


if __name__ == "__main__":
    raise SystemExit(main())
