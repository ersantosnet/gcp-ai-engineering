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
"""Deterministic zero-network offline test doubles for Workshop #14 (OKF v0.3).

All fake/spy/scripted doubles live exclusively under `tests/fakes.py` so the
runtime package `okf_lab/` stays strictly production-shaped with zero offline
or fake helpers.
"""

from __future__ import annotations

import ipaddress
import json
import socket
import xml.sax.saxutils
from collections.abc import AsyncGenerator, Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import httpx
import yaml
from google.adk.models.base_llm import BaseLlm, LlmCapabilities
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.api_core.exceptions import NotFound
from google.cloud import dataplex_v1, dlp_v2, modelarmor_v1
from google.genai import types as genai_types
from pydantic import Field

DEFAULT_ACME_COGS_ROWS: tuple[dict[str, Any], ...] = (
    {
        "period": "2026-Q1",
        "revenue": 1_250_000.0,
        "product_cost": 540_000.0,
        "fulfillment_cost": 72_500.0,
        "shipping_cost": 48_000.0,
        "payment_fee": 31_250.0,
        "gross_margin": 558_250.0,
        "gross_margin_pct": 0.4466,
    },
)


# =============================================================================
# BigQuery Offline Test Doubles
# =============================================================================


@dataclass(frozen=True)
class FakeQueryParameter:
    """Normalized BigQuery named query parameter matching SDK attributes."""

    name: str
    value: Any
    type_: str = "STRING"


def _normalize_query_parameters(raw_params: Any) -> list[FakeQueryParameter]:
    """Normalize SDK ScalarQueryParameter objects or dict specs into FakeQueryParameter items."""
    if not raw_params:
        return []
    out: list[FakeQueryParameter] = []
    for item in raw_params:
        if isinstance(item, FakeQueryParameter):
            out.append(item)
        elif isinstance(item, Mapping):
            out.append(
                FakeQueryParameter(
                    name=str(item.get("name", "")),
                    value=item.get("value"),
                    type_=str(item.get("type_", item.get("type", "STRING"))),
                )
            )
        else:
            out.append(
                FakeQueryParameter(
                    name=str(getattr(item, "name", "")),
                    value=getattr(item, "value", None),
                    type_=str(getattr(item, "type_", getattr(item, "type", "STRING"))),
                )
            )
    return out


class FakeBigQueryJob:
    """Deterministic BigQuery QueryJob stand-in for offline attestation tests."""

    def __init__(
        self,
        *,
        job_id: str,
        query: str,
        query_parameters: Sequence[Any] = (),
        project: str = "acme-test-project",
        state: str = "DONE",
        use_legacy_sql: bool = False,
        labels: Mapping[str, str] | None = None,
        total_bytes_billed: int = 10_485_760,
        total_bytes_processed: int | None = None,
        dry_run: bool = False,
        rows: Sequence[Mapping[str, Any]] | None = None,
    ) -> None:
        self.job_id = job_id
        self.query = query
        self.query_parameters: list[FakeQueryParameter] = _normalize_query_parameters(
            query_parameters
        )
        self.project = project
        self.state = state
        self.use_legacy_sql = use_legacy_sql
        self.labels: dict[str, str] = dict(labels or {})
        self.dry_run = dry_run
        self.total_bytes_billed = 0 if dry_run else int(total_bytes_billed)
        self.total_bytes_processed = (
            int(total_bytes_processed)
            if total_bytes_processed is not None
            else int(total_bytes_billed)
        )
        self._rows: list[dict[str, Any]] = (
            [dict(r) for r in rows]
            if rows is not None
            else [dict(r) for r in DEFAULT_ACME_COGS_ROWS]
        )

    def result(self, timeout: float | None = None) -> list[dict[str, Any]]:
        """Return shallow copies of authoritative result rows."""
        _ = timeout
        return [dict(r) for r in self._rows]


