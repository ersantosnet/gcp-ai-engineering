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
"""Lesson 02.3 Exercise [LIVE-OPT-IN]: Break-It #4a remediation & KMS tier selector."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from lakehouse_lab.cli import run_lesson_cli

LESSON_DIR = Path(__file__).resolve().parent
EXERCISE_SQL_PATH = LESSON_DIR / "exercise.sql"
KmsTier = Literal["gmec_default", "kms_autokey", "single_tenant_hsm", "cloud_ekm_kaj"]


def build_post_restore_remediation_plan(
    source_meta: Mapping[str, Any],
    restored_meta: Mapping[str, Any],
    *,
    target_region: str = "us-central1",
) -> dict[str, Any]:
    """Return an IaC patch restoring every attribute dropped by Secret Manager Backup & Restore.

    TODO:
    Compare `source_meta` against `restored_meta` and emit a dict containing keys:
    - `"reapply_iam_bindings"` (list)
    - `"reapply_rotation"` (dict or None)
    - `"reapply_expiration"` (str or None)
    - `"reapply_pubsub_topics"` (list)
    - `"cmek_key_required"` (str) — confirm `f"/locations/{target_region}/"` appears in CMEK URI
      when CMEK is set, raising `ValueError` on regional mismatch.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: implement build_post_restore_remediation_plan() in 02.3/exercise.py"
    )


def select_kms_encryption_tier(
    *,
    requires_external_key_custody: bool,
    requires_dedicated_hsm_quorum_2fa: bool,
    requires_cmek_separation_of_duties: bool,
) -> KmsTier:
    """Select the minimum-complexity encryption tier meeting compliance requirements.

    TODO:
    1. External key custody / KAJ kill-switch -> `"cloud_ekm_kaj"`.
    2. Dedicated physical HSM with quorum 2FA -> `"single_tenant_hsm"`.
    3. CMEK with automated provisioning & separation of duties -> `"kms_autokey"`.
    4. Otherwise -> `"gmec_default"`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: implement select_kms_encryption_tier() in 02.3/exercise.py"
    )


def main(argv: Sequence[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if "--print-plan" in argv or "--dry-run" in argv:
        return run_lesson_cli(
            lesson_id="02.3",
            title="Exercise — Secret Restore Drift Patch & KMS Tier Selector",
            exec_tag="LIVE-OPT-IN",
            steps=(
                ("TODO 1", "Implement build_post_restore_remediation_plan() closing Break-It #4a drift."),
                ("TODO 2", "Implement select_kms_encryption_tier() mapping compliance to Autokey/HSM/EKM."),
                ("TODO 3", "Complete the Log Analytics (_AllLogs) + CAI security correlation query in exercise.sql."),
            ),
            argv=argv,
            sql_path=EXERCISE_SQL_PATH,
        )
    build_post_restore_remediation_plan({}, {})
    select_kms_encryption_tier(
        requires_external_key_custody=False,
        requires_dedicated_hsm_quorum_2fa=False,
        requires_cmek_separation_of_duties=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
