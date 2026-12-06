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
"""Lesson 05.2: Databricks Unity Catalog & Snowflake Horizon BigQuery DTS federation validator."""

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

CONNECTOR_SPECS_DIR: Path = WORKSHOP_ROOT / "data" / "connector_specs"
DATABRICKS_SPEC_PATH: Path = CONNECTOR_SPECS_DIR / "databricks_unity_transfer.json"
SNOWFLAKE_SPEC_PATH: Path = CONNECTOR_SPECS_DIR / "snowflake_horizon_transfer.json"
DEFAULT_DRY_RUN_PROJECT: str = "example-kc-project"

ALLOWED_AUTH_MODES: frozenset[str] = frozenset(
    {"oauth_m2m_secret_manager", "key_pair_secret_manager"}
)
FORBIDDEN_INLINE_CREDENTIAL_KEYS: frozenset[str] = frozenset(
    {
        "raw_pat",
        "access_pat",
        "client_pass",
        "user_pwd",
        "password",
        "private_key",
        "private_key_pem",
        "service_account_json",
        "api_key",
        "bearer",
    }
)
CANONICAL_SENSITIVITY_LEVELS: frozenset[str] = frozenset(
    {"PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED_PII"}
)
CANONICAL_TIERS: frozenset[str] = frozenset({"GOLD", "SILVER", "BRONZE", "BRONZE_ADHOC"})

SENSITIVITY_SYNONYM_MAP: dict[str, str] = {
    "public": "PUBLIC",
    "open": "PUBLIC",
    "internal": "INTERNAL",
    "internal_only": "INTERNAL",
    "confidential": "CONFIDENTIAL",
    "sensitive": "CONFIDENTIAL",
    "pii": "RESTRICTED_PII",
    "pii_restricted": "RESTRICTED_PII",
    "restricted_pii": "RESTRICTED_PII",
    "highly_confidential_pii": "RESTRICTED_PII",
    "pci": "RESTRICTED_PII",
}

_SCHEDULE_RE = re.compile(r"^every\s+(\d+)\s+(hours?|minutes?|days?)$", re.IGNORECASE)
_ENTRY_GROUP_RE = re.compile(
    r"^projects/[a-z0-9_${}-]+/locations/[a-z0-9-]+/entryGroups/[a-z][a-z0-9-]{0,62}$",
    re.IGNORECASE,
)


def load_connector_spec(path: Path) -> dict[str, Any]:
    """Load a JSON managed connectivity transfer blueprint."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Connector blueprint {path.name} must be a JSON object.")
    return data


def _scan_forbidden_keys(obj: Any, prefix: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, Mapping):
        for key, value in obj.items():
            full_key = f"{prefix}.{key}" if prefix else str(key)
            if str(key).strip().lower() in FORBIDDEN_INLINE_CREDENTIAL_KEYS:
                hits.append(full_key)
            hits.extend(_scan_forbidden_keys(value, full_key))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            hits.extend(_scan_forbidden_keys(item, f"{prefix}[{idx}]"))
    return hits


def validate_connector_blueprint(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a Databricks Unity or Snowflake Horizon BigQuery DTS transfer blueprint."""
    errors: list[str] = []
    required_top = (
        "connector_type",
        "transport",
        "display_name",
        "schedule",
        "target_entry_group",
        "source_config",
        "aspect_mapping",
    )
    for field in required_top:
        if field not in spec or not spec[field]:
            errors.append(f"Missing required field: {field}")

    if spec.get("transport") != "bigquery_data_transfer_service":
        errors.append(
            f"Unsupported transport {spec.get('transport')!r}; expected 'bigquery_data_transfer_service'."
        )

    schedule = str(spec.get("schedule", "")).strip()
    if schedule and not _SCHEDULE_RE.match(schedule):
        errors.append(f"Invalid DTS schedule expression: {schedule!r}.")

    entry_group = str(spec.get("target_entry_group", "")).strip()
    if entry_group and not _ENTRY_GROUP_RE.match(entry_group):
        errors.append(f"Invalid target_entry_group resource path: {entry_group!r}.")

    forbidden_hits = _scan_forbidden_keys(spec)
    if forbidden_hits:
        errors.append(
            f"Forbidden inline credential keys detected (use Secret Manager): {forbidden_hits}"
        )

    source_cfg = spec.get("source_config", {})
    if isinstance(source_cfg, Mapping):
        auth_mode = str(source_cfg.get("auth_mode", "")).strip()
        if auth_mode not in ALLOWED_AUTH_MODES:
            errors.append(
                f"Disallowed auth_mode {auth_mode!r}; must be one of {sorted(ALLOWED_AUTH_MODES)}."
            )
        ctype = str(spec.get("connector_type", ""))
        if ctype == "databricks_unity_catalog":
            if not source_cfg.get("include_catalogs") or not source_cfg.get("include_schemas"):
                errors.append(
                    "Databricks Unity transfer must specify non-empty include_catalogs and include_schemas."
                )
        elif ctype == "snowflake_horizon":
            if not source_cfg.get("include_databases"):
                errors.append("Snowflake Horizon transfer must specify non-empty include_databases.")
        else:
            errors.append(f"Unsupported connector_type: {ctype!r}.")
    else:
        errors.append("source_config must be a mapping.")

    aspect_map = spec.get("aspect_mapping", {})
    if not isinstance(aspect_map, Mapping) or not aspect_map:
        errors.append("aspect_mapping must be a non-empty mapping.")
    elif "kc-data-sensitivity.classification" not in set(aspect_map.values()):
        errors.append("aspect_mapping must map a vendor tag to 'kc-data-sensitivity.classification'.")

    if errors:
        raise ValueError("; ".join(errors))

    return {
        "connector_type": str(spec["connector_type"]),
        "display_name": str(spec["display_name"]),
        "schedule": schedule,
        "auth_mode": str(source_cfg["auth_mode"]),
        "target_entry_group": entry_group,
        "mapped_aspect_count": len(aspect_map),
        "lineage_enabled": bool(
            source_cfg.get("harvest_table_lineage")
            or source_cfg.get("harvest_access_history_lineage")
        ),
        "semantic_views_enabled": bool(source_cfg.get("include_semantic_views", False)),
    }


