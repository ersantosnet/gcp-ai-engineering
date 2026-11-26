# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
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
"""Deterministic 10-category cloud resource teardown backed by `adk_lab.ledger`."""

from __future__ import annotations

import argparse
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import quote

from adk_lab.config import PROJECT_ID_RE, AdkLabConfig, is_placeholder_project
from adk_lab.ledger import list_resources, mark_resource_status, resolve_ledger_path
from adk_lab.sanitizer import sanitize_text

# All 10 resource categories (some categories expose paired sub-resource kinds
# such as pubsub subscription/topic, eventarc trigger/bus, or model armor template/floor).
RESOURCE_CATEGORIES: tuple[tuple[int, str, tuple[str, ...]], ...] = (
    (1, "agent_runtime_engine", ("agent_runtime_engine",)),
    (2, "cloud_run_service", ("cloud_run_service",)),
    (3, "pubsub", ("pubsub_subscription", "pubsub_topic")),
    (4, "eventarc", ("eventarc_trigger", "eventarc_bus")),
    (5, "model_armor", ("model_armor_floor_setting", "model_armor_template")),
    (6, "agent_registry_entry", ("agent_registry_entry",)),
    (7, "vertex_context_cache", ("vertex_context_cache",)),
    (8, "gcs_prefix", ("gcs_prefix",)),
    (9, "bq_table", ("bq_table",)),
    (10, "firestore_and_spanner", ("firestore_session_doc", "spanner_instance")),
)

SUPPORTED_RESOURCE_KINDS: tuple[str, ...] = tuple(
    kind for _, _, kinds in RESOURCE_CATEGORIES for kind in kinds
)

_TEARDOWN_PRIORITY: dict[str, int] = {
    "eventarc_trigger": 10,
    "eventarc_bus": 20,
    "pubsub_subscription": 30,
    "pubsub_topic": 40,
    "agent_registry_entry": 50,
    "cloud_run_service": 60,
    "agent_runtime_engine": 70,
    "vertex_context_cache": 80,
    "model_armor_floor_setting": 90,
    "model_armor_template": 100,
    "gcs_prefix": 110,
    "bq_table": 120,
    "firestore_session_doc": 130,
    "spanner_instance": 140,
}


def describe_teardown_action(kind: str, resource_id: str, metadata: dict[str, Any]) -> str:
    """Return a human-readable teardown plan description for a single ledger entry."""
    if kind == "agent_runtime_engine":
        return (
            f"Purge Agent Platform Sessions and Memory Bank storage, then delete "
            f"Reasoning Engine `{resource_id}`"
        )
    if kind == "cloud_run_service":
        return f"Delete Cloud Run v2 service `{resource_id}`"
    if kind == "pubsub_subscription":
        return f"Delete Pub/Sub subscription `{resource_id}`"
    if kind == "pubsub_topic":
        return f"Delete Pub/Sub topic `{resource_id}`"
    if kind == "eventarc_trigger":
        return f"Delete Eventarc trigger `{resource_id}`"
    if kind == "eventarc_bus":
        return f"Delete Eventarc message bus `{resource_id}`"
    if kind == "model_armor_floor_setting":
        has_snapshot = bool(metadata.get("prior_floor_setting"))
        action = "Restore prior floor setting snapshot" if has_snapshot else "Reset floor setting"
        return f"{action} on `{resource_id}` (global Model Armor endpoint)"
    if kind == "model_armor_template":
        return f"Delete regional Model Armor template `{resource_id}`"
    if kind == "agent_registry_entry":
        return f"Delete Agent Registry entry `{resource_id}`"
    if kind == "vertex_context_cache":
        return f"Delete Vertex AI explicit context cache `{resource_id}`"
    if kind == "gcs_prefix":
        return f"Delete objects under GCS prefix `{resource_id}` (preserving bucket)"
    if kind == "bq_table":
        return f"Delete temporary BigQuery table `{resource_id}`"
    if kind == "firestore_session_doc":
        return f"Purge Firestore session document(s) `{resource_id}`"
    if kind == "spanner_instance":
        return f"Delete optional Spanner instance `{resource_id}`"
    return f"Skip unsupported resource kind `{kind}` (`{resource_id}`)"


_HTTP_STATUS_RE = re.compile(r"\bhttp\s+(\d{3})\b")


