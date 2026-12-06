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
"""Reverse-order, idempotent teardown of ledger-tracked Lakehouse cloud resources."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from lakehouse_lab.config import PROJECT_ID_RE, LakehouseConfig, is_placeholder_project
from lakehouse_lab.ledger import list_resources, mark_resource_status
from lakehouse_lab.safety import (
    MODEL_ARMOR_REP_ENDPOINT_TEMPLATE,
    get_dlp_client,
    get_model_armor_client,
)
from lakehouse_lab.sanitizer import sanitize_text

# Lower priority runs FIRST (children before parents, reverse creation order)
_TEARDOWN_PRIORITY: dict[str, int] = {
    "model_armor_template": 10,
    "dlp_template": 15,
    "dataplex_entry": 20,
    "dataplex_scan": 22,
    "dataplex_entry_group": 24,
    "data_product": 25,
    "dataplex_aspect_type": 26,
    "data_domain": 28,
    "iceberg_table": 30,
    "iceberg_namespace": 34,
    "iceberg_catalog": 38,
    "bq_routine": 40,
    "bq_model": 42,
    "bq_view": 45,
    "bq_table": 48,
    "bq_dataset": 55,
    "gcs_object": 60,
    "gcs_prefix": 65,
}
_UNFINISHED_STATUSES: frozenset[str] = frozenset({"ACTIVE", "FAILED"})

_CLOUD_SCOPE: str = "https://www.googleapis.com/auth/cloud-platform"


@dataclass(slots=True)
class TeardownReport:
    """Structured summary of owner-scoped or full Lakehouse resource teardown."""

    owner_tag: str
    deleted: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    planned: list[str] = field(default_factory=list)
    dry_run: bool = False
    remaining_active: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable report dictionary."""
        return asdict(self)


def _is_not_found(exc: Exception) -> bool:
    try:
        from google.api_core.exceptions import NotFound

        if isinstance(exc, NotFound):
            return True
    except ImportError:
        pass
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code == 404:
        return True
    msg = str(exc).lower()
    return any(tok in msg for tok in ("404", "not found", "does not exist", "already deleted"))


def _is_valid_project(project_id: str) -> bool:
    clean = (project_id or "").strip()
    return bool(clean) and not is_placeholder_project(clean) and bool(PROJECT_ID_RE.match(clean))


def _split_gcs_uri(uri: str) -> tuple[str, str]:
    body = uri.strip().removeprefix("gs://").strip("/")
    if "/" in body:
        bucket, prefix = body.split("/", 1)
        return bucket, prefix
    return body, ""


def _get_rest_session(clients: Mapping[str, Any]) -> Any:
    if clients.get("session") is not None:
        return clients["session"]
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=[_CLOUD_SCOPE])
    return AuthorizedSession(creds)


def _delete_rest_idempotent(session: Any, url: str, project_id: str) -> None:
    resp = session.delete(url, headers={"x-goog-user-project": project_id}, timeout=20.0)
    status = int(getattr(resp, "status_code", 200) or 200)
    if status == 404:
        return
    if status >= 400:
        raise RuntimeError(f"REST DELETE failed with HTTP {status} for {url}")


