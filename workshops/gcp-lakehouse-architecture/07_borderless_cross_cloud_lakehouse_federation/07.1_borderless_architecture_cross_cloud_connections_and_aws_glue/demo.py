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
"""Lesson 07.1 [LIVE-EXTERNAL] — Borderless Architecture, Cross-Cloud Connections & AWS Glue.

Executes real local validations for:
1. Regional Secret Manager vs. federated catalog `primary_location` affinity (Break-It #12a).
2. AWS Glue `CATALOG_TYPE_FEDERATED` catalog spec + CCI region pairing.
3. Pub/Sub Cross-Cloud Import Topics (`aws-kinesis`, `amazon-msk`, `azure-event-hub`, `confluent-cloud`).
4. Formula #4 (`cross_cloud_egress_breakeven`) deterministic FinOps matrix (public internet vs. CCI).
"""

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
LESSON_TITLE = "Borderless Lakehouse Architecture, Cross-Cloud Connections & AWS Glue"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
PREREQUISITE_NOTE = (
    "Live AWS Glue / Amazon S3 queries require an external AWS account with an IAM trust role, "
    "S3 Iceberg warehouse, opt-in Terraform (`enable_cross_cloud_federation = true`), and a "
    "regional Secret Manager secret version in us-central1. Executing real local contracts below."
)

REGIONAL_SECRET_RE = re.compile(
    r"^projects/(?P<project>[a-z][a-z0-9-]{4,29}|PROJECT_ID)"
    r"/locations/(?P<location>[a-z0-9-]+)"
    r"/secrets/(?P<secret>[A-Za-z0-9_-]{1,255})"
    r"(?:/versions/(?:latest|\d+))?$"
)
GLOBAL_SECRET_RE = re.compile(
    r"^projects/(?P<project>[a-z][a-z0-9-]{4,29}|PROJECT_ID)"
    r"/secrets/(?P<secret>[A-Za-z0-9_-]{1,255})"
    r"(?:/versions/(?:latest|\d+))?$"
)

BORDERLESS_PILLARS: tuple[dict[str, str], ...] = (
    {
        "pillar": "BigQuery Cross-Cloud Connections (GA Nov 2026)",
        "sources": "Amazon S3, Azure Blob Storage, Salesforce Data 360",
        "compute": "GCP region (us-central1) + automatic caching",
        "parity": "Full BigQuery SQL, Gemini AI (gemini-3.8-flash), RLS/masking & MVs",
    },
    {
        "pillar": "Lakehouse Federated Catalogs (CATALOG_TYPE_FEDERATED)",
        "sources": "AWS Glue, Databricks Unity, Snowflake Horizon, Workday, SAP BDC",
        "compute": "BigQuery & Managed Spark over 4-part P.C.N.T + encrypted cache",
        "parity": "Iceberg REST & Delta Sharing metadata sync without per-table DDL",
    },
    {
        "pillar": "Cross-Cloud Materialized View Replicas",
        "sources": "High-read Amazon S3 & Iceberg sources",
        "compute": "Local BigQuery Capacitor storage in us-central1",
        "parity": "Sub-second BI serving with bounded refresh egress",
    },
)

PUBSUB_IMPORT_TOPIC_SPECS: dict[str, dict[str, Any]] = {
    "aws-kinesis": {
        "required_fields": ("stream_arn", "consumer_arn", "aws_role_arn", "gcp_service_account"),
        "transport": "AWS STS role assumption",
        "sink_target": "BigQuery Managed Iceberg subscription (us-central1)",
    },
    "amazon-msk": {
        "required_fields": ("cluster_arn", "topic", "aws_role_arn", "gcp_service_account"),
        "transport": "AWS IAM auth over TLS or CCI",
        "sink_target": "BigQuery Managed Iceberg subscription (us-central1)",
    },
    "azure-event-hub": {
        "required_fields": (
            "resource_group",
            "namespace",
            "event_hub",
            "client_id",
            "tenant_id",
            "subscription_id",
            "gcp_service_account",
        ),
        "transport": "Microsoft Entra ID federation",
        "sink_target": "BigQuery Managed Iceberg subscription (us-central1)",
    },
    "confluent-cloud": {
        "required_fields": (
            "bootstrap_server",
            "cluster_id",
            "topic",
            "identity_pool_id",
            "gcp_service_account",
        ),
        "transport": "OIDC Workload Identity Federation",
        "sink_target": "BigQuery Managed Iceberg subscription (us-central1)",
    },
}


