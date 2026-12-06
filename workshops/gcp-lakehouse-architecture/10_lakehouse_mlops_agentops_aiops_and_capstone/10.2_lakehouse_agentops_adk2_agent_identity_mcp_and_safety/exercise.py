#!/usr/bin/env python3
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
"""Lesson 10.2 Exercise [LIVE-CORE, Break-It #15b]: Safety-trace verifier & MCP tier policy."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

EXEC_TAG = "LIVE-CORE"
MedallionTier = Literal["bronze", "silver", "gold"]


def verify_safety_trace_order(
    audit_trace: Sequence[Mapping[str, Any]],
    *,
    forbidden_raw_pii: Sequence[str] = (),
) -> tuple[bool, str]:
    """Remediate Break-It #15b by validating Cloud DLP v2 strictly precedes Model Armor.

    TODO:
      1. Require both `dlp_deidentify` and `model_armor` entries in `audit_trace`.
      2. Ensure `dlp_deidentify` appears strictly before `model_armor` (and no reversed pair).
      3. Reject any trace whose `model_armor` payload snippet contains a `forbidden_raw_pii` token.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement verify_safety_trace_order() for Lesson 10.2 (Break-It #15b)."
    )


def build_medallion_mcp_policy(
    tier: MedallionTier,
    requested_tools: Sequence[str],
) -> dict[str, Any]:
    """Build a least-privilege read-only MCP tool allowlist for the requested Medallion tier.

    TODO:
      1. Reject mutating tools such as `execute_sql`, `delete_service`, or `delete_binding`.
      2. Restrict `gold` agents to certified Data Products, BigQuery readonly SQL, and `lookup_context`.
      3. Return `{"tier": tier, "allowed_tools": [...], "denied_tools": [...]}`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement build_medallion_mcp_policy() for Lesson 10.2."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-CORE] Lesson 10.2 Exercise (Break-It #15b)")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-CORE] Lesson 10.2 Exercise Plan (Break-It #15b) ===")
        print("  1. TODO: Implement verify_safety_trace_order() catching reversed Armor->DLP traces.")
        print("  2. TODO: Implement build_medallion_mcp_policy() blocking mutating MCP tools.")
        print("  3. TODO: Complete exercise.sql computing Model Armor block rates per agent tier.")
        return 0

    verify_safety_trace_order([{"stage": "model_armor"}, {"stage": "dlp_deidentify"}])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
