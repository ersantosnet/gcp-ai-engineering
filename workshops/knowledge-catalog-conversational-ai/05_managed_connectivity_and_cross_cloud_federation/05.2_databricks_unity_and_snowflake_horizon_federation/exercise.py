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
"""Lesson 05.2 Exercise: Cross-cloud BigQuery DTS connector & GCS discovery validation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def validate_connector_blueprint(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a Databricks Unity or Snowflake Horizon DTS transfer blueprint.

    Requirements:
    - Confirm `transport == "bigquery_data_transfer_service"`.
    - Require Secret Manager auth (`oauth_m2m_secret_manager` or `key_pair_secret_manager`).
    - Reject any inline credential keys (`password`, `private_key`, `api_key`, etc.).
    - Require non-empty include scopes (`include_catalogs`/`include_schemas` or `include_databases`).
    - Require a mapping target for `kc-data-sensitivity.classification`.
    """
    raise NotImplementedError(
        "Implement validate_connector_blueprint() checking transport, auth, scope, and mappings."
    )


def map_external_tags_to_aspects(
    raw_metadata: Mapping[str, Any],
    aspect_mapping: Mapping[str, str],
) -> dict[str, dict[str, Any]]:
    """Normalize vendor metadata tags into canonical Knowledge Catalog aspects (fail-closed).

    Requirements:
    - Map `kc-data-sensitivity.classification` strictly into
      `{PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED_PII}` and raise `ValueError` on unknown values.
    - Validate `official-data-product-spec.tier` against `{GOLD, SILVER, BRONZE, BRONZE_ADHOC}`.
    - Convert `horizon.semantic_view.verified_queries` lists into integer counts.
    """
    raise NotImplementedError(
        "Implement map_external_tags_to_aspects() with fail-closed sensitivity normalization."
    )


def extract_snowflake_semantic_view_aspect(semantic_view: Mapping[str, Any]) -> dict[str, Any]:
    """Return `kc-ai-readiness` aspect summary for a harvested Snowflake Semantic View."""
    raise NotImplementedError(
        "Implement extract_snowflake_semantic_view_aspect() counting verified queries and metrics."
    )


def build_gcs_discovery_spec(
    *,
    project_id: str,
    bq_location: str = "US",
    connection_id: str = "kc_ai_conn",
    include_patterns: Sequence[str] = ("curated/parquet/**", "curated/csv/**"),
    exclude_patterns: Sequence[str] = ("**/_temporary/**", "**/_SUCCESS", "**/*.tmp"),
) -> dict[str, Any]:
    """Construct a validated `dataplex_v1.DataDiscoverySpec` publishing `BIGLAKE` tables."""
    raise NotImplementedError(
        "Implement build_gcs_discovery_spec() using google.cloud.dataplex_v1.DataDiscoverySpec."
    )


def check_external_tenant_gate(
    environ: Mapping[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Inspect `DATABRICKS_HOST` and `SNOWFLAKE_ACCOUNT` and return safe masked readiness status."""
    raise NotImplementedError(
        "Implement check_external_tenant_gate() gating unlicensed external tenants cleanly."
    )