def _delete_single(
    kind: str,
    resource_id: str,
    metadata: Mapping[str, Any],
    cfg: LakehouseConfig,
    clients: Mapping[str, Any],
) -> None:
    if bool(metadata.get("dry_run")):
        return
    norm = kind.strip().lower()
    project_id = str(metadata.get("project_id") or cfg.project_id).strip()
    region = str(metadata.get("region") or metadata.get("location") or cfg.region).strip()

    has_injected = (
        (norm.startswith("bq_") and clients.get("bq") is not None)
        or (norm.startswith("gcs_") and clients.get("gcs") is not None)
        or (norm == "dlp_template" and clients.get("dlp") is not None)
        or (norm == "model_armor_template" and clients.get("model_armor") is not None)
        or (norm.startswith(("iceberg_", "dataplex_", "data_")) and (clients.get("session") is not None or clients.get("dataplex") is not None))
    )
    if not has_injected and not _is_valid_project(project_id):
        raise ValueError(
            f"Refusing live teardown of {kind}:{resource_id} with invalid project_id "
            f"({project_id!r}); pass dry_run=True or configure GOOGLE_CLOUD_PROJECT."
        )

    try:
        if norm == "model_armor_template":
            endpoint = MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=region)
            ma = clients.get("model_armor") or get_model_armor_client(region, cfg=cfg, api_endpoint=endpoint)
            name = (
                resource_id
                if resource_id.startswith("projects/")
                else f"projects/{project_id}/locations/{region}/templates/{resource_id}"
            )
            ma.delete_template(request={"name": name})
            return

        if norm == "dlp_template":
            dlp = clients.get("dlp") or get_dlp_client(cfg)
            name = (
                resource_id
                if resource_id.startswith("projects/")
                else f"projects/{project_id}/locations/{region}/deidentifyTemplates/{resource_id}"
            )
            dlp.delete_deidentify_template(request={"name": name})
            return

        if norm in {
            "dataplex_entry",
            "dataplex_entry_group",
            "dataplex_aspect_type",
            "dataplex_scan",
            "data_product",
            "data_domain",
        }:
            dp_client = clients.get("dataplex")
            if dp_client is not None and norm == "dataplex_entry":
                dp_client.delete_entry(name=resource_id)
                return
            session = _get_rest_session(clients)
            url = (
                resource_id
                if resource_id.startswith("https://")
                else f"https://dataplex.googleapis.com/v1/{resource_id.lstrip('/')}"
            )
            _delete_rest_idempotent(session, url, project_id)
            return

        if norm in {"iceberg_table", "iceberg_namespace", "iceberg_catalog"}:
            session = _get_rest_session(clients)
            base = str(metadata.get("endpoint") or cfg.regional_rest_endpoint).rstrip("/")
            url = (
                resource_id
                if resource_id.startswith("https://")
                else f"{base}/{resource_id.lstrip('/')}"
            )
            _delete_rest_idempotent(session, url, project_id)
            return

        if norm in {"bq_routine", "bq_model", "bq_view", "bq_table", "bq_dataset"}:
            bq = clients.get("bq")
            if bq is None:
                from google.cloud import bigquery

                bq = bigquery.Client(project=project_id, location=cfg.bq_location)
            if norm == "bq_routine":
                bq.delete_routine(resource_id, not_found_ok=True)
            elif norm == "bq_model":
                bq.delete_model(resource_id, not_found_ok=True)
            elif norm in {"bq_view", "bq_table"}:
                bq.delete_table(resource_id, not_found_ok=True)
            else:
                bq.delete_dataset(resource_id, delete_contents=True, not_found_ok=True)
            return

        if norm in {"gcs_object", "gcs_prefix"}:
            gcs = clients.get("gcs")
            if gcs is None:
                from google.cloud import storage

                gcs = storage.Client(project=project_id)
            bucket_name, prefix = _split_gcs_uri(resource_id)
            if not bucket_name:
                return
            bucket = gcs.bucket(bucket_name)
            if norm == "gcs_object" and prefix:
                bucket.blob(prefix).delete()
            else:
                for blob in list(gcs.list_blobs(bucket_name, prefix=prefix or None)):
                    blob.delete()
            return

        raise ValueError(f"Unsupported ledger resource kind for teardown: {kind!r}")
    except Exception as exc:
        if _is_not_found(exc):
            return
        raise


def _unfinished_resources(
    *,
    owner_tag: str | None,
    ledger_path: Path | None,
) -> list[dict[str, Any]]:
    """Return resources with `ACTIVE` or `FAILED` status so failed deletions stay visible and retryable."""
    return [
        rec
        for rec in list_resources(owner_tag=owner_tag, ledger_path=ledger_path)
        if str(rec.get("status", "")).upper() in _UNFINISHED_STATUSES
    ]


