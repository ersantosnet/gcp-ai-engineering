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
"""Lesson 03.2 Exercise [LIVE-CORE]: Implement Break-It #5 Logical Governance Auditor."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

EXEC_TAG = "LIVE-CORE"
LESSON_ID = "03.2"


def audit_logical_medallion_guards(
    *,
    existing_aspect_fields: Mapping[str, Mapping[str, Any]],
    proposed_aspect_fields: Mapping[str, Mapping[str, Any]],
    domain_bindings: Sequence[Mapping[str, Any]],
    routine_redeployed: bool,
    authorized_views: int,
    authorized_routines: int,
    use_authorized_dataset: bool,
) -> dict[str, Any]:
    """TODO: Detect all four Break-It #5 failure modes and emit actionable remediations.

    Each item in `domain_bindings` has keys: `binding_id` (str), `resource` (str),
    and `principal_still_authorized` (bool).

    Expected return keys:
    - `aspect_breaking_changes`: list[str]
    - `orphaned_domain_bindings`: list[str] (binding IDs needing explicit `bindings.delete`)
    - `routine_reauth_required`: bool (`True` when `routine_redeployed` is `True`)
    - `acl_exceeds_limit`: bool (against BigQuery's `2,500`-resource dataset ACL cap)
    - `remediations`: list[str]
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement audit_logical_medallion_guards() in Lesson 03.2 exercise.py."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Print TODO scaffold under `--print-plan`, or invoke unimplemented stub."""
    parser = argparse.ArgumentParser(description=f"[{EXEC_TAG}] Lesson {LESSON_ID} Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print(f"=== [{EXEC_TAG}] Lesson {LESSON_ID} Exercise TODO Plan (Break-It #5) ===")
        print("  1. Validate additive-only AspectType field/type/enum evolution.")
        print("  2. Flag DataDomainBindings left behind after IAM revocation (Preview caveat).")
        print("  3. Require stale ACL removal + re-authorization after routine CREATE OR REPLACE.")
        print("  4. Detect > 2,500 authorized resource ACLs and recommend an Authorized Dataset.")
        return 0

    audit_logical_medallion_guards(
        existing_aspect_fields={"tier": {"type": "enum", "enumValues": ["BRONZE", "GOLD"]}},
        proposed_aspect_fields={"tier": {"type": "enum", "enumValues": ["GOLD"]}},
        domain_bindings=[
            {
                "binding_id": "bind-retail-01",
                "resource": "bigquery.googleapis.com/projects/acme-prod/datasets/orders",
                "principal_still_authorized": False,
            }
        ],
        routine_redeployed=True,
        authorized_views=2_800,
        authorized_routines=10,
        use_authorized_dataset=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
