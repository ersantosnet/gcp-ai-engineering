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
"""Lesson 05.3: SAP BDC (Preview) ORD/CSN harvesting, BigLake Delta Sharing & keyless WIF check."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parent.parent
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.config import load_config, mask_identifier  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402

SAP_SPEC_PATH: Path = WORKSHOP_ROOT / "data" / "connector_specs" / "sap_bdc_csn_delta_sharing.json"
DEFAULT_DRY_RUN_PROJECT: str = "example-kc-project"

FORBIDDEN_STATIC_KEY_FIELDS: frozenset[str] = frozenset(
    {
        "private_key",
        "private_key_id",
        "service_account_key",
        "service_account_json",
        "sa_key_path",
        "key_file",
        "credentials_json",
    }
)
CSN_TYPE_MAP: dict[str, str] = {
    "cds.String": "STRING",
    "cds.UUID": "STRING",
    "cds.Integer": "INT64",
    "cds.Integer64": "INT64",
    "cds.Decimal": "NUMERIC",
    "cds.Double": "FLOAT64",
    "cds.Boolean": "BOOL",
    "cds.Date": "DATE",
    "cds.Timestamp": "TIMESTAMP",
}
_SECRET_VERSION_RE = re.compile(
    r"^projects/[A-Za-z0-9_${}-]+/secrets/[a-zA-Z0-9_-]+/versions/(?:latest|\d+)$"
)

# Canonical CSN entity descriptors corresponding to the blueprint's `csn_packages`.
CANONICAL_CSN_DEFINITIONS: dict[str, dict[str, Any]] = {
    "sap.s4.finance.gl": {
        "entity": "sap.s4.finance.gl.JournalEntryItem",
        "ordId": "sap.s4:dataProduct:JournalEntryItem:v1",
        "label": "S/4HANA General Ledger Journal Entry Item",
        "description": "Zero-copy SAP BDC general ledger items preserving company code and currency annotations.",
        "elements": {
            "company_code": {"type": "cds.String", "key": True, "@EndUserText.label": "Company Code"},
            "fiscal_year": {"type": "cds.Integer", "key": True, "@EndUserText.label": "Fiscal Year"},
            "journal_entry_id": {"type": "cds.String", "key": True, "@EndUserText.label": "Journal Entry ID"},
            "posting_date": {"type": "cds.Date", "@EndUserText.label": "Posting Date"},
            "company_currency": {"type": "cds.String", "@EndUserText.label": "Company Code Currency"},
            "amount_company_ccy": {
                "type": "cds.Decimal",
                "@EndUserText.label": "Amount in Company Code Currency",
                "@Semantics.amount.currencyCode": "company_currency",
            },
        },
    },
    "sap.s4.supplychain.orders": {
        "entity": "sap.s4.supplychain.orders.SalesOrderSchedule",
        "ordId": "sap.s4:dataProduct:SalesOrderSchedule:v1",
        "label": "S/4HANA Supply Chain Sales Order Schedule",
        "description": "Zero-copy SAP BDC sales order fulfillment schedule lines for inventory and margin analytics.",
        "elements": {
            "sales_order_id": {"type": "cds.String", "key": True, "@EndUserText.label": "Sales Order ID"},
            "schedule_line": {"type": "cds.Integer", "key": True, "@EndUserText.label": "Schedule Line"},
            "requested_delivery_date": {"type": "cds.Date", "@EndUserText.label": "Requested Delivery Date"},
            "confirmed_qty": {"type": "cds.Decimal", "@EndUserText.label": "Confirmed Quantity"},
            "order_currency": {"type": "cds.String", "@EndUserText.label": "Document Currency"},
            "net_value_amount": {
                "type": "cds.Decimal",
                "@EndUserText.label": "Net Value Amount",
                "@Semantics.amount.currencyCode": "order_currency",
            },
        },
    },
}


def load_sap_bdc_spec(path: Path | None = None) -> dict[str, Any]:
    """Load `data/connector_specs/sap_bdc_csn_delta_sharing.json`."""
    target = Path(path) if path is not None else SAP_SPEC_PATH
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("SAP BDC blueprint must deserialize to a JSON object.")
    return data


def assert_wif_no_static_keys(spec: Mapping[str, Any]) -> None:
    """Enforce keyless Workload Identity Federation and reject static SA JSON keys anywhere in spec."""
    auth_mode = str(spec.get("auth_mode", "")).strip()
    if auth_mode != "workload_identity_federation":
        raise ValueError(
            f"SAP BDC bridge requires auth_mode='workload_identity_federation' "
            f"(zero static SA JSON keys); got {auth_mode!r}."
        )

    def _walk(node: Any, path: str = "") -> None:
        if isinstance(node, Mapping):
            for key, val in node.items():
                key_l = str(key).strip().lower()
                cur = f"{path}.{key}" if path else str(key)
                if key_l in FORBIDDEN_STATIC_KEY_FIELDS:
                    raise ValueError(f"Static service account key field disallowed: {cur}")
                if key_l == "type" and str(val).strip().lower() == "service_account":
                    raise ValueError(f"Exported service_account JSON payload disallowed at {cur}")
                _walk(val, cur)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                _walk(item, f"{path}[{idx}]")
        elif isinstance(node, str) and "BEGIN PRIVATE KEY" in node:
            raise ValueError(f"Embedded PEM private key material disallowed at {path}")

    _walk(spec)


def validate_sap_bdc_blueprint(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Validate SAP BDC CSN + ORD + BigLake Delta Sharing blueprint contract."""
    assert_wif_no_static_keys(spec)
    errors: list[str] = []

    if spec.get("connector_type") != "sap_business_data_cloud":
        errors.append(f"Unexpected connector_type: {spec.get('connector_type')!r}.")
    if spec.get("metadata_format") != "CSN":
        errors.append(f"Expected metadata_format='CSN', got {spec.get('metadata_format')!r}.")
    if spec.get("data_access_pattern") != "biglake_delta_sharing_zero_copy":
        errors.append(
            "Expected data_access_pattern='biglake_delta_sharing_zero_copy', "
            f"got {spec.get('data_access_pattern')!r}."
        )

    src = spec.get("source_config")
    if not isinstance(src, Mapping):
        errors.append("source_config must be a JSON object.")
    else:
        ord_path = str(src.get("ord_document_path", ""))
        if not ord_path.startswith("/open-resource-discovery/"):
            errors.append(f"Invalid ORD document path: {ord_path!r}.")
        packages = src.get("csn_packages")
        if not isinstance(packages, list) or not packages:
            errors.append("csn_packages must be a non-empty list of CSN namespaces.")
        secret_ref = str(src.get("delta_sharing_profile_secret", ""))
        if not _SECRET_VERSION_RE.match(secret_ref):
            errors.append(
                f"delta_sharing_profile_secret must be a Secret Manager version URI, got {secret_ref!r}."
            )

    if errors:
        raise ValueError("; ".join(errors))

    return {
        "connector_type": str(spec["connector_type"]),
        "status": str(spec.get("status", "preview_blueprint_dry_run")),
        "metadata_format": str(spec["metadata_format"]),
        "data_access_pattern": str(spec["data_access_pattern"]),
        "auth_mode": str(spec["auth_mode"]),
        "ord_document_path": str(spec["source_config"]["ord_document_path"]),
        "csn_packages": list(spec["source_config"]["csn_packages"]),
        "bidirectional_lineage": bool(spec["source_config"].get("bidirectional_lineage", False)),
    }