class FakeBigQueryClient:
    """In-memory BigQuery client supporting query execution, get_job, and tamper hooks."""

    def __init__(
        self,
        project: str = "acme-test-project",
        *,
        default_rows: Sequence[Mapping[str, Any]] | None = None,
        default_bytes_billed: int = 10_485_760,
        raise_on_get_job: BaseException | None = None,
    ) -> None:
        self.project = project
        self._default_rows: list[dict[str, Any]] = (
            [dict(r) for r in default_rows]
            if default_rows is not None
            else [dict(r) for r in DEFAULT_ACME_COGS_ROWS]
        )
        self._default_bytes_billed = int(default_bytes_billed)
        self.raise_on_get_job = raise_on_get_job
        self.jobs: dict[str, FakeBigQueryJob] = {}
        self.queries: list[tuple[str, Any]] = []
        self._counter = 0

    def query(
        self,
        sql: str,
        job_config: Any = None,
        **kwargs: Any,
    ) -> FakeBigQueryJob:
        """Record query and return a deterministic FakeBigQueryJob."""
        self.queries.append((sql, job_config))
        self._counter += 1
        job_id = str(kwargs.get("job_id") or f"fake-bq-job-{self._counter:04d}")

        query_parameters: Any = ()
        use_legacy_sql = False
        labels: dict[str, str] = {}
        dry_run = False
        if isinstance(job_config, Mapping):
            query_parameters = job_config.get("query_parameters", ())
            use_legacy_sql = bool(job_config.get("use_legacy_sql", False))
            labels = dict(job_config.get("labels") or {})
            dry_run = bool(job_config.get("dry_run", False))
        elif job_config is not None:
            query_parameters = getattr(job_config, "query_parameters", ()) or ()
            use_legacy_sql = bool(getattr(job_config, "use_legacy_sql", False))
            labels = dict(getattr(job_config, "labels", None) or {})
            dry_run = bool(getattr(job_config, "dry_run", False))

        job = FakeBigQueryJob(
            job_id=job_id,
            query=sql,
            query_parameters=query_parameters,
            project=self.project,
            state="DONE",
            use_legacy_sql=use_legacy_sql,
            labels=labels,
            total_bytes_billed=self._default_bytes_billed,
            dry_run=dry_run,
            rows=self._default_rows,
        )
        self.jobs[job.job_id] = job
        return job

    def get_job(self, job_id: str, **_kwargs: Any) -> FakeBigQueryJob:
        """Return authoritative job by ID or raise NotFound / configured exception."""
        if self.raise_on_get_job is not None:
            raise self.raise_on_get_job
        if job_id not in self.jobs:
            raise NotFound(f"FakeBigQueryClient: job {job_id!r} not found")
        return self.jobs[job_id]

    def register_job(self, job: FakeBigQueryJob) -> None:
        """Register a pre-constructed FakeBigQueryJob for authoritative lookup."""
        self.jobs[job.job_id] = job

    def tamper_sql(self, job_id: str, new_sql: str) -> None:
        """Mutate authoritative job SQL to verify attester provenance detection."""
        self.get_job(job_id).query = new_sql

    def tamper_result(self, job_id: str, new_rows: Sequence[Mapping[str, Any]]) -> None:
        """Mutate authoritative job result rows to verify attester fidelity detection."""
        self.get_job(job_id)._rows = [dict(r) for r in new_rows]

    def tamper_project(self, job_id: str, new_project: str) -> None:
        """Mutate authoritative job project to verify cross-project mismatch detection."""
        self.get_job(job_id).project = new_project

    def tamper_state(self, job_id: str, new_state: str) -> None:
        """Mutate authoritative job state (e.g. 'RUNNING'/'FAILED') for fail-closed tests."""
        self.get_job(job_id).state = new_state


# =============================================================================
# Dataplex / Knowledge Catalog Offline Test Double
# =============================================================================


