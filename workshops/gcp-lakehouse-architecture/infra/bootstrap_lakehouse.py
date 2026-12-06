#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Idempotent regional Lakehouse, Knowledge Catalog, and safety bootstrap CLI.

Provisions or verifies the writable ``us-central1`` Google Cloud Lakehouse spine
while leaving read-only ``US`` Borderless Lakehouse public datasets untouched:

1. Validates configuration and ADC preflight (zero network I/O in ``--dry-run``).
2. Creates or verifies the regional Lakehouse Apache Iceberg REST catalog
   (``https://biglake.<region>.rep.googleapis.com/iceberg/v1/restcatalog``) and
   Medallion namespaces (``medallion``, ``bronze``, ``silver``, ``gold``).
3. Creates or verifies regional Knowledge Catalog (Dataplex) entry group and
   Medallion tier aspect type in ``<region>``.
4. Creates or verifies the regional Cloud DLP v2 de-identification template
   (``lakehouse-workshop-dlp-deid``).
5. Idempotently ensures the Regional Model Armor template
   (``lakehouse-workshop-ma-guard``) against ``modelarmor.<region>.rep.googleapis.com``
   without ever modifying project-wide Model Armor floor settings.
6. Optionally executes ``data/seed_lakehouse_tables.sql`` with enforced
   ``maximum_bytes_billed`` when present.

Every non-Terraform resource created by this CLI is recorded in
``lakehouse_lab.ledger`` for deterministic reverse-order teardown.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

WORKSHOP_DIR: Path = Path(__file__).resolve().parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

DEFAULT_PLACEHOLDER_PROJECT: str = "my-project-id"
CLOUD_PLATFORM_SCOPE: str = "https://www.googleapis.com/auth/cloud-platform"
DEFAULT_ENTRY_GROUP_ID: str = "lakehouse-workshop-entries"
DEFAULT_ASPECT_TYPE_ID: str = "lakehouse-medallion-tier"
SEED_SQL_PATH: Path = WORKSHOP_DIR / "data" / "seed_lakehouse_tables.sql"

_DDL_OBJECT_RE: re.Pattern[str] = re.compile(
    r"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?(?:(?:EXTERNAL|MATERIALIZED)\s+)?"
    r"(?P<kind>TABLE|VIEW|FUNCTION|PROCEDURE)\s+"
    r"(?:IF\s+NOT\s+EXISTS\s+)?"
    r"(?P<name>(?:`[^`]+`|[A-Za-z0-9_\-${}]+)(?:\.(?:`[^`]+`|[A-Za-z0-9_\-${}]+))*)",
    re.IGNORECASE,
)


def _is_not_found_error(exc: Exception) -> bool:
    """Return True when `exc` represents an HTTP/gRPC 404 NotFound response."""
    try:
        from google.api_core.exceptions import NotFound

        if isinstance(exc, NotFound):
            return True
    except ImportError:
        pass
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    return code == 404


def _disable_broken_cloudtop_mtls() -> None:
    """Disable client-certificate mTLS when the Endpoint Verification helper is absent."""
    if not Path("/opt/google/endpoint-verification/bin/apihelper").exists():
        if os.environ.get("GOOGLE_API_USE_CLIENT_CERTIFICATE", "").strip().lower() != "false":
            os.environ["GOOGLE_API_USE_CLIENT_CERTIFICATE"] = "false"


def _split_sql_statements(sql: str) -> list[str]:
    """Split a GoogleSQL script into statements outside quotes and comments."""
    stmts: list[str] = []
    buf: list[str] = []
    quote_mode: str | None = None
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if quote_mode is not None:
            if ch == "\\" and i + 1 < n:
                buf.append(sql[i : i + 2])
                i += 2
                continue
            if len(quote_mode) == 3:
                if sql.startswith(quote_mode, i):
                    buf.append(quote_mode)
                    quote_mode = None
                    i += 3
                    continue
            elif ch == quote_mode:
                buf.append(ch)
                quote_mode = None
                i += 1
                continue
            buf.append(ch)
            i += 1
            continue

        if ch == "-" and nxt == "-":
            while i < n and sql[i] not in ("\n", "\r"):
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                i += 1
            i = i + 2 if i + 1 < n else n
            buf.append(" ")
            continue
        if sql.startswith("'''", i) or sql.startswith('"""', i):
            quote_mode = sql[i : i + 3]
            buf.append(quote_mode)
            i += 3
            continue
        if ch in ("'", '"', "`"):
            quote_mode = ch
            buf.append(ch)
            i += 1
            continue
        if ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                stmts.append(stmt)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


def _create_authorized_session() -> Any:
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=[CLOUD_PLATFORM_SCOPE])
    return AuthorizedSession(creds)


def _dedupe_namespaces(primary: str) -> tuple[str, ...]:
    ordered: list[str] = []
    for candidate in (primary.strip() or "medallion", "bronze", "silver", "gold"):
        if candidate not in ordered:
            ordered.append(candidate)
    return tuple(ordered)


