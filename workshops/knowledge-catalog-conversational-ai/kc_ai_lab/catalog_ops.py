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
"""Knowledge Catalog (Dataplex Universal Catalog) SDK helpers and REST v1 fallbacks."""

from __future__ import annotations

import time
from collections.abc import Collection, Mapping, Sequence
from typing import Any

from kc_ai_lab.config import KcAiConfig

SCHEMA_JOIN_ASPECT_TYPE: str = "dataplex-types.global.schema-join"
SCHEMA_JOIN_ASPECT_RESOURCE: str = (
    "projects/dataplex-types/locations/global/aspectTypes/schema-join"
)
MAX_LOOKUP_CONTEXT_RESOURCES: int = 10
ALLOWED_LOOKUP_CONTEXT_FORMATS: frozenset[str] = frozenset({"yaml", "xml", "json"})
DATAPLEX_REST_BASE: str = "https://dataplex.googleapis.com/v1"

ALLOWED_REGIONAL_ALIGNMENTS: dict[str, frozenset[str]] = {
    "global": frozenset({"global", "us-central1"}),
    "us": frozenset({"us", "us-central1", "us-east1", "us-east4", "us-west1", "us-south1"}),
    "eu": frozenset({"eu", "europe-west1", "europe-west4", "europe-west3", "europe-west2"}),
}

# Verified 15 unique Hosted Remote MCP tools across 3 official endpoints.
HOSTED_MCP_ENDPOINTS: dict[str, tuple[str, ...]] = {
    "https://dataplex.googleapis.com/mcp": (
        "search_entries",
        "lookup_context",
        "lookup_entry",
    ),
    "https://dataplex.googleapis.com/mcp/data-products": (
        "create_data_product",
        "get_data_product",
        "list_data_products",
        "update_data_product",
        "delete_data_product",
        "create_data_asset",
        "get_data_asset",
        "list_data_assets",
        "update_data_asset",
        "delete_data_asset",
        "get_operation",
    ),
    "https://datalineage.googleapis.com/mcp": ("search_lineage",),
}


def validate_schema_join_aspects(aspects: Mapping[str, Any]) -> None:
    """Enforce the `entryLinkTypes/schema-join` rule: exactly 1 mandatory system aspect.

    Knowledge Catalog requires the system aspect `dataplex-types.global.schema-join`
    (with `data.joins` and optional `userManaged`) and disallows extra custom aspects.
    """
    if not isinstance(aspects, Mapping) or len(aspects) != 1:
        raise ValueError(
            f"`schema-join` EntryLinks require exactly 1 aspect ({SCHEMA_JOIN_ASPECT_TYPE!r}); "
            f"received {len(aspects) if isinstance(aspects, Mapping) else type(aspects).__name__}."
        )
    key = next(iter(aspects.keys()))
    if key != SCHEMA_JOIN_ASPECT_TYPE:
        raise ValueError(
            f"Disallowed aspect key {key!r} on `schema-join` EntryLink; "
            f"only {SCHEMA_JOIN_ASPECT_TYPE!r} is permitted."
        )
    payload = aspects[key]
    if not isinstance(payload, Mapping) or "data" not in payload:
        raise ValueError(f"Aspect {SCHEMA_JOIN_ASPECT_TYPE!r} must include a `data` mapping.")
    data = payload["data"]
    if not isinstance(data, Mapping) or not data.get("joins"):
        raise ValueError(f"Aspect {SCHEMA_JOIN_ASPECT_TYPE!r} `data.joins` must be non-empty.")


def validate_lookup_context_resources(resources: Sequence[str]) -> list[str]:
    """Validate `LookupContextRequest.resources` bounds (`1 <= len <= 10`)."""
    if isinstance(resources, (str, bytes)) or not isinstance(resources, Sequence):
        raise ValueError("`resources` must be a non-empty sequence of Dataplex entry names.")
    cleaned = [str(r).strip() for r in resources if str(r).strip()]
    if not cleaned:
        raise ValueError("`resources` must contain at least 1 Dataplex entry resource name.")
    if len(cleaned) != len(resources):
        raise ValueError("`resources` must not contain empty or whitespace-only entries.")
    if len(cleaned) > MAX_LOOKUP_CONTEXT_RESOURCES:
        raise ValueError(
            f"`lookup_context` supports at most {MAX_LOOKUP_CONTEXT_RESOURCES} resources per call; "
            f"received {len(cleaned)}."
        )
    return cleaned