def convert_csn_entity_to_kc_entry(
    csn_def: Mapping[str, Any],
    *,
    project_id: str,
    location: str = "us-central1",
    entry_group_id: str = "sap-bdc-csn",
    ord_document_path: str = "/open-resource-discovery/v1/documents/data-products",
) -> dict[str, Any]:
    """Convert a CSN entity definition (with semantic annotations) to a Knowledge Catalog Entry dict."""
    entity_fqn = str(csn_def["entity"])
    entry_id = entity_fqn.lower().replace(".", "-")
    elements = csn_def.get("elements", {})

    columns: list[dict[str, Any]] = []
    primary_keys: list[str] = []
    currency_bindings: dict[str, str] = {}

    for col_name, col_spec in elements.items():
        cds_type = str(col_spec.get("type", "cds.String"))
        sql_type = CSN_TYPE_MAP.get(cds_type, "STRING")
        if col_spec.get("key"):
            primary_keys.append(col_name)
        ccy_ref = col_spec.get("@Semantics.amount.currencyCode")
        if ccy_ref:
            currency_bindings[col_name] = str(ccy_ref)
        columns.append(
            {
                "name": col_name,
                "cds_type": cds_type,
                "googlesql_type": sql_type,
                "label": str(col_spec.get("@EndUserText.label", col_name)),
                "is_primary_key": bool(col_spec.get("key", False)),
                "currency_column": str(ccy_ref) if ccy_ref else None,
            }
        )

    return {
        "name": (
            f"projects/{project_id}/locations/{location}/entryGroups/{entry_group_id}"
            f"/entries/{entry_id}"
        ),
        "entryType": f"projects/{project_id}/locations/{location}/entryTypes/sap-bdc-csn-entity",
        "fullyQualifiedName": f"sap_bdc:{entity_fqn}",
        "entrySource": {
            "resource": f"{ord_document_path}#{csn_def['ordId']}",
            "system": "SAP_BDC",
            "platform": "SAP",
            "displayName": str(csn_def.get("label", entity_fqn)),
            "description": str(csn_def.get("description", "")),
        },
        "aspects": {
            f"{project_id}.{location}.sap-csn-semantics": {
                "data": {
                    "ord_id": str(csn_def["ordId"]),
                    "primary_keys": primary_keys,
                    "currency_bindings": currency_bindings,
                    "columns": columns,
                }
            }
        },
    }