class FakeCatalogEntry(dict[str, Any]):
    """Dictionary-backed entry supporting both mapping access and protobuf-like attributes."""

    def __getattr__(self, item: str) -> Any:
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    def to_dict(self) -> dict[str, Any]:
        return dict(self)


@dataclass
class FakeSearchEntryResult:
    """Stand-in for dataplex_v1.SearchEntriesResult."""

    dataplex_entry: FakeCatalogEntry
    linked_resource: str = ""
    snippets: dict[str, Any] = field(default_factory=dict)


def _proto_or_mapping_to_dict(obj: Any) -> dict[str, Any]:
    """Convert a dict, protobuf message, or simple attribute object into a plain dict."""
    if obj is None:
        return {}
    if isinstance(obj, Mapping):
        return dict(obj)
    to_dict_fn = getattr(type(obj), "to_dict", None)
    if callable(to_dict_fn):
        try:
            converted = to_dict_fn(obj)
            if isinstance(converted, Mapping):
                return dict(converted)
        except Exception:
            pass
    meta = getattr(type(obj), "_meta", None)
    if meta is not None and hasattr(meta, "fields"):
        return {field_name: getattr(obj, field_name) for field_name in meta.fields}
    if hasattr(obj, "__dict__"):
        return {k: v for k, v in vars(obj).items() if not k.startswith("_")}
    return {}


def _unpack_request(request: Any, kwargs: Mapping[str, Any]) -> dict[str, Any]:
    """Merge request (dict or proto) with explicit keyword arguments."""
    params = _proto_or_mapping_to_dict(request)
    for k, v in kwargs.items():
        if v is not None or k not in params:
            params[k] = v
    return params


