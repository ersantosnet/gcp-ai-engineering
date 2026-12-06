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
"""Lesson 02.3 Solution [LIVE-OPT-IN]: Break-It #4a restore-drift patch & KMS tier selector."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from lakehouse_lab.cli import run_lesson_cli
from lakehouse_lab.config import LakehouseConfig

LESSON_DIR = Path(__file__).resolve().parent
SOLUTION_SQL_PATH = LESSON_DIR / "solution.sql"
KmsTier = Literal["gmec_default", "kms_autokey", "single_tenant_hsm", "cloud_ekm_kaj"]


def build_post_restore_remediation_plan(
    source_meta: Mapping[str, Any],
    restored_meta: Mapping[str, Any],
    *,
    target_region: str = "us-central1",
) -> dict[str, Any]:
    """Generate an idempotent IaC patch for attributes dropped on Secret Manager backup restore."""
    cmek_uri = str(restored_meta.get("cmek_key_name") or source_meta.get("cmek_key_name") or "")
    if cmek_uri and f"/locations/{target_region}/" not in cmek_uri:
        raise ValueError(
            f"CMEK key {cmek_uri!r} does not reside in target regional location {target_region!r}."
        )

    return {
        "target_region": target_region,
        "reapply_iam_bindings": (
            list(source_meta.get("iam_bindings", ()))
            if not restored_meta.get("iam_bindings")
            else []
        ),
        "reapply_rotation": (
            dict(source_meta["rotation"])
            if source_meta.get("rotation") and not restored_meta.get("rotation")
            else None
        ),
        "reapply_expiration": (
            str(source_meta["expire_time_or_ttl"])
            if source_meta.get("expire_time_or_ttl")
            and not restored_meta.get("expire_time_or_ttl")
            else None
        ),
        "reapply_pubsub_topics": (
            list(source_meta.get("pubsub_topics", ()))
            if not restored_meta.get("pubsub_topics")
            else []
        ),
        "cmek_key_required": cmek_uri,
    }


def select_kms_encryption_tier(
    *,
    requires_external_key_custody: bool,
    requires_dedicated_hsm_quorum_2fa: bool,
    requires_cmek_separation_of_duties: bool,
) -> KmsTier:
    """Choose the minimum-complexity Google Cloud encryption tier satisfying compliance rules."""
    if requires_external_key_custody:
        return "cloud_ekm_kaj"
    if requires_dedicated_hsm_quorum_2fa:
        return "single_tenant_hsm"
    if requires_cmek_separation_of_duties:
        return "kms_autokey"
    return "gmec_default"


def build_hardened_vpc_sc_service_lists(*, include_image_streaming: bool = True) -> dict[str, list[str]]:
    """Build Knowledge-Catalog-compliant VPC-SC restrictedServices & vpcAccessibleServices lists."""
    base = [
        "aiplatform.googleapis.com",
        "analyticshub.googleapis.com",
        "biglake.googleapis.com",
        "bigquery.googleapis.com",
        "datalineage.googleapis.com",
        "dataplex.googleapis.com",
        "dlp.googleapis.com",
        "secretmanager.googleapis.com",
        "storage.googleapis.com",
    ]
    if include_image_streaming:
        base.append("containerfilesystem.googleapis.com")
    ordered = sorted(set(base))
    # Dual-list bigquery.googleapis.com and storage.googleapis.com in both lists for Knowledge Catalog.
    return {"restrictedServices": ordered, "vpcAccessibleServices": list(ordered)}


def _run_solution(cfg: LakehouseConfig) -> int:
    source = {
        "iam_bindings": ["roles/secretmanager.secretAccessor:group:fed-ops@acme.example.com"],
        "rotation": {"rotation_period": "2592000s"},
        "expire_time_or_ttl": "31536000s",
        "pubsub_topics": [f"projects/{cfg.project_id}/topics/credential-rotate"],
        "cmek_key_name": (
            f"projects/{cfg.project_id}/locations/{cfg.region}/keyRings/autokey/cryptoKeys/fed-key"
        ),
    }
    patch = build_post_restore_remediation_plan(source, {}, target_region=cfg.region)
    assert len(patch["reapply_iam_bindings"]) == 1
    assert patch["reapply_rotation"] is not None
    assert patch["reapply_expiration"] == "31536000s"
    assert len(patch["reapply_pubsub_topics"]) == 1
    print(f"[PASS] Regional restore remediation keys: {sorted(patch.keys())}")

    tiers = [
        ("External KAJ", True, False, True, "cloud_ekm_kaj"),
        ("Dedicated HSM 2FA", False, True, True, "single_tenant_hsm"),
        ("Default CMEK", False, False, True, "kms_autokey"),
        ("Baseline GMEK", False, False, False, "gmec_default"),
    ]
    for name, ext, hsm, cmek, expected in tiers:
        got = select_kms_encryption_tier(
            requires_external_key_custody=ext,
            requires_dedicated_hsm_quorum_2fa=hsm,
            requires_cmek_separation_of_duties=cmek,
        )
        assert got == expected
        print(f"  [PASS] {name:<18} -> {got}")

    svc = build_hardened_vpc_sc_service_lists(include_image_streaming=True)
    assert "bigquery.googleapis.com" in svc["vpcAccessibleServices"]
    assert "storage.googleapis.com" in svc["vpcAccessibleServices"]
    assert "containerfilesystem.googleapis.com" in svc["restrictedServices"]
    print(f"[PASS] Dual-listed VPC-SC services ({len(svc['restrictedServices'])} APIs)")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    return run_lesson_cli(
        lesson_id="02.3",
        title="Solution — Break-It #4a Restore Patch, KMS Tiers & Hardened VPC-SC Lists",
        exec_tag="LIVE-OPT-IN",
        steps=(
            ("Generate restore-drift IaC patch", "Re-apply IAM, rotation, TTL, Pub/Sub & regional CMEK."),
            ("Select KMS encryption tier", "Map requirements across GMEK, Autokey, HSM & EKM+KAJ."),
            ("Emit dual-listed VPC-SC lists", "Include bigquery, storage & containerfilesystem APIs."),
            ("Validate solution.sql", "Check AEAD keyset crypto-shredding & _AllLogs + CAI join."),
        ),
        argv=argv,
        prerequisite_note=(
            "Opt-in organization-level VPC-SC, KMS Autokey/EKM, and SecOps BYOBQ mutations "
            "require elevated org roles; running local security contract verification."
        ),
        live_runner=_run_solution,
        sql_path=SOLUTION_SQL_PATH,
    )


if __name__ == "__main__":
    sys.exit(main())