def validate_regional_alignment(app_location: str, gateway_region: str) -> None:
    """Enforce Gemini Enterprise / Agent Gateway regional alignment (`global->us-central1`, `eu->europe-west1`)."""
    app_loc = (app_location or "").strip().lower()
    gw_reg = (gateway_region or "").strip().lower()
    allowed = ALLOWED_REGIONAL_ALIGNMENTS.get(app_loc)
    if allowed is None:
        raise ValueError(
            f"Unsupported app location {app_location!r}; expected one of "
            f"{sorted(ALLOWED_REGIONAL_ALIGNMENTS)}."
        )
    if gw_reg not in allowed:
        raise ValueError(
            f"Regional misalignment: app location {app_loc!r} cannot route to gateway region "
            f"{gw_reg!r} (allowed: {sorted(allowed)})."
        )


def check_fqn_allowed(fqn: str, allowed_projects: Collection[str]) -> str:
    """Fail-closed guard blocking INFORMATION_SCHEMA and unauthorized 3-part BigQuery FQNs."""
    cleaned = (fqn or "").strip().strip("`")
    if not cleaned:
        raise ValueError("Table FQN must be non-empty.")
    if "information_schema" in cleaned.lower():
        raise ValueError(f"INFORMATION_SCHEMA access is prohibited: {cleaned!r}.")
    parts = [p.strip("`").strip() for p in cleaned.split(".") if p.strip("`").strip()]
    if len(parts) < 2 or len(parts) > 3:
        raise ValueError(f"Expected `dataset.table` or `project.dataset.table`, got {cleaned!r}.")
    if len(parts) == 3:
        allowed_lower = {p.strip().lower() for p in allowed_projects}
        if parts[0].lower() not in allowed_lower:
            raise ValueError(
                f"Cross-project FQN {cleaned!r} is outside allowed projects {sorted(allowed_lower)}."
            )
    return ".".join(parts)


def build_bigquery_entry_name(
    project_id: str,
    bq_location: str,
    dataset: str,
    table: str,
) -> str:
    """Construct canonical `@bigquery` Dataplex Universal Catalog entry resource name."""
    loc = bq_location.strip().lower()
    return (
        f"projects/{project_id}/locations/{loc}/entryGroups/@bigquery/entries/"
        f"bigquery.googleapis.com/projects/{project_id}/datasets/{dataset}/tables/{table}"
    )


def get_catalog_client(cfg: KcAiConfig) -> Any:
    """Return `dataplex_v1.CatalogServiceClient` configured with caller quota project."""
    from google.api_core.client_options import ClientOptions
    from google.cloud import dataplex_v1

    opts = ClientOptions(quota_project_id=cfg.project_id) if cfg.is_valid_project else None
    return dataplex_v1.CatalogServiceClient(client_options=opts)


def wait_for_bigquery_entry(
    client: Any,
    entry_name: str,
    *,
    max_attempts: int = 6,
    base_delay_s: float = 1.5,
) -> Any:
    """Poll `lookup_entry` with exponential backoff to handle async `@bigquery` ingestion lag."""
    from google.cloud import dataplex_v1

    last_exc: Exception | None = None
    for attempt in range(max(1, max_attempts)):
        try:
            parts = entry_name.split("/")
            parent = "/".join(parts[:4])
            return client.lookup_entry(
                request=dataplex_v1.LookupEntryRequest(name=parent, entry=entry_name)
            )
        except Exception as exc:
            if "notfound" not in type(exc).__name__.lower() and "404" not in str(exc):
                raise
            last_exc = exc
            if attempt + 1 < max_attempts:
                time.sleep(base_delay_s * (2**attempt))
    raise TimeoutError(
        f"Timed out waiting for async @bigquery entry ingestion: {entry_name}"
    ) from last_exc


