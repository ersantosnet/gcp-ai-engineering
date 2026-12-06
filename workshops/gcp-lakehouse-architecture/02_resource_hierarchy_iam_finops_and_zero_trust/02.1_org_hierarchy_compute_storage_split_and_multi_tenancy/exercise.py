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
"""Lesson 02.1 Exercise [LIVE-OPT-IN]: Multi-tenancy classifier & SWP proxy subnet validator."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from lakehouse_lab.cli import run_lesson_cli

LESSON_DIR = Path(__file__).resolve().parent
EXERCISE_SQL_PATH = LESSON_DIR / "exercise.sql"
TenantArchetype = Literal["silo", "pool", "bridge", "clean_room"]


def classify_tenant_archetype(
    *,
    external_org_sql_access: bool,
    requires_dedicated_ekm: bool,
    annual_contract_usd: float,
    total_platform_tenants: int,
) -> TenantArchetype:
    """Select the safest multi-tenancy pattern for a tenant onboarding request.

    TODO:
    1. If `external_org_sql_access` is True and `requires_dedicated_ekm` is False, return
       `"clean_room"` (never expose shared-table BigQuery RLS across untrusted external orgs).
    2. If `requires_dedicated_ekm` is True or `annual_contract_usd >= 250_000`, return `"silo"`.
    3. If `total_platform_tenants >= 50`, return `"bridge"` (Tier-1 dedicated + long-tail pooled).
    4. Otherwise return `"pool"` for small internal single-org teams.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: implement classify_tenant_archetype() in 02.1/exercise.py"
    )


def validate_swp_proxy_cidr(cidr: str, *, spark_subnet_cidr: str) -> tuple[bool, str]:
    """Validate that a Secure Web Proxy proxy-only subnet is RFC 1918 IPv4, <= /23, non-overlapping.

    TODO:
    1. Parse both CIDRs strictly with `ipaddress.ip_network(..., strict=True)`.
    2. Reject IPv6, public ranges, prefix lengths narrower than `/23` (`prefixlen > 23`),
       or any overlap with `spark_subnet_cidr`.
    3. Return `(True, "ok")` when valid or `(False, reason)` when invalid.
    """
    raise NotImplementedError(
        "EXERCISE_STUB: implement validate_swp_proxy_cidr() in 02.1/exercise.py"
    )


def main(argv: Sequence[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if "--print-plan" in argv or "--dry-run" in argv:
        return run_lesson_cli(
            lesson_id="02.1",
            title="Exercise — Multi-Tenancy Classifier & SWP Subnet Validator",
            exec_tag="LIVE-OPT-IN",
            steps=(
                ("TODO 1", "Implement classify_tenant_archetype() preventing cross-org RLS reuse."),
                ("TODO 2", "Implement validate_swp_proxy_cidr() enforcing IPv4 RFC 1918 <= /23 non-overlap."),
                ("TODO 3", "Complete the single-org internal ROW ACCESS POLICY filter in exercise.sql."),
            ),
            argv=argv,
            sql_path=EXERCISE_SQL_PATH,
        )
    classify_tenant_archetype(
        external_org_sql_access=True,
        requires_dedicated_ekm=False,
        annual_contract_usd=120_000.0,
        total_platform_tenants=200,
    )
    validate_swp_proxy_cidr("10.30.16.0/23", spark_subnet_cidr="10.30.0.0/20")
    return 0


if __name__ == "__main__":
    sys.exit(main())