def _teardown_sort_key(rec: Mapping[str, Any]) -> tuple[int, int, str]:
    kind = str(rec.get("kind", "")).lower()
    res_id = str(rec.get("resource_id", ""))
    # Order 4-part P.C.N.T tables ahead of parent Iceberg namespaces (34) and catalogs (38)
    if kind == "bq_table" and len(res_id.strip("`").split(".")) == 4:
        priority = 30
    else:
        priority = _TEARDOWN_PRIORITY.get(kind, 99)
    # Delete deeper child Dataplex resources (`/entries/`) before parent `entryGroups/<g>`
    depth_key = -res_id.count("/") if kind.startswith("dataplex_") else 0
    return (priority, depth_key, res_id)


def _run_teardown(
    cfg: LakehouseConfig,
    *,
    owner_tag: str | None,
    dry_run: bool,
    ledger_path: Path | None,
    clients: Mapping[str, Any] | None,
) -> TeardownReport:
    label = owner_tag if owner_tag is not None else "all"
    items = _unfinished_resources(owner_tag=owner_tag, ledger_path=ledger_path)
    ordered = sorted(items, key=_teardown_sort_key)

    if dry_run:
        planned = [f"{r['kind']}:{r['resource_id']}" for r in ordered]
        return TeardownReport(
            owner_tag=label,
            planned=planned,
            dry_run=True,
            remaining_active=len(ordered),
        )

    client_map = dict(clients or {})
    deleted: list[str] = []
    failed: list[str] = []
    for rec in ordered:
        kind = str(rec["kind"])
        res_id = str(rec["resource_id"])
        meta = dict(rec.get("metadata") or {})
        key = f"{kind}:{res_id}"
        try:
            _delete_single(kind, res_id, meta, cfg, client_map)
            mark_resource_status(
                kind,
                res_id,
                "DELETED",
                expected_owner_tag=owner_tag,
                ledger_path=ledger_path,
            )
            deleted.append(key)
        except Exception as exc:
            err_msg = sanitize_text(str(exc), project_id=cfg.project_id, mode="mask")[:200]
            mark_resource_status(
                kind,
                res_id,
                "FAILED",
                expected_owner_tag=owner_tag,
                error=err_msg,
                ledger_path=ledger_path,
            )
            safe_key = sanitize_text(key, project_id=cfg.project_id, mode="mask")
            failed.append(f"{safe_key} ({err_msg})")

    remaining = len(_unfinished_resources(owner_tag=owner_tag, ledger_path=ledger_path))
    return TeardownReport(
        owner_tag=label,
        deleted=deleted,
        failed=failed,
        dry_run=False,
        remaining_active=remaining,
    )


def teardown_owner(
    cfg: LakehouseConfig,
    owner: str,
    *,
    dry_run: bool = False,
    ledger_path: Path | None = None,
    clients: Mapping[str, Any] | None = None,
) -> TeardownReport:
    """Idempotently tear down all `ACTIVE` ledger resources owned by `owner`."""
    clean_owner = (owner or "").strip()
    if not clean_owner:
        raise ValueError("`owner` must be a non-empty string.")
    return _run_teardown(
        cfg,
        owner_tag=clean_owner,
        dry_run=dry_run,
        ledger_path=ledger_path,
        clients=clients,
    )


def teardown_all(
    cfg: LakehouseConfig,
    *,
    dry_run: bool = False,
    ledger_path: Path | None = None,
    clients: Mapping[str, Any] | None = None,
) -> TeardownReport:
    """Idempotently tear down every `ACTIVE` resource in the active ledger."""
    return _run_teardown(
        cfg,
        owner_tag=None,
        dry_run=dry_run,
        ledger_path=ledger_path,
        clients=clients,
    )


__all__ = ["TeardownReport", "teardown_all", "teardown_owner"]
