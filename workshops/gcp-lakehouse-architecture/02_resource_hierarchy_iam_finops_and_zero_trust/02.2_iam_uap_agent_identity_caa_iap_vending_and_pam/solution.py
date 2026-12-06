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
"""Lesson 02.2 Solution [LIVE-CORE]: Break-It #3 remediation, UAP limits & CAA agent checks."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from lakehouse_lab.catalog_ops import build_iceberg_rest_headers, probe_public_datasets
from lakehouse_lab.cli import run_lesson_cli
from lakehouse_lab.config import LakehouseConfig

LESSON_DIR = Path(__file__).resolve().parent
SOLUTION_SQL_PATH = LESSON_DIR / "solution.sql"


def validate_uap_policy_limits(
    *,
    rules: Sequence[Mapping[str, Any]],
    bound_resources: Sequence[str],
) -> tuple[bool, list[str]]:
    """Enforce Unified Access Policy (UAP, Preview) limits: <= 100 rules, <= 5 bound resources."""
    errors: list[str] = []
    if not rules:
        errors.append("UAP must contain at least 1 rule.")
    if len(rules) > 100:
        errors.append(f"UAP exceeds maximum of 100 rules (got {len(rules)}).")
    if len(bound_resources) > 5:
        errors.append(f"UAP exceeds maximum of 5 bound resources (got {len(bound_resources)}).")

    for idx, rule in enumerate(rules):
        effect = str(rule.get("effect", "")).upper()
        if effect not in {"ALLOW", "DENY"}:
            errors.append(f"Rule {idx}: effect must be 'ALLOW' or 'DENY', got {effect!r}.")
        perms = rule.get("permissions", ())
        if not isinstance(perms, Sequence) or isinstance(perms, str) or len(perms) == 0:
            errors.append(f"Rule {idx}: permissions must be a non-empty sequence.")
    return len(errors) == 0, errors


def evaluate_iam_refactor_impact(
    *,
    proposed_revocations: Sequence[tuple[str, str]],
    audit_log_access_90d: Sequence[Mapping[str, Any]],
) -> dict[str, list[str]]:
    """Replay 90-day audit activity to prevent breaking non-catalog GCS readers during refactor."""
    safe_to_revoke: list[str] = []
    migrate_to_vending: list[str] = []
    breaking_block: list[str] = []

    for principal, permission in proposed_revocations:
        hits = [
            rec
            for rec in audit_log_access_90d
            if rec.get("principal") == principal and rec.get("permission") == permission
        ]
        if not hits:
            safe_to_revoke.append(principal)
        elif any(not bool(rec.get("via_iceberg_rest", False)) for rec in hits):
            breaking_block.append(principal)
        else:
            migrate_to_vending.append(principal)

    return {
        "safe_to_revoke": sorted(set(safe_to_revoke)),
        "migrate_to_credential_vending": sorted(set(migrate_to_vending)),
        "breaking_change_block": sorted(set(breaking_block)),
    }


def validate_agent_caa_flags(env: Mapping[str, str]) -> tuple[bool, list[str]]:
    """Reject opt-out flags that strip mTLS/DPoP runtime token binding from AI agents."""
    issues: list[str] = []
    for key in (
        "GOOGLE_API_PREVENT_AGENT_TOKEN_SHARING_FOR_GCP_SERVICES",
        "GOOGLE_API_ENABLE_RUNTIME_BOUND_TOKEN",
    ):
        val = env.get(key)
        if val is not None and val.strip().lower() in {"false", "0", "no"}:
            issues.append(f"{key}={val!r} disables agent token replay protection.")
    return len(issues) == 0, issues


def _run_solution(cfg: LakehouseConfig) -> int:
    uap_ok, uap_errs = validate_uap_policy_limits(
        rules=[
            {"effect": "ALLOW", "permissions": ["biglake.tables.get", "biglake.tables.list"]},
            {
                "effect": "DENY",
                "permissions": ["storage.objects.delete"],
                "excludedPrincipals": ["group:break-glass@acme.example.com"],
            },
        ],
        bound_resources=["folders/1001", "folders/1002"],
    )
    assert uap_ok and not uap_errs
    print(f"[PASS] UAP Preview validation: ok={uap_ok}")

    raw_loader = (
        "principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/"
        "workloadIdentityPools/etl/subject/raw-loader"
    )
    impact = evaluate_iam_refactor_impact(
        proposed_revocations=[
            ("group:retired-interns@acme.example.com", "storage.objects.get"),
            ("group:all-analysts@acme.example.com", "storage.objects.get"),
            (raw_loader, "storage.objects.get"),
        ],
        audit_log_access_90d=[
            {
                "principal": "group:all-analysts@acme.example.com",
                "permission": "storage.objects.get",
                "via_iceberg_rest": True,
            },
            {
                "principal": raw_loader,
                "permission": "storage.objects.get",
                "via_iceberg_rest": False,
            },
        ],
    )
    print(f"[PASS] Break-It #3 90-day impact report: {impact}")

    caa_ok, _ = validate_agent_caa_flags({})
    caa_bad, caa_issues = validate_agent_caa_flags({"GOOGLE_API_ENABLE_RUNTIME_BOUND_TOKEN": "false"})
    assert caa_ok and not caa_bad
    print(f"[PASS] Agent CAA defaults ok={caa_ok} | opt-out caught={caa_issues}")

    headers = build_iceberg_rest_headers(cfg.project_id, vended_credentials=True)
    assert headers["X-Iceberg-Access-Delegation"] == "vended-credentials"
    for res in probe_public_datasets(cfg):
        print(f"[LIVE REST PROBE] {res.warehouse} -> HTTP {res.status_code} (ok={res.ok})")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    return run_lesson_cli(
        lesson_id="02.2",
        title="Solution — Break-It #3 Remediation, UAP Validation & Agent CAA Guard",
        exec_tag="LIVE-CORE",
        steps=(
            ("Validate UAP rules & resource bindings", "Enforce <= 100 rules and <= 5 bound resources."),
            ("Evaluate 90-day IAM refactor impact", "Block revocation of active non-catalog GCS readers."),
            ("Verify Agent CAA mTLS + RFC 9449 DPoP defaults", "Reject runtime-bound token opt-out env flags."),
            ("Probe Iceberg REST with vended-credentials", "Send x-goog-user-project & access-delegation header."),
        ),
        argv=argv,
        live_runner=_run_solution,
        sql_path=SOLUTION_SQL_PATH,
    )


if __name__ == "__main__":
    sys.exit(main())
