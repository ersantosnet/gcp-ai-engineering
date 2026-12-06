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
"""Lakehouse Iceberg REST, Knowledge Catalog FQN guard, Lineage, and Conversational REST ops."""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from typing import Any, Literal

from lakehouse_lab.config import (
    GLOBAL_ICEBERG_REST_ENDPOINT,
    PUBLIC_DATASET_WAREHOUSES,
    PUBLIC_LAKEHOUSE_LOCATION,
    LakehouseConfig,
)
from lakehouse_lab.sanitizer import sanitize_text
from lakehouse_lab.schemas import CONTROL_CHAR_RE, iter_unquote_strict

_FQN_SEG_RE: re.Pattern[str] = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_ENCODED_PATH_META_RE: re.Pattern[str] = re.compile(r"%(?:25)*(?:2e|2f|5c)", re.IGNORECASE)
_CLOUD_SCOPE: str = "https://www.googleapis.com/auth/cloud-platform"


@dataclass(frozen=True, slots=True)
class CatalogProbeResult:
    """Normalized outcome of probing a Lakehouse Iceberg REST `/v1/config` endpoint."""

    endpoint: str
    warehouse: str
    location: str
    status_code: int
    ok: bool
    prefixes: tuple[str, ...]
    defaults: dict[str, Any]
    overrides: dict[str, Any]
    error: str = ""


def _build_authorized_session(session: Any | None) -> Any:
    if session is not None:
        return session
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=[_CLOUD_SCOPE])
    return AuthorizedSession(creds)


def validate_dataplex_fqn(
    fqn: str,
    *,
    expected_project: str | None = None,
) -> tuple[bool, str]:
    """Fail closed on `INFORMATION_SCHEMA`, traversal, SSRF, CRLF, or cross-project FQNs.

    Call this strictly before `CatalogServiceClient.get_entry()` to prevent BigQuery
    `INFORMATION_SCHEMA` `PermissionDenied` errors and unsafe resource path injection.
    """
    if not isinstance(fqn, str):
        return False, "FQN must be a non-empty string."
    if CONTROL_CHAR_RE.search(fqn) or any(ch.isspace() for ch in fqn):
        return False, "FQN must not contain control characters or whitespace."
    raw = fqn.strip()
    if not raw:
        return False, "FQN must be a non-empty string."
    try:
        candidates = iter_unquote_strict(raw)
    except ValueError as exc:
        return False, f"FQN rejected: {exc}"
    for cand in candidates:
        if "\\" in cand or ".." in cand:
            return False, "FQN contains disallowed path traversal or backslash characters."
        if "://" in cand or "/" in cand or any(ch.isspace() for ch in cand):
            return False, "FQN must be a dot-separated identifier without URL schemes or slashes."

    raw_parts = raw.split(".")
    if not (2 <= len(raw_parts) <= 4):
        return False, f"FQN must have 2 to 4 dot-separated segments; got {len(raw_parts)}."
    parts: list[str] = []
    for raw_seg in raw_parts:
        if raw_seg.startswith("`") or raw_seg.endswith("`"):
            if len(raw_seg) < 3 or not (raw_seg.startswith("`") and raw_seg.endswith("`")):
                return False, f"FQN segment has unbalanced backticks: {raw_seg!r}."
            seg = raw_seg[1:-1]
            if "`" in seg:
                return False, f"FQN segment has repeated backticks: {raw_seg!r}."
        else:
            seg = raw_seg
        if not seg or not _FQN_SEG_RE.match(seg):
            return False, f"FQN contains invalid identifier segment {seg!r}."
        if seg.lower() == "information_schema":
            return (
                False,
                "INFORMATION_SCHEMA views are excluded from Knowledge Catalog `get_entry()` "
                "lookups (fail-closed guard against PermissionDenied).",
            )
        parts.append(seg)

    if expected_project:
        clean_expected = expected_project.strip().lower()
        if clean_expected and len(parts) >= 3 and parts[0].lower() != clean_expected:
            return (
                False,
                f"FQN project {parts[0]!r} does not match expected project {expected_project!r}.",
            )

    return True, "ok"


