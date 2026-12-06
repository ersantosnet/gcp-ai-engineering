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
"""Lesson 02.3 Demo [LIVE-OPT-IN]: VPC-SC, KMS Autokey/EKM, Secret restore drift & GDPR."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lakehouse_lab.cli import run_lesson_cli
from lakehouse_lab.config import LakehouseConfig

LESSON_DIR = Path(__file__).resolve().parent
DEMO_SQL_PATH = LESSON_DIR / "demo.sql"

DROPPED_ON_SECRET_RESTORE: tuple[str, ...] = (
    "iam_bindings",
    "rotation",
    "expire_time_or_ttl",
    "pubsub_topics",
)


@dataclass(frozen=True, slots=True)
class GhostRowWindow:
    """Computed worst-case GDPR ghost-row survival duration without AEAD crypto-shredding."""

    iceberg_snapshot_days: int
    bq_time_travel_plus_failsafe_days: int
    gcs_soft_delete_days: int
    pinned_by_tag_or_branch: bool
    effective_window_days: int | None
    crypto_shredding_effective_days: int


def audit_vpc_sc_spec(
    *,
    restricted_services: Sequence[str],
    vpc_accessible_services: Sequence[str],
    uses_image_streaming: bool = False,
    uses_dataflow_vertical_autoscaling: bool = False,
    uses_composer_private_ip_ui: bool = False,
    composer_ingress_has_any_identity: bool = False,
    dry_run_only: bool = True,
    tested_restricted_vip_canary: bool = False,
) -> list[str]:
    """Audit a Lakehouse VPC-SC perimeter spec against documented GCP constraints."""
    restricted = set(restricted_services)
    accessible = set(vpc_accessible_services)
    findings: list[str] = []

    if "dataplex.googleapis.com" in restricted:
        for req in ("bigquery.googleapis.com", "storage.googleapis.com"):
            if req not in restricted:
                findings.append(f"Knowledge Catalog requires {req} in restrictedServices.")
            if accessible and req not in accessible:
                findings.append(f"Knowledge Catalog requires {req} in vpcAccessibleServices.")

    if uses_image_streaming and "containerfilesystem.googleapis.com" not in restricted:
        findings.append(
            "Image Streaming requires containerfilesystem.googleapis.com inside the perimeter."
        )

    if uses_dataflow_vertical_autoscaling and accessible:
        findings.append(
            "Dataflow Vertical Autoscaling is incompatible with vpcAccessibleServices enabled."
        )

    if uses_composer_private_ip_ui and not composer_ingress_has_any_identity:
        findings.append(
            "Cloud Composer Private IP web UI requires ANY_IDENTITY in VPC-SC ingress/egress rules."
        )

    if dry_run_only and not tested_restricted_vip_canary:
        findings.append(
            "WARNING: VPC-SC Dry-Run does NOT test restricted.googleapis.com; run a canary subnet test."
        )
    return findings


def diff_secret_backup_restore_drift(
    source_meta: Mapping[str, Any],
    restored_meta: Mapping[str, Any],
) -> list[str]:
    """Detect attributes lost when restoring a Secret Manager regional backup (Break-It #4a)."""
    drift: list[str] = []
    for field in DROPPED_ON_SECRET_RESTORE:
        if source_meta.get(field) and not restored_meta.get(field):
            drift.append(f"Missing {field!r} after restore (must be re-applied by IaC).")
    src_kms = source_meta.get("cmek_key_name")
    dst_kms = restored_meta.get("cmek_key_name")
    if src_kms and not dst_kms:
        drift.append("Missing 'cmek_key_name': explicitly re-select target CMEK key on restore.")
    elif src_kms and dst_kms != src_kms:
        drift.append(f"CMEK key changed on restore ({src_kms} -> {dst_kms}); verify regional match.")
    return drift


def compute_gdpr_ghost_row_window(
    *,
    iceberg_max_snapshot_age_days: int = 5,
    bq_time_travel_days: int = 7,
    gcs_soft_delete_days: int = 7,
    has_iceberg_tags_or_branches: bool = False,
) -> GhostRowWindow:
    """Compute GDPR ghost-row retention across Iceberg, BigQuery Time Travel/Fail-Safe, and GCS."""
    if not (2 <= bq_time_travel_days <= 7):
        raise ValueError("BigQuery Time Travel must be between 2 and 7 days.")
    if not (0 <= gcs_soft_delete_days <= 90):
        raise ValueError("GCS Soft Delete retention must be between 0 and 90 days.")
    if iceberg_max_snapshot_age_days < 0:
        raise ValueError("iceberg_max_snapshot_age_days must be >= 0.")

    bq_total = bq_time_travel_days + 7  # Fail-Safe is a fixed 7-day window beyond Time Travel.
    effective: int | None = (
        None
        if has_iceberg_tags_or_branches
        else max(iceberg_max_snapshot_age_days, bq_total, gcs_soft_delete_days)
    )
    return GhostRowWindow(
        iceberg_snapshot_days=iceberg_max_snapshot_age_days,
        bq_time_travel_plus_failsafe_days=bq_total,
        gcs_soft_delete_days=gcs_soft_delete_days,
        pinned_by_tag_or_branch=has_iceberg_tags_or_branches,
        effective_window_days=effective,
        crypto_shredding_effective_days=0,
    )


def _run_contract_checks(cfg: LakehouseConfig) -> int:
    print(f"Security Spine Region: {cfg.region} (project={cfg.masked_project})")
    vpc_issues = audit_vpc_sc_spec(
        restricted_services=[
            "biglake.googleapis.com",
            "bigquery.googleapis.com",
            "dataplex.googleapis.com",
            "storage.googleapis.com",
        ],
        vpc_accessible_services=["dataplex.googleapis.com"],
        uses_image_streaming=True,
        uses_dataflow_vertical_autoscaling=True,
        dry_run_only=True,
        tested_restricted_vip_canary=False,
    )
    print(f"Break-It #4a VPC-SC Audit caught {len(vpc_issues)} issues:")
    for item in vpc_issues:
        print(f"  - {item}")

    src_entry = {
        "labels": {"env": "prod", "domain": "federation"},
        "version_count": 3,
        "iam_bindings": ["roles/secretmanager.secretAccessor:group:etl@acme.example.com"],
        "rotation": {"rotation_period": "2592000s"},
        "expire_time_or_ttl": "31536000s",
        "pubsub_topics": ["projects/acme-lakehouse-prod/topics/credential-rotate"],
        "cmek_key_name": "projects/acme-lakehouse-prod/locations/us-central1/keyRings/autokey/cryptoKeys/fed-key",
    }
    raw_restored = {
        "labels": {"env": "prod", "domain": "federation"},
        "version_count": 3,
    }
    drift = diff_secret_backup_restore_drift(src_entry, raw_restored)
    print(f"Break-It #4a Regional Backup Restore Drift caught {len(drift)} dropped configs:")
    for item in drift:
        print(f"  - {item}")

    default_win = compute_gdpr_ghost_row_window()
    pinned_win = compute_gdpr_ghost_row_window(has_iceberg_tags_or_branches=True)
    print(
        f"GDPR Ghost-Row Window: default={default_win.effective_window_days}d | "
        f"with_iceberg_tag_pin={pinned_win.effective_window_days} (unbounded until tag drop!) | "
        f"with_AEAD_crypto_shred={default_win.crypto_shredding_effective_days}d"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    steps = (
        (
            "Audit VPC-SC Dry-Run perimeter spec",
            "Check Knowledge Catalog dual-listing, Image Streaming, Dataflow autoscaling & VIP caveat.",
        ),
        (
            "Verify Break-It #4a backup restore drift",
            "Flag dropped IAM, rotation, expireTime/ttl, Pub/Sub topics & CMEK re-selection.",
        ),
        (
            "Evaluate GDPR ghost-row survival & AEAD shredding",
            "Compare Iceberg snapshot/tag pinning + BQ Time Travel/Fail-Safe + GCS Soft Delete vs AEAD.",
        ),
        (
            "Validate Security Lakehouse SQL",
            "Verify AEAD keyset DDL + Log Analytics (_AllLogs) + SecOps (udm_events) + CAI correlation.",
        ),
    )
    return run_lesson_cli(
        lesson_id="02.3",
        title="VPC-SC, Cloud KMS Autokey/EKM, Secret Manager, GDPR & Security Lakehouse",
        exec_tag="LIVE-OPT-IN",
        steps=steps,
        argv=argv,
        prerequisite_note=(
            "Provisioning VPC-SC Access Policies, Cloud KMS Autokey/EKM, Sovereign Controls, or "
            "Google SecOps BYOBQ requires Organization-level permissions (`enable_org_hierarchy = true`, "
            "`create_vpc_sc_dry_run = true`). Running real local security contract checks."
        ),
        live_runner=_run_contract_checks,
        sql_path=DEMO_SQL_PATH,
    )


if __name__ == "__main__":
    sys.exit(main())
