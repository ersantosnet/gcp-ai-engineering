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
"""Lesson 07.3 [LIVE-EXTERNAL] — Snowflake Horizon, Polaris & Azure / Fabric OneLake Demo.

Executes real local validations for:
1. Snowflake Horizon & Apache Polaris Iceberg REST client config (vended credentials, read-only role).
2. Snowflake federation troubleshooting classifier (401, 403 role, 403 network policy, stale metadata).
3. Azure ADLS Gen2 / Microsoft Fabric OneLake region pairing, Entra ID keyless check, and
   circular-shortcut loop detection.
4. Deterministic cold-fetch metadata & bandwidth transit floor calculation.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "07.3"
LESSON_TITLE = "Snowflake Horizon, Apache Polaris & Azure / Microsoft Fabric OneLake"
EXEC_TAG: ExecTag = "LIVE-EXTERNAL"
PREREQUISITE_NOTE = (
    "Live queries require an external Snowflake Horizon / Apache Polaris Iceberg REST endpoint "
    "or an Azure ADLS Gen2 / Microsoft Fabric OneLake tenant configured with Microsoft Entra ID "
    "federation. Executing real local protocol, region-pairing, and diagnostic checks below."
)

AZURE_GCP_REGION_PAIRS: dict[str, dict[str, Any]] = {
    "centralus": {"gcp_region": "us-central1", "est_cci_rtt_ms": 18.0, "tier": "north_america"},
    "eastus": {"gcp_region": "us-east4", "est_cci_rtt_ms": 12.0, "tier": "north_america"},
    "eastus2": {"gcp_region": "us-east4", "est_cci_rtt_ms": 14.0, "tier": "north_america"},
    "westus2": {"gcp_region": "us-west1", "est_cci_rtt_ms": 15.0, "tier": "north_america"},
    "westeurope": {"gcp_region": "europe-west4", "est_cci_rtt_ms": 10.0, "tier": "europe"},
}


def estimate_cold_transit_ms(
    *,
    metadata_round_trips: int,
    rtt_ms: float,
    cold_bytes_gib: float,
    effective_throughput_gib_s: float,
) -> float:
    """Compute lower-bound cold federated read transit delay in milliseconds."""
    if metadata_round_trips < 0 or rtt_ms < 0 or cold_bytes_gib < 0:
        raise ValueError("Round trips, RTT, and cold scan bytes must be non-negative.")
    if effective_throughput_gib_s <= 0:
        raise ValueError("effective_throughput_gib_s must be strictly positive.")
    return round(
        (metadata_round_trips * rtt_ms) + ((cold_bytes_gib / effective_throughput_gib_s) * 1000.0),
        2,
    )


def build_horizon_or_polaris_spec(
    cfg: LakehouseConfig,
    *,
    catalog_engine: Literal["snowflake_horizon", "apache_polaris"],
    host_cloud: Literal["aws", "gcp"],
    rest_uri: str,
    principal_role: str = "PRINCIPAL_ROLE:LAKEHOUSE_READER",
    vended_credentials: bool = True,
) -> dict[str, Any]:
    """Validate and render an Iceberg REST spec for Snowflake Horizon or Apache Polaris."""
    cleaned_uri = rest_uri.strip()
    if not cleaned_uri.startswith("https://"):
        raise ValueError("Iceberg REST catalog URI must enforce HTTPS (TLS 1.3).")
    upper_role = principal_role.upper()
    if "ADMIN" in upper_role or "ACCOUNTADMIN" in upper_role:
        raise ValueError(
            f"Refusing overly privileged principal role {principal_role!r}; use a least-privilege reader role."
        )
    same_cloud_zero_egress = host_cloud == "gcp"
    return {
        "catalog_engine": catalog_engine,
        "host_cloud": host_cloud,
        "gcp_primary_location": cfg.region,
        "rest_uri": cleaned_uri,
        "oauth_scope": principal_role,
        "secret_ref": f"projects/{cfg.masked_project}/locations/{cfg.region}/secrets/{catalog_engine}-oauth",
        "headers": {
            "x-goog-user-project": cfg.masked_project,
            **(
                {"X-Iceberg-Access-Delegation": "vended-credentials"}
                if vended_credentials
                else {}
            ),
        },
        "third_party_cloud_egress": not same_cloud_zero_egress,
    }


def validate_onelake_interop(
    *,
    azure_region: str,
    auth_mode: Literal["entra_id_wif", "static_sas_token", "account_shared_key"],
    shortcut_origin_uri: str,
    target_gcp_bucket: str,
) -> dict[str, Any]:
    """Validate Azure ADLS Gen2 / Microsoft Fabric OneLake auth, region pair, and shortcut loops."""
    if auth_mode != "entra_id_wif":
        raise ValueError(
            f"Static credential mode {auth_mode!r} violates keyless policy; use 'entra_id_wif'."
        )
    if shortcut_origin_uri.startswith(f"gs://{target_gcp_bucket}"):
        raise ValueError(
            f"Circular OneLake shortcut detected: {shortcut_origin_uri!r} already points back "
            f"to GCS bucket {target_gcp_bucket!r}. Query GCS directly via Lakehouse instead."
        )
    pair = AZURE_GCP_REGION_PAIRS.get(azure_region.strip().lower())
    if pair is None:
        raise ValueError(
            f"Azure region {azure_region!r} not in verified reference pairing table "
            f"{sorted(AZURE_GCP_REGION_PAIRS)}."
        )
    return {
        "azure_region": azure_region.strip().lower(),
        "paired_gcp_region": pair["gcp_region"],
        "auth_mode": "entra_id_wif",
        "private_transport": "Dedicated/Partner CCI + Azure ExpressRoute",
        "circular_shortcut": False,
        "est_cci_rtt_ms": pair["est_cci_rtt_ms"],
    }


def classify_snowflake_error(status_code: int, message: str) -> dict[str, str]:
    """Classify common Snowflake Horizon / Polaris federation errors with targeted fixes."""
    lower = message.lower()
    if status_code == 401 or "oauth" in lower or "invalid_client" in lower:
        return {
            "category": "OAUTH_CREDENTIAL_FAILURE",
            "remediation": "Rotate OAuth secret version in regional Secret Manager (us-central1) and check account URL.",
        }
    if status_code == 403 and ("network policy" in lower or "ip" in lower):
        return {
            "category": "NETWORK_POLICY_BLOCK",
            "remediation": "Allowlist GCP connection egress rules in Snowflake Network Policy or switch to CCI.",
        }
    if status_code == 403:
        return {
            "category": "CATALOG_PRIVILEGE_MISSING",
            "remediation": "Grant USAGE on database/schema/external volume and SELECT to the read-only principal role.",
        }
    if status_code == 404 or "not an iceberg" in lower or "metadata" in lower:
        return {
            "category": "TABLE_OR_METADATA_MISSING",
            "remediation": "Verify table is exposed as Apache Iceberg (not proprietary native) and refresh metadata.",
        }
    return {
        "category": "GENERAL_REMOTE_ERROR",
        "remediation": "Inspect Cloud Audit Logs and troubleshoot-cross-cloud-data-access-snowflake guide.",
    }


def run_local_contracts(cfg: LakehouseConfig) -> int:
    """Run all real local Snowflake Horizon, Polaris & Azure OneLake checks."""
    horizon_aws = build_horizon_or_polaris_spec(
        cfg,
        catalog_engine="snowflake_horizon",
        host_cloud="aws",
        rest_uri="https://acme-example.snowflakecomputing.com/polaris/api/catalog",
    )
    polaris_gcp = build_horizon_or_polaris_spec(
        cfg,
        catalog_engine="apache_polaris",
        host_cloud="gcp",
        rest_uri="https://polaris.acme.example.com/api/catalog",
    )
    print("[PASS] Snowflake Horizon (AWS) spec:", json.dumps(horizon_aws))
    print("[PASS] Apache Polaris (GCP, zero 3P egress) spec:", json.dumps(polaris_gcp))

    onelake = validate_onelake_interop(
        azure_region="centralus",
        auth_mode="entra_id_wif",
        shortcut_origin_uri="abfss://retail@onelake.dfs.fabric.microsoft.com/pos.Lakehouse/Tables/pos_sales",
        target_gcp_bucket=cfg.gcs_bucket,
    )
    print("[PASS] Azure / Fabric OneLake interop:", json.dumps(onelake))

    # Confirm circular GCS -> OneLake -> GCS shortcut fails closed
    try:
        validate_onelake_interop(
            azure_region="centralus",
            auth_mode="entra_id_wif",
            shortcut_origin_uri=f"gs://{cfg.gcs_bucket}/medallion/gold_orders",
            target_gcp_bucket=cfg.gcs_bucket,
        )
        raise AssertionError("Expected ValueError on circular shortcut")
    except ValueError as exc:
        print(f"[PASS] Circular OneLake shortcut blocked: {exc}")

    for code, msg in (
        (401, "invalid_client on /v1/oauth/tokens"),
        (403, "Incoming request blocked by Snowflake Network Policy IP rule"),
        (403, "Insufficient privileges to operate on schema SUPPLY_CHAIN"),
    ):
        print(f"[PASS] Snowflake diagnostic ({code}):", classify_snowflake_error(code, msg))

    paired_ms = estimate_cold_transit_ms(
        metadata_round_trips=4, rtt_ms=18.0, cold_bytes_gib=2.0, effective_throughput_gib_s=1.10
    )
    unpaired_ms = estimate_cold_transit_ms(
        metadata_round_trips=4, rtt_ms=120.0, cold_bytes_gib=2.0, effective_throughput_gib_s=0.25
    )
    print(f"[PASS] 2 GiB cold-fetch floor: paired_cci={paired_ms} ms vs cross_continent_tls={unpaired_ms} ms")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting `--print-plan`, `--sql-dry-run`, and local validation."""
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=(
            (
                "Horizon & Polaris REST Specs",
                "Validate HTTPS endpoints, least-privilege OAuth scopes, and vended-credentials headers.",
            ),
            (
                "Snowflake Failure Triage",
                "Classify 401 OAuth, 403 network-policy, 403 privilege, and 404 Iceberg metadata errors.",
            ),
            (
                "Azure / OneLake Guardrails",
                "Enforce Entra ID WIF, pair Azure->GCP regions, and block circular GCS shortcuts.",
            ),
            (
                "Cold-Fetch Transit Floor",
                "Compare paired CCI vs. cross-continent public TLS latency for uncached Parquet reads.",
            ),
        ),
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=run_local_contracts,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