def validate_table_rule_path(namespace_path: str, table_location: str) -> tuple[bool, str]:
    """Enforce Lakehouse table-rule containment: `gs://{namespace_path}/.../{table}`."""
    if not isinstance(namespace_path, str) or not isinstance(table_location, str):
        return False, "namespace_path and table_location must be strings."
    for raw_arg in (namespace_path, table_location):
        if CONTROL_CHAR_RE.search(raw_arg) or any(ch.isspace() for ch in raw_arg):
            return False, "namespace_path and table_location must not contain control chars or whitespace."
    if not namespace_path or not table_location:
        return False, "namespace_path and table_location must be non-empty."
    if _ENCODED_PATH_META_RE.search(namespace_path) or _ENCODED_PATH_META_RE.search(table_location):
        return False, "Percent-encoded dot, slash, or backslash sequences are prohibited."

    try:
        ns_candidates = iter_unquote_strict(namespace_path)
        loc_candidates = iter_unquote_strict(table_location)
    except ValueError as exc:
        return False, f"Invalid path encoding: {exc}"

    for cand in ns_candidates + loc_candidates:
        if any(ch.isspace() for ch in cand):
            return False, "Whitespace (raw or encoded) is prohibited in table locations."
        if "\\" in cand or ".." in cand or "?" in cand or "#" in cand:
            return False, "Traversal, backslash, query, or fragment characters are prohibited."

    ns_body = (
        namespace_path[len("gs://") :]
        if namespace_path.startswith("gs://")
        else namespace_path
    )
    if "://" in ns_body:
        return False, "namespace_path must not contain non-gs:// URL schemes."
    if ns_body.startswith("/") or "//" in ns_body:
        return False, "namespace_path contains empty path segments."
    ns_clean = ns_body[:-1] if ns_body.endswith("/") else ns_body
    if not ns_clean or any(seg in {"", ".", ".."} for seg in ns_clean.split("/")):
        return False, "namespace_path must contain valid non-empty segments."

    if not table_location.startswith("gs://"):
        return False, "table_location must be a `gs://` URI."
    loc_body = table_location[len("gs://") :]
    if "://" in loc_body:
        return False, "table_location contains a nested URL scheme."
    if loc_body.startswith("/") or "//" in loc_body:
        return False, "table_location contains empty path segments."
    loc_clean = loc_body[:-1] if loc_body.endswith("/") else loc_body

    prefix = f"{ns_clean}/"
    for cand in loc_candidates:
        if not cand.startswith("gs://"):
            return False, "Decoded table_location must remain a `gs://` URI."
        cand_body = cand[len("gs://") :]
        if cand_body.startswith("/") or "//" in cand_body:
            return False, "Decoded table_location contains empty path segments."
        cand_clean = cand_body[:-1] if cand_body.endswith("/") else cand_body
        if not cand_clean.startswith(prefix):
            return (
                False,
                f"table_location {table_location!r} escapes namespace root `gs://{ns_clean}/`.",
            )
        rel = cand_clean[len(prefix) :]
        if not rel or any(seg in {"", ".", ".."} for seg in rel.split("/")):
            return False, "table_location must specify a valid nested table directory under namespace."

    if not loc_clean.startswith(prefix):
        return False, f"table_location {table_location!r} escapes namespace root `gs://{ns_clean}/`."
    return True, "ok"


def build_iceberg_rest_headers(
    project_id: str,
    *,
    vended_credentials: bool = True,
) -> dict[str, str]:
    """Construct standard Lakehouse Iceberg REST headers with caller billing attribution."""
    clean_proj = (project_id or "").strip()
    if not clean_proj:
        raise ValueError("`project_id` must be non-empty for x-goog-user-project attribution.")
    headers: dict[str, str] = {
        "x-goog-user-project": clean_proj,
        "Accept": "application/json",
    }
    if vended_credentials:
        headers["X-Iceberg-Access-Delegation"] = "vended-credentials"
    return headers


