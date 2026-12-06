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
"""Lesson 05.2 Reference Solution: Cross-cloud DTS connectors, Semantic Views & GCS discovery."""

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

SPECS_DIR: Path = WORKSHOP_ROOT / "data" / "connector_specs"
DEFAULT_DRY_RUN_PROJECT: str = "example-kc-project"
ALLOWED_AUTH: frozenset[str] = frozenset({"oauth_m2m_secret_manager", "key_pair_secret_manager"})
FORBIDDEN_KEYS: frozenset[str] = frozenset(
    {"password", "private_key", "private_key_pem", "service_account_json", "api_key"}
)
SENSITIVITY_MAP: dict[str, str] = {
    "public": "PUBLIC",
    "internal": "INTERNAL",
    "confidential": "CONFIDENTIAL",
    "pii_restricted": "RESTRICTED_PII",
    "restricted_pii": "RESTRICTED_PII",
    "highly_confidential_pii": "RESTRICTED_PII",
}
ALLOWED_TIERS: frozenset[str] = frozenset({"GOLD", "SILVER", "BRONZE", "BRONZE_ADHOC"})
_SCHEDULE_RE = re.compile(r"^every\s+\d+\s+(?:hours?|minutes?|days?)$", re.IGNORECASE)


def _find_forbidden_keys(node: Any) -> list[str]:
    found: list[str] = []
    if isinstance(node, Mapping):
        for k, v in node.items():
            if str(k).lower() in FORBIDDEN_KEYS:
                found.append(str(k))
            found.extend(_find_forbidden_keys(v))
    elif isinstance(node, list):
        for item in node:
            found.extend(_find_forbidden_keys(item))
    return found


