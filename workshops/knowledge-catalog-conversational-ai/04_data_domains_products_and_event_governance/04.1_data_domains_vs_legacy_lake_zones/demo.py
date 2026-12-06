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
"""Lesson 04.1 demo: Preview Data Domains (REST v1 fallback) vs. legacy Dataplex Lake Zones."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import dataplex_v1  # noqa: E402
from kc_ai_lab.catalog_ops import (  # noqa: E402
    DATAPLEX_REST_BASE,
    build_data_domain_rest_request,
    invoke_dataplex_rest_v1,
)
from kc_ai_lab.config import AIP122_ID_RE, KcAiConfig, load_config, mask_identifier  # noqa: E402
from kc_ai_lab.datasets import RESTRICTED_TABLES, TRAP_TABLES  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.sanitizer import sanitize_text  # noqa: E402

DEMO_PLACEHOLDER_PROJECT = "your-gcp-project-id"
REQUIRED_APIS: tuple[str, ...] = ("dataplex.googleapis.com",)

MAX_DOMAIN_NESTING_LEVELS = 5
MAX_DIRECT_SUBDOMAINS = 50
MAX_DOMAINS_PER_REGION = 1000
MAX_RESOURCES_PER_DOMAIN = 500
STORAGE_ZONE_ANTIPATTERNS: frozenset[str] = frozenset(
    {"raw", "curated", "bronze", "silver", "gold", "landing", "staging"}
)


@dataclass(frozen=True, slots=True)
class DomainNode:
    """Declarative Data Domain or subdomain specification."""

    domain_id: str
    display_name: str
    description: str
    parent_id: str | None = None
    bound_tables: tuple[str, ...] = ()


def default_workshop_domains() -> list[DomainNode]:
    """Return the 3-level 4-vertical business Data Domain tree for `kc_ai_workshop`."""
    return [
        DomainNode(
            domain_id="enterprise-mesh",
            display_name="Enterprise Data Mesh",
            description="Root business-ownership domain across all four synthetic enterprise verticals.",
        ),
        DomainNode(
            domain_id="retail-commerce",
            display_name="Retail Commerce",
            description="Business domain owning merchandising, orders, and product margin.",
            parent_id="enterprise-mesh",
        ),
        DomainNode(
            domain_id="retail-orders-margin",
            display_name="Digital Orders & Margin",
            description="Owns certified retail orders fact table and Net Realized Margin KPIs.",
            parent_id="retail-commerce",
            bound_tables=("retail_fct_orders_certified", "thelook_products_copy"),
        ),
        DomainNode(
            domain_id="fintech-lending",
            display_name="FinTech & Lending",
            description="Business domain owning loan servicing, balances, and merchant risk.",
            parent_id="enterprise-mesh",
        ),
        DomainNode(
            domain_id="fintech-credit-risk",
            display_name="Credit Risk & Balances",
            description="Owns loan ledger delinquency buckets, EOD balances, and chargeback risk.",
            parent_id="fintech-lending",
            bound_tables=("fintech_loan_ledger", "fintech_acct_balances", "fintech_merchant_risk"),
        ),
        DomainNode(
            domain_id="insurance-claims",
            display_name="Insurance & Claims",
            description="Owns policy earned premium and actuarial claims loss-ratio governance.",
            parent_id="enterprise-mesh",
            bound_tables=("ins_policy_master",),
        ),
        DomainNode(
            domain_id="healthcare-ops",
            display_name="Healthcare Operations",
            description="Owns 100% synthetic non-PHI hospital encounter and readmission metrics.",
            parent_id="enterprise-mesh",
            bound_tables=("hc_encounters", "hc_readmission_flags", "hc_provider_dim"),
        ),
    ]


def validate_domain_tree(nodes: Sequence[DomainNode]) -> dict[str, int]:
    """Validate all 4 Data Domain quotas, AIP-122 IDs, cycles, and storage-zone antipatterns."""
    if len(nodes) > MAX_DOMAINS_PER_REGION:
        raise ValueError(
            f"Domain count {len(nodes)} exceeds regional cap ({MAX_DOMAINS_PER_REGION})."
        )
    by_id: dict[str, DomainNode] = {}
    children_count: Counter[str] = Counter()
    for node in nodes:
        if not AIP122_ID_RE.match(node.domain_id):
            raise ValueError(f"Domain ID {node.domain_id!r} violates lowercase AIP-122 syntax.")
        if node.domain_id in by_id:
            raise ValueError(f"Duplicate domain ID: {node.domain_id!r}.")
        tokens = set(node.domain_id.split("-"))
        if node.domain_id in STORAGE_ZONE_ANTIPATTERNS or tokens <= STORAGE_ZONE_ANTIPATTERNS:
            raise ValueError(
                f"Domain ID {node.domain_id!r} looks like a legacy Lake Zone (storage layout), "
                "not a business Data Domain."
            )
        if len(node.bound_tables) > MAX_RESOURCES_PER_DOMAIN:
            raise ValueError(
                f"Domain {node.domain_id!r} binds {len(node.bound_tables)} resources "
                f"(max {MAX_RESOURCES_PER_DOMAIN})."
            )
        forbidden = [t for t in node.bound_tables if t in TRAP_TABLES or t in RESTRICTED_TABLES]
        if forbidden:
            raise ValueError(
                f"Domain {node.domain_id!r} must not bind trap or restricted PII tables: {forbidden}."
            )
        by_id[node.domain_id] = node
        if node.parent_id:
            children_count[node.parent_id] += 1

    for parent_id, cnt in children_count.items():
        if parent_id not in by_id:
            raise ValueError(f"Unknown parent_id {parent_id!r}.")
        if cnt > MAX_DIRECT_SUBDOMAINS:
            raise ValueError(
                f"Parent domain {parent_id!r} has {cnt} direct subdomains "
                f"(max {MAX_DIRECT_SUBDOMAINS})."
            )

    max_depth = 0
    for node in nodes:
        depth = 1
        seen = {node.domain_id}
        curr = node.parent_id
        while curr is not None:
            if curr in seen:
                raise ValueError(f"Cycle detected in Data Domain hierarchy at {curr!r}.")
            seen.add(curr)
            depth += 1
            if depth > MAX_DOMAIN_NESTING_LEVELS:
                raise ValueError(
                    f"Domain {node.domain_id!r} exceeds {MAX_DOMAIN_NESTING_LEVELS}-level nesting cap."
                )
            curr = by_id[curr].parent_id
        max_depth = max(max_depth, depth)

    return {
        "total_domains": len(nodes),
        "max_depth": max_depth,
        "max_direct_subdomains": max(children_count.values(), default=0),
        "total_bound_tables": sum(len(n.bound_tables) for n in nodes),
    }


def build_domain_rest_requests(
    nodes: Sequence[DomainNode],
    *,
    project_id: str,
    location: str,
) -> list[dict[str, Any]]:
    """Build ordered parent-before-child REST v1 `POST .../dataDomains` payloads."""
    validate_domain_tree(nodes)
    requests: list[dict[str, Any]] = []
    for node in nodes:
        parent_resource = (
            f"projects/{project_id}/locations/{location.lower()}/dataDomains/{node.parent_id}"
            if node.parent_id
            else None
        )
        requests.append(
            build_data_domain_rest_request(
                project_id=project_id,
                location=location,
                domain_id=node.domain_id,
                display_name=node.display_name,
                description=node.description,
                parent_domain=parent_resource,
            )
        )
    return requests


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return deterministic Lesson 04.1 execution steps."""
    proj = cfg.masked_project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    return [
        f"1. Confirm `DataDomainServiceClient` present in SDK: {hasattr(dataplex_v1, 'DataDomainServiceClient')} (use REST v1 fallback)",
        "2. Validate 4-vertical domain tree against quotas (depth<=5, direct<=50, region<=1000, resources<=500)",
        "3. Reject legacy Lake Zone naming (`raw`/`curated`) and block trap/PII tables from general business domains",
        f"4. Build parent-before-child REST v1 payloads targeting `{proj}` in `{cfg.resource_region}`",
        "5. In live mode, list Preview `dataDomains` and optionally create/delete a temporary domain in `finally:`",
    ]