def build_spark_iceberg_catalog_config(
    cfg: LakehouseConfig,
    *,
    client_mode: Literal["spark_sql", "dataproc_session"] = "dataproc_session",
    warehouse: str | None = None,
    endpoint: str | None = None,
) -> dict[str, str]:
    """Build Spark Iceberg REST catalog properties respecting the `rest.auth.type` split.

    Use `"google"` for direct `spark_sql` / Iceberg 1.10+ shorthand and
    `"org.apache.iceberg.gcp.auth.GoogleAuthManager"` for Managed Spark sessions.
    """
    if client_mode not in {"spark_sql", "dataproc_session"}:
        raise ValueError(
            f"client_mode must be 'spark_sql' or 'dataproc_session', got {client_mode!r}."
        )
    cat = cfg.lakehouse_catalog
    prefix = f"spark.sql.catalog.{cat}"
    target_endpoint = endpoint or cfg.regional_rest_endpoint
    target_warehouse = warehouse or cfg.iceberg_warehouse_uri
    auth_type = (
        "google"
        if client_mode == "spark_sql"
        else "org.apache.iceberg.gcp.auth.GoogleAuthManager"
    )
    return {
        prefix: "org.apache.iceberg.spark.SparkCatalog",
        f"{prefix}.type": "rest",
        f"{prefix}.uri": target_endpoint,
        f"{prefix}.warehouse": target_warehouse,
        f"{prefix}.header.x-goog-user-project": cfg.project_id,
        f"{prefix}.header.X-Iceberg-Access-Delegation": "vended-credentials",
        f"{prefix}.rest.auth.type": auth_type,
        f"{prefix}.io-impl": "org.apache.iceberg.gcp.gcs.GCSFileIO",
    }


def probe_iceberg_rest_config(
    cfg: LakehouseConfig,
    *,
    warehouse: str,
    endpoint: str | None = None,
    location: str = PUBLIC_LAKEHOUSE_LOCATION,
    session: Any | None = None,
    timeout_sec: float = 15.0,
) -> CatalogProbeResult:
    """Issue a read-only `GET {endpoint}/v1/config?warehouse=...` via `AuthorizedSession`."""
    resolved_endpoint = endpoint or (
        GLOBAL_ICEBERG_REST_ENDPOINT
        if location.strip().upper() == "US"
        else cfg.regional_rest_endpoint
    )
    base = resolved_endpoint.rstrip("/")
    query = urllib.parse.urlencode({"warehouse": warehouse})
    url = f"{base}/v1/config?{query}"
    headers = build_iceberg_rest_headers(cfg.project_id, vended_credentials=True)

    try:
        http = _build_authorized_session(session)
        resp = http.get(url, headers=headers, timeout=timeout_sec)
    except Exception as exc:
        return CatalogProbeResult(
            endpoint=base,
            warehouse=warehouse,
            location=location,
            status_code=0,
            ok=False,
            prefixes=(),
            defaults={},
            overrides={},
            error=sanitize_text(str(exc), project_id=cfg.project_id, mode="mask")[:240],
        )

    status = int(getattr(resp, "status_code", 0) or 0)
    if status >= 400 or status == 0:
        snippet = sanitize_text(
            (getattr(resp, "text", "") or "")[:512],
            project_id=cfg.project_id,
            mode="mask",
        )[:200]
        return CatalogProbeResult(
            endpoint=base,
            warehouse=warehouse,
            location=location,
            status_code=status,
            ok=False,
            prefixes=(),
            defaults={},
            overrides={},
            error=f"HTTP {status}: {snippet}",
        )

    payload = resp.json() if callable(getattr(resp, "json", None)) else {}
    defaults = dict(payload.get("defaults") or {})
    overrides = dict(payload.get("overrides") or {})
    raw_prefix = overrides.get("prefix") or defaults.get("prefix")
    prefixes = (str(raw_prefix),) if raw_prefix else ()
    return CatalogProbeResult(
        endpoint=base,
        warehouse=warehouse,
        location=location,
        status_code=status,
        ok=True,
        prefixes=prefixes,
        defaults=defaults,
        overrides=overrides,
    )


