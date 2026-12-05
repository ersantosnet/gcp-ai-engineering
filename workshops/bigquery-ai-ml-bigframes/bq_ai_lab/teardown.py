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
"""Owner-scoped and full cloud resource teardown driven by `bq_ai_lab.ledger`."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from bq_ai_lab.config import PROJECT_ID_RE, BqAiConfig, is_placeholder_project
from bq_ai_lab.ledger import (
    list_resources,
    mark_resource_status,
    resolve_ledger_path,
)
from bq_ai_lab.safety import MODEL_ARMOR_REP_ENDPOINT_TEMPLATE

_TEARDOWN_PRIORITY: dict[str, int] = {
    "bq_index": 10,
    "bq_vector_index": 10,
    "bq_ai_index": 10,
    "bq_search_index": 10,
    "bq_property_graph": 15,
    "bq_routine": 20,
    "bq_function": 20,
    "bq_python_udf": 20,
    "bq_model": 30,
    "bq_view": 40,
    "bq_table": 45,
    "bq_dataset": 50,
    "gcs_object": 60,
    "gcs_prefix": 65,
    "gcs_bucket": 70,
    "model_armor_template": 80,
    "dlp_template": 90,
}

_SAFE_BQ_IDENT_RE = re.compile(r"^[A-Za-z0-9_.:`-]+$")


@dataclass(slots=True)
class TeardownReport:
    """Structured summary of owner-scoped or full resource cleanup."""

    owner_tag: str
    deleted: list[str]
    failed: list[str]
    remaining_active: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to a JSON-friendly dictionary."""
        return asdict(self)


def _is_not_found_error(exc: Exception) -> bool:
    from google.api_core.exceptions import NotFound

    if isinstance(exc, NotFound):
        return True
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code == 404:
        return True
    msg = str(exc).lower()
    return any(tok in msg for tok in ("404", "not found", "does not exist", "already deleted"))


def _parse_gcs_uri(uri: str) -> tuple[str, str]:
    cleaned = uri.removeprefix("gs://").strip("/")
    if "/" in cleaned:
        bucket, prefix = cleaned.split("/", 1)
        return bucket, prefix
    return cleaned, ""


def _is_valid_project_id(value: str) -> bool:
    cleaned = (value or "").strip()
    return bool(cleaned) and not is_placeholder_project(cleaned) and bool(PROJECT_ID_RE.match(cleaned))


