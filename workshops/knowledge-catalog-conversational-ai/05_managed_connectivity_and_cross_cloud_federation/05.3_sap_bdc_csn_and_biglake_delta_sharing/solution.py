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
"""Lesson 05.3 Reference Solution: SAP BDC (Preview) CSN/ORD, keyless WIF & Delta Sharing."""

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

from kc_ai_lab.config import load_config  # noqa: E402

SAP_SPEC_PATH: Path = WORKSHOP_ROOT / "data" / "connector_specs" / "sap_bdc_csn_delta_sharing.json"
DEFAULT_DRY_RUN_PROJECT: str = "example-kc-project"
BANNED_KEY_NAMES: frozenset[str] = frozenset(
    {
        "private_key",
        "private_key_id",
        "service_account_key",
        "service_account_json",
        "sa_key_path",
        "key_file",
    }
)
CDS_TO_SQL: dict[str, str] = {
    "cds.String": "STRING",
    "cds.Integer": "INT64",
    "cds.Decimal": "NUMERIC",
    "cds.Date": "DATE",
    "cds.Boolean": "BOOL",
    "cds.Timestamp": "TIMESTAMP",
}
_SECRET_URI_RE = re.compile(
    r"^projects/[A-Za-z0-9_${}-]+/secrets/[a-zA-Z0-9_-]+/versions/(?:latest|\d+)$"
)


def assert_wif_no_static_keys(spec: Mapping[str, Any]) -> None:
    """Enforce Workload Identity Federation and fail closed on any static SA key artifact."""
    if spec.get("auth_mode") != "workload_identity_federation":
        raise ValueError("auth_mode must be 'workload_identity_federation' (no static SA keys).")

    def _inspect(node: Any) -> None:
        if isinstance(node, Mapping):
            for k, v in node.items():
                kl = str(k).strip().lower()
                if kl in BANNED_KEY_NAMES:
                    raise ValueError(f"Disallowed static key field: {k}")
                if kl == "type" and str(v).strip().lower() == "service_account":
                    raise ValueError("Exported service_account JSON payload is prohibited.")
                _inspect(v)
        elif isinstance(node, list):
            for item in node:
                _inspect(item)

    _inspect(spec)