def probe_public_datasets(
    cfg: LakehouseConfig,
    *,
    session: Any | None = None,
) -> list[CatalogProbeResult]:
    """Probe both read-only `US` Borderless Lakehouse public dataset Iceberg warehouses."""
    return [
        probe_iceberg_rest_config(
            cfg,
            warehouse=uri,
            endpoint=GLOBAL_ICEBERG_REST_ENDPOINT,
            location=PUBLIC_LAKEHOUSE_LOCATION,
            session=session,
        )
        for uri in PUBLIC_DATASET_WAREHOUSES.values()
    ]


def _build_dataplex_entry_name(cfg: LakehouseConfig, entry_fqn: str) -> str:
    parts = [p.strip("`") for p in entry_fqn.strip().split(".")]
    proj = parts[0] if len(parts) >= 3 else cfg.project_id
    if len(parts) == 4:
        _, catalog, namespace, table = parts
        entry_id = f"bigquery.googleapis.com/projects/{proj}/datasets/{catalog}.{namespace}/tables/{table}"
        group = "@biglake"
    elif len(parts) == 3:
        _, dataset, table = parts
        entry_id = f"bigquery.googleapis.com/projects/{proj}/datasets/{dataset}/tables/{table}"
        group = "@bigquery"
    else:
        dataset, table = parts
        entry_id = f"bigquery.googleapis.com/projects/{proj}/datasets/{dataset}/tables/{table}"
        group = "@bigquery"
    return f"projects/{proj}/locations/{cfg.bq_location}/entryGroups/{group}/entries/{entry_id}"


def fetch_dataplex_entry_guarded(
    cfg: LakehouseConfig,
    entry_fqn: str,
    *,
    client: Any | None = None,
    session: Any | None = None,
    expected_project: str | None = None,
) -> dict[str, Any]:
    """Validate `entry_fqn` fail-closed before fetching a Knowledge Catalog entry.

    Prefers GAPIC `dataplex_v1.CatalogServiceClient.get_entry()` (or an injected spy client)
    and falls back to `AuthorizedSession` REST with `x-goog-user-project` when GAPIC is absent.
    """
    allowed, reason = validate_dataplex_fqn(entry_fqn, expected_project=expected_project)
    if not allowed:
        raise ValueError(f"Blocked Knowledge Catalog lookup for {entry_fqn!r}: {reason}")
    parts = [p.strip("`") for p in entry_fqn.strip().split(".")]
    if expected_project:
        clean_expected = expected_project.strip().lower()
        effective_project = (parts[0] if len(parts) >= 3 else cfg.project_id).strip().lower()
        if clean_expected and effective_project != clean_expected:
            raise ValueError(
                f"Blocked Knowledge Catalog lookup for {entry_fqn!r}: effective project "
                f"{effective_project!r} does not match expected project {expected_project!r}."
            )

    entry_name = _build_dataplex_entry_name(cfg, entry_fqn)
    if client is not None:
        entry = client.get_entry(name=entry_name)
        if isinstance(entry, dict):
            return entry
        return {
            "name": getattr(entry, "name", entry_name),
            "fully_qualified_name": getattr(entry, "fully_qualified_name", entry_fqn),
            "entry_type": getattr(entry, "entry_type", ""),
        }

    if session is None:
        try:
            from google.api_core.client_options import ClientOptions
            from google.cloud import dataplex_v1

            opts = ClientOptions(quota_project_id=cfg.project_id) if cfg.is_valid_project else None
            gapic = dataplex_v1.CatalogServiceClient(client_options=opts)
            entry = gapic.get_entry(name=entry_name)
            return {
                "name": getattr(entry, "name", entry_name),
                "fully_qualified_name": getattr(entry, "fully_qualified_name", entry_fqn),
                "entry_type": getattr(entry, "entry_type", ""),
            }
        except ImportError:
            pass

    http = _build_authorized_session(session)
    url = f"https://dataplex.googleapis.com/v1/{entry_name}"
    resp = http.get(url, headers={"x-goog-user-project": cfg.project_id}, timeout=20.0)
    resp.raise_for_status()
    return dict(resp.json())


