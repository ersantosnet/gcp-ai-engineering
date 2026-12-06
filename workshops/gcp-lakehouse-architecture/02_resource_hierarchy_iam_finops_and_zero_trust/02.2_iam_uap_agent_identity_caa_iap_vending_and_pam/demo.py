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
"""Lesson 02.2 Demo [LIVE-CORE]: IAM, UAP, Agent Identity, CAA, IAP, Vending & Break-It #3."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lakehouse_lab.catalog_ops import (
    build_iceberg_rest_headers,
    build_spark_iceberg_catalog_config,
    probe_public_datasets,
)
from lakehouse_lab.cli import run_lesson_cli
from lakehouse_lab.config import LakehouseConfig

LESSON_DIR = Path(__file__).resolve().parent
DEMO_SQL_PATH = LESSON_DIR / "demo.sql"

BACKDOOR_STORAGE_ROLES: frozenset[str] = frozenset(
    {
        "roles/storage.objectViewer",
        "roles/storage.objectUser",
        "roles/storage.objectAdmin",
        "roles/storage.admin",
        "roles/storage.legacyBucketReader",
        "roles/storage.legacyObjectReader",
    }
)
UAP_MAX_RULES = 100
UAP_MAX_BINDINGS = 5


class EtagConcurrencyError(RuntimeError):
    """Raised when an Iceberg REST catalog/namespace/table IAM update supplies a stale etag."""


@dataclass(frozen=True, slots=True)
class BackdoorFinding:
    """Represents a direct Cloud Storage IAM grant bypassing Iceberg REST table ACLs."""

    principal: str
    role: str
    bucket_uri: str
    has_non_catalog_prefix_activity: bool
    recommended_action: str


def compute_policy_etag(bindings: Sequence[Mapping[str, Any]]) -> str:
    """Compute a deterministic opaque etag matching optimistic-concurrency ACL semantics."""
    canonical = json.dumps(list(bindings), sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()[:16]


def update_acl_policy_with_etag(
    current_policy: Mapping[str, Any],
    *,
    expected_etag: str,
    role: str,
    add_member: str,
) -> dict[str, Any]:
    """Perform read-modify-write on a Lakehouse table ACL policy enforcing `etag` matching."""
    actual_etag = str(current_policy.get("etag", ""))
    if actual_etag != expected_etag:
        raise EtagConcurrencyError(
            f"Stale etag {expected_etag!r} (current={actual_etag!r}); re-run get-iam-policy."
        )
    new_bindings: list[dict[str, Any]] = []
    updated = False
    for entry in current_policy.get("bindings", ()):
        members = list(entry.get("members", ()))
        if entry.get("role") == role:
            if add_member not in members:
                members.append(add_member)
            updated = True
        new_bindings.append({"role": str(entry["role"]), "members": sorted(set(members))})
    if not updated:
        new_bindings.append({"role": role, "members": [add_member]})
    return {"bindings": new_bindings, "etag": compute_policy_etag(new_bindings)}


def audit_break_it_3_bucket_backdoors(
    bucket_uri: str,
    bucket_bindings: Sequence[Mapping[str, Any]],
    *,
    active_raw_prefix_principals: frozenset[str],
    catalog_service_agents: frozenset[str],
) -> list[BackdoorFinding]:
    """Identify direct GCS roles bypassing Iceberg REST ACLs and prevent breaking raw readers."""
    findings: list[BackdoorFinding] = []
    for binding in bucket_bindings:
        role = str(binding.get("role", ""))
        if role not in BACKDOOR_STORAGE_ROLES:
            continue
        for member in binding.get("members", ()):
            principal = str(member)
            if principal in catalog_service_agents:
                continue
            needs_raw = principal in active_raw_prefix_principals
            action = (
                "MIGRATE_TO_MANAGED_FOLDER_BEFORE_REVOKE"
                if needs_raw
                else "REVOKE_AND_USE_CREDENTIAL_VENDING"
            )
            findings.append(
                BackdoorFinding(
                    principal=principal,
                    role=role,
                    bucket_uri=bucket_uri,
                    has_non_catalog_prefix_activity=needs_raw,
                    recommended_action=action,
                )
            )
    return findings


def build_agent_zero_trust_profile(
    *,
    project_id: str,
    agent_id: str,
    pool_id: str = "lakehouse-agent-pool",
) -> dict[str, Any]:
    """Build a reference IAM Agent Identity + CAA (mTLS + RFC 9449 DPoP) + IAP + PAB spec."""
    spiffe_id = f"spiffe://{project_id}.svc.id.goog/ns/agents/sa/{agent_id}"
    return {
        "principal": f"principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/agentPools/{pool_id}/agents/{agent_id}",
        "spiffe_id": spiffe_id,
        "allow_long_lived_keys": False,
        "allow_impersonation": False,
        "delegated_auth_mode": "3LO_AUTH_MANAGER",
        "audit_attribution": "DUAL_AGENT_AND_HUMAN",
        "caa_transport": "MTLS_CERTIFICATE_BOUND_TOKEN",
        "caa_gateway_downstream": "RFC_9449_DPOP",
        "prevent_token_sharing_env": True,
        "runtime_bound_token_env": True,
        "iap_agent_gateway_enforced": True,
        "pab_principal_type": "iam.googleapis.com/AgentPoolIdentity",
    }


def pam_jit_exposure_reduction(
    *,
    incidents_per_month: int = 4,
    grant_duration_hours: float = 1.0,
    hourly_compromise_rate: float = 1e-4,
) -> dict[str, float]:
    """Compute standing-privilege reduction and compromise-window probability under PAM JIT."""
    month_hours = 720.0
    active_hours = min(month_hours, max(0.0, incidents_per_month * grant_duration_hours))
    reduction_pct = round((1.0 - active_hours / month_hours) * 100.0, 2)
    p_standing = 1.0 - math.exp(-hourly_compromise_rate * month_hours)
    p_jit = 1.0 - math.exp(-hourly_compromise_rate * active_hours)
    return {
        "active_admin_hours_per_month": round(active_hours, 2),
        "exposure_reduction_pct": reduction_pct,
        "standing_window_prob": round(p_standing, 6),
        "jit_window_prob": round(p_jit, 6),
    }


def _print_local_security_checks(cfg: LakehouseConfig) -> None:
    headers = build_iceberg_rest_headers(cfg.project_id, vended_credentials=True)
    spark_cfg = build_spark_iceberg_catalog_config(cfg, client_mode="dataproc_session")
    print(
        f"Credential Vending Headers: keys={sorted(headers.keys())} | "
        f"delegation={headers.get('X-Iceberg-Access-Delegation')} | "
        f"spark_auth={spark_cfg[f'spark.sql.catalog.{cfg.lakehouse_catalog}.rest.auth.type']}"
    )

    # Break-It #3 demonstration: direct objectViewer backdoor vs active raw-prefix reader
    sample_bindings = [
        {
            "role": "roles/storage.objectViewer",
            "members": [
                "group:all-analysts@acme.example.com",
                "principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/etl/subject/raw-csv-loader",
                "serviceAccount:service-PROJECT_NUMBER@gcp-sa-biglake.iam.gserviceaccount.com",
            ],
        }
    ]
    findings = audit_break_it_3_bucket_backdoors(
        f"gs://{cfg.gcs_bucket}",
        sample_bindings,
        active_raw_prefix_principals=frozenset(
            {
                "principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/etl/subject/raw-csv-loader"
            }
        ),
        catalog_service_agents=frozenset(
            {"serviceAccount:service-PROJECT_NUMBER@gcp-sa-biglake.iam.gserviceaccount.com"}
        ),
    )
    print(f"Break-It #3 Findings ({len(findings)} direct bucket grants detected):")
    for f in findings:
        print(f"  - {f.principal} ({f.role}) -> {f.recommended_action}")

    # Optimistic-concurrency etag verification
    initial_bindings = [
        {"role": "roles/biglake.viewer", "members": ["group:hr-comp@acme.example.com"]}
    ]
    policy = {"bindings": initial_bindings, "etag": compute_policy_etag(initial_bindings)}
    updated = update_acl_policy_with_etag(
        policy,
        expected_etag=policy["etag"],
        role="roles/biglake.metadataViewer",
        add_member="group:data-stewards@acme.example.com",
    )
    print(f"Table ACL etag rotated: {policy['etag']} -> {updated['etag']}")

    pam = pam_jit_exposure_reduction()
    print(
        f"PAM JIT Exposure Reduction: {pam['exposure_reduction_pct']}% "
        f"({pam['active_admin_hours_per_month']}h/mo active vs 720h standing)"
    )


def _run_live(cfg: LakehouseConfig) -> int:
    _print_local_security_checks(cfg)
    results = probe_public_datasets(cfg)
    for res in results:
        print(
            f"[LIVE REST PROBE] warehouse={res.warehouse} location={res.location} "
            f"status={res.status_code} ok={res.ok}"
        )
        if not res.ok and res.error:
            print(f"  detail: {res.error}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    steps = (
        (
            "Build Credential Vending REST headers",
            "Attach x-goog-user-project and X-Iceberg-Access-Delegation: vended-credentials.",
        ),
        (
            "Construct IAM Agent Identity & CAA profile",
            "Verify SPIFFE ID, 3LO Auth Manager, dual attribution, mTLS, RFC 9449 DPoP, IAP & PAB.",
        ),
        (
            "Run Break-It #3 backdoor & 90-day impact audit",
            "Separate catalog-only readers from raw-prefix readers before revoking objectViewer.",
        ),
        (
            "Verify etag ACL update & PAM JIT exposure math",
            "Prevent concurrent set-iam-policy overwrites and quantify standing-privilege reduction.",
        ),
        (
            "Probe live read-only Iceberg REST /v1/config (live mode)",
            "Validate US public dataset config endpoints billed to caller GOOGLE_CLOUD_PROJECT.",
        ),
    )
    return run_lesson_cli(
        lesson_id="02.2",
        title="IAM, UAP, Agent Identity, CAA, IAP, Credential Vending & Break-It #3",
        exec_tag="LIVE-CORE",
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=DEMO_SQL_PATH,
    )


if __name__ == "__main__":
    sys.exit(main())
