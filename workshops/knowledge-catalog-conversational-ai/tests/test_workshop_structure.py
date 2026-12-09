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
"""Structural sanity tests for workshop hubs, skills, fixtures, and module layout."""

from __future__ import annotations

import json
import re
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_MODULES: tuple[str, ...] = (
    "01_catalog_foundations_and_ai_context_model",
    "02_business_glossaries_relationships_and_context_sets",
    "03_data_quality_profiling_insights_and_lineage",
    "04_data_domains_products_and_event_governance",
    "05_managed_connectivity_and_cross_cloud_federation",
    "06_conversational_analytics_and_bigquery_data_agents",
    "07_gemini_enterprise_federated_search_and_a2a",
    "08_adk_agents_hosted_mcp_and_safety_gates",
    "09_eval_finops_context_testing_and_capstone",
)


def test_core_files_and_skills_present() -> None:
    for rel in (
        "README.md",
        "INSTRUCTOR_GUIDE.md",
        "pyproject.toml",
        ".env.example",
        ".gitignore",
        "00_setup_and_knowledge_catalog_compass.ipynb",
        "skills/knowledge-catalog-governance/SKILL.md",
        "skills/data-context-verifier/SKILL.md",
        "references/README.md",
        "data/kc_ai_docs_urls.json",
        "data/seed_kc_mesh.sql",
        "data/eval_golden_20.jsonl",
    ):
        assert (WORKSHOP_ROOT / rel).is_file(), f"Missing required file: {rel}"
    assert not (WORKSHOP_ROOT / "kc_ai_lab" / "offline.py").exists()


def test_modules_and_hub_directories_present() -> None:
    for mod in EXPECTED_MODULES:
        assert (WORKSHOP_ROOT / mod / "README.md").is_file(), f"Missing {mod}/README.md"
    for hub in ("lectures", "architectures", "cheatsheets", "slides", "references"):
        assert (WORKSHOP_ROOT / hub / "README.md").is_file(), f"Missing {hub}/README.md"
    manifest = json.loads((WORKSHOP_ROOT / "data" / "kc_ai_docs_urls.json").read_text(encoding="utf-8"))
    assert manifest["http_verified"] is True and len(manifest["urls"]) == 471


