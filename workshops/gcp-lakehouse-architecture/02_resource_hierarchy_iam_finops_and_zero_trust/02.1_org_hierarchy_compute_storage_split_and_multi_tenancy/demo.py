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
"""Lesson 02.1 Demo [LIVE-OPT-IN]: Org hierarchy, compute-storage split & multi-tenancy."""

from __future__ import annotations

import ipaddress
import math
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from lakehouse_lab.cli import run_lesson_cli
from lakehouse_lab.config import WORKSHOP_ROOT, LakehouseConfig
from lakehouse_lab.pricing import load_pricing

LESSON_DIR = Path(__file__).resolve().parent
DEMO_SQL_PATH = LESSON_DIR / "demo.sql"
HOURS_PER_MONTH = 730
SLOT_INCREMENT = 50


@dataclass(frozen=True, slots=True)
class TerraformContractReport:
    """Offline static verification result for opt-in hierarchy and Spark network modules."""

    org_module_present: bool
    spark_network_present: bool
    default_off_flags: dict[str, bool]
    zero_static_sa_keys: bool
    swp_subnet_cidr: str
    swp_subnet_valid: bool
    private_google_access_enabled: bool
    auto_create_network_disabled: bool

    @property
    def ok(self) -> bool:
        return (
            self.org_module_present
            and self.spark_network_present
            and all(self.default_off_flags.values())
            and self.zero_static_sa_keys
            and self.swp_subnet_valid
            and self.private_google_access_enabled
            and self.auto_create_network_disabled
        )


def _var_defaults_false(tf_text: str, var_name: str) -> bool:
    pattern = rf'variable\s+"{re.escape(var_name)}"\s*\{{([^}}]*)\}}'
    match = re.search(pattern, tf_text, re.DOTALL)
    return bool(match and re.search(r"\bdefault\s*=\s*false\b", match.group(1)))


def validate_opt_in_terraform_contracts(workshop_root: Path = WORKSHOP_ROOT) -> TerraformContractReport:
    """Inspect `infra/modules/org_hierarchy` and `infra/modules/spark_network` HCL contracts."""
    infra_dir = workshop_root / "infra"
    root_vars = (infra_dir / "variables.tf").read_text(encoding="utf-8")
    org_main_path = infra_dir / "modules" / "org_hierarchy" / "main.tf"
    spark_main_path = infra_dir / "modules" / "spark_network" / "main.tf"
    spark_vars_path = infra_dir / "modules" / "spark_network" / "variables.tf"

    org_main = org_main_path.read_text(encoding="utf-8") if org_main_path.is_file() else ""
    spark_main = spark_main_path.read_text(encoding="utf-8") if spark_main_path.is_file() else ""
    spark_vars = spark_vars_path.read_text(encoding="utf-8") if spark_vars_path.is_file() else ""

    cidr_match = re.search(
        r'variable\s+"swp_proxy_only_subnet_cidr"\s*\{[^}]*default\s*=\s*"([^"]+)"',
        spark_vars,
        re.DOTALL,
    )
    swp_cidr = cidr_match.group(1) if cidr_match else ""
    swp_valid = False
    if swp_cidr:
        net = ipaddress.ip_network(swp_cidr, strict=True)
        # Google Cloud Secure Web Proxy requires a regional proxy-only subnet of /23 or larger.
        swp_valid = net.version == 4 and net.prefixlen <= 23 and net.is_private

    combined = f"{org_main}\n{spark_main}"
    return TerraformContractReport(
        org_module_present=org_main_path.is_file(),
        spark_network_present=spark_main_path.is_file(),
        default_off_flags={
            "enable_org_hierarchy": _var_defaults_false(root_vars, "enable_org_hierarchy"),
            "enable_spark_network": _var_defaults_false(root_vars, "enable_spark_network"),
            "enable_secure_web_proxy": _var_defaults_false(spark_vars, "enable_secure_web_proxy"),
        },
        zero_static_sa_keys=("google_service_account_" + "key") not in combined,
        swp_subnet_cidr=swp_cidr,
        swp_subnet_valid=swp_valid,
        private_google_access_enabled="private_ip_google_access = true" in spark_main,
        auto_create_network_disabled=(
            "auto_create_network = false" in org_main
            and "auto_create_subnetworks = false" in spark_main
        ),
    )