def _resolve_config(
    *,
    project: str | None,
    region: str | None,
    bq_location: str | None,
    dataset: str | None,
    catalog: str | None,
    namespace: str | None,
    bucket: str | None,
    owner_tag: str,
    dry_run: bool,
) -> Any:
    from lakehouse_lab.config import (
        DEFAULT_BQ_CONNECTION,
        DEFAULT_BQ_DATASET,
        DEFAULT_BQ_LOCATION,
        DEFAULT_DLP_TEMPLATE_ID,
        DEFAULT_ICEBERG_NAMESPACE,
        DEFAULT_LAKEHOUSE_CATALOG,
        DEFAULT_MODEL_ARMOR_TEMPLATE_ID,
        DEFAULT_RESOURCE_REGION,
        LakehouseConfig,
        load_dotenv_file,
    )
    from lakehouse_lab.preflight import verify_gcp_preflight

    dotenv_override = os.environ.get("DOTENV_PATH", "").strip()
    env_path = Path(dotenv_override) if dotenv_override else None
    dotenv_vals = load_dotenv_file(env_path=env_path)

    merged_env = dict(os.environ)
    if isinstance(dotenv_vals, dict):
        for key, val in dotenv_vals.items():
            if key not in merged_env or not merged_env[key].strip():
                merged_env[key] = str(val)

    if project:
        merged_env["GOOGLE_CLOUD_PROJECT"] = project.strip()
        merged_env["GCP_PROJECT_ID"] = project.strip()
    if region:
        merged_env["GOOGLE_CLOUD_REGION"] = region.strip()
    if bq_location:
        merged_env["BQ_LOCATION"] = bq_location.strip()
    if dataset:
        merged_env["BQ_DATASET"] = dataset.strip()
    if catalog:
        merged_env["LAKEHOUSE_CATALOG"] = catalog.strip()
    if namespace:
        merged_env["ICEBERG_NAMESPACE"] = namespace.strip()
    if bucket:
        merged_env["GCS_BUCKET"] = bucket.strip()

    if not dry_run:
        cfg = verify_gcp_preflight(
            env_path=env_path,
            environ=merged_env,
            check_live_apis=False,
        )
    else:
        raw_proj = (
            project
            or merged_env.get("GOOGLE_CLOUD_PROJECT")
            or merged_env.get("GCP_PROJECT_ID")
            or DEFAULT_PLACEHOLDER_PROJECT
        ).strip() or DEFAULT_PLACEHOLDER_PROJECT
        cfg = LakehouseConfig(
            project_id=raw_proj,
            region=(
                region or merged_env.get("GOOGLE_CLOUD_REGION") or DEFAULT_RESOURCE_REGION
            ).strip(),
            bq_location=(
                bq_location or merged_env.get("BQ_LOCATION") or DEFAULT_BQ_LOCATION
            ).strip(),
            bq_dataset=(dataset or merged_env.get("BQ_DATASET") or DEFAULT_BQ_DATASET).strip(),
            bq_connection=(merged_env.get("BQ_CONNECTION") or DEFAULT_BQ_CONNECTION).strip(),
            lakehouse_catalog=(
                catalog or merged_env.get("LAKEHOUSE_CATALOG") or DEFAULT_LAKEHOUSE_CATALOG
            ).strip(),
            iceberg_namespace=(
                namespace or merged_env.get("ICEBERG_NAMESPACE") or DEFAULT_ICEBERG_NAMESPACE
            ).strip(),
            gcs_bucket=(bucket or merged_env.get("GCS_BUCKET") or "").strip(),
            dlp_template_id=(
                merged_env.get("DLP_TEMPLATE_ID") or DEFAULT_DLP_TEMPLATE_ID
            ).strip(),
            model_armor_template_id=(
                merged_env.get("MODEL_ARMOR_TEMPLATE_ID") or DEFAULT_MODEL_ARMOR_TEMPLATE_ID
            ).strip(),
            owner_tag=owner_tag,
        )

    return replace(
        cfg,
        region=region.strip() if region else cfg.region,
        bq_location=bq_location.strip() if bq_location else cfg.bq_location,
        bq_dataset=dataset.strip() if dataset else cfg.bq_dataset,
        lakehouse_catalog=catalog.strip() if catalog else cfg.lakehouse_catalog,
        iceberg_namespace=namespace.strip() if namespace else cfg.iceberg_namespace,
        gcs_bucket=bucket.strip() if bucket else cfg.gcs_bucket,
        owner_tag=owner_tag,
    )