def _is_benign_teardown_error(exc: Exception) -> bool:
    if isinstance(exc, (ValueError, TypeError)):
        return False
    resp = getattr(exc, "response", None)
    for val in (
        getattr(exc, "code", None),
        getattr(exc, "status_code", None),
        getattr(resp, "status_code", None),
    ):
        if isinstance(val, int) and not isinstance(val, bool):
            if val == 404:
                return True
            if 100 <= val <= 599:
                return False
    msg = str(exc).lower()
    http_match = _HTTP_STATUS_RE.search(msg)
    if http_match is not None:
        return int(http_match.group(1)) == 404
    return any(
        token in msg
        for token in (
            "not found",
            "already deleted",
            "does not exist",
        )
    )


def _authorized_session() -> Any:
    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    return AuthorizedSession(creds)


def _rest_delete(session: Any, url: str, *, project_id: str, params: dict[str, Any] | None = None) -> None:
    resp = session.delete(
        url,
        headers={"x-goog-user-project": project_id},
        params=params,
        timeout=60,
    )
    if resp.status_code in {200, 202, 204, 404}:
        return
    raise RuntimeError(f"DELETE {url} returned HTTP {resp.status_code}: {resp.text[:200]}")


_RESOURCE_LOCATION_RE = re.compile(r"/locations/([^/]+)(?:/|$)")


def _has_unsafe_id_chars(value: str) -> bool:
    """Return True if `value` contains whitespace, ASCII control chars, `?`, or `#`."""
    return any(
        ch.isspace() or ord(ch) < 32 or ord(ch) == 127 or ch in {"?", "#"}
        for ch in value
    )


def _resolve_gcp_resource_name(
    kind: str,
    resource_id: str,
    *,
    fallback_prefix: str | None = None,
    exact_fallback: str | None = None,
) -> str:
    """Validate and normalize a GCP REST resource name before issuing teardown calls."""
    cleaned = resource_id.strip()
    if not cleaned or _has_unsafe_id_chars(cleaned):
        raise ValueError(f"Invalid {kind} resource identifier `{resource_id}`.")
    if cleaned.startswith("projects/"):
        segments = cleaned.split("/")
        if len(segments) < 4 or any(not seg or seg in {".", ".."} for seg in segments):
            raise ValueError(f"Invalid {kind} resource identifier `{resource_id}`.")
        return cleaned
    if "/" in cleaned or cleaned in {".", ".."}:
        raise ValueError(f"Invalid {kind} resource identifier `{resource_id}`.")
    if exact_fallback is not None:
        return exact_fallback
    if fallback_prefix is None:
        raise ValueError(f"Invalid {kind} resource identifier `{resource_id}`.")
    return f"{fallback_prefix}/{quote(cleaned, safe='')}"


def _resolve_resource_location(
    resource_id: str,
    metadata: Mapping[str, Any],
    cfg: AdkLabConfig,
) -> str:
    """Extract `/locations/<loc>/` from `resource_id` when present, else metadata/config."""
    match = _RESOURCE_LOCATION_RE.search(resource_id)
    if match:
        extracted = match.group(1).strip()
        if extracted and not _has_unsafe_id_chars(extracted):
            return extracted
    for candidate in (
        metadata.get("location"),
        metadata.get("region"),
        cfg.location,
        "us-central1",
    ):
        cleaned = str(candidate or "").strip()
        if cleaned and not _has_unsafe_id_chars(cleaned):
            return cleaned
    return "us-central1"


def _aiplatform_host(location: str) -> str:
    return "aiplatform.googleapis.com" if location == "global" else f"{location}-aiplatform.googleapis.com"


def _purge_agent_runtime_storage(
    session: Any,
    *,
    project_id: str,
    location: str,
    engine_name: str,
) -> None:
    """Purge Sessions & Memory Bank records under an engine before deleting it.

    Sessions and Memory Bank storage incur $0.30/GiB-month until explicitly purged.
    """
    host = _aiplatform_host(location)
    base_url = f"https://{host}/v1beta1/{engine_name}"
    headers = {"x-goog-user-project": project_id}
    for collection in ("sessions", "memories"):
        list_resp = session.get(f"{base_url}/{collection}", headers=headers, timeout=30)
        if list_resp.status_code != 200:
            continue
        items = list_resp.json().get(collection, []) or []
        for item in items:
            item_name = item.get("name")
            if item_name:
                _rest_delete(
                    session,
                    f"https://{host}/v1beta1/{item_name}",
                    project_id=project_id,
                )


