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
"""Lesson 04.2 demo: DataProductServiceClient, contracts & Governance Workflow ChangeRequests."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import dataplex_v1  # noqa: E402
from kc_ai_lab.catalog_ops import (  # noqa: E402
    build_bigquery_entry_name,
    build_change_request_rest_request,
    invoke_dataplex_rest_v1,
)
from kc_ai_lab.config import KcAiConfig, load_config, mask_identifier  # noqa: E402
from kc_ai_lab.datasets import RESTRICTED_TABLES, TRAP_TABLES  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.sanitizer import sanitize_text  # noqa: E402

DEMO_PLACEHOLDER_PROJECT = "your-gcp-project-id"
REQUIRED_APIS: tuple[str, ...] = ("dataplex.googleapis.com",)

MAX_ASSETS_PER_PRODUCT = 50
MAX_ACCESS_GROUPS_PER_PRODUCT = 3
CHANGE_REQUEST_TTL_DAYS = 90


def build_retail_data_product(
    *,
    project_id: str,
    owner_email: str = "retail-data-stewards@example.com",
    include_stewards_group: bool = True,
) -> dataplex_v1.DataProduct:
    """Build a compliant `DataProduct` protobuf (`<= 3` access groups, group-owned)."""
    groups: dict[str, dataplex_v1.DataProduct.AccessGroup] = {
        "analysts": dataplex_v1.DataProduct.AccessGroup(
            id="analysts",
            display_name="BI & Financial Analysts",
            description="Read-only access to certified retail margin tables.",
            principal=dataplex_v1.DataProduct.Principal(
                google_group="retail-analysts@example.com"
            ),
        ),
        "ai-agents": dataplex_v1.DataProduct.AccessGroup(
            id="ai-agents",
            display_name="Conversational Analytics Agents",
            description="Service account running gated read-only NL2SQL queries.",
            principal=dataplex_v1.DataProduct.Principal(
                service_account=f"kc-ai-agent@{project_id}.iam.gserviceaccount.com"
            ),
        ),
    }
    if include_stewards_group:
        groups["stewards"] = dataplex_v1.DataProduct.AccessGroup(
            id="stewards",
            display_name="Retail Data Stewards",
            description="Metadata attestation and quality review group.",
            principal=dataplex_v1.DataProduct.Principal(
                google_group="retail-data-stewards@example.com"
            ),
        )
    if len(groups) > MAX_ACCESS_GROUPS_PER_PRODUCT:
        raise ValueError(
            f"DataProduct supports at most {MAX_ACCESS_GROUPS_PER_PRODUCT} access groups."
        )
    return dataplex_v1.DataProduct(
        display_name="Retail Net Realized Margin Product",
        description=(
            "Certified GOLD retail orders and product dimensions for Net Realized Margin KPIs "
            "(excludes Cancelled/Returned rows and tmp_retail_revenue_dump_v2)."
        ),
        owner_emails=[owner_email],
        labels={"workshop": "kc-ai", "lesson": "04-2", "domain": "retail-commerce"},
        access_groups=groups,
    )


def build_data_assets(
    *,
    project_id: str,
    dataset: str,
    tables: Sequence[str],
    access_group_ids: Sequence[str],
) -> list[tuple[str, dataplex_v1.DataAsset]]:
    """Build validated `DataAsset` protos (`<= 50` assets, blocking trap/PII tables)."""
    if not (1 <= len(tables) <= MAX_ASSETS_PER_PRODUCT):
        raise ValueError(
            f"Asset count {len(tables)} outside [1, {MAX_ASSETS_PER_PRODUCT}]."
        )
    assets: list[tuple[str, dataplex_v1.DataAsset]] = []
    for table in tables:
        if table in TRAP_TABLES or table in RESTRICTED_TABLES:
            raise ValueError(
                f"Refusing to bundle trap or RESTRICTED_PII table {table!r} in a general DataProduct."
            )
        asset_id = table.replace("_", "-")
        configs = {
            gid: dataplex_v1.DataAsset.AccessGroupConfig(
                iam_roles=[
                    "roles/bigquery.metadataViewer"
                    if gid == "stewards"
                    else "roles/bigquery.dataViewer"
                ]
            )
            for gid in access_group_ids
        }
        assets.append(
            (
                asset_id,
                dataplex_v1.DataAsset(
                    resource=(
                        f"//bigquery.googleapis.com/projects/{project_id}"
                        f"/datasets/{dataset}/tables/{table}"
                    ),
                    access_group_configs=configs,
                ),
            )
        )
    return assets


def build_contract_aspects() -> dict[str, Mapping[str, Any]]:
    """Return canonical `refresh-cadence` and Gemini `overview` contract aspect payloads."""
    return {
        "refresh-cadence": {
            "frequency": "DAILY",
            "sla_utc": "06:00Z",
            "grace_window_hours": 2,
            "freshness_dq_rule": "recent-orders-freshness",
        },
        "dataplex-types.global.overview": {
            "content": (
                "## Retail Net Realized Margin Contract\n"
                "- **Certified Grain:** One row per `order_id` joined to `thelook_products_copy`.\n"
                "- **Formula:** `SUM((sale_price - unit_cost) * quantity)` excluding "
                "`Cancelled` and `Returned`.\n"
                "- **Do Not Use:** `tmp_retail_revenue_dump_v2` (duplicate rows) or "
                "`thelook_users_copy` (`RESTRICTED_PII`).\n"
                "- **Refresh Cadence:** Daily by `06:00 UTC`."
            )
        },
    }


def build_overview_change_request(
    *,
    project_id: str,
    bq_location: str,
    resource_region: str,
    dataset: str,
    table: str,
) -> tuple[dataplex_v1.ChangeRequest, dict[str, Any]]:
    """Build both the verified `ChangeRequest` proto and REST v1 fallback payload."""
    entry_name = build_bigquery_entry_name(project_id, bq_location, dataset, table)
    contracts = build_contract_aspects()
    overview_md = str(contracts["dataplex-types.global.overview"]["content"])
    summary = "Attach daily 06:00 UTC refresh-cadence and Net Realized Margin contract overview."

    proto_cr = dataplex_v1.ChangeRequest(
        justification=summary,
        resource=entry_name,
        change_type=dataplex_v1.ChangeRequest.ChangeType.UPDATE_ENTRY,
        labels={"workshop": "kc-ai", "lesson": "04-2"},
    )
    rest_cr = build_change_request_rest_request(
        project_id=project_id,
        location=resource_region,
        entry_name=entry_name,
        proposed_overview=overview_md,
        summary=summary,
    )
    return proto_cr, rest_cr


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return deterministic Lesson 04.2 execution steps."""
    proj = cfg.masked_project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    return [
        f"1. Build `DataProduct` for `{proj}` (`<= 3` access groups, `<= 50` certified assets)",
        "2. Attach `refresh-cadence` and `dataplex-types.global.overview` contract specs",
        f"3. Validate `dataplex_v1.ChangeRequest` proto and REST v1 fallback (`ApprovalWorkflowServiceClient` present={hasattr(dataplex_v1, 'ApprovalWorkflowServiceClient')}, 90-day TTL)",
        "4. Record Preview compliance limits (Governance Workflows: no CMEK, no VPC-SC)",
        "5. In live mode, list Data Products and optionally run `validate_only=True` creation check",
    ]