def _ensure_iceberg_catalog_and_namespaces(
    cfg: Any,
    *,
    dry_run: bool,
    ledger_path: Path | None,
    session: Any | None = None,
) -> dict[str, Any]:
    """Create or verify the regional Iceberg REST catalog and Medallion namespaces."""
    from lakehouse_lab.catalog_ops import build_iceberg_rest_headers
    from lakehouse_lab.ledger import record_resource

    endpoint = cfg.regional_rest_endpoint.rstrip("/")
    catalog_id = cfg.lakehouse_catalog
    catalog_url = f"{endpoint}/extensions/projects/{cfg.project_id}/catalogs/{catalog_id}"
    prefix = f"projects/{cfg.project_id}/catalogs/{catalog_id}"
    namespaces = _dedupe_namespaces(cfg.iceberg_namespace)

    if dry_run:
        return {
            "endpoint": endpoint,
            "region": cfg.region,
            "catalog_name": catalog_id,
            "catalog_url": catalog_url,
            "warehouse": cfg.iceberg_warehouse_uri,
            "catalog_status": "planned",
            "namespaces": [
                {
                    "namespace": ns,
                    "url": f"{endpoint}/v1/{prefix}/namespaces/{ns}",
                    "status": "planned",
                }
                for ns in namespaces
            ],
        }

    active_session = session if session is not None else _create_authorized_session()
    headers = build_iceberg_rest_headers(cfg.project_id, vended_credentials=True)

    cat_get = active_session.get(catalog_url, headers=headers, timeout=20.0)
    catalog_status = "existing"
    if cat_get.status_code == 404:
        create_url = f"{endpoint}/extensions/projects/{cfg.project_id}/catalogs"
        payload = {
            "catalog_type": "CATALOG_TYPE_BIGLAKE",
            "credential_mode": "CREDENTIAL_MODE_VENDED_CREDENTIALS",
            "default_location": cfg.iceberg_warehouse_uri,
            "description": f"Regional Lakehouse Iceberg REST catalog ({cfg.region}).",
        }
        cat_post = active_session.post(
            create_url,
            params={"iceberg-catalog-id": catalog_id},
            headers=headers,
            json=payload,
            timeout=30.0,
        )
        if cat_post.status_code in {200, 201}:
            catalog_status = "created"
            record_resource(
                "iceberg_catalog",
                catalog_url,
                owner_tag=cfg.owner_tag,
                metadata={
                    "project_id": cfg.project_id,
                    "region": cfg.region,
                    "catalog": catalog_id,
                    "endpoint": endpoint,
                },
                ledger_path=ledger_path,
            )
        elif cat_post.status_code == 409:
            catalog_status = "existing"
        else:
            raise RuntimeError(
                f"Failed creating regional Iceberg catalog {catalog_id!r} "
                f"(HTTP {cat_post.status_code})."
            )
    elif cat_get.status_code >= 400:
        raise RuntimeError(
            f"Failed inspecting regional Iceberg catalog {catalog_id!r} "
            f"(HTTP {cat_get.status_code})."
        )

    ns_results: list[dict[str, str]] = []
    ns_collection_url = f"{endpoint}/v1/{prefix}/namespaces"
    for ns in namespaces:
        ns_url = f"{ns_collection_url}/{ns}"
        ns_get = active_session.get(ns_url, headers=headers, timeout=20.0)
        if ns_get.status_code == 200:
            ns_results.append({"namespace": ns, "url": ns_url, "status": "existing"})
            continue
        if ns_get.status_code != 404:
            raise RuntimeError(
                f"Failed inspecting Iceberg namespace {ns!r} (HTTP {ns_get.status_code})."
            )
        ns_post = active_session.post(
            ns_collection_url,
            headers=headers,
            json={
                "namespace": [ns],
                "properties": {
                    "workshop": "gcp-lakehouse-architecture",
                    "owner": cfg.owner_tag,
                },
            },
            timeout=20.0,
        )
        if ns_post.status_code in {200, 201}:
            record_resource(
                "iceberg_namespace",
                ns_url,
                owner_tag=cfg.owner_tag,
                metadata={
                    "project_id": cfg.project_id,
                    "region": cfg.region,
                    "catalog": catalog_id,
                    "namespace": ns,
                    "endpoint": endpoint,
                },
                ledger_path=ledger_path,
            )
            ns_results.append({"namespace": ns, "url": ns_url, "status": "created"})
        elif ns_post.status_code == 409:
            ns_results.append({"namespace": ns, "url": ns_url, "status": "existing"})
        else:
            raise RuntimeError(
                f"Failed creating Iceberg namespace {ns!r} (HTTP {ns_post.status_code})."
            )

    return {
        "endpoint": endpoint,
        "region": cfg.region,
        "catalog_name": catalog_id,
        "catalog_url": catalog_url,
        "warehouse": cfg.iceberg_warehouse_uri,
        "catalog_status": catalog_status,
        "namespaces": ns_results,
    }