class FakeDataplexCatalogClient:
    """In-memory Dataplex / Knowledge Catalog client for Path A sync and lookup tests."""

    def __init__(
        self,
        *,
        entries: Mapping[str, Mapping[str, Any]] | None = None,
        entry_groups: Mapping[str, Mapping[str, Any]] | None = None,
        aspect_types: Mapping[str, Mapping[str, Any]] | None = None,
        entry_links: Mapping[str, Mapping[str, Any]] | None = None,
        lag_not_found_count: int = 0,
        auto_synthesize_after_lag: bool = True,
    ) -> None:
        self.entries: dict[str, FakeCatalogEntry] = {
            k: FakeCatalogEntry(dict(v)) for k, v in (entries or {}).items()
        }
        self.entry_groups: dict[str, dict[str, Any]] = {
            k: dict(v) for k, v in (entry_groups or {}).items()
        }
        self.aspect_types: dict[str, dict[str, Any]] = {
            k: dict(v) for k, v in (aspect_types or {}).items()
        }
        self.entry_links: dict[str, dict[str, Any]] = {
            k: dict(v) for k, v in (entry_links or {}).items()
        }
        self.lag_not_found_count = int(lag_not_found_count)
        self.auto_synthesize_after_lag = auto_synthesize_after_lag
        self._lookup_attempts: dict[str, int] = {}
        self.call_history: list[tuple[str, dict[str, Any]]] = []

    def create_entry_group(self, request: Any = None, **kwargs: Any) -> dict[str, Any]:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("create_entry_group", params))
        parent = str(params.get("parent", ""))
        eg_id = str(params.get("entry_group_id", ""))
        eg_data = _proto_or_mapping_to_dict(params.get("entry_group"))
        name = str(eg_data.get("name") or f"{parent}/entryGroups/{eg_id}")
        eg_data["name"] = name
        self.entry_groups[name] = eg_data
        return dict(eg_data)

    def create_aspect_type(self, request: Any = None, **kwargs: Any) -> dict[str, Any]:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("create_aspect_type", params))
        parent = str(params.get("parent", ""))
        at_id = str(params.get("aspect_type_id", ""))
        at_data = _proto_or_mapping_to_dict(params.get("aspect_type"))
        name = str(at_data.get("name") or f"{parent}/aspectTypes/{at_id}")
        at_data["name"] = name
        self.aspect_types[name] = at_data
        return dict(at_data)

    def create_entry(self, request: Any = None, **kwargs: Any) -> FakeCatalogEntry:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("create_entry", params))
        parent = str(params.get("parent", "")).rstrip("/")
        entry_id = str(params.get("entry_id", ""))
        entry_data = _proto_or_mapping_to_dict(params.get("entry"))
        name = str(entry_data.get("name") or (f"{parent}/entries/{entry_id}" if parent else entry_id))
        entry_data["name"] = name
        stored = FakeCatalogEntry(entry_data)
        self.entries[name] = stored
        return FakeCatalogEntry(stored)

    def update_entry(self, request: Any = None, **kwargs: Any) -> FakeCatalogEntry:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("update_entry", params))
        entry_data = _proto_or_mapping_to_dict(params.get("entry"))
        name = str(entry_data.get("name") or params.get("name") or "")
        if not name:
            raise ValueError("update_entry requires entry.name")
        existing = dict(self.entries.get(name, {}))
        existing.update(entry_data)
        existing["name"] = name
        stored = FakeCatalogEntry(existing)
        self.entries[name] = stored
        return FakeCatalogEntry(stored)

    def list_entries(self, request: Any = None, **kwargs: Any) -> list[FakeCatalogEntry]:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("list_entries", params))
        parent = str(params.get("parent", "")).rstrip("/")
        if not parent:
            return [FakeCatalogEntry(e) for _, e in sorted(self.entries.items())]
        prefix = f"{parent}/entries/"
        return [
            FakeCatalogEntry(e)
            for name, e in sorted(self.entries.items())
            if name.startswith(prefix) or name == parent
        ]

    def lookup_entry(self, request: Any = None, **kwargs: Any) -> FakeCatalogEntry:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("lookup_entry", params))
        entry_key = str(params.get("entry") or params.get("name") or "")
        if not entry_key:
            raise ValueError("lookup_entry requires `entry` or `name`")

        attempts = self._lookup_attempts.get(entry_key, 0) + 1
        self._lookup_attempts[entry_key] = attempts
        if attempts <= self.lag_not_found_count:
            raise NotFound(
                f"Entry {entry_key!r} not yet indexed (attempt {attempts}/{self.lag_not_found_count})"
            )

        if entry_key in self.entries:
            return FakeCatalogEntry(self.entries[entry_key])
        if self.lag_not_found_count > 0 and self.auto_synthesize_after_lag:
            synthesized = FakeCatalogEntry(
                {
                    "name": entry_key,
                    "entry_type": "bigquery-table",
                    "fully_qualified_name": entry_key,
                    "aspects": {},
                }
            )
            self.entries[entry_key] = synthesized
            return FakeCatalogEntry(synthesized)
        raise NotFound(f"Entry {entry_key!r} not found")

    def lookup_context(
        self,
        request: Any = None,
        **kwargs: Any,
    ) -> dataplex_v1.LookupContextResponse:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("lookup_context", params))
        resources = list(params.get("resources") or ())
        if not resources or len(resources) > 10:
            raise ValueError(
                f"lookup_context requires 1..10 resources, got {len(resources)}"
            )

        options = dict(params.get("options") or {})
        output_format = str(options.get("format", params.get("format", "yaml"))).lower()
        if output_format not in {"yaml", "xml", "json"}:
            raise ValueError(f"Unsupported lookup_context format: {output_format!r}")

        raw_budget = options.get("context_budget", params.get("context_budget"))
        context_budget = int(raw_budget) if raw_budget is not None else None

        records: list[dict[str, Any]] = []
        for res in resources:
            res_str = str(res)
            if res_str in self.entries:
                records.append(dict(self.entries[res_str]))
            else:
                records.append({"resource": res_str, "status": "resolved"})

        def _render(items: list[dict[str, Any]]) -> str:
            if output_format == "json":
                return json.dumps({"resources": items}, indent=2, sort_keys=True)
            if output_format == "xml":
                chunks = ["<context>"]
                for item in items:
                    res_id = xml.sax.saxutils.escape(str(item.get("name") or item.get("resource", "")))
                    body = xml.sax.saxutils.escape(json.dumps(item, sort_keys=True))
                    chunks.append(f'  <entry id="{res_id}">{body}</entry>')
                chunks.append("</context>")
                return "\n".join(chunks)
            return yaml.safe_dump({"resources": items}, sort_keys=True)

        rendered = _render(records)
        if context_budget is not None and context_budget > 0 and len(rendered) > context_budget:
            fitted: list[dict[str, Any]] = []
            for rec in records:
                candidate = _render([*fitted, rec])
                if len(candidate) <= context_budget or not fitted:
                    fitted.append(rec)
                else:
                    break
            rendered = _render(fitted)[:context_budget]

        return dataplex_v1.LookupContextResponse(context=rendered)

    def search_entries(self, request: Any = None, **kwargs: Any) -> list[FakeSearchEntryResult]:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("search_entries", params))
        query = str(params.get("query", "")).strip().lower()
        results: list[FakeSearchEntryResult] = []
        for _, entry in sorted(self.entries.items()):
            blob = json.dumps(entry, sort_keys=True, default=str).lower()
            if not query or query in blob:
                results.append(
                    FakeSearchEntryResult(
                        dataplex_entry=FakeCatalogEntry(entry),
                        linked_resource=str(entry.get("fully_qualified_name") or entry.get("name", "")),
                    )
                )
        return results

    def delete_entry(self, request: Any = None, **kwargs: Any) -> None:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("delete_entry", params))
        name = str(params.get("name") or "")
        if name not in self.entries:
            raise NotFound(f"Entry {name!r} not found")
        del self.entries[name]

    def create_entry_link(self, request: Any = None, **kwargs: Any) -> dict[str, Any]:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("create_entry_link", params))
        parent = str(params.get("parent", "")).rstrip("/")
        link_id = str(params.get("entry_link_id", ""))
        link_data = _proto_or_mapping_to_dict(params.get("entry_link"))
        name = str(link_data.get("name") or f"{parent}/entryLinks/{link_id}")
        link_data["name"] = name
        self.entry_links[name] = link_data
        return dict(link_data)

    def list_entry_links(self, request: Any = None, **kwargs: Any) -> list[dict[str, Any]]:
        params = _unpack_request(request, kwargs)
        self.call_history.append(("list_entry_links", params))
        return [dict(v) for _, v in sorted(self.entry_links.items())]


