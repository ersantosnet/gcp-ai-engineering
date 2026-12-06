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
"""Lesson 02.1 Solution [LIVE-OPT-IN]: Multi-tenancy classifier & SWP proxy subnet validator."""

from __future__ import annotations

import ipaddress
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from lakehouse_lab.cli import run_lesson_cli
from lakehouse_lab.config import LakehouseConfig

LESSON_DIR = Path(__file__).resolve().parent
SOLUTION_SQL_PATH = LESSON_DIR / "solution.sql"
TenantArchetype = Literal["silo", "pool", "bridge", "clean_room"]


def classify_tenant_archetype(
    *,
    external_org_sql_access: bool,
    requires_dedicated_ekm: bool,
    annual_contract_usd: float,
    total_platform_tenants: int,
) -> TenantArchetype:
    """Select the safest multi-tenancy archetype while blocking cross-org shared-table RLS."""
    if annual_contract_usd < 0 or total_platform_tenants < 1:
        raise ValueError("annual_contract_usd must be >= 0 and total_platform_tenants >= 1.")
    if requires_dedicated_ekm:
        return "silo"
    if external_org_sql_access:
        # Cross-organization SQL consumers must never rely on shared-table RLS (side-channel risk).
        return "clean_room"
    if annual_contract_usd >= 250_000.0:
        return "silo"
    if total_platform_tenants >= 50:
        return "bridge"
    return "pool"


def validate_swp_proxy_cidr(cidr: str, *, spark_subnet_cidr: str) -> tuple[bool, str]:
    """Validate an RFC 1918 IPv4 regional managed proxy-only subnet (`/23` or larger)."""
    try:
        swp_net = ipaddress.ip_network(cidr.strip(), strict=True)
        spark_net = ipaddress.ip_network(spark_subnet_cidr.strip(), strict=True)
    except ValueError as exc:
        return False, f"Invalid CIDR specification: {exc}"

    if swp_net.version != 4 or spark_net.version != 4:
        return False, "Both Secure Web Proxy and Spark subnets must use IPv4."
    if not swp_net.is_private:
        return False, f"Proxy-only subnet {swp_net} must be RFC 1918 private."
    if swp_net.prefixlen > 23:
        return (
            False,
            f"Proxy-only subnet {swp_net} is too small (/{swp_net.prefixlen}); require /23 or larger.",
        )
    if swp_net.overlaps(spark_net):
        return False, f"Proxy-only subnet {swp_net} overlaps Spark subnet {spark_net}."
    return True, "ok"


def audit_split_project_topology(
    *,
    storage_project: str,
    compute_project: str,
    compute_roles_on_storage: Sequence[str],
) -> tuple[bool, list[str]]:
    """Ensure storage and compute projects are separated and compute holds zero admin roles on storage."""
    findings: list[str] = []
    if storage_project.strip() == compute_project.strip():
        findings.append("Storage and compute share the same project ID; split for billing/quota isolation.")
    forbidden = {
        "roles/owner",
        "roles/editor",
        "roles/bigquery.admin",
        "roles/storage.admin",
        "roles/storage.objectViewer",
    }
    for role in compute_roles_on_storage:
        if role in forbidden:
            findings.append(
                f"Disallowed role {role!r} granted directly to compute principal on storage project."
            )
    return len(findings) == 0, findings


def _run_solution_checks(cfg: LakehouseConfig) -> int:
    scenarios = [
        ("External partner SQL", True, False, 120_000.0, 200, "clean_room"),
        ("Sovereign bank (Cloud EKM)", False, True, 90_000.0, 200, "silo"),
        ("Tier-1 internal whale", False, False, 400_000.0, 200, "silo"),
        ("Mid-market SaaS tenant", False, False, 40_000.0, 200, "bridge"),
        ("Small internal team", False, False, 20_000.0, 12, "pool"),
    ]
    for label, ext, ekm, acv, total, expected in scenarios:
        actual = classify_tenant_archetype(
            external_org_sql_access=ext,
            requires_dedicated_ekm=ekm,
            annual_contract_usd=acv,
            total_platform_tenants=total,
        )
        assert actual == expected, f"{label}: got {actual}, expected {expected}"
        print(f"  [PASS] {label:<28} -> {actual}")

    ok_cidr, msg_cidr = validate_swp_proxy_cidr("10.30.16.0/23", spark_subnet_cidr="10.30.0.0/20")
    bad_cidr, bad_msg = validate_swp_proxy_cidr("10.30.16.0/26", spark_subnet_cidr="10.30.0.0/20")
    print(f"  [PASS] SWP /23 valid={ok_cidr} ({msg_cidr}) | /26 rejected={not bad_cidr} ({bad_msg})")

    split_ok, split_issues = audit_split_project_topology(
        storage_project=f"{cfg.project_id}-storage",
        compute_project=f"{cfg.project_id}-compute-retail",
        compute_roles_on_storage=("roles/biglake.viewer",),
    )
    print(f"  [PASS] Split-project least-privilege audit: ok={split_ok}, findings={split_issues}")
    return 0 if (ok_cidr and not bad_cidr and split_ok) else 1


def main(argv: Sequence[str] | None = None) -> int:
    return run_lesson_cli(
        lesson_id="02.1",
        title="Solution — Multi-Tenancy Classifier, SWP Subnet & Split-Project Audit",
        exec_tag="LIVE-OPT-IN",
        steps=(
            ("Classify 5 tenant scenarios", "Enforce Clean Rooms for external SQL and Silo for EKM."),
            ("Validate SWP proxy-only CIDRs", "Accept RFC 1918 /23 non-overlapping; reject /26."),
            ("Audit split-project IAM", "Verify zero admin or direct objectViewer grants on storage host."),
            ("Validate solution.sql", "Check Bridge dataset, GRANT, internal RLS, and 4-part P.C.N.T view."),
        ),
        argv=argv,
        prerequisite_note=(
            "Opt-in organization folders and Shared VPC require `enable_org_hierarchy = true` and "
            "`enable_spark_network = true`; running local architecture contract verification."
        ),
        live_runner=_run_solution_checks,
        sql_path=SOLUTION_SQL_PATH,
    )


if __name__ == "__main__":
    sys.exit(main())