def run_dry_run(cfg: KcAiConfig) -> dict[str, Any]:
    """Validate DataProduct, DataAssets, contracts, and ChangeRequest payloads offline."""
    project_id = cfg.project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    product = build_retail_data_product(project_id=project_id)
    assets = build_data_assets(
        project_id=project_id,
        dataset=cfg.bq_dataset,
        tables=("retail_fct_orders_certified", "thelook_products_copy"),
        access_group_ids=list(product.access_groups.keys()),
    )
    proto_cr, rest_cr = build_overview_change_request(
        project_id=project_id,
        bq_location=cfg.bq_location,
        resource_region=cfg.resource_region,
        dataset=cfg.bq_dataset,
        table="retail_fct_orders_certified",
    )
    return {
        "project": mask_identifier(project_id) if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT,
        "sdk_has_data_product_client": hasattr(dataplex_v1, "DataProductServiceClient"),
        "sdk_has_approval_workflow_client": hasattr(dataplex_v1, "ApprovalWorkflowServiceClient"),
        "sdk_has_change_request_proto": hasattr(dataplex_v1, "ChangeRequest"),
        "access_group_count": len(product.access_groups),
        "max_access_groups": MAX_ACCESS_GROUPS_PER_PRODUCT,
        "asset_count": len(assets),
        "max_assets": MAX_ASSETS_PER_PRODUCT,
        "asset_ids": [aid for aid, _ in assets],
        "change_request_type": proto_cr.change_type.name,
        "change_request_ttl_days": CHANGE_REQUEST_TTL_DAYS,
        "change_request_rest_suffix": rest_cr["url"].split("/v1/", 1)[-1],
        "governance_workflows_preview_compliance": {"cmek": False, "vpc_sc": False},
    }