def _destroy_single_resource(
    kind: str,
    resource_id: str,
    metadata: dict[str, Any],
    cfg: BqAiConfig,
    *,
    bq_client: Any | None = None,
    gcs_client: Any | None = None,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> None:
    """Invoke the cloud SDK deletion for a single ledger-tracked resource."""
    project_id = str(metadata.get("project_id") or cfg.project_id).strip()
    if bool(metadata.get("dry_run")):
        return

    norm_kind = kind.strip().lower()
    has_relevant_injected = (
        (bq_client is not None and norm_kind.startswith("bq_"))
        or (gcs_client is not None and norm_kind.startswith("gcs_"))
        or (dlp_client is not None and norm_kind == "dlp_template")
        or (ma_client is not None and norm_kind == "model_armor_template")
    )
    if not has_relevant_injected and not _is_valid_project_id(project_id):
        raise ValueError(
            f"Refusing live teardown of {kind}:{resource_id} with invalid or placeholder "
            f"project_id ({project_id!r}); supply a valid GCP project or pass dry_run=True."
        )

    region = str(metadata.get("region") or metadata.get("location") or cfg.resource_region)

    if norm_kind in {"bq_index", "bq_vector_index", "bq_ai_index", "bq_search_index"}:
        from google.cloud import bigquery

        client = bq_client or bigquery.Client(project=project_id, location=cfg.bq_location)
        table_fqn = str(metadata.get("table_id") or "")
        index_name = resource_id.strip()
        if not table_fqn or not _SAFE_BQ_IDENT_RE.match(index_name) or not _SAFE_BQ_IDENT_RE.match(table_fqn):
            return
        idx_type = (
            "VECTOR INDEX"
            if norm_kind == "bq_vector_index"
            else "SEARCH INDEX"
            if norm_kind == "bq_search_index"
            else "AI INDEX"
            if norm_kind == "bq_ai_index"
            else "INDEX"
        )
        try:
            job = client.query(
                f"DROP {idx_type} IF EXISTS `{index_name.strip('`')}` ON `{table_fqn.strip('`')}`",
                location=cfg.bq_location,
            )
            if callable(getattr(job, "result", None)):
                job.result()
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise
        return

    if norm_kind == "bq_property_graph":
        from google.cloud import bigquery

        client = bq_client or bigquery.Client(project=project_id, location=cfg.bq_location)
        graph_name = resource_id.strip()
        if not graph_name or not _SAFE_BQ_IDENT_RE.match(graph_name):
            raise ValueError(f"Invalid BigQuery property graph identifier: {resource_id!r}")
        try:
            job = client.query(
                f"DROP PROPERTY GRAPH IF EXISTS `{graph_name.strip('`')}`",
                location=cfg.bq_location,
            )
            if callable(getattr(job, "result", None)):
                job.result()
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise
        return

    if norm_kind in {"bq_routine", "bq_function", "bq_python_udf"}:
        from google.cloud import bigquery

        client = bq_client or bigquery.Client(project=project_id, location=cfg.bq_location)
        try:
            client.delete_routine(resource_id, not_found_ok=True)
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise
        return

    if norm_kind == "bq_model":
        from google.cloud import bigquery

        client = bq_client or bigquery.Client(project=project_id, location=cfg.bq_location)
        try:
            client.delete_model(resource_id, not_found_ok=True)
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise
        return

    if norm_kind in {"bq_table", "bq_view"}:
        from google.cloud import bigquery

        client = bq_client or bigquery.Client(project=project_id, location=cfg.bq_location)
        try:
            client.delete_table(resource_id, not_found_ok=True)
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise
        return

    if norm_kind == "bq_dataset":
        from google.cloud import bigquery

        client = bq_client or bigquery.Client(project=project_id, location=cfg.bq_location)
        try:
            client.delete_dataset(resource_id, delete_contents=True, not_found_ok=True)
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise
        return

    if norm_kind in {"gcs_object", "gcs_prefix"}:
        from google.cloud import storage

        client = gcs_client or storage.Client(project=project_id)
        bucket_name, prefix = _parse_gcs_uri(resource_id)
        if not bucket_name:
            return
        bucket = client.bucket(bucket_name)
        try:
            if norm_kind == "gcs_object" and prefix:
                blob = bucket.blob(prefix)
                blob.delete()
            else:
                blobs = list(client.list_blobs(bucket_name, prefix=prefix or None))
                for blob in blobs:
                    blob.delete()
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise
        return

    if norm_kind == "gcs_bucket":
        from google.cloud import storage

        client = gcs_client or storage.Client(project=project_id)
        bucket_name, _ = _parse_gcs_uri(resource_id)
        if not bucket_name:
            return
        try:
            bucket = client.bucket(bucket_name)
            for blob in list(client.list_blobs(bucket_name)):
                blob.delete()
            bucket.delete()
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise
        return

    if norm_kind == "dlp_template":
        from google.api_core.client_options import ClientOptions
        from google.cloud import dlp_v2

        dlp_opts = (
            ClientOptions(quota_project_id=project_id) if _is_valid_project_id(project_id) else None
        )
        client = dlp_client or dlp_v2.DlpServiceClient(client_options=dlp_opts)
        name = (
            resource_id
            if resource_id.startswith("projects/")
            else f"projects/{project_id}/locations/{region}/deidentifyTemplates/{resource_id}"
        )
        try:
            client.delete_deidentify_template(name=name)
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise
        return

    if norm_kind == "model_armor_template":
        from google.api_core.client_options import ClientOptions
        from google.cloud import modelarmor_v1

        endpoint = MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=region)
        ma_opts_kwargs: dict[str, Any] = {"api_endpoint": endpoint}
        if _is_valid_project_id(project_id):
            ma_opts_kwargs["quota_project_id"] = project_id
        client = ma_client or modelarmor_v1.ModelArmorClient(
            client_options=ClientOptions(**ma_opts_kwargs)
        )
        name = (
            resource_id
            if resource_id.startswith("projects/")
            else f"projects/{project_id}/locations/{region}/templates/{resource_id}"
        )
        try:
            client.delete_template(name=name)
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise
        return


