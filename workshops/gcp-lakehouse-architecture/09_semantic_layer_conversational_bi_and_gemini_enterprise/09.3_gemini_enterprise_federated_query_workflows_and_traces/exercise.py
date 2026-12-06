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
"""Lesson 09.3 Exercise [LIVE-OPT-IN]: Gemini Enterprise VPC-SC & Trace Explorer auditor."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

EXEC_TAG = "LIVE-OPT-IN"


def validate_vpc_sc_ge_perimeter(
    restricted_services: Sequence[str],
    vpc_accessible_services: Sequence[str],
) -> tuple[bool, list[str]]:
    """Verify a VPC-SC perimeter encloses Gemini Enterprise & Knowledge Catalog pathways.

    TODO:
      1. Require `discoveryengine.googleapis.com`, `bigquery.googleapis.com`,
         `biglake.googleapis.com`, `dataplex.googleapis.com`, and `storage.googleapis.com`
         inside `restricted_services`.
      2. Enforce Knowledge Catalog's dual-list rule: `bigquery.googleapis.com` and
         `storage.googleapis.com` must ALSO be listed in `vpc_accessible_services`.
      3. Return `(len(errors) == 0, errors)`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement validate_vpc_sc_ge_perimeter() for Lesson 09.3."
    )


def audit_trace_spans(spans: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Audit W3C Trace Explorer spans for completeness, redaction, and guardrail correlation.

    TODO:
      1. Verify root `/AssistantService.StreamAssist`, `invoke_agent`, and `execute_tool` spans.
      2. Flag any span where `payload_redacted` is not True.
      3. Confirm every `apply_guardrail` span carries a non-empty `sanitize_trace_id`.
      4. Return dict with `ok`, `span_count`, `guardrail_spans`, and `violations`.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: Implement audit_trace_spans() for Lesson 09.3."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="[LIVE-OPT-IN] Lesson 09.3 Exercise")
    parser.add_argument("--print-plan", "--dry-run", dest="print_plan", action="store_true")
    args = parser.parse_args(argv)
    if args.print_plan:
        print("=== [LIVE-OPT-IN] Lesson 09.3 Exercise Plan ===")
        print("  1. TODO: Implement validate_vpc_sc_ge_perimeter() incl. KC dual-list rule.")
        print("  2. TODO: Implement audit_trace_spans() checking W3C nesting, redaction, Model Armor.")
        print("  3. TODO: Complete exercise.sql fail-closed Workforce Identity acl_info filter.")
        return 0

    validate_vpc_sc_ge_perimeter(["discoveryengine.googleapis.com"], [])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