def _ensure_knowledge_catalog_resources(
    cfg: Any,
    *,
    dry_run: bool,
    ledger_path: Path | None,
    session: Any | None = None,
) -> dict[str, Any]:
    """Create or verify regional Knowledge Catalog entry group and Medallion aspect type."""
    from lakehouse_lab.ledger import record_resource

    parent = f"projects/{cfg.project_id}/locations/{cfg.region}"
    eg_name = f"{parent}/entryGroups/{DEFAULT_ENTRY_GROUP_ID}"
    at_name = f"{parent}/aspectTypes/{DEFAULT_ASPECT_TYPE_ID}"

    if dry_run:
        return {
            "region": cfg.region,
            "entry_group": {"name": eg_name, "status": "planned"},
            "aspect_type": {"name": at_name, "status": "planned"},
        }

    active_session = session if session is not None else _create_authorized_session()
    headers = {"x-goog-user-project": cfg.project_id}
    base = "https://dataplex.googleapis.com/v1"

    eg_status = "existing"
    eg_get = active_session.get(f"{base}/{eg_name}", headers=headers, timeout=20.0)
    if eg_get.status_code == 404:
        eg_post = active_session.post(
            f"{base}/{parent}/entryGroups",
            params={"entryGroupId": DEFAULT_ENTRY_GROUP_ID},
            headers=headers,
            json={
                "displayName": "Lakehouse Workshop Entry Group",
                "description": "Logical governance entry group for Lakehouse workshop assets.",
                "labels": {"workshop": "gcp-lakehouse-architecture"},
            },
            timeout=30.0,
        )
        if eg_post.status_code in {200, 201}:
            eg_status = "created"
            record_resource(
                "dataplex_entry_group",
                eg_name,
                owner_tag=cfg.owner_tag,
                metadata={
                    "project_id": cfg.project_id,
                    "region": cfg.region,
                    "resource_type": "entry_group",
                },
                ledger_path=ledger_path,
            )
        elif eg_post.status_code != 409:
            raise RuntimeError(
                f"Failed creating Knowledge Catalog entry group (HTTP {eg_post.status_code})."
            )
    elif eg_get.status_code >= 400:
        raise RuntimeError(
            f"Failed inspecting Knowledge Catalog entry group (HTTP {eg_get.status_code})."
        )

    at_status = "existing"
    at_get = active_session.get(f"{base}/{at_name}", headers=headers, timeout=20.0)
    if at_get.status_code == 404:
        at_post = active_session.post(
            f"{base}/{parent}/aspectTypes",
            params={"aspectTypeId": DEFAULT_ASPECT_TYPE_ID},
            headers=headers,
            json={
                "displayName": "Lakehouse Medallion Tier",
                "description": "Classifies logical and hybrid Medallion assets by tier and domain.",
                "labels": {"workshop": "gcp-lakehouse-architecture"},
                "metadataTemplate": {
                    "name": "LakehouseMedallionTier",
                    "type": "record",
                    "recordFields": [
                        {
                            "name": "tier",
                            "type": "enum",
                            "index": 1,
                            "enumValues": [
                                {"name": "BRONZE", "index": 1},
                                {"name": "SILVER", "index": 2},
                                {"name": "GOLD", "index": 3},
                            ],
                            "constraints": {"required": True},
                        },
                        {"name": "domain", "type": "string", "index": 2},
                        {"name": "certified", "type": "bool", "index": 3},
                    ],
                },
            },
            timeout=30.0,
        )
        if at_post.status_code in {200, 201}:
            at_status = "created"
            record_resource(
                "dataplex_aspect_type",
                at_name,
                owner_tag=cfg.owner_tag,
                metadata={
                    "project_id": cfg.project_id,
                    "region": cfg.region,
                    "resource_type": "aspect_type",
                },
                ledger_path=ledger_path,
            )
        elif at_post.status_code != 409:
            raise RuntimeError(
                f"Failed creating Knowledge Catalog aspect type (HTTP {at_post.status_code})."
            )
    elif at_get.status_code >= 400:
        raise RuntimeError(
            f"Failed inspecting Knowledge Catalog aspect type (HTTP {at_get.status_code})."
        )

    return {
        "region": cfg.region,
        "entry_group": {"name": eg_name, "status": eg_status},
        "aspect_type": {"name": at_name, "status": at_status},
    }