def render_dts_transfer_config(
    spec: Mapping[str, Any],
    *,
    project_id: str,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Render a concrete BigQuery DTS transfer payload with unresolved external hosts flagged."""
    env = os.environ if environ is None else environ
    target_eg = str(spec["target_entry_group"]).replace("${PROJECT_ID}", project_id)
    src = dict(spec["source_config"])
    ctype = str(spec["connector_type"])

    if ctype == "databricks_unity_catalog":
        host = env.get("DATABRICKS_HOST", "").strip()
        src["workspace_url"] = host or "<unset:DATABRICKS_HOST>"
        data_source_id = "databricks_unity_metadata"
    else:
        acct = env.get("SNOWFLAKE_ACCOUNT", "").strip()
        src["account_identifier"] = acct or "<unset:SNOWFLAKE_ACCOUNT>"
        data_source_id = "snowflake_horizon_metadata"

    return {
        "parent": f"projects/{project_id}/locations/us-central1",
        "dataSourceId": data_source_id,
        "displayName": str(spec["display_name"]),
        "schedule": str(spec["schedule"]),
        "params": {
            "target_entry_group": target_eg,
            "source_config": src,
            "aspect_mapping": dict(spec["aspect_mapping"]),
        },
    }


def normalize_sensitivity_tag(raw_value: str) -> str:
    """Map vendor sensitivity tag values to canonical Knowledge Catalog classification (fail-closed)."""
    cleaned = (raw_value or "").strip().lower().replace("-", "_").replace(" ", "_")
    canonical = SENSITIVITY_SYNONYM_MAP.get(cleaned)
    if canonical is None or canonical not in CANONICAL_SENSITIVITY_LEVELS:
        raise ValueError(
            f"Unrecognized vendor sensitivity tag {raw_value!r}; refusing fail-open mapping. "
            f"Allowed canonical values: {sorted(CANONICAL_SENSITIVITY_LEVELS)}."
        )
    return canonical


def map_external_tags_to_aspects(
    raw_metadata: Mapping[str, Any],
    aspect_mapping: Mapping[str, str],
) -> dict[str, dict[str, Any]]:
    """Transform Databricks Unity or Snowflake Horizon tags into canonical Knowledge Catalog aspects."""
    aspects: dict[str, dict[str, Any]] = {}
    for src_key, target_path in sorted(aspect_mapping.items()):
        if src_key not in raw_metadata:
            continue
        aspect_id, field_name = target_path.split(".", 1)
        raw_val = raw_metadata[src_key]

        if target_path == "kc-data-sensitivity.classification":
            value: Any = normalize_sensitivity_tag(str(raw_val))
        elif target_path == "official-data-product-spec.tier":
            tier = str(raw_val).strip().upper()
            if tier not in CANONICAL_TIERS:
                raise ValueError(f"Unsupported tier {raw_val!r}; expected {sorted(CANONICAL_TIERS)}.")
            value = tier
        elif target_path == "kc-ai-readiness.verified_query_count":
            if isinstance(raw_val, list):
                value = len(raw_val)
            elif isinstance(raw_val, int) and not isinstance(raw_val, bool) and raw_val >= 0:
                value = raw_val
            else:
                raise ValueError(
                    f"Expected non-negative int or query list for {src_key}, got {raw_val!r}."
                )
        else:
            value = raw_val

        aspects.setdefault(aspect_id, {})[field_name] = value
    return aspects


def extract_snowflake_semantic_view_aspect(semantic_view: Mapping[str, Any]) -> dict[str, Any]:
    """Build `kc-ai-readiness` aspect data from a harvested Snowflake Semantic View descriptor."""
    verified_queries = list(semantic_view.get("verified_queries", []))
    metrics = [str(m) for m in semantic_view.get("metrics", [])]
    dimensions = [str(d) for d in semantic_view.get("dimensions", [])]
    return {
        "semantic_view_fqn": str(semantic_view["fqn"]),
        "has_semantic_layer": bool(metrics or dimensions),
        "verified_query_count": len(verified_queries),
        "metric_count": len(metrics),
        "dimension_count": len(dimensions),
        "metric_names": metrics,
    }


def build_gcs_discovery_spec(
    *,
    project_id: str,
    bq_location: str = "US",
    connection_id: str = "kc_ai_conn",
    include_patterns: Sequence[str] = ("curated/parquet/**", "curated/csv/**"),
    exclude_patterns: Sequence[str] = ("**/_temporary/**", "**/_SUCCESS", "**/*.tmp"),
) -> dict[str, Any]:
    """Construct and validate a `dataplex_v1.DataDiscoverySpec` for Cloud Storage auto-discovery."""
    from google.cloud import dataplex_v1

    if not include_patterns:
        raise ValueError("GCS DataDiscoverySpec requires non-empty include_patterns.")
    if not exclude_patterns:
        raise ValueError("GCS DataDiscoverySpec should specify exclude_patterns to skip staging files.")

    conn_resource = (
        f"projects/{project_id}/locations/{bq_location.lower()}/connections/{connection_id}"
    )
    proto = dataplex_v1.DataDiscoverySpec(
        bigquery_publishing_config=dataplex_v1.DataDiscoverySpec.BigQueryPublishingConfig(
            table_type=dataplex_v1.DataDiscoverySpec.BigQueryPublishingConfig.TableType.BIGLAKE,
            connection=conn_resource,
        ),
        storage_config=dataplex_v1.DataDiscoverySpec.StorageConfig(
            include_patterns=list(include_patterns),
            exclude_patterns=list(exclude_patterns),
        ),
    )
    return {
        "sdk_class": type(proto).__name__,
        "table_type": proto.bigquery_publishing_config.table_type.name,
        "connection": proto.bigquery_publishing_config.connection,
        "include_patterns": list(proto.storage_config.include_patterns),
        "exclude_patterns": list(proto.storage_config.exclude_patterns),
    }


def check_external_tenant_gate(
    environ: Mapping[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Deterministically gate live Databricks and Snowflake tenant access without printing secrets."""
    env = os.environ if environ is None else environ
    dbx_host = env.get("DATABRICKS_HOST", "").strip()
    sf_acct = env.get("SNOWFLAKE_ACCOUNT", "").strip()

    dbx_valid = dbx_host.startswith("https://") and len(dbx_host) > len("https://")
    sf_valid = bool(sf_acct) and not sf_acct.startswith("<") and not sf_acct.startswith("$")

    return {
        "databricks_unity_catalog": {
            "env_var": "DATABRICKS_HOST",
            "configured": dbx_valid,
            "mode": "live_tenant_configured" if dbx_valid else "unconfigured_deterministic_dry_run",
            "masked_target": mask_identifier(dbx_host.removeprefix("https://")) if dbx_valid else "",
        },
        "snowflake_horizon": {
            "env_var": "SNOWFLAKE_ACCOUNT",
            "configured": sf_valid,
            "mode": "live_tenant_configured" if sf_valid else "unconfigured_deterministic_dry_run",
            "masked_target": mask_identifier(sf_acct) if sf_valid else "",
        },
    }


def run_federation_validation(
    *,
    project_id: str,
    bq_location: str = "US",
    connection_id: str = "kc_ai_conn",
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Validate both connector specs, aspect mappings, Semantic View schema, and GCS discovery."""
    dbx_spec = load_connector_spec(DATABRICKS_SPEC_PATH)
    sf_spec = load_connector_spec(SNOWFLAKE_SPEC_PATH)

    dbx_summary = validate_connector_blueprint(dbx_spec)
    sf_summary = validate_connector_blueprint(sf_spec)

    dbx_dts = render_dts_transfer_config(dbx_spec, project_id=project_id, environ=environ)
    sf_dts = render_dts_transfer_config(sf_spec, project_id=project_id, environ=environ)

    # Canonical aspect mapping demonstration over contract records matching spec keys.
    dbx_mapped = map_external_tags_to_aspects(
        {
            "unity.table_properties.tier": "gold",
            "unity.tags.sensitivity": "pii_restricted",
        },
        dbx_spec["aspect_mapping"],
    )
    sf_mapped = map_external_tags_to_aspects(
        {
            "horizon.tag.DATA_CLASS": "HIGHLY_CONFIDENTIAL_PII",
            "horizon.semantic_view.verified_queries": [
                "What is Q4 net realized margin by sales region?",
                "Top 5 product categories by active order revenue",
            ],
        },
        sf_spec["aspect_mapping"],
    )
    semantic_aspect = extract_snowflake_semantic_view_aspect(
        {
            "fqn": "ANALYTICS_PROD.CURATED.SV_RETAIL_MARGIN",
            "metrics": ["net_realized_margin", "active_order_revenue"],
            "dimensions": ["region", "category", "status"],
            "verified_queries": [
                "What is Q4 net realized margin by sales region?",
                "Top 5 product categories by active order revenue",
            ],
        }
    )
    gcs_discovery = build_gcs_discovery_spec(
        project_id=project_id,
        bq_location=bq_location,
        connection_id=connection_id,
    )
    gate = check_external_tenant_gate(environ)

    return {
        "blueprints": {"databricks": dbx_summary, "snowflake": sf_summary},
        "dts_configs": {"databricks": dbx_dts, "snowflake": sf_dts},
        "mapped_aspects": {"databricks": dbx_mapped, "snowflake": sf_mapped},
        "snowflake_semantic_view_aspect": semantic_aspect,
        "gcs_discovery_spec": gcs_discovery,
        "tenant_gate": gate,
    }


def build_plan(project_label: str) -> list[str]:
    """Return human-readable execution plan for Lesson 05.2."""
    return [
        "1. Load and schema-validate data/connector_specs/databricks_unity_transfer.json & snowflake_horizon_transfer.json.",
        "2. Verify Secret Manager auth modes and reject any inline credential keys.",
        f"3. Render BigQuery DTS transfer blueprints scoped to project {project_label} (us-central1).",
        "4. Normalize vendor tags (unity.tags.sensitivity, horizon.tag.DATA_CLASS) into canonical kc-data-sensitivity aspects and harvest Snowflake Semantic View metrics.",
        "5. Construct a validated dataplex_v1.DataDiscoverySpec for Cloud Storage BigLake discovery scanning.",
        "6. Gate live external calls strictly on DATABRICKS_HOST and SNOWFLAKE_ACCOUNT (exit 0 cleanly in deterministic validation mode when unset).",
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 05.2: Databricks Unity & Snowflake Horizon DTS federation validator."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print planned steps and exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate connector specs, aspect mappings, and GCS DataDiscoverySpec offline.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    cfg = load_config()
    if args.print_plan:
        label = cfg.masked_project_id if cfg.is_valid_project else "<your-project-id>"
        print(f"[05.2][plan] project={label}")
        for step in build_plan(label):
            print(f"  {step}")
        return 0

    if not args.dry_run:
        try:
            cfg = verify_gcp_preflight(check_live_apis=False)
        except KcAiPreflightError as exc:
            print(f"[05.2][notice] GCP project unset ({exc}); running deterministic blueprint checks.")

    proj = cfg.project_id if cfg.is_valid_project else DEFAULT_DRY_RUN_PROJECT
    result = run_federation_validation(
        project_id=proj,
        bq_location=cfg.bq_location,
        connection_id=cfg.bq_connection,
    )
    mode = "dry-run" if args.dry_run else "validated"
    print(
        f"[05.2][{mode}] Databricks Unity: auth={result['blueprints']['databricks']['auth_mode']} "
        f"| schedule={result['blueprints']['databricks']['schedule']} "
        f"| mapped={result['mapped_aspects']['databricks']}"
    )
    print(
        f"[05.2][{mode}] Snowflake Horizon: auth={result['blueprints']['snowflake']['auth_mode']} "
        f"| semantic_views={result['blueprints']['snowflake']['semantic_views_enabled']} "
        f"| verified_queries={result['snowflake_semantic_view_aspect']['verified_query_count']}"
    )
    print(
        f"[05.2][{mode}] GCS DataDiscoverySpec: table_type={result['gcs_discovery_spec']['table_type']} "
        f"| includes={len(result['gcs_discovery_spec']['include_patterns'])} "
        f"| excludes={len(result['gcs_discovery_spec']['exclude_patterns'])}"
    )
    for name, status in result["tenant_gate"].items():
        print(f"[05.2][gate] {name}: {status['mode']} ({status['env_var']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