def validate_sap_bdc_blueprint(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Validate SAP BDC CSN, ORD, WIF, and Secret Manager profile URI fields."""
    assert_wif_no_static_keys(spec)
    if spec.get("connector_type") != "sap_business_data_cloud":
        raise ValueError("connector_type must be 'sap_business_data_cloud'.")
    if spec.get("metadata_format") != "CSN":
        raise ValueError("metadata_format must be 'CSN'.")
    if spec.get("data_access_pattern") != "biglake_delta_sharing_zero_copy":
        raise ValueError("data_access_pattern must be 'biglake_delta_sharing_zero_copy'.")
    src = spec.get("source_config")
    if not isinstance(src, Mapping):
        raise ValueError("source_config must be a mapping.")
    if not str(src.get("ord_document_path", "")).startswith("/open-resource-discovery/"):
        raise ValueError("ord_document_path must start with '/open-resource-discovery/'.")
    pkgs = src.get("csn_packages")
    if not isinstance(pkgs, list) or not pkgs:
        raise ValueError("csn_packages must be a non-empty list.")
    if not _SECRET_URI_RE.match(str(src.get("delta_sharing_profile_secret", ""))):
        raise ValueError("delta_sharing_profile_secret must be a valid Secret Manager version URI.")
    return {
        "connector_type": str(spec["connector_type"]),
        "auth_mode": str(spec["auth_mode"]),
        "csn_packages": list(pkgs),
        "bidirectional_lineage": bool(src.get("bidirectional_lineage", False)),
    }


def convert_csn_entity_to_kc_entry(
    csn_def: Mapping[str, Any],
    *,
    project_id: str,
    location: str = "us-central1",
    entry_group_id: str = "sap-bdc-csn",
) -> dict[str, Any]:
    """Convert a CSN entity definition into a Knowledge Catalog Entry dict."""
    entity = str(csn_def["entity"])
    entry_id = entity.lower().replace(".", "-")
    keys: list[str] = []
    currencies: dict[str, str] = {}
    cols: list[dict[str, Any]] = []
    for name, el in csn_def.get("elements", {}).items():
        if el.get("key"):
            keys.append(name)
        if "@Semantics.amount.currencyCode" in el:
            currencies[name] = str(el["@Semantics.amount.currencyCode"])
        cols.append(
            {
                "name": name,
                "googlesql_type": CDS_TO_SQL.get(str(el.get("type", "cds.String")), "STRING"),
                "label": str(el.get("@EndUserText.label", name)),
            }
        )
    return {
        "name": f"projects/{project_id}/locations/{location}/entryGroups/{entry_group_id}/entries/{entry_id}",
        "fullyQualifiedName": f"sap_bdc:{entity}",
        "aspects": {
            f"{project_id}.{location}.sap-csn-semantics": {
                "data": {
                    "ord_id": str(csn_def["ordId"]),
                    "primary_keys": keys,
                    "currency_bindings": currencies,
                    "columns": cols,
                }
            }
        },
    }


def build_biglake_delta_sharing_contract(
    spec: Mapping[str, Any],
    *,
    project_id: str,
    location: str = "us-central1",
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build zero-copy BigLake Delta Sharing + WIF contract."""
    env = os.environ if environ is None else environ
    tenant = env.get("SAP_BDC_TENANT_URL", "").strip()
    return {
        "access_pattern": "biglake_delta_sharing_zero_copy",
        "tenant_url": tenant or "<unset:SAP_BDC_TENANT_URL>",
        "delta_sharing_profile_secret": str(
            spec["source_config"]["delta_sharing_profile_secret"]
        ).replace("${PROJECT_ID}", project_id),
        "wif_provider_resource": (
            f"projects/{project_id}/locations/global/workloadIdentityPools/"
            "sap-bdc-wif-pool/providers/sap-bdc-oidc"
        ),
        "static_sa_json_keys_permitted": False,
        "biglake_region": location,
    }


def build_bidirectional_lineage_edges(
    csn_entries: Sequence[Mapping[str, Any]],
    *,
    project_id: str,
    bq_dataset: str = "kc_ai_workshop",
    published_gcp_product: str = "retail_fct_orders_certified",
) -> list[dict[str, str]]:
    """Build inbound and outbound bidirectional lineage edge contracts."""
    edges: list[dict[str, str]] = []
    for entry in csn_entries:
        sap_fqn = str(entry["fullyQualifiedName"])
        short = sap_fqn.split(".")[-1].lower()
        bl_fqn = f"biglake_delta:{project_id}.sap_bdc_shared.{short}"
        edges.append({"direction": "inbound", "source_fqn": sap_fqn, "target_fqn": bl_fqn})
        edges.append(
            {
                "direction": "inbound",
                "source_fqn": bl_fqn,
                "target_fqn": f"bigquery:{project_id}.{bq_dataset}.v_sap_{short}",
            }
        )
    edges.append(
        {
            "direction": "outbound",
            "source_fqn": f"bigquery:{project_id}.{bq_dataset}.{published_gcp_product}",
            "target_fqn": f"sap_bdc:gcp.published.{published_gcp_product}",
        }
    )
    return edges


def verify_solution_invariants(project_id: str = DEFAULT_DRY_RUN_PROJECT) -> dict[str, Any]:
    """Run deterministic positive and negative checks on the SAP BDC contract."""
    spec = json.loads(SAP_SPEC_PATH.read_text(encoding="utf-8"))
    summary = validate_sap_bdc_blueprint(spec)
    assert len(summary["csn_packages"]) == 2
    assert summary["bidirectional_lineage"] is True

    # Negative check 1: reject static SA JSON key auth mode.
    bad_auth = dict(spec, auth_mode="static_service_account_json")
    try:
        assert_wif_no_static_keys(bad_auth)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for non-WIF auth mode.")

    # Negative check 2: reject embedded service_account_json key field.
    bad_nested = json.loads(json.dumps(spec))
    bad_nested["source_config"]["service_account_json"] = "disallowed.json"
    try:
        assert_wif_no_static_keys(bad_nested)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for embedded service_account_json field.")

    entry = convert_csn_entity_to_kc_entry(
        {
            "entity": "sap.s4.finance.gl.JournalEntryItem",
            "ordId": "sap.s4:dataProduct:JournalEntryItem:v1",
            "elements": {
                "company_code": {"type": "cds.String", "key": True, "@EndUserText.label": "Company Code"},
                "company_currency": {"type": "cds.String", "@EndUserText.label": "Currency"},
                "amount_company_ccy": {
                    "type": "cds.Decimal",
                    "@EndUserText.label": "Amount",
                    "@Semantics.amount.currencyCode": "company_currency",
                },
            },
        },
        project_id=project_id,
    )
    aspect = next(iter(entry["aspects"].values()))["data"]
    assert aspect["primary_keys"] == ["company_code"]
    assert aspect["currency_bindings"] == {"amount_company_ccy": "company_currency"}

    contract = build_biglake_delta_sharing_contract(spec, project_id=project_id, environ={})
    assert contract["static_sa_json_keys_permitted"] is False
    edges = build_bidirectional_lineage_edges([entry], project_id=project_id)
    assert sum(1 for e in edges if e["direction"] == "inbound") == 2
    assert sum(1 for e in edges if e["direction"] == "outbound") == 1
    return {"packages": summary["csn_packages"], "lineage_edge_count": len(edges)}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.3 Reference Solution runner.")
    parser.add_argument("--print-plan", action="store_true", help="Print steps and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline contract assertions.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        print("[05.3][solution][plan] Verify SAP BDC CSN/ORD contract, keyless WIF enforcement, and bidirectional lineage.")
        return 0

    cfg = load_config()
    proj = cfg.project_id if cfg.is_valid_project else DEFAULT_DRY_RUN_PROJECT
    res = verify_solution_invariants(project_id=proj)
    print(f"[05.3][solution] All invariants passed: {res}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