def _ensure_regional_dlp_template(
    cfg: Any,
    *,
    dry_run: bool,
    ledger_path: Path | None,
    dlp_client: Any | None = None,
) -> dict[str, Any]:
    """Create or verify the regional Cloud DLP v2 de-identification template."""
    from lakehouse_lab.ledger import record_resource

    parent = f"projects/{cfg.project_id}/locations/{cfg.region}"
    template_name = cfg.dlp_template_name

    if dry_run:
        return {
            "region": cfg.region,
            "template_name": template_name,
            "status": "planned",
        }

    from google.api_core.client_options import ClientOptions
    from google.api_core.exceptions import AlreadyExists, NotFound
    from google.cloud import dlp_v2
    from lakehouse_lab.config import is_placeholder_project

    if dlp_client is None:
        quota_project = None if is_placeholder_project(cfg.project_id) else cfg.project_id
        dlp_client = dlp_v2.DlpServiceClient(
            client_options=ClientOptions(quota_project_id=quota_project)
        )

    created = False
    try:
        dlp_client.get_deidentify_template(request={"name": template_name})
    except NotFound:
        template = dlp_v2.DeidentifyTemplate(
            display_name="Lakehouse Workshop PII De-Identification Template",
            description=(
                "Replaces detected PII infoTypes with [INFO_TYPE] tokens strictly before "
                "Regional Model Armor screening."
            ),
            deidentify_config=dlp_v2.DeidentifyConfig(
                info_type_transformations=dlp_v2.InfoTypeTransformations(
                    transformations=[
                        dlp_v2.InfoTypeTransformations.InfoTypeTransformation(
                            primitive_transformation=dlp_v2.PrimitiveTransformation(
                                replace_with_info_type_config=dlp_v2.ReplaceWithInfoTypeConfig()
                            )
                        )
                    ]
                )
            ),
        )
        try:
            dlp_client.create_deidentify_template(
                request={
                    "parent": parent,
                    "template_id": cfg.dlp_template_id,
                    "deidentify_template": template,
                }
            )
            created = True
        except AlreadyExists:
            created = False

    if created:
        record_resource(
            "dlp_template",
            template_name,
            owner_tag=cfg.owner_tag,
            metadata={
                "project_id": cfg.project_id,
                "region": cfg.region,
                "template_id": cfg.dlp_template_id,
            },
            ledger_path=ledger_path,
        )

    return {
        "region": cfg.region,
        "template_name": template_name,
        "status": "created" if created else "existing",
    }


def _ensure_regional_model_armor_template(
    cfg: Any,
    *,
    dry_run: bool,
    ledger_path: Path | None,
    armor_client: Any | None = None,
) -> dict[str, Any]:
    """Ensure the Regional Model Armor template without touching project floor settings."""
    from lakehouse_lab.ledger import record_resource

    region = cfg.region
    template_id = cfg.model_armor_template_id
    endpoint = f"modelarmor.{region}.rep.googleapis.com"
    parent = f"projects/{cfg.project_id}/locations/{region}"
    template_name = cfg.model_armor_template_name

    if dry_run:
        return {
            "endpoint": endpoint,
            "region": region,
            "template_name": template_name,
            "status": "planned",
            "floor_settings_mutated": False,
        }

    from google.api_core.client_options import ClientOptions
    from google.api_core.exceptions import AlreadyExists, NotFound
    from google.cloud import modelarmor_v1
    from lakehouse_lab.config import is_placeholder_project

    if armor_client is None:
        quota_project = None if is_placeholder_project(cfg.project_id) else cfg.project_id
        armor_client = modelarmor_v1.ModelArmorClient(
            client_options=ClientOptions(
                api_endpoint=endpoint,
                quota_project_id=quota_project,
            )
        )

    created = False
    try:
        armor_client.get_template(request={"name": template_name})
    except NotFound:
        template = modelarmor_v1.Template(
            filter_config=modelarmor_v1.FilterConfig(
                pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                    filter_enforcement=(
                        modelarmor_v1.PiAndJailbreakFilterSettings.PiAndJailbreakFilterEnforcement.ENABLED
                    ),
                    confidence_level=modelarmor_v1.DetectionConfidenceLevel.LOW_AND_ABOVE,
                ),
                malicious_uri_filter_settings=modelarmor_v1.MaliciousUriFilterSettings(
                    filter_enforcement=(
                        modelarmor_v1.MaliciousUriFilterSettings.MaliciousUriFilterEnforcement.ENABLED
                    ),
                ),
                rai_settings=modelarmor_v1.RaiFilterSettings(
                    rai_filters=[
                        modelarmor_v1.RaiFilterSettings.RaiFilter(
                            filter_type=modelarmor_v1.RaiFilterType.HATE_SPEECH,
                            confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                        ),
                        modelarmor_v1.RaiFilterSettings.RaiFilter(
                            filter_type=modelarmor_v1.RaiFilterType.DANGEROUS,
                            confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                        ),
                        modelarmor_v1.RaiFilterSettings.RaiFilter(
                            filter_type=modelarmor_v1.RaiFilterType.HARASSMENT,
                            confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                        ),
                        modelarmor_v1.RaiFilterSettings.RaiFilter(
                            filter_type=modelarmor_v1.RaiFilterType.SEXUALLY_EXPLICIT,
                            confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                        ),
                    ]
                ),
            ),
        )
        try:
            armor_client.create_template(
                parent=parent,
                template_id=template_id,
                template=template,
            )
            created = True
        except AlreadyExists:
            created = False

    if created:
        record_resource(
            "model_armor_template",
            template_name,
            owner_tag=cfg.owner_tag,
            metadata={
                "project_id": cfg.project_id,
                "region": region,
                "template_id": template_id,
                "endpoint": endpoint,
            },
            ledger_path=ledger_path,
        )
    return {
        "endpoint": endpoint,
        "region": region,
        "template_name": template_name,
        "status": "created" if created else "existing",
        "floor_settings_mutated": False,
    }


