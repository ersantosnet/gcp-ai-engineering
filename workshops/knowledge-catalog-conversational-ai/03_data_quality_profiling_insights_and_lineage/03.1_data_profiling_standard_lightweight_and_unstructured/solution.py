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
"""Lesson 03.1 reference solution: PII-safe profiling matrix across Standard, Lightweight & Unstructured."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import dataplex_v1  # noqa: E402
from kc_ai_lab.catalog_ops import build_unstructured_profile_rest_request  # noqa: E402
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.datasets import RESTRICTED_TABLES  # noqa: E402

DEMO_PLACEHOLDER_PROJECT = "your-gcp-project-id"


def build_pii_safe_lightweight_scan(
    *,
    project_id: str,
    dataset: str,
    table: str,
    pii_columns: Sequence[str],
    service_account_email: str,
    sampling_percent: float = 20.0,
) -> dataplex_v1.DataScan:
    """Build a `LIGHTWEIGHT` profile `DataScan` that excludes PII columns and binds a domain SA."""
    if not (0.0 < sampling_percent <= 100.0):
        raise ValueError(f"`sampling_percent` must be in (0, 100], got {sampling_percent}.")
    if not service_account_email.strip():
        raise ValueError("`service_account_email` must be non-empty for domain chargeback.")

    cleaned_pii = [col.strip() for col in pii_columns if col.strip()]
    is_restricted = table in RESTRICTED_TABLES
    publish_allowed = bool(cleaned_pii) if is_restricted else True

    spec_kwargs: dict[str, Any] = {
        "sampling_percent": sampling_percent,
        "mode": dataplex_v1.DataProfileSpec.Mode.LIGHTWEIGHT,
        "catalog_publishing_enabled": publish_allowed,
    }
    if cleaned_pii:
        spec_kwargs["exclude_fields"] = dataplex_v1.DataProfileSpec.SelectedFields(
            field_names=cleaned_pii
        )

    return dataplex_v1.DataScan(
        display_name=f"PII-Safe Lightweight Profile — {table}",
        labels={"workshop": "kc-ai", "lesson": "03-1", "pii_guarded": "true"},
        data=dataplex_v1.DataSource(
            resource=f"//bigquery.googleapis.com/projects/{project_id}/datasets/{dataset}/tables/{table}"
        ),
        execution_spec=dataplex_v1.DataScan.ExecutionSpec(
            trigger=dataplex_v1.Trigger(on_demand=dataplex_v1.Trigger.OnDemand())
        ),
        data_profile_spec=dataplex_v1.DataProfileSpec(**spec_kwargs),
        execution_identity=dataplex_v1.ExecutionIdentity(
            service_account=dataplex_v1.ExecutionIdentity.ServiceAccount(
                email=service_account_email.strip()
            )
        ),
    )


def build_sop_unstructured_request(
    *,
    project_id: str,
    location: str,
    dataset: str,
    object_table: str = "obj_governance_sops",
    scan_id: str = "kc-ai-sops-graph-profile",
    service_account_email: str | None = None,
) -> dict[str, Any]:
    """Build Preview REST v1 `UNSTRUCTURED` profile request using `kc_ai_lab.catalog_ops`."""
    resource = (
        f"//bigquery.googleapis.com/projects/{project_id}/datasets/{dataset}/tables/{object_table}"
    )
    exec_id = None
    if service_account_email and service_account_email.strip():
        sa = service_account_email.strip()
        exec_id = sa if sa.startswith("serviceAccount:") else f"serviceAccount:{sa}"
    return build_unstructured_profile_rest_request(
        project_id=project_id,
        location=location,
        scan_id=scan_id,
        object_table_resource=resource,
        execution_identity=exec_id,
    )


def choose_profile_mode(
    *,
    is_unstructured: bool,
    is_certified_gold: bool,
    table_bytes: int,
    standard_budget_bytes: int = 500 * 1024**3,
) -> str:
    """Select `'UNSTRUCTURED'`, `'STANDARD'`, or `'LIGHTWEIGHT'` based on modality, tier, and size."""
    if table_bytes < 0:
        raise ValueError("`table_bytes` must be non-negative.")
    if is_unstructured:
        return "UNSTRUCTURED"
    if is_certified_gold and table_bytes <= standard_budget_bytes:
        return "STANDARD"
    return "LIGHTWEIGHT"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 03.1 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print solution plan and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Verify solution offline and exit.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    cfg = load_config()
    project_id = cfg.project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    sa = f"kc-governance@{project_id}.iam.gserviceaccount.com"

    if args.print_plan:
        print("[03.1][solution][plan]")
        print("  1. Verify choose_profile_mode() routing across GOLD, large staging, and ObjectTable")
        print("  2. Verify build_pii_safe_lightweight_scan() excludes PII and blocks unguarded publish")
        print("  3. Verify build_sop_unstructured_request() REST v1 graph-profile payload")
        if not args.dry_run:
            return 0

    guarded = build_pii_safe_lightweight_scan(
        project_id=project_id,
        dataset=cfg.bq_dataset,
        table="kc_banking_customers_pii",
        pii_columns=("full_name", "email_address", "synthetic_tax_id", "phone_number"),
        service_account_email=sa,
        sampling_percent=20.0,
    )
    unguarded = build_pii_safe_lightweight_scan(
        project_id=project_id,
        dataset=cfg.bq_dataset,
        table="kc_banking_customers_pii",
        pii_columns=(),
        service_account_email=sa,
        sampling_percent=20.0,
    )
    assert guarded.data_profile_spec.catalog_publishing_enabled is True
    assert unguarded.data_profile_spec.catalog_publishing_enabled is False
    assert list(guarded.data_profile_spec.exclude_fields.field_names) == [
        "full_name",
        "email_address",
        "synthetic_tax_id",
        "phone_number",
    ]
    assert choose_profile_mode(is_unstructured=True, is_certified_gold=False, table_bytes=1024) == "UNSTRUCTURED"
    assert choose_profile_mode(is_unstructured=False, is_certified_gold=True, table_bytes=1024) == "STANDARD"
    assert choose_profile_mode(is_unstructured=False, is_certified_gold=True, table_bytes=1024**4) == "LIGHTWEIGHT"

    uns_req = build_sop_unstructured_request(
        project_id=project_id,
        location=cfg.resource_region,
        dataset=cfg.bq_dataset,
        service_account_email=sa,
    )
    assert uns_req["json"]["dataProfileSpec"]["mode"] == "UNSTRUCTURED"
    assert uns_req["json"]["executionIdentity"] == f"serviceAccount:{sa}"

    print(
        json.dumps(
            {
                "status": "ok",
                "mode_routing": {
                    "gold_small": "STANDARD",
                    "gold_1tib": "LIGHTWEIGHT",
                    "gcs_sops": "UNSTRUCTURED",
                },
                "guarded_publish": guarded.data_profile_spec.catalog_publishing_enabled,
                "unguarded_restricted_publish": unguarded.data_profile_spec.catalog_publishing_enabled,
                "unstructured_url_suffix": uns_req["url"].split("/v1/", 1)[-1],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
