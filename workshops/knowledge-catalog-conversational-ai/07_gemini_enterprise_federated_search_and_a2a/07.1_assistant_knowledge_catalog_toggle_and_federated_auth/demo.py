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
"""Lesson 07.1 demo: Assistant Knowledge Catalog toggle, federated auth, dual-AlloyDB, Org Policy."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import (  # noqa: E402
    build_bigquery_entry_name,
    get_catalog_client,
    lookup_entry_context,
    validate_regional_alignment,
)
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402

ORG_POLICY_CONSTRAINT = "constraints/discoveryengine.managed.allowedDataSources"
CANONICAL_ALLOWED_DATA_SOURCES: tuple[str, ...] = (
    "bigquery_mcp",
    "spanner",
    "cloudsql",
    "alloydb",
    "custom_mcp",
)

AUTH_MATRIX: tuple[dict[str, Any], ...] = (
    {
        "surface": "1P Data Cloud MCP (bigquery_mcp, spanner, cloudsql)",
        "auth_protocol": "IAM or OAuth 2.1",
        "identity_scope": "per-user",
        "per_user_iam_trimming": True,
    },
    {
        "surface": "AlloyDB Console 1P Federated Connector",
        "auth_protocol": "IAM or OAuth 2.1",
        "identity_scope": "per-user",
        "per_user_iam_trimming": True,
    },
    {
        "surface": "AlloyDB API-only v1alpha Connector",
        "auth_protocol": "AUTH_MODE_SERVICE_ACCOUNT",
        "identity_scope": "shared-service-account",
        "per_user_iam_trimming": False,
        "caveat": "Bypasses per-user IAM row trimming; isolate from multi-tenant sensitive data.",
    },
    {
        "surface": "3P Connectors (custom_mcp, SaaS) & A2A Authorization Header",
        "auth_protocol": "OAuth 2.0",
        "identity_scope": "per-user delegated",
        "per_user_iam_trimming": True,
    },
)


def build_assistant_toggle_spec(project_id: str, app_location: str, app_id: str) -> dict[str, Any]:
    """Model the app-level Assistant `Enable Knowledge Catalog` toggle (NOT a separate data store)."""
    return {
        "resource_name": (
            f"projects/{project_id}/locations/{app_location}/collections/default_collection"
            f"/engines/{app_id}/assistants/default_assistant"
        ),
        "is_separate_data_store": False,
        "enable_knowledge_catalog": True,
        "release_stage": "Preview",
        "query_mode": "FEDERATED_LIVE",
        "note": (
            "Configured at the Gemini Enterprise app-level Assistant toggle rather than "
            "provisioning an indexed Knowledge Catalog data store."
        ),
    }


def build_org_policy_spec(
    project_id: str,
    allowed_sources: Sequence[str] = CANONICAL_ALLOWED_DATA_SOURCES,
) -> dict[str, Any]:
    """Build an Organization Policy payload for `constraints/discoveryengine.managed.allowedDataSources`."""
    cleaned = [str(src).strip().lower() for src in allowed_sources if str(src).strip()]
    unknown = sorted(set(cleaned) - set(CANONICAL_ALLOWED_DATA_SOURCES))
    if unknown:
        raise ValueError(
            f"Unsupported data source(s) {unknown}; canonical options: "
            f"{list(CANONICAL_ALLOWED_DATA_SOURCES)}."
        )
    if not cleaned:
        raise ValueError("`allowed_sources` must include at least one data source.")
    return {
        "name": f"projects/{project_id}/policies/discoveryengine.managed.allowedDataSources",
        "constraint": ORG_POLICY_CONSTRAINT,
        "spec": {"rules": [{"values": {"allowedValues": cleaned}}]},
    }


def audit_regional_pairs() -> list[dict[str, Any]]:
    """Verify required regional alignments (`global->us-central1`, `eu->europe-west1`) and rejects."""
    pairs = [
        ("global", "us-central1"),
        ("eu", "europe-west1"),
        ("global", "europe-west1"),
        ("eu", "us-central1"),
    ]
    results: list[dict[str, Any]] = []
    for app_loc, gw_reg in pairs:
        try:
            validate_regional_alignment(app_loc, gw_reg)
            results.append({"app_location": app_loc, "gateway_region": gw_reg, "aligned": True})
        except ValueError as exc:
            results.append(
                {
                    "app_location": app_loc,
                    "gateway_region": gw_reg,
                    "aligned": False,
                    "reason": str(exc),
                }
            )
    return results


def evaluate_alloydb_posture(connector_mode: str) -> dict[str, Any]:
    """Audit the dual-AlloyDB connector security posture."""
    mode = connector_mode.strip().lower()
    if mode == "console_1p_federated":
        return {
            "connector_mode": mode,
            "auth_mode": "IAM_OR_OAUTH_2_1",
            "per_user_iam_trimming": True,
            "risk_level": "LOW",
        }
    if mode == "api_v1alpha":
        return {
            "connector_mode": mode,
            "auth_mode": "AUTH_MODE_SERVICE_ACCOUNT",
            "per_user_iam_trimming": False,
            "risk_level": "HIGH",
            "warning": "Shared SA does not trim rows per end user; require explicit exception.",
        }
    raise ValueError(f"Unknown AlloyDB connector_mode: {connector_mode!r}")


def run_live_probe(cfg: KcAiConfig) -> dict[str, Any]:
    """Verify live Knowledge Catalog context retrieval and guard optional Gemini Enterprise app ID."""
    ge_app_id = os.environ.get("GEMINI_ENTERPRISE_APP_ID", "").strip()
    ge_loc = os.environ.get("GEMINI_ENTERPRISE_LOCATION", cfg.location).strip() or "global"
    validate_regional_alignment(ge_loc, cfg.resource_region)

    entry_name = build_bigquery_entry_name(
        cfg.project_id,
        cfg.bq_location,
        cfg.bq_dataset,
        "retail_fct_orders_certified",
    )
    kc_status: dict[str, Any]
    try:
        cat_client = get_catalog_client(cfg)
        resp = lookup_entry_context(
            cat_client,
            cfg.project_id,
            cfg.dataplex_entry_location,
            [entry_name],
            output_format="yaml",
            context_budget=4000,
        )
        kc_status = {"ok": True, "context_chars": len(getattr(resp, "context", "") or "")}
    except Exception as exc:
        kc_status = {"ok": False, "diagnostic": f"{type(exc).__name__}: {exc}"}

    if not ge_app_id:
        ge_status: dict[str, Any] = {
            "configured": False,
            "diagnostic": (
                "GEMINI_ENTERPRISE_APP_ID is unset. Set it in .env on a licensed Gemini Enterprise "
                "project to inspect the Assistant 'Enable Knowledge Catalog' toggle live."
            ),
        }
    else:
        ge_status = {
            "configured": True,
            "assistant_spec": build_assistant_toggle_spec(cfg.masked_project_id, ge_loc, ge_app_id),
        }

    return {"project": cfg.masked_project_id, "knowledge_catalog_probe": kc_status, "gemini_enterprise": ge_status}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print toggle, auth, and Org Policy plan.")
    parser.add_argument("--dry-run", action="store_true", help="Validate rules and YAML offline and exit 0.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        proj_label = cfg.masked_project_id if cfg.is_valid_project else "example-project"
        policy = build_org_policy_spec(proj_label)
        policy_yaml = yaml.safe_dump(policy, sort_keys=False)
        regional = audit_regional_pairs()
        assert regional[0]["aligned"] and regional[1]["aligned"]
        assert not regional[2]["aligned"] and not regional[3]["aligned"]

        report = {
            "lesson": "07.1",
            "assistant_toggle": build_assistant_toggle_spec(proj_label, "global", "kc-ai-ge-app"),
            "auth_matrix": list(AUTH_MATRIX),
            "dual_alloydb_audit": [
                evaluate_alloydb_posture("console_1p_federated"),
                evaluate_alloydb_posture("api_v1alpha"),
            ],
            "org_policy": policy,
            "org_policy_yaml_lines": len(policy_yaml.splitlines()),
            "regional_alignment_checks": regional,
        }
        print(json.dumps(report, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True, required_apis=("dataplex.googleapis.com",))
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(run_live_probe(cfg), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