def _classify_ddl_object(stmt: str, cfg: Any) -> dict[str, Any] | None:
    """Classify a `CREATE TABLE/VIEW/FUNCTION/PROCEDURE` statement for ledger tracking."""
    match = _DDL_OBJECT_RE.match(stmt)
    if not match:
        return None
    sql_kind = match.group("kind").upper()
    cleaned_fqn = match.group("name").replace("`", "").strip()
    parts = [seg.strip() for seg in cleaned_fqn.split(".") if seg.strip()]
    if not parts:
        return None
    normalized_fqn = ".".join(parts)

    if sql_kind == "TABLE" and len(parts) == 4:
        proj, cat, ns, tbl = parts
        endpoint = cfg.regional_rest_endpoint.rstrip("/")
        return {
            "kind": "iceberg_table",
            "resource_id": (
                f"{endpoint}/v1/projects/{proj}/catalogs/{cat}/namespaces/{ns}/tables/{tbl}"
            ),
            "fqn": normalized_fqn,
            "metadata": {
                "project_id": cfg.project_id,
                "region": cfg.region,
                "catalog": cat,
                "namespace": ns,
                "table": tbl,
                "fqn": normalized_fqn,
                "endpoint": endpoint,
            },
        }

    if sql_kind == "VIEW":
        kind = "bq_view"
    elif sql_kind in {"FUNCTION", "PROCEDURE"}:
        kind = "bq_routine"
    else:
        kind = "bq_table"

    return {
        "kind": kind,
        "resource_id": normalized_fqn,
        "fqn": normalized_fqn,
        "metadata": {
            "project_id": cfg.project_id,
            "dataset": cfg.bq_dataset,
            "location": cfg.bq_location,
        },
    }


def _sql_object_exists(
    item: dict[str, Any],
    cfg: Any,
    *,
    client: Any,
    has_injected_bq: bool,
    rest_session: Any | None,
) -> bool:
    """Return True if the target table, view, routine, or 4-part Iceberg table already exists."""
    kind = item["kind"]
    if kind == "iceberg_table":
        if rest_session is not None:
            from lakehouse_lab.catalog_ops import build_iceberg_rest_headers

            headers = build_iceberg_rest_headers(cfg.project_id, vended_credentials=True)
            resp = rest_session.get(item["resource_id"], headers=headers, timeout=20.0)
            if resp.status_code == 200:
                return True
            if resp.status_code == 404:
                return False
            raise RuntimeError(
                f"Failed inspecting Iceberg table {item['fqn']!r} (HTTP {resp.status_code})."
            )
        if not has_injected_bq:
            return False

    getter_name = "get_routine" if kind == "bq_routine" else "get_table"
    getter = getattr(client, getter_name, None)
    if not callable(getter):
        return False
    try:
        getter(item["fqn"])
        return True
    except Exception as exc:
        if _is_not_found_error(exc):
            return False
        raise


def _seed_lakehouse_sql(
    cfg: Any,
    *,
    dry_run: bool,
    ledger_path: Path | None,
    bq_client: Any | None = None,
    session: Any | None = None,
) -> dict[str, Any]:
    """Render and optionally execute `data/seed_lakehouse_tables.sql` in `cfg.bq_location`."""
    if not SEED_SQL_PATH.is_file():
        return {
            "seed_sql": SEED_SQL_PATH.name,
            "statement_count": 0,
            "planned_objects": [],
            "executed": False,
            "status": "not_present",
        }

    from lakehouse_lab.config import DEFAULT_MAX_BYTES_BILLED
    from lakehouse_lab.ledger import record_resource
    from lakehouse_lab.sql_runner import render_sql_template

    raw_sql = SEED_SQL_PATH.read_text(encoding="utf-8")
    rendered_sql = render_sql_template(raw_sql, cfg)
    statements = _split_sql_statements(rendered_sql)
    classified = [(stmt, _classify_ddl_object(stmt, cfg)) for stmt in statements]

    planned_objects: list[dict[str, str]] = [
        {"kind": item["kind"], "resource_id": item["resource_id"]}
        for _stmt, item in classified
        if item is not None
    ]

    if dry_run:
        return {
            "seed_sql": SEED_SQL_PATH.name,
            "location": cfg.bq_location,
            "statement_count": len(statements),
            "planned_objects": planned_objects,
            "executed": False,
            "status": "planned",
        }

    from google.cloud import bigquery

    has_injected_bq = bq_client is not None
    client = bq_client if has_injected_bq else bigquery.Client(project=cfg.project_id)
    needs_iceberg_probe = any(
        item is not None and item["kind"] == "iceberg_table" for _stmt, item in classified
    )
    rest_session = session
    if rest_session is None and needs_iceberg_probe and not has_injected_bq:
        rest_session = _create_authorized_session()

    job_config = bigquery.QueryJobConfig(
        maximum_bytes_billed=max(cfg.max_bytes_billed, DEFAULT_MAX_BYTES_BILLED),
        use_query_cache=False,
    )
    created_objects: list[dict[str, str]] = []
    existing_objects: list[dict[str, str]] = []
    created_keys: set[tuple[str, str]] = set()

    for stmt, item in classified:
        pre_existed = False
        if item is not None:
            pre_existed = _sql_object_exists(
                item,
                cfg,
                client=client,
                has_injected_bq=has_injected_bq,
                rest_session=rest_session,
            )

        job = client.query(stmt, job_config=job_config, location=cfg.bq_location)
        job.result()

        if item is not None:
            obj_key = (item["kind"], item["resource_id"])
            summary_entry = {"kind": item["kind"], "resource_id": item["resource_id"]}
            created = not pre_existed
            if created:
                record_resource(
                    item["kind"],
                    item["resource_id"],
                    owner_tag=cfg.owner_tag,
                    metadata=item["metadata"],
                    ledger_path=ledger_path,
                )
                created_keys.add(obj_key)
                created_objects.append(summary_entry)
            elif obj_key not in created_keys:
                existing_objects.append(summary_entry)

    return {
        "seed_sql": SEED_SQL_PATH.name,
        "location": cfg.bq_location,
        "statement_count": len(statements),
        "created_objects": created_objects,
        "existing_objects": existing_objects,
        "executed": True,
        "status": "executed",
    }