def _extract_hcl_block(hcl_text: str, header_pattern: str) -> str:
    match = re.search(header_pattern, hcl_text)
    assert match is not None, f"Missing HCL block matching {header_pattern!r}"
    depth = 1
    idx = match.end()
    while idx < len(hcl_text) and depth > 0:
        ch = hcl_text[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        idx += 1
    assert depth == 0, f"Unclosed HCL block matching {header_pattern!r}"
    return hcl_text[match.end() : idx - 1]


def test_terraform_notebook_apis_and_network_invariants() -> None:
    """Verify BigQuery Studio APIs, default PGA VPC, opt-in Cloud NAT, validations, and guarded outputs."""
    infra_dir = WORKSHOP_ROOT / "infra"
    main_tf = (infra_dir / "main.tf").read_text(encoding="utf-8")
    vars_tf = (infra_dir / "variables.tf").read_text(encoding="utf-8")
    outputs_tf = (infra_dir / "outputs.tf").read_text(encoding="utf-8")

    # 1. Core APIs include notebook services and compute.googleapis.com is not duplicated in optional_apis
    core_apis_match = re.search(r"core_workshop_apis\s*=\s*toset\(\[(.*?)\]\)", main_tf, re.DOTALL)
    assert core_apis_match is not None, "Missing local.core_workshop_apis in infra/main.tf"
    core_apis_block = core_apis_match.group(1)
    for api in (
        "compute.googleapis.com",
        "dataform.googleapis.com",
        "bigqueryunified.googleapis.com",
    ):
        assert f'"{api}"' in core_apis_block, f"{api} missing from local.core_workshop_apis"

    optional_apis_match = re.search(r"optional_apis\s*=\s*setunion\((.*?)\n\s*\)", main_tf, re.DOTALL)
    assert optional_apis_match is not None, "Missing local.optional_apis in infra/main.tf"
    assert "compute.googleapis.com" not in optional_apis_match.group(1), (
        "compute.googleapis.com must not be duplicated in local.optional_apis"
    )
    assert re.search(
        r"provision_notebook_network\s*=\s*var\.create_notebook_network\s*\|\|\s*var\.enable_network_pga",
        main_tf,
    )

    # 2. Variable defaults and validation blocks
    create_net_block = _extract_hcl_block(vars_tf, r'\bvariable\s+"create_notebook_network"\s*\{')
    assert re.search(r"\bdefault\s*=\s*true\b", create_net_block) is not None

    for opt_false_var in ("enable_network_pga", "enable_vpc_flow_logs"):
        block = _extract_hcl_block(vars_tf, rf'\bvariable\s+"{opt_false_var}"\s*\{{')
        assert re.search(r"\bdefault\s*=\s*false\b", block) is not None

    project_id_block = _extract_hcl_block(vars_tf, r'\bvariable\s+"project_id"\s*\{')
    assert "validation" in project_id_block
    assert "your-gcp-project-id" in project_id_block
    assert r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$" in project_id_block

    subnet_cidr_block = _extract_hcl_block(vars_tf, r'\bvariable\s+"subnet_cidr"\s*\{')
    assert "validation" in subnet_cidr_block
    assert "cidrnetmask(var.subnet_cidr)" in subnet_cidr_block
    assert "192" in subnet_cidr_block and "172" in subnet_cidr_block and "10" in subnet_cidr_block
    assert "2[0-8]" in subnet_cidr_block

    # 3. VPC, subnet (with dynamic log_config), subnet-scoped IAM, Cloud Router, and Cloud NAT
    vpc_block = _extract_hcl_block(main_tf, r'\bresource\s+"google_compute_network"\s+"pga_vpc"\s*\{')
    assert "local.provision_notebook_network ? 1 : 0" in vpc_block
    assert re.search(r"\bauto_create_subnetworks\s*=\s*false\b", vpc_block) is not None

    subnet_block = _extract_hcl_block(
        main_tf, r'\bresource\s+"google_compute_subnetwork"\s+"pga_subnet"\s*\{'
    )
    assert "local.provision_notebook_network ? 1 : 0" in subnet_block
    assert re.search(r"\bprivate_ip_google_access\s*=\s*true\b", subnet_block) is not None
    assert 'dynamic "log_config"' in subnet_block
    assert "var.enable_vpc_flow_logs" in subnet_block

    sub_iam_block = _extract_hcl_block(
        main_tf,
        r'\bresource\s+"google_compute_subnetwork_iam_member"\s+"active_principal_network_user"\s*\{',
    )
    assert 'role       = "roles/compute.networkUser"' in sub_iam_block or (
        re.search(r'\brole\s*=\s*"roles/compute\.networkUser"', sub_iam_block) is not None
    )
    assert "var.active_principal_member" in sub_iam_block
    assert "local.provision_notebook_network" in sub_iam_block

    router_block = _extract_hcl_block(
        main_tf, r'\bresource\s+"google_compute_router"\s+"pga_router"\s*\{'
    )
    assert "var.enable_network_pga ? 1 : 0" in router_block

    nat_block = _extract_hcl_block(
        main_tf, r'\bresource\s+"google_compute_router_nat"\s+"pga_nat"\s*\{'
    )
    assert "var.enable_network_pga ? 1 : 0" in nat_block
    assert re.search(r'\bnat_ip_allocate_option\s*=\s*"AUTO_ONLY"', nat_block) is not None
    assert (
        re.search(
            r'\bsource_subnetwork_ip_ranges_to_nat\s*=\s*"LIST_OF_SUBNETWORKS"', nat_block
        )
        is not None
    )
    assert "google_compute_subnetwork.pga_subnet[0].id" in nat_block
    assert '"ALL_IP_RANGES"' in nat_block
    assert re.search(r"\benable\s*=\s*true\b", nat_block) is not None
    assert re.search(r'\bfilter\s*=\s*"ERRORS_ONLY"', nat_block) is not None

    # 4. Guarded network outputs
    for out_name in (
        "notebook_vpc_name",
        "notebook_subnet_name",
        "notebook_subnet_id",
        "cloud_nat_enabled",
    ):
        out_block = _extract_hcl_block(outputs_tf, rf'\boutput\s+"{out_name}"\s*\{{')
        assert re.search(r"length\([^)]+\)\s*>\s*0", out_block) is not None, (
            f"output {out_name!r} must be guarded with length(...) > 0"
        )