def _count_unfinished_resources(
    *,
    owner_tag: str | None,
    ledger_path: Path,
) -> int:
    """Count both `ACTIVE` and `FAILED` entries so failed teardowns are never masked as clean."""
    post_entries = list_resources(
        owner_tag=owner_tag,
        active_only=False,
        ledger_path=ledger_path,
    )
    return sum(
        1 for entry in post_entries if str(entry.get("status", "")).upper() in {"ACTIVE", "FAILED"}
    )


def _execute_teardown(
    *,
    owner_tag: str | None,
    cfg: BqAiConfig | None,
    dry_run: bool,
    ledger_path: Path | None,
    bq_client: Any | None,
    gcs_client: Any | None,
    dlp_client: Any | None,
    ma_client: Any | None,
) -> TeardownReport:
    resolved_ledger = resolve_ledger_path(ledger_path)
    active_cfg = cfg if cfg is not None else BqAiConfig.from_env()
    entries = list_resources(
        owner_tag=owner_tag,
        active_only=False,
        ledger_path=resolved_ledger,
    )
    candidates = [
        e for e in entries if str(e.get("status", "ACTIVE")).upper() in {"ACTIVE", "FAILED"}
    ]
    candidates.sort(
        key=lambda e: _TEARDOWN_PRIORITY.get(str(e.get("kind", "")).lower(), 500)
    )

    deleted: list[str] = []
    failed: list[str] = []

    for entry in candidates:
        kind = str(entry.get("kind", ""))
        resource_id = str(entry.get("resource_id", ""))
        entry_owner = str(entry.get("owner_tag", "default"))
        metadata = dict(entry.get("metadata") or {})
        label = f"{kind}:{resource_id}"

        if dry_run:
            deleted.append(label)
            continue

        try:
            _destroy_single_resource(
                kind,
                resource_id,
                metadata,
                active_cfg,
                bq_client=bq_client,
                gcs_client=gcs_client,
                dlp_client=dlp_client,
                ma_client=ma_client,
            )
            mark_resource_status(
                kind,
                resource_id,
                "DELETED",
                expected_owner_tag=owner_tag if owner_tag is not None else entry_owner,
                ledger_path=resolved_ledger,
            )
            deleted.append(label)
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {exc}"
            mark_resource_status(
                kind,
                resource_id,
                "FAILED",
                expected_owner_tag=owner_tag if owner_tag is not None else entry_owner,
                error=err_msg,
                ledger_path=resolved_ledger,
            )
            failed.append(f"{label} ({err_msg})")

    remaining = _count_unfinished_resources(owner_tag=owner_tag, ledger_path=resolved_ledger)
    return TeardownReport(
        owner_tag=owner_tag if owner_tag is not None else "*",
        deleted=deleted,
        failed=failed,
        remaining_active=remaining,
    )


def teardown_owner(
    owner_tag: str,
    cfg: BqAiConfig | None = None,
    *,
    dry_run: bool = False,
    ledger_path: Path | None = None,
    bq_client: Any | None = None,
    gcs_client: Any | None = None,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> TeardownReport:
    """Clean up only ledger-tracked resources owned by `owner_tag`."""
    if not owner_tag or not owner_tag.strip():
        raise ValueError("`owner_tag` must be a non-empty string.")
    return _execute_teardown(
        owner_tag=owner_tag.strip(),
        cfg=cfg,
        dry_run=dry_run,
        ledger_path=ledger_path,
        bq_client=bq_client,
        gcs_client=gcs_client,
        dlp_client=dlp_client,
        ma_client=ma_client,
    )


def teardown_all(
    cfg: BqAiConfig | None = None,
    *,
    dry_run: bool = False,
    ledger_path: Path | None = None,
    bq_client: Any | None = None,
    gcs_client: Any | None = None,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> TeardownReport:
    """Clean up all active ledger-tracked workshop resources across all owners."""
    return _execute_teardown(
        owner_tag=None,
        cfg=cfg,
        dry_run=dry_run,
        ledger_path=ledger_path,
        bq_client=bq_client,
        gcs_client=gcs_client,
        dlp_client=dlp_client,
        ma_client=ma_client,
    )


__all__ = [
    "TeardownReport",
    "teardown_all",
    "teardown_owner",
]