def _destroy_single_resource(
    kind: str,
    resource_id: str,
    metadata: dict[str, Any],
    cfg: AdkLabConfig,
) -> str:
    """Execute real GCP REST teardown for a single ledger resource."""
    if bool(metadata.get("dry_run")):
        return "RESTORED" if kind == "model_armor_floor_setting" else "DELETED"

    project_id = str(metadata.get("project_id") or cfg.project_id).strip()
    if (
        not project_id
        or is_placeholder_project(project_id)
        or not PROJECT_ID_RE.match(project_id)
    ):
        raise ValueError(
            f"Live teardown for `{kind}` requires a valid non-placeholder GCP project_id "
            f"(got {project_id!r}). Set GOOGLE_CLOUD_PROJECT or pass --dry-run."
        )
    location = _resolve_resource_location(resource_id, metadata, cfg)

    if kind == "agent_runtime_engine":
        engine_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            fallback_prefix=f"projects/{project_id}/locations/{location}/reasoningEngines",
        )
        session = _authorized_session()
        _purge_agent_runtime_storage(
            session,
            project_id=project_id,
            location=location,
            engine_name=engine_name,
        )
        host = _aiplatform_host(location)
        _rest_delete(
            session,
            f"https://{host}/v1beta1/{engine_name}",
            project_id=project_id,
            params={"force": "true"},
        )
        return "DELETED"

    if kind == "cloud_run_service":
        svc_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            fallback_prefix=f"projects/{project_id}/locations/{location}/services",
        )
        session = _authorized_session()
        _rest_delete(
            session,
            f"https://run.googleapis.com/v2/{svc_name}",
            project_id=project_id,
        )
        return "DELETED"

    if kind == "pubsub_subscription":
        sub_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            fallback_prefix=f"projects/{project_id}/subscriptions",
        )
        session = _authorized_session()
        _rest_delete(session, f"https://pubsub.googleapis.com/v1/{sub_name}", project_id=project_id)
        return "DELETED"

    if kind == "pubsub_topic":
        topic_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            fallback_prefix=f"projects/{project_id}/topics",
        )
        session = _authorized_session()
        _rest_delete(session, f"https://pubsub.googleapis.com/v1/{topic_name}", project_id=project_id)
        return "DELETED"

    if kind == "eventarc_trigger":
        trig_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            fallback_prefix=f"projects/{project_id}/locations/{location}/triggers",
        )
        session = _authorized_session()
        _rest_delete(session, f"https://eventarc.googleapis.com/v1/{trig_name}", project_id=project_id)
        return "DELETED"

    if kind == "eventarc_bus":
        bus_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            fallback_prefix=f"projects/{project_id}/locations/{location}/messageBuses",
        )
        session = _authorized_session()
        _rest_delete(session, f"https://eventarc.googleapis.com/v1/{bus_name}", project_id=project_id)
        return "DELETED"

    if kind == "model_armor_floor_setting":
        prior_snapshot = metadata.get("prior_floor_setting")
        if not isinstance(prior_snapshot, dict):
            raise ValueError(
                f"Missing `prior_floor_setting` dict snapshot in ledger metadata for "
                f"`{resource_id}`; refusing to mark model_armor_floor_setting RESTORED."
            )
        floor_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            exact_fallback=f"projects/{project_id}/locations/global/floorSetting",
        )
        session = _authorized_session()
        resp = session.patch(
            f"https://modelarmor.googleapis.com/v1/{floor_name}",
            headers={"x-goog-user-project": project_id},
            json=prior_snapshot,
            timeout=30,
        )
        if resp.status_code >= 400 and resp.status_code != 404:
            raise RuntimeError(
                f"Model Armor floor restore failed with HTTP {resp.status_code}: {resp.text[:200]}"
            )
        return "RESTORED"

    if kind == "model_armor_template":
        tpl_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            fallback_prefix=f"projects/{project_id}/locations/{location}/templates",
        )
        session = _authorized_session()
        ma_host = (
            "modelarmor.googleapis.com"
            if location == "global"
            else f"modelarmor.{location}.rep.googleapis.com"
        )
        _rest_delete(
            session,
            f"https://{ma_host}/v1/{tpl_name}",
            project_id=project_id,
        )
        return "DELETED"

    if kind == "agent_registry_entry":
        entry_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            fallback_prefix=f"projects/{project_id}/locations/{location}/services",
        )
        session = _authorized_session()
        _rest_delete(
            session,
            f"https://agentregistry.googleapis.com/v1/{entry_name}",
            project_id=project_id,
        )
        return "DELETED"

    if kind == "vertex_context_cache":
        cache_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            fallback_prefix=f"projects/{project_id}/locations/{location}/cachedContents",
        )
        session = _authorized_session()
        host = _aiplatform_host(location)
        _rest_delete(session, f"https://{host}/v1/{cache_name}", project_id=project_id)
        return "DELETED"

    if kind == "gcs_prefix":
        cleaned = resource_id.strip().removeprefix("gs://")
        if "/" not in cleaned:
            raise ValueError(
                f"Refusing to delete entire bucket without prefix for gcs_prefix `{resource_id}`."
            )
        bucket_name, prefix = cleaned.split("/", 1)
        if not bucket_name or _has_unsafe_id_chars(bucket_name) or ":" in bucket_name:
            raise ValueError(f"Invalid GCS bucket name in gcs_prefix `{resource_id}`.")
        if not any(seg.strip() for seg in prefix.split("/")):
            raise ValueError(
                f"Refusing to delete entire bucket with empty prefix for gcs_prefix `{resource_id}`."
            )
        session = _authorized_session()
        encoded_bucket = quote(bucket_name, safe="")
        list_url = f"https://storage.googleapis.com/storage/v1/b/{encoded_bucket}/o"
        headers = {"x-goog-user-project": project_id}
        page_token: str | None = None
        while True:
            params: dict[str, str] = {"prefix": prefix}
            if page_token:
                params["pageToken"] = page_token
            resp = session.get(list_url, headers=headers, params=params, timeout=30)
            if resp.status_code == 404:
                return "DELETED"
            if resp.status_code >= 400:
                raise RuntimeError(
                    f"GCS list {list_url} returned HTTP {resp.status_code}: {resp.text[:200]}"
                )
            payload = resp.json() or {}
            for item in payload.get("items") or []:
                obj_name = item.get("name")
                if obj_name:
                    _rest_delete(
                        session,
                        f"https://storage.googleapis.com/storage/v1/b/{encoded_bucket}/o/{quote(str(obj_name), safe='')}",
                        project_id=project_id,
                    )
            page_token = payload.get("nextPageToken")
            if not page_token:
                break
        return "DELETED"

    if kind == "bq_table":
        cleaned = resource_id.strip()
        if len(cleaned) >= 2 and cleaned.startswith("`") and cleaned.endswith("`"):
            cleaned = cleaned[1:-1]
        if not cleaned or _has_unsafe_id_chars(cleaned) or any(bad in cleaned for bad in ("/", "`")):
            raise ValueError(f"Invalid BigQuery table identifier `{resource_id}`.")
        if ":" in cleaned:
            bq_proj, rest = cleaned.split(":", 1)
            parts = rest.split(".")
            if not bq_proj or ":" in rest or len(parts) != 2 or not all(parts):
                raise ValueError(f"Invalid BigQuery table identifier `{resource_id}`.")
            dataset_id, table_id = parts
        else:
            parts = cleaned.split(".")
            if len(parts) == 3 and all(parts):
                bq_proj, dataset_id, table_id = parts
            elif len(parts) == 2 and all(parts):
                bq_proj, dataset_id, table_id = project_id, parts[0], parts[1]
            else:
                raise ValueError(f"Invalid BigQuery table identifier `{resource_id}`.")
        session = _authorized_session()
        _rest_delete(
            session,
            f"https://bigquery.googleapis.com/bigquery/v2/projects/{quote(bq_proj, safe='')}"
            f"/datasets/{quote(dataset_id, safe='')}/tables/{quote(table_id, safe='')}",
            project_id=project_id,
        )
        return "DELETED"

    if kind == "firestore_session_doc":
        database = str(metadata.get("database") or "(default)").strip() or "(default)"
        if _has_unsafe_id_chars(database) or "/" in database:
            raise ValueError(f"Invalid Firestore database `{database}` for `{resource_id}`.")
        if not resource_id.strip():
            raise ValueError(f"Empty Firestore path for `{resource_id}`.")
        cleaned_fs = resource_id.strip()
        if cleaned_fs.startswith("projects/") and "/documents/" in cleaned_fs:
            prefix_part, doc_part = cleaned_fs.split("/documents/", 1)
            prefix_segs = prefix_part.split("/")
            doc_segs = doc_part.split("/")
            if (
                _has_unsafe_id_chars(cleaned_fs)
                or len(prefix_segs) < 4
                or any(not seg or seg in {".", ".."} for seg in prefix_segs)
                or not doc_part
                or any(not seg or seg in {".", ".."} for seg in doc_segs)
            ):
                raise ValueError(f"Invalid Firestore path for `{resource_id}`.")
            session = _authorized_session()
            _rest_delete(
                session,
                f"https://firestore.googleapis.com/v1/{cleaned_fs}",
                project_id=project_id,
            )
            return "DELETED"
        segments = resource_id.strip("/").split("/")
        if not segments or any(
            not seg or _has_unsafe_id_chars(seg) or seg in {".", ".."}
            for seg in segments
        ):
            raise ValueError(f"Empty or invalid Firestore path for `{resource_id}`.")
        encoded_path = "/".join(quote(seg, safe="") for seg in segments)
        session = _authorized_session()
        doc_root = (
            f"https://firestore.googleapis.com/v1/projects/{quote(project_id, safe='')}"
            f"/databases/{quote(database, safe='()')}/documents"
        )
        if len(segments) >= 2 and len(segments) % 2 == 0:
            _rest_delete(session, f"{doc_root}/{encoded_path}", project_id=project_id)
            return "DELETED"
        headers = {"x-goog-user-project": project_id}
        fs_page_token: str | None = None
        while True:
            params = {"pageToken": fs_page_token} if fs_page_token else None
            resp = session.get(
                f"{doc_root}/{encoded_path}",
                headers=headers,
                params=params,
                timeout=30,
            )
            if resp.status_code == 404:
                return "DELETED"
            if resp.status_code >= 400:
                raise RuntimeError(
                    f"Firestore list returned HTTP {resp.status_code}: {resp.text[:200]}"
                )
            payload = resp.json() or {}
            for doc in payload.get("documents") or []:
                doc_name = doc.get("name")
                if doc_name:
                    _rest_delete(
                        session,
                        f"https://firestore.googleapis.com/v1/{doc_name}",
                        project_id=project_id,
                    )
            fs_page_token = payload.get("nextPageToken")
            if not fs_page_token:
                break
        return "DELETED"

    if kind == "spanner_instance":
        inst_name = _resolve_gcp_resource_name(
            kind,
            resource_id,
            fallback_prefix=f"projects/{project_id}/instances",
        )
        session = _authorized_session()
        _rest_delete(session, f"https://spanner.googleapis.com/v1/{inst_name}", project_id=project_id)
        return "DELETED"

    raise ValueError(f"Unsupported teardown resource kind: {kind!r}")


