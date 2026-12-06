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
"""Lesson 07.1 reference solution: Federated auth audit, Org Policy, and regional alignment."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import validate_regional_alignment  # noqa: E402
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402

ALLOWED_ORG_POLICY_SOURCES: frozenset[str] = frozenset(
    {"bigquery_mcp", "spanner", "cloudsql", "alloydb", "custom_mcp"}
)


def audit_connector_auth(connector_spec: Mapping[str, Any]) -> dict[str, Any]:
    """Audit a Gemini Enterprise connector spec against auth protocol and dual-AlloyDB rules."""
    source = str(connector_spec.get("source", "")).strip().lower()
    kind = str(connector_spec.get("kind", "")).strip().lower()
    tier = str(connector_spec.get("tier", "1p")).strip().lower()
    auth_protocol = str(connector_spec.get("auth_protocol", "")).strip()
    auth_mode = str(connector_spec.get("auth_mode", "")).strip().upper()
    allow_exception = bool(connector_spec.get("allow_shared_sa_exception", False))

    if source == "knowledge_catalog" and kind == "data_store":
        raise ValueError(
            "Knowledge Catalog is an app-level Assistant toggle ('Enable Knowledge Catalog'), "
            "not a separate indexed data store."
        )

    if source == "alloydb" and auth_mode == "AUTH_MODE_SERVICE_ACCOUNT":
        return {
            "source": source,
            "per_user_iam_trimming": False,
            "high_risk": not allow_exception,
            "reason": "API-only v1alpha AlloyDB connector uses a shared service account.",
        }

    if tier == "1p":
        if auth_protocol not in {"IAM", "OAuth 2.1"}:
            raise ValueError(
                f"1P Data Cloud MCP requires 'IAM' or 'OAuth 2.1' per-user auth, got {auth_protocol!r}."
            )
    elif tier in {"3p", "a2a"}:
        if auth_protocol != "OAuth 2.0":
            raise ValueError(
                f"3P connectors and A2A Authorization headers require 'OAuth 2.0', got {auth_protocol!r}."
            )
    else:
        raise ValueError(f"Unsupported connector tier: {tier!r}")

    return {
        "source": source,
        "per_user_iam_trimming": True,
        "high_risk": False,
        "reason": f"Approved {tier.upper()} per-user auth ({auth_protocol}).",
    }


def build_allowed_datasources_org_policy(
    project_id: str,
    allowed_sources: Sequence[str],
) -> dict[str, Any]:
    """Emit the Org Policy dict for `constraints/discoveryengine.managed.allowedDataSources`."""
    cleaned = [str(s).strip().lower() for s in allowed_sources if str(s).strip()]
    if not cleaned:
        raise ValueError("`allowed_sources` must be non-empty.")
    invalid = sorted(set(cleaned) - ALLOWED_ORG_POLICY_SOURCES)
    if invalid:
        raise ValueError(f"Disallowed source values: {invalid}.")
    return {
        "name": f"projects/{project_id}/policies/discoveryengine.managed.allowedDataSources",
        "constraint": "constraints/discoveryengine.managed.allowedDataSources",
        "spec": {"rules": [{"values": {"allowedValues": cleaned}}]},
    }


def check_deployment_topology(app_location: str, gateway_region: str) -> dict[str, Any]:
    """Wrap `validate_regional_alignment` into `{aligned, app_location, gateway_region, error}`."""
    try:
        validate_regional_alignment(app_location, gateway_region)
        return {
            "aligned": True,
            "app_location": app_location,
            "gateway_region": gateway_region,
            "error": None,
        }
    except ValueError as exc:
        return {
            "aligned": False,
            "app_location": app_location,
            "gateway_region": gateway_region,
            "error": str(exc),
        }


def _verify_solution(project_label: str) -> dict[str, Any]:
    bq_audit = audit_connector_auth({"source": "bigquery_mcp", "tier": "1p", "auth_protocol": "OAuth 2.1"})
    a2a_audit = audit_connector_auth({"source": "custom_a2a", "tier": "a2a", "auth_protocol": "OAuth 2.0"})
    adb_api = audit_connector_auth({"source": "alloydb", "auth_mode": "AUTH_MODE_SERVICE_ACCOUNT"})
    assert not bq_audit["high_risk"] and not a2a_audit["high_risk"] and adb_api["high_risk"]

    policy = build_allowed_datasources_org_policy(
        project_label, ("bigquery_mcp", "spanner", "cloudsql", "alloydb", "custom_mcp")
    )
    topo_ok = check_deployment_topology("eu", "europe-west1")
    topo_bad = check_deployment_topology("eu", "us-central1")
    assert topo_ok["aligned"] is True and topo_bad["aligned"] is False
    return {
        "audits": [bq_audit, a2a_audit, adb_api],
        "policy_sources": policy["spec"]["rules"][0]["values"]["allowedValues"],
        "topology_checks": [topo_ok, topo_bad],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification and exit 0.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        label = cfg.masked_project_id if cfg.is_valid_project else "example-project"
        print(json.dumps({"lesson": "07.1_solution", **_verify_solution(label)}, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    print(json.dumps({"lesson": "07.1_solution", **_verify_solution(cfg.masked_project_id)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