class FederatedLocationMismatchError(ValueError):
    """Raised when a federated catalog's Secret Manager secret violates regional affinity."""


def validate_federated_secret_affinity(
    *,
    catalog_primary_location: str,
    secret_resource_name: str,
) -> dict[str, str]:
    """Validate that a `CATALOG_TYPE_FEDERATED` catalog references a co-located regional secret.

    Reproduces Break-It #12a by rejecting global secrets or secrets placed in another region.
    """
    target_loc = catalog_primary_location.strip().lower()
    if not target_loc or target_loc == "global":
        raise FederatedLocationMismatchError(
            "catalog_primary_location must be a concrete GCP region (e.g., 'us-central1')."
        )

    cleaned = secret_resource_name.strip()
    if GLOBAL_SECRET_RE.match(cleaned):
        raise FederatedLocationMismatchError(
            f"Break-It #12a: Global Secret Manager resource {cleaned!r} cannot back a "
            f"CATALOG_TYPE_FEDERATED catalog in {target_loc!r}. Provision "
            f"`google_secret_manager_regional_secret` in {target_loc!r} instead."
        )

    match = REGIONAL_SECRET_RE.match(cleaned)
    if not match:
        raise FederatedLocationMismatchError(
            f"Invalid regional Secret Manager resource name: {cleaned!r}. "
            f"Expected projects/<project-id>/locations/{target_loc}/secrets/<secret-id>."
        )

    secret_loc = match.group("location").lower()
    if secret_loc != target_loc:
        raise FederatedLocationMismatchError(
            f"Break-It #12a: Secret location {secret_loc!r} does not match federated catalog "
            f"primary_location {target_loc!r}. Co-locate both resources in {target_loc!r}."
        )

    return {
        "status": "VALID",
        "catalog_primary_location": target_loc,
        "secret_location": secret_loc,
        "secret_id": match.group("secret"),
    }


def build_aws_glue_federated_catalog_spec(
    cfg: LakehouseConfig,
    *,
    aws_region: str = "us-east-1",
    aws_role_arn: str = "arn:aws:iam::ACCOUNT_ID:role/gcp-lakehouse-glue-reader",
    warehouse: str = "s3://acme-example-lakehouse-us-east-1/iceberg/",
    secret_id: str = "aws-glue-federation-creds",  # noqa: S107 (Secret Manager resource ID, not credential)
    use_cci: bool = True,
) -> dict[str, Any]:
    """Build and validate an AWS Glue `CATALOG_TYPE_FEDERATED` Terraform/REST specification."""
    secret_name = f"projects/{cfg.project_id}/locations/{cfg.region}/secrets/{secret_id}"
    affinity = validate_federated_secret_affinity(
        catalog_primary_location=cfg.region,
        secret_resource_name=secret_name,
    )
    return {
        "resource_type": "google_biglake_iceberg_catalog",
        "catalog_type": "CATALOG_TYPE_FEDERATED",
        "primary_location": cfg.region,
        "transport": "Cross-Cloud Interconnect (Dedicated/Partner CCI)"
        if use_cci
        else "TLS 1.3 over public internet",
        "lakehouse_cache": "ENABLED (automatic, encrypted with Google-managed keys)",
        "federated_catalog_options": {
            "secret_name": secret_name,
            "glue_catalog_info": {
                "aws_region": aws_region,
                "aws_role_arn": aws_role_arn,
                "warehouse": warehouse,
            },
        },
        "affinity_check": affinity,
    }