def _execute_teardown(
    *,
    owner_tag: str | None,
    workshop: str | None,
    config: AdkLabConfig | None,
    ledger_path: Path | None,
    dry_run: bool,
) -> dict[str, Any]:
    resolved_ledger = resolve_ledger_path(ledger_path)
    cfg = config or AdkLabConfig.from_env()
    all_entries = list_resources(
        owner_tag=owner_tag,
        workshop=workshop,
        active_only=False,
        ledger_path=resolved_ledger,
    )
    active_entries = [
        e for e in all_entries if str(e.get("status", "ACTIVE")).upper() in {"ACTIVE", "FAILED"}
    ]
    active_entries.sort(key=lambda item: _TEARDOWN_PRIORITY.get(str(item.get("kind", "")), 999))

    summary: dict[str, Any] = {
        "owner_tag": owner_tag or "*",
        "workshop": workshop or "*",
        "dry_run": dry_run,
        "deleted": [],
        "skipped": [],
        "errors": [],
    }

    for entry in active_entries:
        kind = str(entry.get("kind", ""))
        resource_id = str(entry.get("resource_id", ""))
        metadata = dict(entry.get("metadata") or {})
        sanitize_pid = str(metadata.get("project_id") or cfg.project_id).strip()
        action_desc = sanitize_text(
            describe_teardown_action(kind, resource_id, metadata),
            project_id=sanitize_pid,
            mode="mask",
        )
        safe_id = sanitize_text(resource_id, project_id=sanitize_pid, mode="mask")

        if kind not in SUPPORTED_RESOURCE_KINDS:
            summary["skipped"].append(
                {"kind": kind, "resource_id": safe_id, "reason": "unsupported_kind"}
            )
            continue

        if dry_run:
            summary["deleted"].append(
                {
                    "kind": kind,
                    "resource_id": safe_id,
                    "dry_run": True,
                    "action": action_desc,
                }
            )
            continue

        try:
            new_status = _destroy_single_resource(kind, resource_id, metadata, cfg)
            mark_resource_status(
                kind,
                resource_id,
                new_status,
                expected_owner_tag=owner_tag,
                ledger_path=resolved_ledger,
            )
            summary["deleted"].append(
                {
                    "kind": kind,
                    "resource_id": safe_id,
                    "status": new_status,
                    "action": action_desc,
                }
            )
        except Exception as exc:
            if _is_benign_teardown_error(exc):
                mark_resource_status(
                    kind,
                    resource_id,
                    "DELETED",
                    expected_owner_tag=owner_tag,
                    ledger_path=resolved_ledger,
                )
                summary["deleted"].append(
                    {
                        "kind": kind,
                        "resource_id": safe_id,
                        "status": "DELETED",
                        "action": f"{action_desc} (already absent)",
                    }
                )
            else:
                safe_err = sanitize_text(
                    f"{type(exc).__name__}: {exc}",
                    project_id=sanitize_pid,
                    mode="mask",
                )
                mark_resource_status(
                    kind,
                    resource_id,
                    "FAILED",
                    expected_owner_tag=owner_tag,
                    error=safe_err,
                    ledger_path=resolved_ledger,
                )
                summary["errors"].append(
                    {"kind": kind, "resource_id": safe_id, "error": safe_err}
                )

    post_entries = list_resources(
        owner_tag=owner_tag,
        workshop=workshop,
        active_only=False,
        ledger_path=resolved_ledger,
    )
    remaining = [
        e for e in post_entries if str(e.get("status", "ACTIVE")).upper() in {"ACTIVE", "FAILED"}
    ]
    summary["remaining_active"] = len(remaining)
    summary["remaining_failed"] = sum(
        1 for e in post_entries if str(e.get("status", "")).upper() == "FAILED"
    )
    return summary


