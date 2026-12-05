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
"""Namespace-safe shared offline test spies and path constants for BigQuery AI tests."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

WORKSHOP_ROOT: Path = Path(__file__).resolve().parent.parent
REPO_ROOT: Path = WORKSHOP_ROOT.parent.parent

if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))


class OfflineCredentials:
    """Minimal credential stub used during offline tests so CI needs no ADC JSON."""

    def __init__(self, *, valid: bool = True, expired: bool = False, token: str = "") -> None:
        self.valid = valid
        self.expired = expired
        self.token = token
        self.refresh_calls = 0

    def refresh(self, _request: Any) -> None:
        self.refresh_calls += 1
        self.valid = True
        self.expired = False


class RecordingBqJob:
    """In-memory BigQuery job spy exposing dry-run metadata and row results."""

    def __init__(
        self,
        *,
        total_bytes_processed: int = 12_582_912,
        schema: list[Any] | None = None,
        referenced_tables: list[Any] | None = None,
        rows: list[dict[str, Any]] | None = None,
    ) -> None:
        from google.cloud import bigquery

        self.total_bytes_processed = total_bytes_processed
        self.schema = schema if schema is not None else [bigquery.SchemaField("ok", "INT64")]
        self.referenced_tables = (
            referenced_tables
            if referenced_tables is not None
            else [bigquery.TableReference.from_string("acme-analytics-prod.bq_ai_workshop.reviews")]
        )
        self._rows = rows if rows is not None else [{"ok": 1}]

    def result(self) -> list[dict[str, Any]]:
        return list(self._rows)


class RecordingBqClient:
    """In-memory BigQuery client spy recording queries, DDL deletions, and configs."""

    def __init__(
        self,
        *,
        project: str = "acme-analytics-prod",
        location: str = "US",
        job: RecordingBqJob | None = None,
    ) -> None:
        self.project = project
        self.location = location
        self._job = job or RecordingBqJob()
        self.queries: list[dict[str, Any]] = []
        self.deleted_routines: list[str] = []
        self.deleted_models: list[str] = []
        self.deleted_tables: list[str] = []
        self.deleted_datasets: list[tuple[str, bool]] = []

    def query(
        self,
        query: str,
        job_config: Any = None,
        location: str | None = None,
        **kwargs: Any,
    ) -> RecordingBqJob:
        self.queries.append(
            {
                "query": query,
                "job_config": job_config,
                "location": location,
                "kwargs": kwargs,
            }
        )
        return self._job

    def delete_routine(self, routine_id: str, *, not_found_ok: bool = True) -> None:
        self.deleted_routines.append(routine_id)

    def delete_model(self, model_id: str, *, not_found_ok: bool = True) -> None:
        self.deleted_models.append(model_id)

    def delete_table(self, table_id: str, *, not_found_ok: bool = True) -> None:
        self.deleted_tables.append(table_id)

    def delete_dataset(
        self,
        dataset_id: str,
        *,
        delete_contents: bool = False,
        not_found_ok: bool = True,
    ) -> None:
        self.deleted_datasets.append((dataset_id, delete_contents))


class DlpOrderSpy:
    """Stateful Cloud DLP v2 spy verifying invocation order and nested finding counts."""

    def __init__(
        self,
        call_log: list[tuple[str, str]],
        *,
        replacements: Mapping[str, str] | None = None,
    ) -> None:
        self.call_log = call_log
        self.replacements = dict(
            replacements
            if replacements is not None
            else {"alice@example.com": "[EMAIL_NONCE_77]"}
        )
        self.requests: list[Any] = []

    def deidentify_content(self, request: Any = None, **_kwargs: Any) -> Any:
        from google.cloud import dlp_v2

        self.requests.append(request)
        if isinstance(request, Mapping):
            raw_text = str(request.get("item", {}).get("value", ""))
        else:
            raw_text = str(getattr(getattr(request, "item", None), "value", ""))
        self.call_log.append(("dlp", raw_text))

        redacted = raw_text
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


class ModelArmorOrderSpy:
    """Stateful Regional Model Armor spy verifying DLP runs before Model Armor."""

    def __init__(
        self,
        call_log: list[tuple[str, str]],
        *,
        match_state: Any | None = None,
        raise_exc: Exception | None = None,
    ) -> None:
        from google.cloud import modelarmor_v1

        self.call_log = call_log
        self.match_state = (
            match_state
            if match_state is not None
            else modelarmor_v1.FilterMatchState.NO_MATCH_FOUND
        )
        self.raise_exc = raise_exc
        self.requests: list[Any] = []

    def _extract_text(self, request: Any, field: str) -> str:
        if isinstance(request, Mapping):
            return str(request.get(field, {}).get("text", ""))
        return str(getattr(getattr(request, field, None), "text", ""))

    def sanitize_user_prompt(self, request: Any = None, **_kwargs: Any) -> Any:
        from google.cloud import modelarmor_v1

        self.requests.append(request)
        text = self._extract_text(request, "user_prompt_data")
        self.call_log.append(("model_armor", text))
        if self.raise_exc is not None:
            raise self.raise_exc
        return modelarmor_v1.SanitizeUserPromptResponse(
            sanitization_result=modelarmor_v1.SanitizationResult(
                filter_match_state=self.match_state
            )
        )

    def sanitize_model_response(self, request: Any = None, **_kwargs: Any) -> Any:
        from google.cloud import modelarmor_v1

        self.requests.append(request)
        text = self._extract_text(request, "model_response_data")
        self.call_log.append(("model_armor", text))
        if self.raise_exc is not None:
            raise self.raise_exc
        return modelarmor_v1.SanitizeModelResponseResponse(
            sanitization_result=modelarmor_v1.SanitizationResult(
                filter_match_state=self.match_state
            )
        )