def compare_multi_tenancy_reservation_cost(
    *,
    total_tenants: int = 100,
    tier1_silo_tenants: int = 5,
    min_slots_per_silo: int = 50,
    pool_concurrency_ratio: float = 0.12,
    edition: str = "enterprise",
) -> dict[str, float | int | str]:
    """Compare monthly BigQuery Edition fixed slot-baseline cost for Silo vs. Pool vs. Bridge."""
    if total_tenants < 1 or not (0 <= tier1_silo_tenants <= total_tenants):
        raise ValueError("total_tenants must be >= 1 and 0 <= tier1_silo_tenants <= total_tenants.")
    if min_slots_per_silo < SLOT_INCREMENT or min_slots_per_silo % SLOT_INCREMENT != 0:
        raise ValueError("min_slots_per_silo must be a positive multiple of 50 slots.")
    if not (0.0 < pool_concurrency_ratio <= 1.0):
        raise ValueError("pool_concurrency_ratio must be in (0.0, 1.0].")

    bq = load_pricing()["bigquery"]
    rate_key = f"edition_{edition}_slot_hour"
    if rate_key not in bq:
        raise ValueError(f"Unsupported edition {edition!r}; expected standard/enterprise/enterprise_plus.")
    slot_rate = float(bq[rate_key])

    silo_slots = total_tenants * min_slots_per_silo
    pure_pool_slots = (
        math.ceil((total_tenants * min_slots_per_silo * pool_concurrency_ratio) / SLOT_INCREMENT)
        * SLOT_INCREMENT
    )
    pooled_tenants = total_tenants - tier1_silo_tenants
    bridge_pool_slots = (
        math.ceil((pooled_tenants * min_slots_per_silo * pool_concurrency_ratio) / SLOT_INCREMENT)
        * SLOT_INCREMENT
        if pooled_tenants > 0
        else 0
    )
    bridge_slots = (tier1_silo_tenants * min_slots_per_silo) + bridge_pool_slots

    silo_usd = round(silo_slots * slot_rate * HOURS_PER_MONTH, 2)
    pool_usd = round(pure_pool_slots * slot_rate * HOURS_PER_MONTH, 2)
    bridge_usd = round(bridge_slots * slot_rate * HOURS_PER_MONTH, 2)
    bridge_savings_pct = round((1.0 - bridge_usd / silo_usd) * 100.0, 2)

    return {
        "edition": edition,
        "slot_rate_usd_hr": slot_rate,
        "silo_slots": silo_slots,
        "silo_monthly_usd": silo_usd,
        "pool_slots": pure_pool_slots,
        "pool_monthly_usd": pool_usd,
        "bridge_slots": bridge_slots,
        "bridge_monthly_usd": bridge_usd,
        "bridge_savings_vs_silo_pct": bridge_savings_pct,
    }


def _run_contract_checks(cfg: LakehouseConfig) -> int:
    report = validate_opt_in_terraform_contracts()
    print(f"Storage/Compute Region Spine: {cfg.region} (project={cfg.masked_project})")
    print(
        f"Opt-in Terraform Contracts: ok={report.ok} | flags={report.default_off_flags} | "
        f"swp_cidr={report.swp_subnet_cidr} (valid={report.swp_subnet_valid}) | "
        f"zero_sa_keys={report.zero_static_sa_keys}"
    )
    tco = compare_multi_tenancy_reservation_cost()
    print(
        f"Multi-Tenancy ({tco['edition']} @ ${tco['slot_rate_usd_hr']}/slot-hr, 100 tenants, 5 Tier-1): "
        f"Silo={tco['silo_slots']} slots (${tco['silo_monthly_usd']:,.2f}/mo) | "
        f"Bridge={tco['bridge_slots']} slots (${tco['bridge_monthly_usd']:,.2f}/mo, "
        f"-{tco['bridge_savings_vs_silo_pct']}%) | "
        f"Pool={tco['pool_slots']} slots (${tco['pool_monthly_usd']:,.2f}/mo)"
    )
    return 0 if report.ok else 1


def main(argv: Sequence[str] | None = None) -> int:
    steps = (
        (
            "Verify opt-in Terraform contracts",
            "Confirm org_hierarchy & spark_network default to false, zero static SA keys, and SWP /23 CIDR.",
        ),
        (
            "Validate Compute-vs.-Storage split",
            "Inspect caller-billed x-goog-user-project pattern isolating storage-host from domain-compute.",
        ),
        (
            "Model Silo vs. Pool vs. Bridge economics",
            "Calculate monthly BigQuery Edition fixed slot-baseline savings using dated pricing.json.",
        ),
        (
            "Validate companion SQL guardrails",
            "Check demo.sql Bridge schema, GRANT, internal single-org ROW ACCESS POLICY, and 4-part P.C.N.T view.",
        ),
    )
    return run_lesson_cli(
        lesson_id="02.1",
        title="Organization Hierarchy, Compute-vs.-Storage Split & Multi-Tenancy",
        exec_tag="LIVE-OPT-IN",
        steps=steps,
        argv=argv,
        prerequisite_note=(
            "Creating folders, split projects, Shared VPC, PSC, or SWP requires Organization Admin "
            "privileges and enabling `enable_org_hierarchy = true` / `enable_spark_network = true` "
            "in infra/terraform.tfvars. Running real offline Terraform and TCO contract checks."
        ),
        live_runner=_run_contract_checks,
        sql_path=DEMO_SQL_PATH,
    )


if __name__ == "__main__":
    sys.exit(main())