# =============================================================================
# Cloud DLP v2 & Regional Model Armor Offline Spies
# =============================================================================


class NonceDlpSpy:
    """Cryptographic-nonce Cloud DLP v2 spy proving causal DLP -> Model Armor execution order."""

    def __init__(
        self,
        call_log: list[tuple[int, str, str]],
        counter: list[int],
        nonce: str,
        *,
        pii_target: str = "alice@example.com",
        raise_exc: BaseException | None = None,
    ) -> None:
        self._call_log = call_log
        self._counter = counter
        self.nonce = nonce
        self.nonce_token = f"[SPY_EMAIL_{nonce}]"
        self._pii_target = pii_target
        self._raise_exc = raise_exc

    @staticmethod
    def _extract_value(request: Any, kwargs: Mapping[str, Any]) -> str:
        item = None
        if isinstance(request, Mapping):
            item = request.get("item")
        elif request is not None:
            item = getattr(request, "item", None)
        if item is None:
            item = kwargs.get("item")
        if isinstance(item, Mapping):
            return str(item.get("value", ""))
        return str(getattr(item, "value", ""))

    def deidentify_content(
        self,
        request: Any = None,
        **kwargs: Any,
    ) -> dlp_v2.DeidentifyContentResponse:
        self._counter[0] += 1
        raw_text = self._extract_value(request, kwargs)
        self._call_log.append((self._counter[0], "dlp", raw_text))
        if self._raise_exc is not None:
            raise self._raise_exc

        count = raw_text.count(self._pii_target)
        redacted = raw_text.replace(self._pii_target, self.nonce_token)
        summaries = (
            [
                dlp_v2.TransformationSummary(
                    results=[dlp_v2.TransformationSummary.SummaryResult(count=count)]
                )
            ]
            if count > 0
            else []
        )
        return dlp_v2.DeidentifyContentResponse(
            item=dlp_v2.ContentItem(value=redacted),
            overview=dlp_v2.TransformationOverview(transformation_summaries=summaries),
        )


