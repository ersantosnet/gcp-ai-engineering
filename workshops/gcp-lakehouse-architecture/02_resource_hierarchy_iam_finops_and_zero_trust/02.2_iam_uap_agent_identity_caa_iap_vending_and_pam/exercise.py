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
"""Lesson 02.2 Exercise [LIVE-CORE]: Break-It #3 remediation, UAP limits & agent CAA validator."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from lakehouse_lab.cli import run_lesson_cli

LESSON_DIR = Path(__file__).resolve().parent
EXERCISE_SQL_PATH = LESSON_DIR / "exercise.sql"


def validate_uap_policy_limits(
    *,
    rules: Sequence[Mapping[str, Any]],
    bound_resources: Sequence[str],
) -> tuple[bool, list[str]]:
    """Validate Unified Access Policy (UAP) Preview structural limits.

    TODO:
    1. Reject empty `rules` or `len(rules) > 100`.
    2. Reject `len(bound_resources) > 5` (up to 5 resources per UAP).
    3. Require every rule `effect` to be `"ALLOW"` or `"DENY"` with non-empty `permissions`.
    4. Return `(len(errors) == 0, errors)`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: implement validate_uap_policy_limits() in 02.2/exercise.py"
    )


def evaluate_iam_refactor_impact(
    *,
    proposed_revocations: Sequence[tuple[str, str]],
    audit_log_access_90d: Sequence[Mapping[str, Any]],
) -> dict[str, list[str]]:
    """Classify proposed IAM revocations against 90-day audit history before rollout.

    TODO:
    Given `(principal, permission)` revocations and log records containing
    `{"principal": ..., "permission": ..., "via_iceberg_rest": bool}`:
    1. Put principals with ZERO matching permission usage in `"safe_to_revoke"`.
    2. Put principals using the permission ONLY via Iceberg REST (`via_iceberg_rest=True`) in
       `"migrate_to_credential_vending"`.
    3. Put principals using direct GCS access (`via_iceberg_rest=False`) in `"breaking_change_block"`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: implement evaluate_iam_refactor_impact() in 02.2/exercise.py"
    )


def main(argv: Sequence[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if "--print-plan" in argv or "--dry-run" in argv:
        return run_lesson_cli(
            lesson_id="02.2",
            title="Exercise — Break-It #3 Safe Revocation & UAP Policy Validator",
            exec_tag="LIVE-CORE",
            steps=(
                ("TODO 1", "Implement validate_uap_policy_limits() enforcing 100-rule & 5-binding caps."),
                ("TODO 2", "Implement evaluate_iam_refactor_impact() to block breaking direct-GCS revokes."),
                ("TODO 3", "Complete the REVOKE and Policy Analyzer audit query in exercise.sql."),
            ),
            argv=argv,
            sql_path=EXERCISE_SQL_PATH,
        )
    validate_uap_policy_limits(rules=[], bound_resources=[])
    evaluate_iam_refactor_impact(proposed_revocations=[], audit_log_access_90d=[])
    return 0


if __name__ == "__main__":
    sys.exit(main())
