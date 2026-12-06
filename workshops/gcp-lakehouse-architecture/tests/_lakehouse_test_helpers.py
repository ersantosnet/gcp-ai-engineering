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
"""Shared offline recording spies and path constants for Lakehouse workshop tests."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any

WORKSHOP_ROOT: Path = Path(__file__).resolve().parent.parent
REPO_ROOT: Path = WORKSHOP_ROOT.parent.parent

if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))


class OfflineCredentials:
    """Minimal credential double keeping offline pytest runs independent of ambient ADC."""

    def __init__(
        self,
        *,
        valid: bool = True,
        expired: bool = False,
        token: str = "",
        refresh_exc: Exception | None = None,
    ) -> None:
        self.valid = valid
        self.expired = expired
        self.token = token
        self._refresh_exc = refresh_exc
        self.refresh_calls = 0

    def refresh(self, _request: Any) -> None:
        self.refresh_calls += 1
        if self._refresh_exc is not None:
            raise self._refresh_exc
        self.valid = True
        self.expired = False


class RecordingHttpResponse:
    """Lightweight HTTP response record emitted by `RecordingHttpSession`."""

    def __init__(
        self,
        status_code: int = 200,
        payload: dict[str, Any] | None = None,
        text: str = "",
    ) -> None:
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = text or json.dumps(self._payload)

    def json(self) -> dict[str, Any]:
        return dict(self._payload)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}: {self.text}")


class RecordingHttpSession:
    """In-memory REST session spy capturing method, URL, headers, query params, and payload."""

    def __init__(
        self,
        *,
        get_status: int = 200,
        get_payload: dict[str, Any] | None = None,
        get_text: str = "",
        post_status: int = 201,
        post_payload: dict[str, Any] | None = None,
        delete_status: int = 200,
        raise_on_get: Exception | None = None,
        events: list[tuple[str, str]] | None = None,
    ) -> None:
        self.get_status = get_status
        self.get_payload = get_payload
        self.get_text = get_text
        self.post_status = post_status
        self.post_payload = post_payload
        self.delete_status = delete_status
        self.raise_on_get = raise_on_get
        self.events = events if events is not None else []
        self.calls: list[dict[str, Any]] = []

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
        **_kwargs: Any,
    ) -> RecordingHttpResponse:
        self.calls.append(
            {
                "method": "GET",
                "url": url,
                "headers": dict(headers or {}),
                "timeout": timeout,
            }
        )
        if self.raise_on_get is not None:
            raise self.raise_on_get
        return RecordingHttpResponse(self.get_status, self.get_payload, self.get_text)

    def post(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        timeout: float | None = None,
        **_kwargs: Any,
    ) -> RecordingHttpResponse:
        self.calls.append(
            {
                "method": "POST",
                "url": url,
                "headers": dict(headers or {}),
                "params": dict(params or {}),
                "json": json,
                "timeout": timeout,
            }
        )
        return RecordingHttpResponse(self.post_status, self.post_payload or {"ok": True})

    def delete(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
        **_kwargs: Any,
    ) -> RecordingHttpResponse:
        self.calls.append(
            {
                "method": "DELETE",
                "url": url,
                "headers": dict(headers or {}),
                "timeout": timeout,
            }
        )
        self.events.append(("rest_delete", url))
        return RecordingHttpResponse(self.delete_status)


class RecordingBqJob:
    """In-memory BigQuery job spy exposing dry-run byte counts and row iteration."""

    def __init__(
        self,
        *,
        total_bytes_processed: int = 4_096,
        rows: list[Any] | None = None,
    ) -> None:
        self.total_bytes_processed = total_bytes_processed
        self._rows = list(rows) if rows is not None else [{"ok": 1}]

    def result(self) -> list[Any]:
        return list(self._rows)


class RecordingBqSpy:
    """In-memory BigQuery client spy recording queries, job configs, and deletions."""

    def __init__(
        self,
        *,
        project: str = "acme-lakehouse-prod",
        location: str = "us-central1",
        job: RecordingBqJob | None = None,
        events: list[tuple[str, str]] | None = None,
        fail_on_id: str | None = None,
        not_found_on_id: str | None = None,
    ) -> None:
        self.project = project
        self.location = location
        self._job = job or RecordingBqJob()
        self.events = events if events is not None else []
        self.fail_on_id = fail_on_id
        self.not_found_on_id = not_found_on_id
        self.queries: list[dict[str, Any]] = []

    def query(
        self,
        sql: str,
        job_config: Any = None,
        location: str | None = None,
        **kwargs: Any,
    ) -> RecordingBqJob:
        self.queries.append(
            {
                "sql": sql,
                "job_config": job_config,
                "location": location,
                "kwargs": kwargs,
            }
        )
        return self._job

    def _record_delete(self, kind: str, resource_id: str) -> None:
        from google.api_core.exceptions import NotFound

        if resource_id == self.fail_on_id:
            raise RuntimeError(f"permission denied for {self.project} {resource_id}")
        if resource_id == self.not_found_on_id:
            raise NotFound(f"missing {resource_id}")
        self.events.append((kind, resource_id))

    def delete_routine(self, resource_id: str, *, not_found_ok: bool = True) -> None:
        assert not_found_ok is True
        self._record_delete("bq_routine", resource_id)

    def delete_model(self, resource_id: str, *, not_found_ok: bool = True) -> None:
        assert not_found_ok is True
        self._record_delete("bq_model", resource_id)

    def delete_table(self, resource_id: str, *, not_found_ok: bool = True) -> None:
        assert not_found_ok is True
        self._record_delete("bq_table", resource_id)

    def delete_dataset(
        self,
        resource_id: str,
        *,
        delete_contents: bool = False,
        not_found_ok: bool = True,
    ) -> None:
        assert delete_contents is True and not_found_ok is True
        self._record_delete("bq_dataset", resource_id)


class RecordingGcsBlob:
    """In-memory GCS object spy recording deletions."""

    def __init__(self, uri: str, events: list[tuple[str, str]], *, not_found: bool = False) -> None:
        self.uri = uri
        self.events = events
        self.not_found = not_found

    def delete(self) -> None:
        from google.api_core.exceptions import NotFound

        if self.not_found:
            raise NotFound(f"blob not found: {self.uri}")
        self.events.append(("gcs_delete", self.uri))


class RecordingGcsBucket:
    """In-memory GCS bucket spy issuing `RecordingGcsBlob` handles."""

    def __init__(self, name: str, events: list[tuple[str, str]]) -> None:
        self.name = name
        self.events = events

    def blob(self, path: str) -> RecordingGcsBlob:
        return RecordingGcsBlob(f"gs://{self.name}/{path}", self.events)


class RecordingGcsSpy:
    """In-memory GCS client spy recording object and prefix deletions."""

    def __init__(
        self,
        *,
        events: list[tuple[str, str]] | None = None,
        prefix_blobs: Mapping[str, list[str]] | None = None,
    ) -> None:
        self.events = events if events is not None else []
        self.prefix_blobs = dict(prefix_blobs or {})

    def bucket(self, name: str) -> RecordingGcsBucket:
        return RecordingGcsBucket(name, self.events)

    def list_blobs(self, bucket_name: str, *, prefix: str | None = None) -> list[RecordingGcsBlob]:
        key = f"{bucket_name}/{prefix or ''}"
        return [
            RecordingGcsBlob(f"gs://{bucket_name}/{obj}", self.events)
            for obj in self.prefix_blobs.get(key, [])
        ]


class RecordingCatalogSpy:
    """In-memory Knowledge Catalog GAPIC client spy."""

    def __init__(
        self,
        *,
        entry: Any | None = None,
        events: list[tuple[str, str]] | None = None,
    ) -> None:
        self.entry = entry
        self.events = events if events is not None else []
        self.requested_names: list[str] = []

    def get_entry(self, *, name: str) -> Any:
        self.requested_names.append(name)
        if self.entry is not None:
            return self.entry
        return SimpleNamespace(name=name, fully_qualified_name="bigquery:ok", entry_type="table")

    def delete_entry(self, *, name: str) -> None:
        self.events.append(("dataplex_entry", name))


class DlpOrderSpy:
    """Stateful Cloud DLP v2 GAPIC spy verifying call ordering, counts, and template CRUD."""

    def __init__(
        self,
        call_log: list[tuple[str, str]] | None = None,
        *,
        replacements: Mapping[str, str] | None = None,
        fail_first_with: Exception | None = None,
        fail_all_with: Exception | None = None,
        template_exists: bool = False,
    ) -> None:
        self.call_log = call_log if call_log is not None else []
        self.replacements = dict(replacements or {})
        self.fail_first_with = fail_first_with
        self.fail_all_with = fail_all_with
        self.template_exists = template_exists
        self.requests: list[Any] = []
        self.created_templates: list[str] = []

    def deidentify_content(self, request: Any = None, **_kwargs: Any) -> Any:
        from google.cloud import dlp_v2

        self.requests.append(request)
        raw = (
            str(request.get("item", {}).get("value", ""))
            if isinstance(request, Mapping)
            else str(getattr(getattr(request, "item", None), "value", ""))
        )
        self.call_log.append(("dlp", raw))
        if self.fail_all_with is not None:
            raise self.fail_all_with
        if self.fail_first_with is not None and len(self.requests) == 1:
            raise self.fail_first_with

        redacted = raw
        results: list[Any] = []
        for needle, token in self.replacements.items():
            hits = redacted.count(needle)
            if hits:
                redacted = redacted.replace(needle, token)
                results.append(dlp_v2.TransformationSummary.SummaryResult(count=hits))
        summaries = [dlp_v2.TransformationSummary(results=results)] if results else []
        return dlp_v2.DeidentifyContentResponse(
            item=dlp_v2.ContentItem(value=redacted),
            overview=dlp_v2.TransformationOverview(transformation_summaries=summaries),
        )

    def get_deidentify_template(self, *, request: Mapping[str, Any]) -> dict[str, Any]:
        from google.api_core.exceptions import NotFound

        if not self.template_exists:
            raise NotFound(f"missing {request['name']}")
        return {"name": request["name"]}

    def create_deidentify_template(self, *, request: Mapping[str, Any]) -> dict[str, Any]:
        name = f"{request['parent']}/deidentifyTemplates/{request['template_id']}"
        self.created_templates.append(name)
        self.template_exists = True
        return {"name": name}

    def delete_deidentify_template(self, *, request: Mapping[str, Any]) -> None:
        self.call_log.append(("dlp_template", str(request["name"])))


class ModelArmorOrderSpy:
    """Stateful Regional Model Armor spy verifying ordering and rejecting floor mutations."""

    def __init__(
        self,
        call_log: list[tuple[str, str]] | None = None,
        *,
        match_state: Any | None = None,
        custom_response: Any | None = None,
        raise_exc: Exception | None = None,
        template_exists: bool = False,
    ) -> None:
        self.call_log = call_log if call_log is not None else []
        self._match_state = match_state
        self.custom_response = custom_response
        self.raise_exc = raise_exc
        self.template_exists = template_exists
        self.requests: list[Any] = []
        self.created_templates: list[str] = []
        self.floor_setting_calls = 0

    def _resolved_match_state(self) -> Any:
        if self._match_state is not None:
            return self._match_state
        from google.cloud import modelarmor_v1

        return modelarmor_v1.FilterMatchState.NO_MATCH_FOUND

    def _read_text(self, request: Any, field: str) -> str:
        if isinstance(request, Mapping):
            return str(request.get(field, {}).get("text", ""))
        return str(getattr(getattr(request, field, None), "text", ""))

    def sanitize_user_prompt(self, request: Any = None, **_kwargs: Any) -> Any:
        from google.cloud import modelarmor_v1

        self.requests.append(request)
        self.call_log.append(("model_armor", self._read_text(request, "user_prompt_data")))
        if self.raise_exc is not None:
            raise self.raise_exc
        if self.custom_response is not None:
            return self.custom_response
        return modelarmor_v1.SanitizeUserPromptResponse(
            sanitization_result=modelarmor_v1.SanitizationResult(
                filter_match_state=self._resolved_match_state()
            )
        )

    def sanitize_model_response(self, request: Any = None, **_kwargs: Any) -> Any:
        from google.cloud import modelarmor_v1

        self.requests.append(request)
        self.call_log.append(("model_armor", self._read_text(request, "model_response_data")))
        if self.raise_exc is not None:
            raise self.raise_exc
        if self.custom_response is not None:
            return self.custom_response
        return modelarmor_v1.SanitizeModelResponseResponse(
            sanitization_result=modelarmor_v1.SanitizationResult(
                filter_match_state=self._resolved_match_state()
            )
        )

    def get_template(self, *, request: Mapping[str, Any]) -> dict[str, Any]:
        from google.api_core.exceptions import NotFound

        if not self.template_exists:
            raise NotFound(f"missing {request['name']}")
        return {"name": request["name"]}

    def create_template(
        self,
        *,
        parent: str,
        template_id: str,
        template: Any,
    ) -> dict[str, Any]:
        assert template is not None
        name = f"{parent}/templates/{template_id}"
        self.created_templates.append(name)
        self.template_exists = True
        return {"name": name}

    def delete_template(self, *, request: Mapping[str, Any]) -> None:
        self.call_log.append(("model_armor_template", str(request["name"])))

    def update_floor_setting(self, *_args: Any, **_kwargs: Any) -> None:
        self.floor_setting_calls += 1
        raise AssertionError("Project-wide Model Armor floor settings must never be modified")


__all__ = [
    "REPO_ROOT",
    "WORKSHOP_ROOT",
    "DlpOrderSpy",
    "ModelArmorOrderSpy",
    "OfflineCredentials",
    "RecordingBqJob",
    "RecordingBqSpy",
    "RecordingCatalogSpy",
    "RecordingGcsBlob",
    "RecordingGcsBucket",
    "RecordingGcsSpy",
    "RecordingHttpResponse",
    "RecordingHttpSession",
]