class FakeModelArmorClient:
    """Regional Model Armor REP spy recording exact call order and post-DLP text."""

    def __init__(
        self,
        call_log: list[tuple[int, str, str]],
        counter: list[int],
        match_state: modelarmor_v1.FilterMatchState = modelarmor_v1.FilterMatchState.NO_MATCH_FOUND,
        invocation_result: modelarmor_v1.InvocationResult | None = None,
        raise_exc: BaseException | None = None,
        *,
        omit_sanitization_result: bool = False,
    ) -> None:
        self._call_log = call_log
        self._counter = counter
        self._match_state = match_state
        self._invocation_result = (
            invocation_result
            if invocation_result is not None
            else modelarmor_v1.InvocationResult.SUCCESS
        )
        self._raise_exc = raise_exc
        self._omit_sanitization_result = omit_sanitization_result

    @staticmethod
    def _extract_text(request: Any, kwargs: Mapping[str, Any], field_name: str) -> str:
        sub = None
        if isinstance(request, Mapping):
            sub = request.get(field_name)
        elif request is not None:
            sub = getattr(request, field_name, None)
        if sub is None:
            sub = kwargs.get(field_name)
        if isinstance(sub, Mapping):
            return str(sub.get("text", ""))
        return str(getattr(sub, "text", ""))

    def _build_sanitization_result(self) -> modelarmor_v1.SanitizationResult:
        return modelarmor_v1.SanitizationResult(
            filter_match_state=self._match_state,
            invocation_result=self._invocation_result,
        )

    def sanitize_user_prompt(
        self,
        request: Any = None,
        **kwargs: Any,
    ) -> modelarmor_v1.SanitizeUserPromptResponse:
        self._counter[0] += 1
        text = self._extract_text(request, kwargs, "user_prompt_data")
        self._call_log.append((self._counter[0], "model_armor", text))
        if self._raise_exc is not None:
            raise self._raise_exc
        if self._omit_sanitization_result:
            return modelarmor_v1.SanitizeUserPromptResponse()
        return modelarmor_v1.SanitizeUserPromptResponse(
            sanitization_result=self._build_sanitization_result()
        )

    def sanitize_model_response(
        self,
        request: Any = None,
        **kwargs: Any,
    ) -> modelarmor_v1.SanitizeModelResponseResponse:
        self._counter[0] += 1
        text = self._extract_text(request, kwargs, "model_response_data")
        self._call_log.append((self._counter[0], "model_armor", text))
        if self._raise_exc is not None:
            raise self._raise_exc
        if self._omit_sanitization_result:
            return modelarmor_v1.SanitizeModelResponseResponse()
        return modelarmor_v1.SanitizeModelResponseResponse(
            sanitization_result=self._build_sanitization_result()
        )


# =============================================================================
# SSRF-Safe Web Fetcher Offline Doubles (DNS & Chunked HTTPX Transport)
# =============================================================================


