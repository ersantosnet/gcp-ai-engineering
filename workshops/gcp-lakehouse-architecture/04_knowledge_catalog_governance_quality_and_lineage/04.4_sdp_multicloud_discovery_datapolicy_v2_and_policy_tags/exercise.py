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
"""Lesson 04.4 Exercise [LIVE-CORE, Break-It #8]: Cross-region Policy Tag IAM parity auditor."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

EXEC_TAG = "LIVE-CORE"


def audit_cross_region_policy_tag_parity(
    source_state: Mapping[str, Any],
    target_state: Mapping[str, Any],
) -> dict[str, Any]:
    """Audit DR region readiness after `taxonomies:import` (Break-It #8).

    Each state mapping contains:
      - `tag_ids`: sequence of policy tag IDs
      - `iam_bindings`: dict mapping tag_id -> sequence of IAM member strings
      - `column_attachments`: dict mapping `table.column` -> tag_id

    TODO:
      1. Identify `missing_tag_ids`, `missing_iam_bindings`, and `missing_column_attachments`.
      2. Return `{"dr_ready": bool, "missing_tag_ids": [...], "missing_iam_bindings": {...},
         "missing_column_attachments": {...}}`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement audit_cross_region_policy_tag_parity() for Lesson 04.4."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 04.4 Exercise (Break-It #8)")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 04.4 Exercise Plan (Break-It #8) ===")
        print("  1. TODO: Implement audit_cross_region_policy_tag_parity() for us-central1 -> us-east4.")
        print("  2. TODO: Detect missing IAM bindings & missing column attachments post taxonomies:import.")
        print("  3. TODO: Complete exercise.sql with EMAIL_MASK, FIRST_FOUR, and SHA256 projection.")
        return 0

    audit_cross_region_policy_tag_parity(
        {"tag_ids": ["pii_email"], "iam_bindings": {}, "column_attachments": {}},
        {"tag_ids": ["pii_email"], "iam_bindings": {}, "column_attachments": {}},
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