def run_dry_run(cfg: KcAiConfig) -> dict[str, Any]:
    """Validate domain tree quotas and emit REST v1 fallback request summaries offline."""
    project_id = cfg.project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    nodes = default_workshop_domains()
    stats = validate_domain_tree(nodes)
    reqs = build_domain_rest_requests(nodes, project_id=project_id, location=cfg.resource_region)
    return {
        "project": mask_identifier(project_id) if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT,
        "region": cfg.resource_region,
        "sdk_has_data_domain_client": hasattr(dataplex_v1, "DataDomainServiceClient"),
        "tree_stats": stats,
        "quotas": {
            "max_nesting_levels": MAX_DOMAIN_NESTING_LEVELS,
            "max_direct_subdomains": MAX_DIRECT_SUBDOMAINS,
            "max_domains_per_region": MAX_DOMAINS_PER_REGION,
            "max_resources_per_domain": MAX_RESOURCES_PER_DOMAIN,
        },
        "rest_requests_count": len(reqs),
        "sample_endpoint_suffix": reqs[0]["url"].split("/v1/", 1)[-1],
        "sample_subdomain_has_parent": "parentDomain" in reqs[2]["json"],
    }


def run_live(cfg: KcAiConfig, *, create_temp: bool = False) -> int:
    """Probe Preview REST v1 `dataDomains` and clean up any temporary domain in `finally:`."""
    list_req = {
        "method": "GET",
        "url": f"{DATAPLEX_REST_BASE}/projects/{cfg.project_id}/locations/{cfg.resource_region}/dataDomains",
    }
    try:
        resp = invoke_dataplex_rest_v1(list_req, cfg)
        existing = resp.get("dataDomains", [])
        print(f"[04.1][live] Listed {len(existing)} existing Data Domain(s) in {cfg.resource_region}.")
    except Exception as exc:
        print(
            "[04.1][live] Preview dataDomains list notice: "
            f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
        )
        return 0

    if not create_temp:
        return 0

    temp_id = f"kc-ai-l041-tmp-{uuid.uuid4().hex[:8]}"
    created = False
    try:
        req = build_data_domain_rest_request(
            project_id=cfg.project_id,
            location=cfg.resource_region,
            domain_id=temp_id,
            display_name="KC AI Temporary Domain",
            description="Ephemeral Lesson 04.1 verification domain.",
        )
        invoke_dataplex_rest_v1(req, cfg)
        created = True
        print(f"[04.1][live] Created temporary Data Domain: {temp_id}")
    except Exception as exc:
        print(
            "[04.1][live] Preview dataDomains create notice: "
            f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
        )
    finally:
        if created:
            del_req = {
                "method": "DELETE",
                "url": (
                    f"{DATAPLEX_REST_BASE}/projects/{cfg.project_id}"
                    f"/locations/{cfg.resource_region}/dataDomains/{temp_id}"
                ),
            }
            try:
                invoke_dataplex_rest_v1(del_req, cfg)
                print(f"[04.1][cleanup] Deleted temporary Data Domain: {temp_id}")
            except Exception as exc:
                print(
                    "[04.1][cleanup][warn] Could not delete Data Domain: "
                    f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
                )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 04.1: Data Domains (REST v1) vs. Legacy Lake Zones."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print execution plan and exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate 4-vertical domain quotas and REST v1 payloads offline.",
    )
    parser.add_argument(
        "--create-temp",
        action="store_true",
        help="In live mode, create and immediately delete one temporary Data Domain.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        if args.print_plan:
            print("[04.1][plan]")
            for step in build_plan(cfg):
                print(f"  {step}")
        if args.dry_run:
            print(json.dumps(run_dry_run(cfg), indent=2))
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True, required_apis=REQUIRED_APIS)
    return run_live(cfg, create_temp=args.create_temp)


if __name__ == "__main__":
    raise SystemExit(main())