class FakeDnsResolver:
    """Deterministic socket.getaddrinfo stand-in returning IPv4/IPv6 5-tuples."""

    def __init__(self, mapping: Mapping[str, Sequence[str]]) -> None:
        self._mapping: dict[str, list[str]] = {
            host.lower(): list(ips) for host, ips in mapping.items()
        }
        self.calls: list[tuple[str, Any]] = []

    def __call__(
        self,
        host: str,
        port: int | str | None = 443,
        family: int = 0,
        type: int = 0,  # noqa: A002
        proto: int = 0,
        flags: int = 0,
    ) -> list[tuple[Any, ...]]:
        _ = (family, type, proto, flags)
        self.calls.append((host, port))
        ips = self._mapping.get(host.lower())
        if not ips:
            raise socket.gaierror(socket.EAI_NONAME, f"FakeDnsResolver: unknown host {host!r}")
        port_num = int(port) if port is not None else 443
        tuples: list[tuple[Any, ...]] = []
        for ip_str in ips:
            addr = ipaddress.ip_address(ip_str)
            if isinstance(addr, ipaddress.IPv6Address):
                tuples.append((socket.AF_INET6, socket.SOCK_STREAM, 6, "", (ip_str, port_num, 0, 0)))
            else:
                tuples.append((socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip_str, port_num)))
        return tuples


class FakeByteStream(httpx.SyncByteStream):
    """Chunked SyncByteStream tracking exact chunks/bytes consumed before abort."""

    def __init__(self, chunks: Sequence[bytes]) -> None:
        self._chunks = [bytes(c) for c in chunks]
        self.chunks_yielded = 0
        self.bytes_yielded = 0
        self.closed = False

    def __iter__(self) -> Iterator[bytes]:
        for chunk in self._chunks:
            self.chunks_yielded += 1
            self.bytes_yielded += len(chunk)
            yield chunk

    def close(self) -> None:
        self.closed = True


class FakeHttpxTransport(httpx.BaseTransport):
    """Offline httpx.BaseTransport recording IP-pinning tuples and streaming chunked bodies."""

    def __init__(
        self,
        routes: Mapping[str, Any] | None = None,
        *,
        default_status: int = 404,
        handler: Callable[[httpx.Request], httpx.Response] | None = None,
    ) -> None:
        self._routes: dict[str, Any] = dict(routes or {})
        self._default_status = default_status
        self._handler = handler
        self.requests: list[tuple[str, str | None, Any]] = []
        self.raw_requests: list[httpx.Request] = []
        self.streams: list[FakeByteStream] = []

    def _lookup_route(self, request: httpx.Request) -> Any:
        raw_sni = request.extensions.get("sni_hostname")
        sni_str = raw_sni.decode("ascii", errors="replace") if isinstance(raw_sni, bytes) else raw_sni
        orig_host = str(request.headers.get("host") or sni_str or request.url.host)
        bare_host = orig_host.rsplit(":", 1)[0] if orig_host.endswith(":443") else orig_host
        raw_path = request.url.raw_path.decode("ascii", errors="replace") or "/"
        path_only = request.url.path or "/"
        candidates = (
            f"{request.url.scheme}://{orig_host}{raw_path}",
            f"{request.url.scheme}://{orig_host}{path_only}",
            f"{request.url.scheme}://{bare_host}{raw_path}",
            f"{request.url.scheme}://{bare_host}{path_only}",
            f"{orig_host}{raw_path}",
            f"{bare_host}{raw_path}",
            f"{orig_host}{path_only}",
            f"{bare_host}{path_only}",
            raw_path,
            path_only,
            str(request.url),
        )
        for key in candidates:
            if key in self._routes:
                return self._routes[key]
        return None

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.raw_requests.append(request)
        self.requests.append(
            (
                str(request.url.host),
                request.headers.get("host"),
                request.extensions.get("sni_hostname"),
            )
        )
        if self._handler is not None:
            return self._handler(request)

        spec = self._lookup_route(request)
        if spec is None:
            return httpx.Response(
                status_code=self._default_status,
                headers={"content-type": "text/plain; charset=utf-8"},
                content=b"Not Found",
                request=request,
            )
        if callable(spec):
            return spec(request)
        if isinstance(spec, httpx.Response):
            return spec
        if isinstance(spec, (bytes, bytearray)):
            return httpx.Response(
                status_code=200,
                headers={"content-type": "text/html; charset=utf-8"},
                content=bytes(spec),
                request=request,
            )
        if isinstance(spec, str):
            return httpx.Response(
                status_code=200,
                headers={"content-type": "text/html; charset=utf-8"},
                content=spec.encode("utf-8"),
                request=request,
            )
        if isinstance(spec, Mapping):
            status_code = int(spec.get("status_code", 200))
            headers = dict(spec.get("headers") or {})
            if "location" in spec and "Location" not in headers and "location" not in headers:
                headers["Location"] = str(spec["location"])
            if "content-type" not in {k.lower() for k in headers}:
                headers["content-type"] = str(
                    spec.get("content_type", "text/html; charset=utf-8")
                )
            if "chunks" in spec:
                stream = FakeByteStream(spec["chunks"])
                self.streams.append(stream)
                return httpx.Response(
                    status_code=status_code,
                    headers=headers,
                    stream=stream,
                    request=request,
                )
            body = spec.get("body", b"")
            raw_bytes = body.encode("utf-8") if isinstance(body, str) else bytes(body)
            return httpx.Response(
                status_code=status_code,
                headers=headers,
                content=raw_bytes,
                request=request,
            )
        raise TypeError(f"Unsupported FakeHttpxTransport route spec: {type(spec).__name__}")