def build_table_options_payload(
    *,
    enable_table_management: bool = True,
    enable_bigquery_dml: bool = True,
    max_snapshot_age_days: int = 5,
    min_snapshots_to_keep: int = 1,
    compression: Literal["zstd", "snappy"] = "zstd",
) -> dict[str, str]:
    """Build validated Lakehouse Iceberg `table-options` property pairs."""
    if enable_table_management and not enable_bigquery_dml:
        raise ValueError(
            "`gcp.biglake.table-management.enabled` requires `gcp.biglake.bigquery-dml.enabled=true`."
        )
    if compression not in {"zstd", "snappy"}:
        raise ValueError(f"compression must be 'zstd' or 'snappy', got {compression!r}.")
    if max_snapshot_age_days < 1 or max_snapshot_age_days > 3650:
        raise ValueError("max_snapshot_age_days must be between 1 and 3650.")
    if min_snapshots_to_keep < 1 or min_snapshots_to_keep > 1000:
        raise ValueError("min_snapshots_to_keep must be between 1 and 1000.")

    max_age_ms = max_snapshot_age_days * 86_400_000
    return {
        "gcp.biglake.table-management.enabled": str(enable_table_management).lower(),
        "gcp.biglake.bigquery-dml.enabled": str(enable_bigquery_dml).lower(),
        "history.expire.max-snapshot-age-ms": str(max_age_ms),
        "history.expire.min-snapshots-to-keep": str(min_snapshots_to_keep),
        "write.parquet.compression-codec": compression,
        "write.target-file-size-bytes": str(256 * 1024 * 1024),
    }


def search_lineage_rest(
    cfg: LakehouseConfig,
    target_fqn: str,
    *,
    direction: Literal["upstream", "downstream"] = "upstream",
    session: Any | None = None,
    timeout_sec: float = 20.0,
) -> dict[str, Any]:
    """Query Data Lineage `searchLinks` REST API using `AuthorizedSession` (`x-goog-user-project`)."""
    allowed, reason = validate_dataplex_fqn(target_fqn)
    if not allowed:
        raise ValueError(f"Blocked Data Lineage query for {target_fqn!r}: {reason}")
    http = _build_authorized_session(session)
    parent = f"projects/{cfg.project_id}/locations/{cfg.bq_location}"
    url = f"https://datalineage.googleapis.com/v1/{parent}:searchLinks"
    key = "target" if direction == "upstream" else "source"
    clean_fqn = target_fqn.strip()
    body = {key: {"fullyQualifiedName": f"bigquery:{clean_fqn}"}}
    resp = http.post(
        url,
        json=body,
        headers={"x-goog-user-project": cfg.project_id, "Content-Type": "application/json"},
        timeout=timeout_sec,
    )
    resp.raise_for_status()
    return dict(resp.json())


def build_conversational_analytics_headers(project_id: str) -> dict[str, str]:
    """Return REST headers for `geminidataanalytics.googleapis.com` with caller billing project."""
    clean = (project_id or "").strip()
    if not clean:
        raise ValueError("`project_id` must be non-empty.")
    return {
        "x-goog-user-project": clean,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


__all__ = [
    "CatalogProbeResult",
    "build_conversational_analytics_headers",
    "build_iceberg_rest_headers",
    "build_spark_iceberg_catalog_config",
    "build_table_options_payload",
    "fetch_dataplex_entry_guarded",
    "probe_iceberg_rest_config",
    "probe_public_datasets",
    "search_lineage_rest",
    "validate_dataplex_fqn",
    "validate_table_rule_path",
]