def run_live(cfg: KcAiConfig, *, submit_change_request: bool = False) -> int:
    """List live Data Products and run non-destructive `validate_only=True` checks."""
    from google.api_core.client_options import ClientOptions
    from google.api_core.exceptions import GoogleAPICallError

    client = dataplex_v1.DataProductServiceClient(
        client_options=ClientOptions(quota_project_id=cfg.project_id)
    )
    parent = f"projects/{cfg.project_id}/locations/{cfg.resource_region}"
    try:
        products = list(client.list_data_products(parent=parent))
        print(f"[04.2][live] Found {len(products)} existing Data Product(s) in {cfg.resource_region}.")
    except GoogleAPICallError as exc:
        print(
            "[04.2][live] list_data_products notice: "
            f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
        )

    product = build_retail_data_product(project_id=cfg.project_id)
    product_id = f"kc-ai-l042-dp-{uuid.uuid4().hex[:8]}"
    try:
        client.create_data_product(
            request=dataplex_v1.CreateDataProductRequest(
                parent=parent,
                data_product_id=product_id,
                data_product=product,
                validate_only=True,
            )
        )
        print(f"[04.2][live] create_data_product(validate_only=True) passed for {product_id}")
    except GoogleAPICallError as exc:
        print(
            "[04.2][live] create_data_product validate_only notice: "
            f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
        )

    if submit_change_request:
        _, rest_cr = build_overview_change_request(
            project_id=cfg.project_id,
            bq_location=cfg.bq_location,
            resource_region=cfg.resource_region,
            dataset=cfg.bq_dataset,
            table="retail_fct_orders_certified",
        )
        rest_cr["url"] = f"{rest_cr['url']}?validateOnly=true"
        try:
            invoke_dataplex_rest_v1(rest_cr, cfg)
            print("[04.2][live] Preview changeRequests validateOnly passed.")
        except Exception as exc:
            print(
                "[04.2][live] Preview changeRequests notice: "
                f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
            )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 04.2: Data Products, Contracts & Governance Workflows."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print execution plan and exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate DataProduct, DataAsset, contracts, and ChangeRequest payloads offline.",
    )
    parser.add_argument(
        "--submit-change-request",
        action="store_true",
        help="In live mode, send validateOnly=true to Preview REST v1 changeRequests.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        if args.print_plan:
            print("[04.2][plan]")
            for step in build_plan(cfg):
                print(f"  {step}")
        if args.dry_run:
            print(json.dumps(run_dry_run(cfg), indent=2))
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True, required_apis=REQUIRED_APIS)
    return run_live(cfg, submit_change_request=args.submit_change_request)


if __name__ == "__main__":
    raise SystemExit(main())