# =============================================================================
# Google ADK 2.15.0 ScriptedLlm Offline BaseLlm
# =============================================================================


class ScriptedLlm(BaseLlm):
    """Deterministic ADK 2.15.0 BaseLlm driving InMemoryRunner without network calls."""

    model: str = "gemini-3.8-flash"
    responses: list[Any] = Field(default_factory=list)
    recorded_requests: list[Any] = Field(default_factory=list)
    cursor: int = 0
    default_text: str = "OKF scripted response."

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(output_schema_and_tools=True)

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"scripted-.*", r"gemini-3\.8-flash"]

    def _coerce_response(self, item: Any, llm_request: LlmRequest) -> LlmResponse:
        usage = genai_types.GenerateContentResponseUsageMetadata(
            prompt_token_count=16,
            candidates_token_count=8,
            total_token_count=24,
        )
        if callable(item):
            item = item(llm_request)
        if isinstance(item, LlmResponse):
            return item
        if isinstance(item, genai_types.Content):
            return LlmResponse(
                content=item,
                usage_metadata=usage,
                partial=False,
                turn_complete=True,
            )
        if isinstance(item, Mapping):
            fc = item.get("tool_call") or item.get("function_call")
            if isinstance(fc, Mapping):
                part = genai_types.Part.from_function_call(
                    name=str(fc["name"]),
                    args=dict(fc.get("args") or {}),
                )
                return LlmResponse(
                    content=genai_types.Content(role="model", parts=[part]),
                    usage_metadata=usage,
                    partial=False,
                    turn_complete=True,
                )
            if "text" in item:
                part = genai_types.Part.from_text(text=str(item["text"]))
                return LlmResponse(
                    content=genai_types.Content(role="model", parts=[part]),
                    usage_metadata=usage,
                    partial=False,
                    turn_complete=True,
                )
        text = str(item)
        return LlmResponse(
            content=genai_types.Content(
                role="model",
                parts=[genai_types.Part.from_text(text=text)],
            ),
            usage_metadata=usage,
            partial=False,
            turn_complete=True,
        )

    async def generate_content_async(
        self,
        llm_request: LlmRequest,
        stream: bool = False,
    ) -> AsyncGenerator[LlmResponse, None]:
        _ = stream
        self.recorded_requests.append(llm_request)
        if self.cursor < len(self.responses):
            item = self.responses[self.cursor]
            self.cursor += 1
        else:
            item = self.default_text
        yield self._coerce_response(item, llm_request)
