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
"""Lesson 09.3 Solution [LIVE-OPT-IN]: Gemini Enterprise VPC-SC & Trace Explorer auditor."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

EXEC_TAG = "LIVE-OPT-IN"
LESSON_DIR = Path(__file__).resolve().parent
_REQUIRED_RESTRICTED: frozenset[str] = frozenset(
    {
        "discoveryengine.googleapis.com",
        "bigquery.googleapis.com",
        "biglake.googleapis.com",
        "dataplex.googleapis.com",
        "storage.googleapis.com",
    }
)
_KC_DUAL_LIST: frozenset[str] = frozenset({"bigquery.googleapis.com", "storage.googleapis.com"})
PREREQUISITE_NOTE = (
    "Requires Gemini Enterprise license, discoveryengine.googleapis.com, and VPC-SC Org Admin "
    "access for live cloud deployment; running local contract validation only."
)


def validate_vpc_sc_ge_perimeter(
    restricted_services: Sequence[str],
    vpc_accessible_services: Sequence[str],
) -> tuple[bool, list[str]]:
    """Check required Gemini Enterprise restricted services and Knowledge Catalog dual-listing."""
    restricted = {s.strip().lower() for s in restricted_services if s.strip()}
    accessible = {s.strip().lower() for s in vpc_accessible_services if s.strip()}
    errors: list[str] = []

    missing_restricted = sorted(_REQUIRED_RESTRICTED - restricted)
    if missing_restricted:
        errors.append(f"Missing restrictedServices: {', '.join(missing_restricted)}.")

    missing_dual = sorted(_KC_DUAL_LIST - accessible)
    if missing_dual:
        errors.append(
            "Knowledge Catalog requires dual-listing in vpcAccessibleServices: "
            + ", ".join(missing_dual)
            + "."
        )
    return (len(errors) == 0, errors)


def audit_trace_spans(spans: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Audit W3C Trace Explorer spans for required chain, redaction, and guardrail link."""
    violations: list[str] = []
    names = [str(s.get("name", "")) for s in spans]
    by_id = {str(s.get("span_id", "")): s for s in spans if s.get("span_id")}

    if "/AssistantService.StreamAssist" not in names:
        violations.append("Missing root /AssistantService.StreamAssist span.")
    if "invoke_agent" not in names:
        violations.append("Missing invoke_agent span.")
    if not any(n.startswith("execute_tool") for n in names):
        violations.append("Missing execute_tool span.")

    guardrail_count = 0
    for span in spans:
        parent = span.get("parent_span_id")
        if parent is not None and str(parent) not in by_id:
            violations.append(f"Span {span.get('span_id')!r} references unknown parent {parent!r}.")
        if span.get("payload_redacted") is not True:
            violations.append(f"Unredacted payload in span {span.get('name')!r}.")
        if str(span.get("name", "")).startswith("apply_guardrail"):
            guardrail_count += 1
            if not str(span.get("sanitize_trace_id", "")).strip():
                violations.append(
                    f"Guardrail span {span.get('span_id')!r} lacks sanitize_trace_id."
                )

    return {
        "ok": len(violations) == 0,
        "span_count": len(spans),
        "guardrail_spans": guardrail_count,
        "violations": violations,
    }


def _run_local_checks(_cfg: LakehouseConfig) -> int:
    ok_perim, errs_perim = validate_vpc_sc_ge_perimeter(
        sorted(_REQUIRED_RESTRICTED),
        sorted(_KC_DUAL_LIST),
    )
    bad_perim, _ = validate_vpc_sc_ge_perimeter(sorted(_REQUIRED_RESTRICTED), [])
    assert ok_perim, errs_perim
    assert not bad_perim

    report = audit_trace_spans(
        [
            {"span_id": "r1", "parent_span_id": None, "name": "/AssistantService.StreamAssist", "payload_redacted": True},
            {"span_id": "a1", "parent_span_id": "r1", "name": "invoke_agent", "payload_redacted": True},
            {"span_id": "t1", "parent_span_id": "a1", "name": "execute_tool federated_search", "payload_redacted": True},
            {"span_id": "g1", "parent_span_id": "a1", "name": 'apply_guardrail "Google Cloud Model Armor"', "payload_redacted": True, "sanitize_trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"},
        ]
    )
    assert report["ok"] is True and report["guardrail_spans"] == 1
    print(f"[CONTRACT PASS] VPC-SC perimeter=OK | trace_audit={report}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    ok_perim, _ = validate_vpc_sc_ge_perimeter(sorted(_REQUIRED_RESTRICTED), sorted(_KC_DUAL_LIST))
    assert ok_perim
    steps = (
        ("VPC-SC Perimeter Check", "5 restricted APIs + Knowledge Catalog dual-list verified"),
        ("Trace Explorer Audit", "W3C StreamAssist -> invoke_agent -> execute_tool + redacted Model Armor link verified"),
        ("Workforce acl_info SQL", "Fail-closed user_id/group_id intersection validated"),
    )
    return run_lesson_cli(
        lesson_id="09.3",
        title="Gemini Enterprise VPC-SC & Trace Explorer Solution",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=_run_local_checks,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