def validate_connector_blueprint(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Validate transport, Secret Manager auth, include scopes, and sensitivity aspect mapping."""
    if spec.get("transport") != "bigquery_data_transfer_service":
        raise ValueError("transport must equal 'bigquery_data_transfer_service'.")
    if not _SCHEDULE_RE.match(str(spec.get("schedule", "")).strip()):
        raise ValueError(f"Invalid schedule: {spec.get('schedule')!r}.")
    bad_keys = _find_forbidden_keys(spec)
    if bad_keys:
        raise ValueError(f"Inline credential keys disallowed: {bad_keys}.")
    src = spec.get("source_config")
    if not isinstance(src, Mapping) or src.get("auth_mode") not in ALLOWED_AUTH:
        raise ValueError("auth_mode must use Secret Manager (oauth_m2m or key_pair).")
    ctype = str(spec.get("connector_type", ""))
    if ctype == "databricks_unity_catalog":
        if not (src.get("include_catalogs") and src.get("include_schemas")):
            raise ValueError("Databricks spec requires include_catalogs and include_schemas.")
    elif ctype == "snowflake_horizon":
        if not src.get("include_databases"):
            raise ValueError("Snowflake spec requires include_databases.")
    else:
        raise ValueError(f"Unknown connector_type: {ctype!r}.")
    amap = spec.get("aspect_mapping")
    if not isinstance(amap, Mapping) or "kc-data-sensitivity.classification" not in amap.values():
        raise ValueError("aspect_mapping must map to 'kc-data-sensitivity.classification'.")
    return {
        "connector_type": ctype,
        "auth_mode": str(src["auth_mode"]),
        "schedule": str(spec["schedule"]),
        "mapped_count": len(amap),
    }


def map_external_tags_to_aspects(
    raw_metadata: Mapping[str, Any],
    aspect_mapping: Mapping[str, str],
) -> dict[str, dict[str, Any]]:
    """Fail-closed vendor tag normalization into canonical Knowledge Catalog aspects."""
    out: dict[str, dict[str, Any]] = {}
    for src_key, target in sorted(aspect_mapping.items()):
        if src_key not in raw_metadata:
            continue
        aspect_id, field = target.split(".", 1)
        val = raw_metadata[src_key]
        if target == "kc-data-sensitivity.classification":
            norm = SENSITIVITY_MAP.get(str(val).strip().lower().replace("-", "_").replace(" ", "_"))
            if norm is None:
                raise ValueError(f"Unmapped sensitivity tag {val!r} rejected (fail-closed).")
            mapped: Any = norm
        elif target == "official-data-product-spec.tier":
            tier = str(val).strip().upper()
            if tier not in ALLOWED_TIERS:
                raise ValueError(f"Invalid tier: {val!r}.")
            mapped = tier
        elif target == "kc-ai-readiness.verified_query_count":
            if isinstance(val, list):
                mapped = len(val)
            elif isinstance(val, int) and not isinstance(val, bool) and val >= 0:
                mapped = val
            else:
                raise ValueError(f"Invalid verified_queries value: {val!r}.")
        else:
            mapped = val
        out.setdefault(aspect_id, {})[field] = mapped
    return out


def extract_snowflake_semantic_view_aspect(semantic_view: Mapping[str, Any]) -> dict[str, Any]:
    """Summarize a Snowflake Semantic View into `kc-ai-readiness` aspect fields."""
    queries = list(semantic_view.get("verified_queries", []))
    metrics = [str(m) for m in semantic_view.get("metrics", [])]
    dims = [str(d) for d in semantic_view.get("dimensions", [])]
    return {
        "semantic_view_fqn": str(semantic_view["fqn"]),
        "has_semantic_layer": bool(metrics or dims),
        "verified_query_count": len(queries),
        "metric_names": metrics,
        "dimension_count": len(dims),
    }


def build_gcs_discovery_spec(
    *,
    project_id: str,
    bq_location: str = "US",
    connection_id: str = "kc_ai_conn",
    include_patterns: Sequence[str] = ("curated/parquet/**", "curated/csv/**"),
    exclude_patterns: Sequence[str] = ("**/_temporary/**", "**/_SUCCESS", "**/*.tmp"),
) -> dict[str, Any]:
    """Build a `dataplex_v1.DataDiscoverySpec` publishing BigLake tables with glob filters."""
    from google.cloud import dataplex_v1

    if not include_patterns or not exclude_patterns:
        raise ValueError("Both include_patterns and exclude_patterns must be non-empty.")
    spec = dataplex_v1.DataDiscoverySpec(
        bigquery_publishing_config=dataplex_v1.DataDiscoverySpec.BigQueryPublishingConfig(
            table_type=dataplex_v1.DataDiscoverySpec.BigQueryPublishingConfig.TableType.BIGLAKE,
            connection=f"projects/{project_id}/locations/{bq_location.lower()}/connections/{connection_id}",
        ),
        storage_config=dataplex_v1.DataDiscoverySpec.StorageConfig(
            include_patterns=list(include_patterns),
            exclude_patterns=list(exclude_patterns),
        ),
    )
    return {
        "table_type": spec.bigquery_publishing_config.table_type.name,
        "connection": spec.bigquery_publishing_config.connection,
        "include_patterns": list(spec.storage_config.include_patterns),
        "exclude_patterns": list(spec.storage_config.exclude_patterns),
    }


def check_external_tenant_gate(
    environ: Mapping[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Return masked live-readiness status for `DATABRICKS_HOST` and `SNOWFLAKE_ACCOUNT`."""
    env = os.environ if environ is None else environ
    dbx = env.get("DATABRICKS_HOST", "").strip()
    sf = env.get("SNOWFLAKE_ACCOUNT", "").strip()
    return {
        "databricks": {
            "configured": dbx.startswith("https://") and len(dbx) > 8,
            "masked": mask_identifier(dbx.removeprefix("https://")) if dbx.startswith("https://") else "",
        },
        "snowflake": {
            "configured": bool(sf) and not sf.startswith(("<", "$")),
            "masked": mask_identifier(sf) if sf else "",
        },
    }


def verify_solution_invariants(project_id: str = DEFAULT_DRY_RUN_PROJECT) -> dict[str, Any]:
    """Run positive and negative checks across both blueprints, tag maps, and GCS discovery."""
    dbx = json.loads((SPECS_DIR / "databricks_unity_transfer.json").read_text(encoding="utf-8"))
    sf = json.loads((SPECS_DIR / "snowflake_horizon_transfer.json").read_text(encoding="utf-8"))
    dbx_res = validate_connector_blueprint(dbx)
    sf_res = validate_connector_blueprint(sf)

    mapped_dbx = map_external_tags_to_aspects(
        {"unity.table_properties.tier": "GOLD", "unity.tags.sensitivity": "pii_restricted"},
        dbx["aspect_mapping"],
    )
    assert mapped_dbx["kc-data-sensitivity"]["classification"] == "RESTRICTED_PII"
    assert mapped_dbx["official-data-product-spec"]["tier"] == "GOLD"

    mapped_sf = map_external_tags_to_aspects(
        {
            "horizon.tag.DATA_CLASS": "HIGHLY_CONFIDENTIAL_PII",
            "horizon.semantic_view.verified_queries": ["q1", "q2"],
        },
        sf["aspect_mapping"],
    )
    assert mapped_sf["kc-data-sensitivity"]["classification"] == "RESTRICTED_PII"
    assert mapped_sf["kc-ai-readiness"]["verified_query_count"] == 2

    # Negative check 1: fail-closed on unknown sensitivity value.
    try:
        map_external_tags_to_aspects(
            {"unity.tags.sensitivity": "GDPR_UNKNOWN_LABEL"}, dbx["aspect_mapping"]
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError on unrecognized sensitivity tag.")

    # Negative check 2: reject inline credential key inside source_config.
    bad_spec = json.loads(json.dumps(dbx))
    bad_spec["source_config"]["api_key"] = "disallowed-inline-value"
    try:
        validate_connector_blueprint(bad_spec)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for inline credential key.")

    sv = extract_snowflake_semantic_view_aspect(
        {"fqn": "ANALYTICS_PROD.CURATED.SV_MARGIN", "metrics": ["m1"], "dimensions": ["d1"], "verified_queries": ["q1"]}
    )
    assert sv["has_semantic_layer"] and sv["verified_query_count"] == 1
    disc = build_gcs_discovery_spec(project_id=project_id)
    assert disc["table_type"] == "BIGLAKE"
    gate = check_external_tenant_gate({})
    assert not gate["databricks"]["configured"] and not gate["snowflake"]["configured"]
    return {"databricks": dbx_res, "snowflake": sf_res, "gcs_table_type": disc["table_type"]}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.2 Reference Solution runner.")
    parser.add_argument("--print-plan", action="store_true", help="Print steps and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline validation checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan:
        print("[05.2][solution][plan] Validate Databricks Unity & Snowflake Horizon specs, tag maps, Semantic Views, and GCS DataDiscoverySpec.")
        return 0

    cfg = load_config()
    proj = cfg.project_id if cfg.is_valid_project else DEFAULT_DRY_RUN_PROJECT
    summary = verify_solution_invariants(project_id=proj)
    print(f"[05.2][solution] All invariants passed: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