def teardown_owner(
    owner_tag: str,
    *,
    workshop: str | None = None,
    config: AdkLabConfig | None = None,
    ledger_path: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Tear down ONLY resources registered under `owner_tag` (and optional `workshop`)."""
    if not owner_tag.strip():
        raise ValueError("`owner_tag` must be a non-empty string.")
    return _execute_teardown(
        owner_tag=owner_tag,
        workshop=workshop.strip() if workshop and workshop.strip() else None,
        config=config,
        ledger_path=ledger_path,
        dry_run=dry_run,
    )


def teardown_workshop(
    workshop: str,
    *,
    config: AdkLabConfig | None = None,
    ledger_path: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Tear down all active resources registered under `workshop`."""
    if not workshop.strip():
        raise ValueError("`workshop` must be a non-empty string.")
    return _execute_teardown(
        owner_tag=None,
        workshop=workshop,
        config=config,
        ledger_path=ledger_path,
        dry_run=dry_run,
    )


def teardown_all(
    *,
    config: AdkLabConfig | None = None,
    ledger_path: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Tear down all active resources across every owner and workshop in the ledger."""
    return _execute_teardown(
        owner_tag=None,
        workshop=None,
        config=config,
        ledger_path=ledger_path,
        dry_run=dry_run,
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m adk_lab.teardown",
        description="Tear down tracked ADK workshop resources recorded in `.adk_lab_state.json`.",
    )
    parser.add_argument("--owner", default="", help="Restrict teardown to a single owner_tag.")
    parser.add_argument("--workshop", default="", help="Restrict teardown to a workshop slug.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned teardown actions without deleting cloud resources or mutating the ledger.",
    )
    parser.add_argument(
        "--ledger",
        default="",
        help="Optional explicit path to `.adk_lab_state.json`.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    ledger = Path(args.ledger) if args.ledger.strip() else None

    owner = args.owner.strip() or None
    workshop = args.workshop.strip() or None
    if owner and workshop:
        result = teardown_owner(owner, workshop=workshop, ledger_path=ledger, dry_run=args.dry_run)
    elif owner:
        result = teardown_owner(owner, ledger_path=ledger, dry_run=args.dry_run)
    elif workshop:
        result = teardown_workshop(workshop, ledger_path=ledger, dry_run=args.dry_run)
    else:
        result = teardown_all(ledger_path=ledger, dry_run=args.dry_run)

    mode_label = "DRY-RUN" if args.dry_run else "LIVE"
    print(
        f"[TEARDOWN {mode_label}] owner={result['owner_tag']} workshop={result['workshop']} "
        f"| planned_or_deleted={len(result['deleted'])} | skipped={len(result['skipped'])} "
        f"| errors={len(result['errors'])} | remaining_active={result['remaining_active']}"
    )
    for item in result["deleted"]:
        print(f"  - [{item['kind']}] {item['action']}")
    for err in result["errors"]:
        print(f"  ! [{err['kind']}] {err['resource_id']}: {err['error']}")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