def build_biglake_delta_sharing_contract(
    spec: Mapping[str, Any],
    *,
    project_id: str,
    location: str = "us-central1",
    wif_pool_id: str = "sap-bdc-wif-pool",
    wif_provider_id: str = "sap-bdc-oidc",
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Render a zero-copy BigLake Delta Sharing + WIF contract using Secret Manager profile URI."""
    env = os.environ if environ is None else environ
    tenant_url = env.get("SAP_BDC_TENANT_URL", "").strip()
    secret_uri = str(spec["source_config"]["delta_sharing_profile_secret"]).replace(
        "${PROJECT_ID}", project_id
    )
    return {
        "access_pattern": "biglake_delta_sharing_zero_copy",
        "target_entry_group": str(spec["target_entry_group"]).replace("${PROJECT_ID}", project_id),
        "tenant_url": tenant_url or "<unset:SAP_BDC_TENANT_URL>",
        "delta_sharing_profile_secret": secret_uri,
        "wif_provider_resource": (
            f"projects/{project_id}/locations/global/workloadIdentityPools/{wif_pool_id}"
            f"/providers/{wif_provider_id}"
        ),
        "wif_attribute_condition_required": True,
        "static_sa_json_keys_permitted": False,
        "biglake_region": location,
        "shared_packages": list(spec["source_config"]["csn_packages"]),
    }


def build_bidirectional_lineage_edges(
    csn_entries: Sequence[Mapping[str, Any]],
    *,
    project_id: str,
    bq_dataset: str = "kc_ai_workshop",
    published_gcp_product: str = "retail_fct_orders_certified",
) -> list[dict[str, str]]:
    """Build inbound (SAP -> BigLake -> BQ) and outbound (GCP Data Product -> SAP) lineage edges."""
    edges: list[dict[str, str]] = []
    for entry in csn_entries:
        sap_fqn = str(entry["fullyQualifiedName"])
        short = sap_fqn.split(".")[-1].lower()
        biglake_fqn = f"biglake_delta:{project_id}.sap_bdc_shared.{short}"
        bq_view_fqn = f"bigquery:{project_id}.{bq_dataset}.v_sap_{short}"
        edges.append(
            {
                "direction": "inbound",
                "mechanism": "biglake_delta_sharing_zero_copy",
                "source_fqn": sap_fqn,
                "target_fqn": biglake_fqn,
            }
        )
        edges.append(
            {
                "direction": "inbound",
                "mechanism": "bigquery_governed_view",
                "source_fqn": biglake_fqn,
                "target_fqn": bq_view_fqn,
            }
        )

    edges.append(
        {
            "direction": "outbound",
            "mechanism": "publish_data_product_to_sap_bdc",
            "source_fqn": f"bigquery:{project_id}.{bq_dataset}.{published_gcp_product}",
            "target_fqn": f"sap_bdc:gcp.published.{published_gcp_product}",
        }
    )
    return edges


def check_sap_tenant_gate(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Deterministically gate live SAP BDC connectivity on `SAP_BDC_TENANT_URL`."""
    env = os.environ if environ is None else environ
    url = env.get("SAP_BDC_TENANT_URL", "").strip()
    configured = url.startswith("https://") and len(url) > len("https://")
    return {
        "env_var": "SAP_BDC_TENANT_URL",
        "configured": configured,
        "mode": "live_preview_tenant_configured" if configured else "unconfigured_deterministic_contract_check",
        "masked_tenant": mask_identifier(url.removeprefix("https://")) if configured else "",
    }


def estimate_zero_copy_storage_savings(
    *,
    shared_tb: float,
    retention_snapshots: int = 30,
    staging_overhead_ratio: float = 0.25,
    zero_copy_cache_tb: float = 0.5,
) -> dict[str, float]:
    """Illustrative storage-duplication model comparing ETL replication vs zero-copy Delta Sharing."""
    duplicated_tb = shared_tb * retention_snapshots * (1.0 + staging_overhead_ratio)
    savings_ratio = max(0.0, 1.0 - (zero_copy_cache_tb / max(1e-9, duplicated_tb)))
    return {
        "shared_tb": shared_tb,
        "etl_duplicated_tb": round(duplicated_tb, 2),
        "zero_copy_cache_tb": round(zero_copy_cache_tb, 2),
        "storage_savings_ratio": round(savings_ratio, 4),
    }


def run_sap_bdc_contract_check(
    *,
    project_id: str,
    location: str = "us-central1",
    bq_dataset: str = "kc_ai_workshop",
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Run deterministic SAP BDC CSN/ORD, keyless WIF, Delta Sharing & bidirectional lineage check."""
    spec = load_sap_bdc_spec()
    summary = validate_sap_bdc_blueprint(spec)
    ord_path = summary["ord_document_path"]

    entries: list[dict[str, Any]] = []
    for pkg in summary["csn_packages"]:
        csn_def = CANONICAL_CSN_DEFINITIONS.get(pkg)
        if csn_def is None:
            raise ValueError(f"Missing canonical CSN descriptor for package {pkg!r}.")
        entries.append(
            convert_csn_entity_to_kc_entry(
                csn_def,
                project_id=project_id,
                location=location,
                ord_document_path=ord_path,
            )
        )

    delta_contract = build_biglake_delta_sharing_contract(
        spec, project_id=project_id, location=location, environ=environ
    )
    lineage_edges = build_bidirectional_lineage_edges(
        entries, project_id=project_id, bq_dataset=bq_dataset
    )
    gate = check_sap_tenant_gate(environ)
    sizing = estimate_zero_copy_storage_savings(shared_tb=2.0)

    return {
        "blueprint": summary,
        "csn_entries": entries,
        "delta_sharing_contract": delta_contract,
        "lineage_edges": lineage_edges,
        "tenant_gate": gate,
        "illustrative_sizing": sizing,
    }


def build_plan(project_label: str) -> list[str]:
    """Return ordered execution plan for Lesson 05.3."""
    return [
        "1. Load data/connector_specs/sap_bdc_csn_delta_sharing.json (Preview/Optional zero-copy bridge).",
        "2. Enforce keyless Workload Identity Federation (reject any static SA JSON key fields or PEM blocks).",
        "3. Validate ORD discovery path, Secret Manager Delta Share profile URI, and CSN package namespaces.",
        f"4. Convert sap.s4.finance.gl & sap.s4.supplychain.orders CSN definitions into Knowledge Catalog entries for {project_label}.",
        "5. Generate BigLake Delta Sharing contract and inbound/outbound bidirectional lineage edges.",
        "6. Gate live SAP BDC calls strictly on SAP_BDC_TENANT_URL (exit 0 cleanly when unset).",
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 05.3: SAP BDC (Preview) CSN/ORD & BigLake Delta Sharing contract validator."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print planned steps and exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate SAP BDC CSN blueprint, keyless WIF rule, and bidirectional lineage offline.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    cfg = load_config()
    if args.print_plan:
        label = cfg.masked_project_id if cfg.is_valid_project else "<your-project-id>"
        print(f"[05.3][plan] project={label}")
        for step in build_plan(label):
            print(f"  {step}")
        return 0

    if not args.dry_run:
        try:
            cfg = verify_gcp_preflight(check_live_apis=False)
        except KcAiPreflightError as exc:
            print(f"[05.3][notice] GCP project unset ({exc}); running deterministic contract checks.")

    proj = cfg.project_id if cfg.is_valid_project else DEFAULT_DRY_RUN_PROJECT
    res = run_sap_bdc_contract_check(
        project_id=proj,
        location=cfg.resource_region,
        bq_dataset=cfg.bq_dataset,
    )
    mode = "dry-run" if args.dry_run else "validated"
    inbound = sum(1 for e in res["lineage_edges"] if e["direction"] == "inbound")
    outbound = sum(1 for e in res["lineage_edges"] if e["direction"] == "outbound")
    print(
        f"[05.3][{mode}] SAP BDC ({res['blueprint']['status']}): auth={res['blueprint']['auth_mode']} "
        f"| static_sa_keys=BLOCKED | csn_entries={len(res['csn_entries'])}"
    )
    print(
        f"[05.3][{mode}] Bidirectional lineage: {inbound} inbound + {outbound} outbound edges "
        f"| access={res['delta_sharing_contract']['access_pattern']}"
    )
    print(
        f"[05.3][gate] {res['tenant_gate']['env_var']}: {res['tenant_gate']['mode']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