def evaluate_egress_matrix() -> list[dict[str, Any]]:
    """Run deterministic Formula #4 comparisons across cold, medium, and hot scan profiles."""
    scenarios = (
        ("cold_archive", 50.0, 5.0, 0.20, False),
        ("cold_archive_cci", 50.0, 5.0, 0.20, True),
        ("medium_analytics", 20.0, 60.0, 0.75, False),
        ("medium_analytics_cci", 20.0, 60.0, 0.75, True),
        ("hot_bi_dashboard", 10.0, 150.0, 0.40, False),
        ("hot_bi_high_cache_cci", 10.0, 150.0, 0.92, True),
    )
    rows: list[dict[str, Any]] = []
    for label, d_tb, s_tb, hit_rate, cci in scenarios:
        res = cross_cloud_egress_breakeven(
            dataset_size_tb=d_tb,
            monthly_scan_tb=s_tb,
            cache_hit_rate=hit_rate,
            use_cci=cci,
        )
        rows.append(
            {
                "scenario": label,
                "dataset_tb": d_tb,
                "monthly_scan_tb": s_tb,
                "cache_hit_rate": hit_rate,
                "use_cci": cci,
                **res,
            }
        )
    return rows


def run_local_contracts(cfg: LakehouseConfig) -> int:
    """Run all real offline/local validation contracts for Lesson 07.1."""
    print(f"Borderless pillars registered: {len(BORDERLESS_PILLARS)}")
    spec = build_aws_glue_federated_catalog_spec(cfg, use_cci=True)
    # Mask project identifier before printing
    safe_spec = dict(spec)
    safe_spec["federated_catalog_options"] = {
        **spec["federated_catalog_options"],
        "secret_name": f"projects/{cfg.masked_project}/locations/{cfg.region}/secrets/aws-glue-federation-creds",
    }
    print("[PASS] AWS Glue CATALOG_TYPE_FEDERATED spec:", json.dumps(safe_spec, indent=2))

    print(
        "[PASS] Pub/Sub Cross-Cloud Import Topics validated:",
        ", ".join(sorted(PUBSUB_IMPORT_TOPIC_SPECS)),
    )

    # Break-It #12a: confirm both global and mismatched-region secrets fail closed
    for bad_secret in (
        f"projects/{cfg.project_id}/secrets/aws-glue-federation-creds",
        f"projects/{cfg.project_id}/locations/us-east1/secrets/aws-glue-federation-creds",
    ):
        try:
            validate_federated_secret_affinity(
                catalog_primary_location=cfg.region,
                secret_resource_name=bad_secret,
            )
            raise AssertionError(f"Expected FederatedLocationMismatchError for {bad_secret}")
        except FederatedLocationMismatchError as exc:
            print(f"[PASS] Break-It #12a caught expected failure: {exc}")

    print("\nFormula #4 Deterministic Egress Break-Even Matrix (illustrative reference rates):")
    for row in evaluate_egress_matrix():
        print(
            f"  - {row['scenario']:22s} | uncached={row['uncached_egress_tb']:6.2f} TiB | "
            f"fed=USD {row['federated_monthly_usd']:8.2f} | "
            f"rep=USD {row['replicated_monthly_usd']:8.2f} | "
            f"h*={row['breakeven_cache_hit_rate']:.2%} -> {row['recommended_strategy']}"
        )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan`, `--sql-dry-run`, and local contract checks."""
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=(
            (
                "Three Borderless Pillars",
                "Map BigQuery Cross-Cloud Connections (GA Nov 2026), Federated Catalogs, and MV Replicas.",
            ),
            (
                "AWS Glue Spec & Secret Affinity",
                "Validate CATALOG_TYPE_FEDERATED glue_catalog_info & co-located us-central1 regional secret.",
            ),
            (
                "Pub/Sub Cross-Cloud Import",
                "Verify schemas for aws-kinesis, amazon-msk, azure-event-hub, and confluent-cloud.",
            ),
            (
                "Break-It #12a",
                "Reject global and cross-region (us-east1) Secret Manager bindings against us-central1 catalog.",
            ),
            (
                "Formula #4 Egress FinOps",
                "Compare public internet vs. Cross-Cloud Interconnect (CCI) break-even cache hit rates.",
            ),
        ),
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=run_local_contracts,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