def run_bootstrap(
    *,
    project: str | None = None,
    region: str | None = None,
    bq_location: str | None = None,
    dataset: str | None = None,
    catalog: str | None = None,
    namespace: str | None = None,
    bucket: str | None = None,
    owner_tag: str = "bootstrap",
    dry_run: bool = False,
    skip_catalog: bool = False,
    skip_knowledge_catalog: bool = False,
    skip_dlp: bool = False,
    skip_model_armor: bool = False,
    skip_sql: bool = False,
    ledger_path: Path | None = None,
    session: Any | None = None,
    dlp_client: Any | None = None,
    armor_client: Any | None = None,
    bq_client: Any | None = None,
) -> dict[str, Any]:
    """Execute the regional Lakehouse bootstrap workflow (or zero-I/O dry-run plan)."""
    _disable_broken_cloudtop_mtls()
    from lakehouse_lab.config import (
        GLOBAL_ICEBERG_REST_ENDPOINT,
        PUBLIC_DATASET_WAREHOUSES,
        PUBLIC_LAKEHOUSE_LOCATION,
        mask_identifier,
    )
    from lakehouse_lab.ledger import resolve_ledger_path

    cfg = _resolve_config(
        project=project,
        region=region,
        bq_location=bq_location,
        dataset=dataset,
        catalog=catalog,
        namespace=namespace,
        bucket=bucket,
        owner_tag=owner_tag,
        dry_run=dry_run,
    )
    resolved_ledger = resolve_ledger_path(ledger_path)

    catalog_summary: dict[str, Any] = {"skipped": True}
    if not skip_catalog:
        catalog_summary = _ensure_iceberg_catalog_and_namespaces(
            cfg,
            dry_run=dry_run,
            ledger_path=resolved_ledger,
            session=session,
        )

    kc_summary: dict[str, Any] = {"skipped": True}
    if not skip_knowledge_catalog:
        kc_summary = _ensure_knowledge_catalog_resources(
            cfg,
            dry_run=dry_run,
            ledger_path=resolved_ledger,
            session=session,
        )

    dlp_summary: dict[str, Any] = {"skipped": True}
    if not skip_dlp:
        dlp_summary = _ensure_regional_dlp_template(
            cfg,
            dry_run=dry_run,
            ledger_path=resolved_ledger,
            dlp_client=dlp_client,
        )

    ma_summary: dict[str, Any] = {"skipped": True, "floor_settings_mutated": False}
    if not skip_model_armor:
        ma_summary = _ensure_regional_model_armor_template(
            cfg,
            dry_run=dry_run,
            ledger_path=resolved_ledger,
            armor_client=armor_client,
        )

    sql_summary: dict[str, Any] = {"skipped": True}
    if not skip_sql:
        sql_summary = _seed_lakehouse_sql(
            cfg,
            dry_run=dry_run,
            ledger_path=resolved_ledger,
            bq_client=bq_client,
            session=session,
        )

    public_datasets = {
        name: {
            "warehouse": uri,
            "location": PUBLIC_LAKEHOUSE_LOCATION,
            "access": "read_only",
            "config_endpoint": f"{GLOBAL_ICEBERG_REST_ENDPOINT}/v1/config?warehouse={uri}",
        }
        for name, uri in PUBLIC_DATASET_WAREHOUSES.items()
    }

    return {
        "dry_run": dry_run,
        "project_masked": mask_identifier(cfg.project_id),
        "owner_tag": cfg.owner_tag,
        "region": cfg.region,
        "bq_location": cfg.bq_location,
        "bq_dataset": cfg.bq_dataset,
        "gcs_bucket": cfg.gcs_bucket,
        "regional_iceberg_rest_endpoint": cfg.regional_rest_endpoint,
        "public_dataset_endpoints": public_datasets,
        "planned_resources" if dry_run else "resources": {
            "iceberg_catalog": catalog_summary,
            "knowledge_catalog": kc_summary,
            "dlp_template": dlp_summary,
            "model_armor_template": ma_summary,
            "sql_seed": sql_summary,
        },
        "floor_settings_mutated": False,
        "ledger_path": resolved_ledger.name,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Bootstrap regional us-central1 Lakehouse Iceberg REST catalog, namespaces, "
            "Knowledge Catalog resources, DLP v2 template, and Regional Model Armor template."
        )
    )
    parser.add_argument(
        "--project",
        "--project-id",
        dest="project",
        type=str,
        default=None,
        help="Target Google Cloud project ID (overrides GOOGLE_CLOUD_PROJECT).",
    )
    parser.add_argument(
        "--region",
        type=str,
        default=None,
        help="Writable regional location (default: us-central1).",
    )
    parser.add_argument(
        "--bq-location",
        type=str,
        default=None,
        help="BigQuery location for writable workshop tables (default: us-central1).",
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help="Primary BigQuery dataset ID (default: lakehouse_workshop).",
    )
    parser.add_argument(
        "--catalog",
        type=str,
        default=None,
        help="Lakehouse Iceberg REST catalog name (default: lakehouse_catalog).",
    )
    parser.add_argument(
        "--namespace",
        type=str,
        default=None,
        help="Primary Iceberg REST namespace (default: medallion).",
    )
    parser.add_argument(
        "--bucket",
        type=str,
        default=None,
        help="Writable HNS GCS bucket name (default: <project>-lakehouse-ws).",
    )
    parser.add_argument(
        "--owner-tag",
        type=str,
        default="bootstrap",
        help="Ledger owner tag assigned to created resources (default: bootstrap).",
    )
    parser.add_argument(
        "--ledger-path",
        type=Path,
        default=None,
        help="Optional override path for the lakehouse_lab JSON resource ledger.",
    )
    parser.add_argument(
        "--skip-catalog",
        action="store_true",
        help="Skip regional Lakehouse Iceberg REST catalog and namespace creation.",
    )
    parser.add_argument(
        "--skip-knowledge-catalog",
        action="store_true",
        help="Skip regional Knowledge Catalog entry group and aspect type creation.",
    )
    parser.add_argument(
        "--skip-dlp",
        action="store_true",
        help="Skip regional Cloud DLP v2 de-identification template verification.",
    )
    parser.add_argument(
        "--skip-model-armor",
        action="store_true",
        help="Skip Regional Model Armor template creation.",
    )
    parser.add_argument(
        "--skip-sql",
        action="store_true",
        help="Skip executing data/seed_lakehouse_tables.sql.",
    )
    parser.add_argument(
        "--json",
        dest="emit_json",
        action="store_true",
        default=True,
        help="Emit structured sanitized JSON summary (default behavior).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview planned us-central1 resources and read-only US public endpoints with zero network I/O or ledger mutation.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning process exit code (`0` on success)."""
    args = _build_parser().parse_args(list(argv) if argv is not None else None)
    _disable_broken_cloudtop_mtls()

    from lakehouse_lab.config import load_dotenv_file
    from lakehouse_lab.preflight import LakehousePreflightError
    from lakehouse_lab.sanitizer import sanitize_text

    dotenv_override = os.environ.get("DOTENV_PATH", "").strip()
    dotenv_vals = load_dotenv_file(env_path=Path(dotenv_override) if dotenv_override else None)
    dotenv_proj = (
        dotenv_vals.get("GOOGLE_CLOUD_PROJECT") if isinstance(dotenv_vals, dict) else None
    )
    effective_project_id = (
        args.project
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or os.environ.get("GCP_PROJECT_ID")
        or dotenv_proj
        or None
    )

    try:
        summary = run_bootstrap(
            project=args.project,
            region=args.region,
            bq_location=args.bq_location,
            dataset=args.dataset,
            catalog=args.catalog,
            namespace=args.namespace,
            bucket=args.bucket,
            owner_tag=args.owner_tag,
            dry_run=args.dry_run,
            skip_catalog=args.skip_catalog,
            skip_knowledge_catalog=args.skip_knowledge_catalog,
            skip_dlp=args.skip_dlp,
            skip_model_armor=args.skip_model_armor,
            skip_sql=args.skip_sql,
            ledger_path=args.ledger_path,
        )
    except LakehousePreflightError as exc:
        print(
            sanitize_text(f"PREFLIGHT ERROR: {exc}", project_id=effective_project_id),
            file=sys.stderr,
        )
        if getattr(exc, "hint", ""):
            print(f"Hint: {exc.hint}", file=sys.stderr)
        return int(getattr(exc, "exit_code", 2))

    raw_json = json.dumps(summary, indent=2)
    print(sanitize_text(raw_json, project_id=effective_project_id))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