def lookup_entry_context(
    client: Any,
    project_id: str,
    location: str,
    resources: Sequence[str],
    *,
    context: str | None = None,
    output_format: str = "yaml",
    context_budget: int | None = None,
) -> Any:
    """Invoke `CatalogServiceClient.lookup_context` using verified proto fields only."""
    from google.cloud import dataplex_v1

    validated = validate_lookup_context_resources(resources)
    fmt = output_format.strip().lower()
    if fmt not in ALLOWED_LOOKUP_CONTEXT_FORMATS:
        raise ValueError(
            f"Unsupported lookup_context format {output_format!r}; "
            f"expected one of {sorted(ALLOWED_LOOKUP_CONTEXT_FORMATS)}."
        )
    options: dict[str, str] = {"format": fmt}
    if context_budget is not None:
        if context_budget <= 0:
            raise ValueError("`context_budget` must be a positive character budget.")
        options["context_budget"] = str(int(context_budget))
    req_kwargs: dict[str, Any] = {
        "name": f"projects/{project_id}/locations/{location.lower()}",
        "resources": validated,
        "options": options,
    }
    if context:
        req_kwargs["context"] = context
    return client.lookup_context(request=dataplex_v1.LookupContextRequest(**req_kwargs))


def build_data_domain_rest_request(
    project_id: str,
    location: str,
    domain_id: str,
    *,
    display_name: str,
    description: str,
    parent_domain: str | None = None,
) -> dict[str, Any]:
    """Build REST v1 request for Preview Data Domains (absent from `google-cloud-dataplex==2.22.0`)."""
    body: dict[str, Any] = {
        "displayName": display_name,
        "description": description,
    }
    if parent_domain:
        body["parentDomain"] = parent_domain
    return {
        "method": "POST",
        "url": (
            f"{DATAPLEX_REST_BASE}/projects/{project_id}/locations/{location.lower()}"
            f"/dataDomains?dataDomainId={domain_id}"
        ),
        "json": body,
    }


def build_change_request_rest_request(
    project_id: str,
    location: str,
    entry_name: str,
    *,
    proposed_overview: str,
    summary: str,
) -> dict[str, Any]:
    """Build REST v1 request for Governance Workflow `changeRequests` (90-day TTL, Preview)."""
    return {
        "method": "POST",
        "url": (
            f"{DATAPLEX_REST_BASE}/projects/{project_id}/locations/{location.lower()}"
            "/changeRequests"
        ),
        "json": {
            "summary": summary,
            "targetResource": entry_name,
            "proposedAspectData": {
                "dataplex-types.global.overview": {"content": proposed_overview}
            },
        },
    }


def build_unstructured_profile_rest_request(
    project_id: str,
    location: str,
    scan_id: str,
    *,
    object_table_resource: str,
    execution_identity: str | None = None,
) -> dict[str, Any]:
    """Build REST v1 DataScan payload for Preview Unstructured Profiling (`graph-profile`)."""
    body: dict[str, Any] = {
        "data": {"resource": object_table_resource},
        "dataProfileSpec": {
            "mode": "UNSTRUCTURED",
            "postScanActions": {"bigqueryExport": {}},
        },
    }
    if execution_identity:
        body["executionIdentity"] = execution_identity
    return {
        "method": "POST",
        "url": (
            f"{DATAPLEX_REST_BASE}/projects/{project_id}/locations/{location.lower()}"
            f"/dataScans?dataScanId={scan_id}"
        ),
        "json": body,
    }


def invoke_dataplex_rest_v1(
    request_spec: Mapping[str, Any],
    cfg: KcAiConfig,
    *,
    timeout_s: float = 30.0,
) -> dict[str, Any]:
    """Execute a validated Dataplex REST v1 fallback request using caller ADC credentials."""
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    url = str(request_spec["url"])
    if not url.startswith(f"{DATAPLEX_REST_BASE}/"):
        raise ValueError(f"Refusing non-Dataplex REST URL: {url!r}")
    creds, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"],
        quota_project_id=cfg.project_id if cfg.is_valid_project else None,
    )
    session = AuthorizedSession(creds)
    resp = session.request(
        method=str(request_spec.get("method", "GET")).upper(),
        url=url,
        json=request_spec.get("json"),
        timeout=timeout_s,
    )
    resp.raise_for_status()
    return dict(resp.json()) if resp.content else {}
