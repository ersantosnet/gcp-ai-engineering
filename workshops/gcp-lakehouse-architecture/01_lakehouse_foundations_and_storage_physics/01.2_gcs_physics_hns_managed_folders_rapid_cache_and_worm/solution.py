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
"""Lesson 01.2 solution: Cloud Storage bucket physics validator & live posture check."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

LESSON_ID = "01.2"
LESSON_TITLE = "Cloud Storage Physics — Solution"
EXEC_TAG = "LIVE-CORE"
SQL_PATH = Path(__file__).resolve().parent / "solution.sql"


def validate_bucket_design(
    *,
    ubla_enabled: bool,
    hns_enabled: bool,
    uses_managed_folders: bool,
    public_access_prevention: str,
    hosts_mutable_iceberg: bool,
    worm_bucket_lock_enabled: bool,
    autoclass_enabled: bool,
    rpo_minutes_required: int | None = None,
    turbo_replication_enabled: bool = False,
) -> list[str]:
    """Validate GCS bucket settings against Lakehouse physics and Org-Policy guardrails."""
    violations: list[str] = []
    if hns_enabled and not ubla_enabled:
        violations.append("Hierarchical Namespace (HNS) requires Uniform Bucket-Level Access (UBLA).")
    if uses_managed_folders and not ubla_enabled:
        violations.append(
            "Managed Folders require UBLA (supported on both flat and HNS buckets once UBLA is enabled)."
        )
    if public_access_prevention.strip().lower() != "enforced":
        violations.append("public_access_prevention must be set to 'enforced'.")
    if hosts_mutable_iceberg and worm_bucket_lock_enabled:
        violations.append(
            "Do not apply locked Bucket Lock (WORM) to a mutable Iceberg bucket; isolate WORM "
            "in a dedicated compliance archive bucket so snapshot GC and GDPR deletion can run."
        )
    if hosts_mutable_iceberg and autoclass_enabled:
        violations.append(
            "Avoid Autoclass on high-churn active Iceberg buckets; reserve Autoclass for cold "
            "or unpredictable archival prefixes."
        )
    if rpo_minutes_required is not None and rpo_minutes_required <= 15 and not turbo_replication_enabled:
        violations.append(
            "Cross-region RPO <= 15 minutes requires a Dual-Region bucket with Turbo Replication "
            "(rpo='ASYNC_TURBO')."
        )
    return violations


def run_self_checks() -> None:
    """Verify compliant HNS/flat setups and negative misconfiguration guards."""
    assert (
        validate_bucket_design(
            ubla_enabled=True,
            hns_enabled=True,
            uses_managed_folders=True,
            public_access_prevention="enforced",
            hosts_mutable_iceberg=True,
            worm_bucket_lock_enabled=False,
            autoclass_enabled=False,
        )
        == []
    )
    # Managed Folders on a flat bucket with UBLA enabled must be valid
    assert (
        validate_bucket_design(
            ubla_enabled=True,
            hns_enabled=False,
            uses_managed_folders=True,
            public_access_prevention="enforced",
            hosts_mutable_iceberg=False,
            worm_bucket_lock_enabled=True,
            autoclass_enabled=True,
        )
        == []
    )
    # Misconfigured bucket must report all 6 violations
    bad = validate_bucket_design(
        ubla_enabled=False,
        hns_enabled=True,
        uses_managed_folders=True,
        public_access_prevention="inherited",
        hosts_mutable_iceberg=True,
        worm_bucket_lock_enabled=True,
        autoclass_enabled=True,
        rpo_minutes_required=15,
        turbo_replication_enabled=False,
    )
    assert len(bad) == 6, f"Expected 6 violations, got {len(bad)}: {bad}"


def run_live(cfg: LakehouseConfig) -> int:
    """Audit live workshop bucket posture via `validate_bucket_design()`."""
    from google.api_core.exceptions import NotFound
    from google.cloud import storage

    run_self_checks()
    client = storage.Client(project=cfg.project_id)
    try:
        bucket = client.get_bucket(cfg.gcs_bucket)
    except NotFound:
        print(f"[INFO] Self-checks passed; gs://{cfg.gcs_bucket} not yet provisioned.")
        return 0

    iam_cfg = bucket.iam_configuration
    issues = validate_bucket_design(
        ubla_enabled=bool(iam_cfg.uniform_bucket_level_access_enabled),
        hns_enabled=bool(getattr(bucket, "hierarchical_namespace_enabled", False)),
        uses_managed_folders=True,
        public_access_prevention=str(iam_cfg.public_access_prevention or ""),
        hosts_mutable_iceberg=True,
        worm_bucket_lock_enabled=bool(bucket.retention_policy_locked),
        autoclass_enabled=bool(getattr(bucket, "autoclass_enabled", False)),
    )
    if issues:
        print(f"[WARN] Bucket gs://{bucket.name} findings:")
        for item in issues:
            print(f"  - {item}")
        return 1
    print(f"[PASS] Bucket gs://{bucket.name} complies with all Lakehouse storage physics rules.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 01.2 solution CLI."""
    run_self_checks()
    steps = (
        ("Verify HNS + Managed Folders + UBLA", "PASS (0 findings)"),
        ("Verify Flat Bucket + Managed Folders + WORM Archive", "PASS (0 findings)"),
        ("Reject UBLA=false, PAP=inherited, WORM/Autoclass on Iceberg, missing Turbo RPO", "PASS (6/6 caught)"),
        ("Validate Storage Insights Solution SQL", "Static guardrail check on solution.sql"),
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
