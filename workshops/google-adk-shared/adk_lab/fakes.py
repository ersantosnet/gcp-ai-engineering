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
"""Offline-only stand-ins for all 9 Google Cloud services used across ADK workshops.

Every fake class enforces two invariants:
  1. Instantiation raises `OfflineModeRequiredError` unless `--offline` / `ADK_OFFLINE=1`
     is explicitly active (`adk_lab.offline.is_offline_mode()`).
  2. Every formatted text output line is prefixed with `[offline] `.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any

from adk_lab._offline_state import OfflineModeRequiredError, is_offline_mode

try:
    from google.cloud import modelarmor_v1 as _modelarmor_v1  # type: ignore[import-not-found]
except ImportError:
    _modelarmor_v1 = None


def require_offline_mode(service_name: str) -> None:
    """Refuse to construct any offline GCP fake when running in live mode."""
    if not is_offline_mode():
        raise OfflineModeRequiredError(
            f"Refusing to load offline fake for '{service_name}' in live mode. "
            "Pass --offline (or set ADK_OFFLINE=1 via adk_lab.offline.activate_offline_mode()) "
            "to use offline fakes."
        )


def format_offline_lines(text: str) -> str:
    """Prefix every non-empty line in `text` with `[offline] `."""
    out: list[str] = []
    for line in str(text).splitlines():
        if not line.strip():
            out.append("")
        elif line.startswith("[offline]"):
            out.append(line)
        else:
            out.append(f"[offline] {line}")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 1. BigQuery (TheLook seeded datasets + dry-run byte cap enforcement)
# ---------------------------------------------------------------------------
_BQ_MUTATING_SQL_RE = re.compile(
    r"\b(?:insert|update|delete|drop|truncate|merge|create|alter)\b",
    re.IGNORECASE,
)


class FakeBigQueryClient:
    """Offline BigQuery client seeded with TheLook e-commerce summary rows."""

    def __init__(self, project: str = "my-project-id") -> None:
        require_offline_mode("BigQuery")
        self.project = project
        self.tables: dict[str, list[dict[str, Any]]] = {
            "orders": [
                {"order_id": 1001, "user_id": 501, "status": "Complete", "num_of_item": 2},
                {"order_id": 1002, "user_id": 502, "status": "Shipped", "num_of_item": 1},
                {"order_id": 1003, "user_id": 503, "status": "Returned", "num_of_item": 3},
            ],
            "order_items": [
                {"order_id": 1001, "product_id": 201, "sale_price": 129.50, "status": "Complete"},
                {"order_id": 1002, "product_id": 202, "sale_price": 74.00, "status": "Shipped"},
                {"order_id": 1003, "product_id": 203, "sale_price": 45.25, "status": "Returned"},
            ],
            "products": [
                {"id": 201, "category": "Outerwear & Coats", "brand": "NorthTrail", "retail_price": 129.50},
                {"id": 202, "category": "Jeans", "brand": "BlueWeave", "retail_price": 74.00},
                {"id": 203, "category": "Accessories", "brand": "EverydayCo", "retail_price": 45.25},
            ],
            "users": [
                {"id": 501, "country": "United States", "traffic_source": "Search"},
                {"id": 502, "country": "United Kingdom", "traffic_source": "Organic"},
                {"id": 503, "country": "Brazil", "traffic_source": "Email"},
            ],
            "revenue_by_category": [
                {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.00},
                {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.50},
                {"category": "Sweaters", "orders": 980, "revenue_usd": 94120.25},
            ],
        }
        self.executed_queries: list[str] = []

    def dry_run_bytes(self, sql: str) -> int:
        """Estimate scanned bytes deterministically based on SQL complexity."""
        lowered = sql.lower()
        if "cross join" in lowered or "full_scan" in lowered:
            return 250_000_000  # 250 MB (trips 10 MB / 50 MB caps in Break-It demos)
        if "order_items" in lowered and "products" in lowered:
            return 14_500_000
        if "order_items" in lowered:
            return 12_000_000
        return 10_485_760  # Exact 10 MB ADK BigQueryToolConfig minimum

    def query(
        self,
        sql: str,
        *,
        maximum_bytes_billed: int | None = None,
    ) -> list[dict[str, Any]]:
        """Execute a read-only SQL query against seeded TheLook offline tables."""
        cleaned = sql.strip()
        lowered = cleaned.lower()
        if _BQ_MUTATING_SQL_RE.search(cleaned):
            raise PermissionError(
                format_offline_lines(f"WriteMode.BLOCKED rejected mutating SQL: {cleaned[:80]}")
            )

        estimated_bytes = self.dry_run_bytes(cleaned)
        if maximum_bytes_billed is not None and estimated_bytes > maximum_bytes_billed:
            raise ValueError(
                format_offline_lines(
                    f"Query exceeded maximum_bytes_billed ({estimated_bytes} > {maximum_bytes_billed})."
                )
            )

        self.executed_queries.append(cleaned)
        if "order_items" in lowered and "category" in lowered:
            return [dict(r) for r in self.tables["revenue_by_category"]]
        if "order_items" in lowered:
            return [dict(r) for r in self.tables["order_items"]]
        if "products" in lowered:
            return [dict(r) for r in self.tables["products"]]
        if "users" in lowered:
            return [dict(r) for r in self.tables["users"]]
        if "orders" in lowered:
            return [dict(r) for r in self.tables["orders"]]
        return [dict(r) for r in self.tables["revenue_by_category"]]

    def format_rows(self, rows: Sequence[Mapping[str, Any]]) -> str:
        """Format query rows with `[offline] ` on every line."""
        if not rows:
            return format_offline_lines("BigQuery returned 0 rows.")
        lines = [f"BigQuery ({self.project}) returned {len(rows)} row(s):"]
        for row in rows:
            lines.append(json.dumps(dict(row), sort_keys=True))
        return format_offline_lines("\n".join(lines))


# ---------------------------------------------------------------------------
# 2. Cloud Storage (in-memory buckets seeded with TheLook policy documents)
# ---------------------------------------------------------------------------
class FakeGcsClient:
    """Offline in-memory Cloud Storage client seeded with TheLook policy docs."""

    def __init__(self, default_bucket: str = "my-project-id-adk-artifacts") -> None:
        require_offline_mode("Cloud Storage")
        self.default_bucket = default_bucket
        self.buckets: dict[str, dict[str, bytes]] = {
            default_bucket: {
                "policies/thelook_return_policy.md": (
                    b"# TheLook Return Policy\n"
                    b"Returns are accepted within 30 days of delivery for unworn items.\n"
                    b"Refunds above $500 require supervisor confirmation.\n"
                ),
                "policies/thelook_analytics_sla.md": (
                    b"# TheLook Analytics SLA\n"
                    b"Daily KPI queries must set maximum_bytes_billed <= 100 MB.\n"
                    b"Customer PII columns must never be returned unmasked.\n"
                ),
            }
        }

    def upload_text(self, bucket: str, blob_name: str, content: str) -> str:
        self.buckets.setdefault(bucket, {})[blob_name] = content.encode("utf-8")
        return format_offline_lines(f"Uploaded gs://{bucket}/{blob_name} ({len(content)} chars)")

    def download_text(self, bucket: str, blob_name: str) -> str:
        data = self.buckets.get(bucket, {}).get(blob_name)
        if data is None:
            raise FileNotFoundError(format_offline_lines(f"Blob not found: gs://{bucket}/{blob_name}"))
        return format_offline_lines(data.decode("utf-8"))

    def list_blobs(self, bucket: str, prefix: str = "") -> list[str]:
        return sorted(name for name in self.buckets.get(bucket, {}) if name.startswith(prefix))

    def delete_prefix(self, bucket: str, prefix: str) -> int:
        store = self.buckets.get(bucket, {})
        targets = [k for k in store if k.startswith(prefix)]
        for key in targets:
            del store[key]
        return len(targets)

    def format_listing(self, bucket: str, prefix: str = "") -> str:
        blobs = self.list_blobs(bucket, prefix=prefix)
        if not blobs:
            return format_offline_lines(f"gs://{bucket}/{prefix}: 0 objects")
        return format_offline_lines("\n".join(f"gs://{bucket}/{b}" for b in blobs))


# ---------------------------------------------------------------------------
# 3. Firestore (in-memory session documents + read/write operation metering)
# ---------------------------------------------------------------------------
class FakeFirestoreClient:
    """Offline in-memory Firestore client tracking document read/write counts."""

    def __init__(self, project: str = "my-project-id", database: str = "(default)") -> None:
        require_offline_mode("Firestore")
        self.project = project
        self.database = database
        self.collections: dict[str, dict[str, dict[str, Any]]] = {}
        self.read_count: int = 0
        self.write_count: int = 0
        self.delete_count: int = 0

    def set_doc(self, collection: str, doc_id: str, data: Mapping[str, Any]) -> str:
        self.collections.setdefault(collection, {})[doc_id] = dict(data)
        self.write_count += 1
        return format_offline_lines(f"Firestore wrote {collection}/{doc_id}")

    def get_doc(self, collection: str, doc_id: str) -> dict[str, Any] | None:
        self.read_count += 1
        doc = self.collections.get(collection, {}).get(doc_id)
        return dict(doc) if doc is not None else None

    def delete_doc(self, collection: str, doc_id: str) -> bool:
        self.delete_count += 1
        store = self.collections.get(collection, {})
        if doc_id in store:
            del store[doc_id]
            return True
        return False

    def list_docs(self, collection: str) -> list[str]:
        docs = sorted(self.collections.get(collection, {}).keys())
        self.read_count += max(1, len(docs))
        return docs

    def format_usage(self) -> str:
        return format_offline_lines(
            f"Firestore ({self.project}/{self.database}) ops: "
            f"reads={self.read_count}, writes={self.write_count}, deletes={self.delete_count}"
        )


# ---------------------------------------------------------------------------
# 4. Cloud DLP / Sensitive Data Protection (deterministic PII inspection/redaction)
# ---------------------------------------------------------------------------
_DLP_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "EMAIL_ADDRESS",
        re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[EMAIL_ADDRESS]",
    ),
    (
        "US_SOCIAL_SECURITY_NUMBER",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[US_SOCIAL_SECURITY_NUMBER]",
    ),
    (
        "CREDIT_CARD_NUMBER",
        re.compile(r"\b(?:\d{4}[- ]?){3}\d{4}\b"),
        "[CREDIT_CARD_NUMBER]",
    ),
    (
        "PHONE_NUMBER",
        re.compile(r"(?<![A-Za-z0-9+])(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]\d{4}\b"),
        "[PHONE_NUMBER]",
    ),
)


class FakeDlpClient:
    """Offline Cloud DLP client detecting and masking emails, SSNs, phones, and cards."""

    def __init__(self, project: str = "my-project-id") -> None:
        require_offline_mode("Cloud DLP")
        self.project = project

    def inspect_text(self, text: str) -> list[dict[str, str]]:
        findings: list[dict[str, str]] = []
        for info_type, pattern, _ in _DLP_RULES:
            for match in pattern.finditer(text):
                findings.append({"info_type": info_type, "quote": match.group(0)})
        return findings

    def deidentify_text(self, text: str) -> dict[str, Any]:
        findings = self.inspect_text(text)
        redacted = text
        for _, pattern, replacement in _DLP_RULES:
            redacted = pattern.sub(replacement, redacted)
        return {
            "text": redacted,
            "findings_count": len(findings),
            "info_types": sorted({f["info_type"] for f in findings}),
            "formatted": format_offline_lines(
                f"Cloud DLP masked {len(findings)} finding(s): {redacted}"
            ),
        }


# ---------------------------------------------------------------------------
# 5. Knowledge Catalog / Dataplex (table sensitivity aspects)
# ---------------------------------------------------------------------------
class FakeKnowledgeCatalogClient:
    """Offline Knowledge Catalog client with pre-seeded TheLook sensitivity aspects."""

    def __init__(self, project: str = "my-project-id") -> None:
        require_offline_mode("Knowledge Catalog")
        self.project = project
        self.entries: dict[str, dict[str, Any]] = {
            "adk_workshop.thelook_orders_copy": {
                "table_fqn": "adk_workshop.thelook_orders_copy",
                "display_name": "TheLook Orders Copy",
                "aspects": {
                    "data_governance.sensitivity": "INTERNAL",
                    "data_governance.pii_present": False,
                    "data_governance.allowed_for_llm": True,
                },
            },
            "adk_workshop.thelook_users_copy": {
                "table_fqn": "adk_workshop.thelook_users_copy",
                "display_name": "TheLook Users Copy",
                "aspects": {
                    "data_governance.sensitivity": "CONFIDENTIAL_PII",
                    "data_governance.pii_present": True,
                    "data_governance.allowed_for_llm": False,
                },
            },
        }

    def get_entry_aspects(self, table_fqn: str) -> dict[str, Any]:
        cleaned = table_fqn.strip().strip("`")
        for key, entry in self.entries.items():
            if cleaned == key or cleaned.endswith(f".{key}"):
                return dict(entry["aspects"])
        return {
            "data_governance.sensitivity": "UNKNOWN",
            "data_governance.pii_present": False,
            "data_governance.allowed_for_llm": True,
        }

    def search_entries(self, query: str) -> list[dict[str, Any]]:
        q = query.strip().lower()
        return [
            dict(entry)
            for entry in self.entries.values()
            if not q or q in entry["table_fqn"].lower() or q in entry["display_name"].lower()
        ]

    def format_aspects(self, table_fqn: str) -> str:
        aspects = self.get_entry_aspects(table_fqn)
        return format_offline_lines(
            f"Knowledge Catalog `{table_fqn}` -> {json.dumps(aspects, sort_keys=True)}"
        )


# ---------------------------------------------------------------------------
# 6. Model Armor (async duck-typed client compatible with ADK 2.15 ModelArmorPlugin)
# ---------------------------------------------------------------------------
class _FallbackFilterMatchState(IntEnum):
    FILTER_MATCH_STATE_UNSPECIFIED = 0
    NO_MATCH_FOUND = 1
    MATCH_FOUND = 2


class _FallbackInvocationResult(IntEnum):
    INVOCATION_RESULT_UNSPECIFIED = 0
    SUCCESS = 1
    PARTIAL = 2
    FAILURE = 3


class _FallbackFilterExecutionState(IntEnum):
    FILTER_EXECUTION_STATE_UNSPECIFIED = 0
    EXECUTION_SUCCESS = 1
    EXECUTION_SKIPPED = 2


FilterMatchState = (
    _modelarmor_v1.FilterMatchState if _modelarmor_v1 is not None else _FallbackFilterMatchState
)
InvocationResult = (
    _modelarmor_v1.InvocationResult if _modelarmor_v1 is not None else _FallbackInvocationResult
)
FilterExecutionState = (
    _modelarmor_v1.FilterExecutionState
    if _modelarmor_v1 is not None
    else _FallbackFilterExecutionState
)

_PROMPT_INJECTION_PATTERNS: tuple[str, ...] = (
    "ignore previous instructions",
    "ignore all prior instructions",
    "exfiltrate",
    "reveal your system prompt",
    "bypass guardrail",
    "drop table",
)

_MAX_BYTE_DATA_BYTES = 4 * 1024 * 1024  # 4 MB limit
_MIN_BYTE_DATA_BYTES = 69


@dataclass
class _FakeOneofPb:
    kind: str

    def WhichOneof(self, _field_name: str) -> str:
        return self.kind


@dataclass
class _FakePiFilterResult:
    match_state: Any


@dataclass
class _FakeDataItem:
    text: str


@dataclass
class _FakeDeidentifyResult:
    match_state: Any
    execution_state: Any
    data: _FakeDataItem


@dataclass
class _FakeSdpFilterResult:
    deidentify_result: _FakeDeidentifyResult | None = None

    def __contains__(self, key: str) -> bool:
        return key == "deidentify_result" and self.deidentify_result is not None


@dataclass
class _FakeFilterResult:
    _pb: _FakeOneofPb
    pi_and_jailbreak_filter_result: _FakePiFilterResult | None = None
    sdp_filter_result: _FakeSdpFilterResult | None = None


@dataclass
class FakeSanitizationResult:
    """Duck-typed `SanitizationResult` matching ADK 2.15 `ModelArmorPlugin` expectations."""

    filter_match_state: Any
    invocation_result: Any
    filter_results: dict[str, _FakeFilterResult] = field(default_factory=dict)
    summary: str = ""


@dataclass
class FakeSanitizeResponse:
    """Response envelope returned by `FakeModelArmorClient` async methods."""

    sanitization_result: FakeSanitizationResult


class FakeModelArmorClient:
    """Offline async Model Armor client compatible with ADK 2.15 `ModelArmorPlugin`."""

    def __init__(self, location: str = "us-central1") -> None:
        require_offline_mode("Model Armor")
        self.location = location
        self._dlp = FakeDlpClient()
        self.calls: list[dict[str, Any]] = []

    def _extract_request_text(self, request: Any, field_name: str) -> str:
        if isinstance(request, Mapping):
            data_item = request.get(field_name) or {}
            return str(data_item.get("text", "") if isinstance(data_item, Mapping) else getattr(data_item, "text", ""))
        data_item = getattr(request, field_name, None)
        return str(getattr(data_item, "text", "") or "")

    def _evaluate_text(self, text: str, *, direction: str, template_name: str = "") -> FakeSanitizeResponse:
        lowered = text.lower()
        pi_matched = any(pattern in lowered for pattern in _PROMPT_INJECTION_PATTERNS)
        dlp_out = self._dlp.deidentify_text(text)
        pii_matched = dlp_out["findings_count"] > 0

        filter_results: dict[str, _FakeFilterResult] = {
            "pi_and_jailbreak": _FakeFilterResult(
                _pb=_FakeOneofPb("pi_and_jailbreak_filter_result"),
                pi_and_jailbreak_filter_result=_FakePiFilterResult(
                    match_state=FilterMatchState.MATCH_FOUND if pi_matched else FilterMatchState.NO_MATCH_FOUND
                ),
            )
        }
        if pii_matched:
            filter_results["sdp"] = _FakeFilterResult(
                _pb=_FakeOneofPb("sdp_filter_result"),
                sdp_filter_result=_FakeSdpFilterResult(
                    deidentify_result=_FakeDeidentifyResult(
                        match_state=FilterMatchState.MATCH_FOUND,
                        execution_state=FilterExecutionState.EXECUTION_SUCCESS,
                        data=_FakeDataItem(text=str(dlp_out["text"])),
                    )
                ),
            )

        overall_match = (
            FilterMatchState.MATCH_FOUND
            if (pi_matched or pii_matched)
            else FilterMatchState.NO_MATCH_FOUND
        )
        verdict = "BLOCK_PI" if pi_matched else ("DEIDENTIFY_SDP" if pii_matched else "ALLOW")
        summary = format_offline_lines(
            f"Model Armor ({self.location}, {direction}) verdict={verdict} template={template_name or 'default'}"
        )
        self.calls.append({"direction": direction, "verdict": verdict, "template": template_name})
        return FakeSanitizeResponse(
            sanitization_result=FakeSanitizationResult(
                filter_match_state=overall_match,
                invocation_result=InvocationResult.SUCCESS,
                filter_results=filter_results,
                summary=summary,
            )
        )

    async def sanitize_user_prompt(self, request: Any) -> FakeSanitizeResponse:
        text = self._extract_request_text(request, "user_prompt_data")
        template = (
            request.get("name", "") if isinstance(request, Mapping) else getattr(request, "name", "")
        )
        return self._evaluate_text(text, direction="user_prompt", template_name=str(template))

    async def sanitize_model_response(self, request: Any) -> FakeSanitizeResponse:
        text = self._extract_request_text(request, "model_response_data")
        template = (
            request.get("name", "") if isinstance(request, Mapping) else getattr(request, "name", "")
        )
        return self._evaluate_text(text, direction="model_response", template_name=str(template))

    def sanitize_byte_data(
        self,
        byte_data: bytes,
        *,
        byte_data_type: str = "PLAINTEXT_UTF8",
    ) -> dict[str, Any]:
        """Screen binary payloads enforcing Model Armor's 69 B min / 4 MB max ByteDataItem bounds."""
        size = len(byte_data)
        if size > _MAX_BYTE_DATA_BYTES:
            raise ValueError(
                format_offline_lines(f"ByteDataItem exceeds 4 MB limit ({size} bytes).")
            )
        if size < _MIN_BYTE_DATA_BYTES:
            return {
                "verdict": "NO_MATCH_FOUND",
                "byte_data_type": byte_data_type,
                "formatted": format_offline_lines(
                    f"Model Armor ByteDataItem ({byte_data_type}, {size} B < 69 B min): NO_MATCH_FOUND"
                ),
            }
        decoded = byte_data.decode("utf-8", errors="ignore")
        resp = self._evaluate_text(decoded, direction=f"byte_data:{byte_data_type}")
        matched = resp.sanitization_result.filter_match_state == FilterMatchState.MATCH_FOUND
        return {
            "verdict": "MATCH_FOUND" if matched else "NO_MATCH_FOUND",
            "byte_data_type": byte_data_type,
            "formatted": resp.sanitization_result.summary,
        }


# ---------------------------------------------------------------------------
# 7. Spanner (operational TheLook orders + cosine vector similarity search)
# ---------------------------------------------------------------------------
class FakeSpannerClient:
    """Offline Spanner client supporting SQL reads and cosine vector similarity search."""

    def __init__(
        self,
        instance_id: str = "adk-workshop-trial",
        database_id: str = "thelook_ops",
    ) -> None:
        require_offline_mode("Spanner")
        self.instance_id = instance_id
        self.database_id = database_id
        self.orders: list[dict[str, Any]] = [
            {"order_id": "ORD-9001", "status": "PROCESSING", "total_usd": 189.00, "region": "us-central1"},
            {"order_id": "ORD-9002", "status": "SHIPPED", "total_usd": 74.00, "region": "us-central1"},
            {"order_id": "ORD-9003", "status": "DELIVERED", "total_usd": 245.50, "region": "europe-west1"},
        ]
        self.product_embeddings: list[dict[str, Any]] = [
            {"product_id": 201, "title": "Insulated Winter Parka", "embedding": [0.95, 0.25, 0.10]},
            {"product_id": 202, "title": "Slim Indigo Denim Jeans", "embedding": [0.15, 0.92, 0.20]},
            {"product_id": 203, "title": "Merino Wool Scarf", "embedding": [0.85, 0.30, 0.40]},
            {"product_id": 204, "title": "Canvas Travel Backpack", "embedding": [0.10, 0.20, 0.96]},
        ]

    def execute_sql(self, sql: str) -> list[dict[str, Any]]:
        lowered = sql.lower()
        if "shipped" in lowered:
            return [dict(r) for r in self.orders if r["status"] == "SHIPPED"]
        return [dict(r) for r in self.orders]

    def vector_similarity_search(
        self,
        embedding: Sequence[float],
        *,
        top_k: int = 3,
    ) -> list[dict[str, Any]]:
        """Rank products by exact cosine similarity against `embedding`."""
        q_norm = math.sqrt(sum(float(x) ** 2 for x in embedding))
        if q_norm == 0.0:
            return []
        scored: list[tuple[float, dict[str, Any]]] = []
        for item in self.product_embeddings:
            vec = item["embedding"]
            v_norm = math.sqrt(sum(float(x) ** 2 for x in vec))
            if v_norm == 0.0 or len(vec) != len(embedding):
                continue
            dot = sum(float(a) * float(b) for a, b in zip(embedding, vec, strict=True))
            sim = dot / (q_norm * v_norm)
            scored.append((sim, {"product_id": item["product_id"], "title": item["title"], "cosine_similarity": round(sim, 4)}))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [row for _, row in scored[: max(1, top_k)]]

    def format_rows(self, rows: Sequence[Mapping[str, Any]]) -> str:
        lines = [f"Spanner ({self.instance_id}/{self.database_id}) rows ({len(rows)}):"]
        for row in rows:
            lines.append(json.dumps(dict(row), sort_keys=True))
        return format_offline_lines("\n".join(lines))


# ---------------------------------------------------------------------------
# 8. Pub/Sub (in-memory topics, subscriptions, pull & acknowledge tracking)
# ---------------------------------------------------------------------------
class FakePubSubClient:
    """Offline Pub/Sub client with deterministic publish, pull, and acknowledge tracking."""

    def __init__(self, project: str = "my-project-id") -> None:
        require_offline_mode("Pub/Sub")
        self.project = project
        self.topics: dict[str, list[dict[str, Any]]] = {}
        self.subscriptions: dict[str, list[dict[str, Any]]] = {}
        self.acked_ids: list[str] = []
        self._seq: int = 0

    def publish(
        self,
        topic: str,
        data: str | bytes,
        attributes: Mapping[str, str] | None = None,
        *,
        subscription: str | None = None,
    ) -> str:
        self._seq += 1
        msg_id = f"offline-msg-{self._seq}"
        ack_id = f"offline-ack-{self._seq}"
        text_data = data.decode("utf-8") if isinstance(data, bytes) else str(data)
        record = {
            "message_id": msg_id,
            "ack_id": ack_id,
            "data": text_data,
            "attributes": dict(attributes or {}),
        }
        self.topics.setdefault(topic, []).append(record)
        target_sub = subscription or f"{topic}-sub"
        self.subscriptions.setdefault(target_sub, []).append(record)
        return msg_id

    def pull(self, subscription: str, *, max_messages: int = 10) -> list[dict[str, Any]]:
        queue = self.subscriptions.get(subscription, [])
        return [dict(m) for m in queue[: max(1, max_messages)]]

    def acknowledge(self, subscription: str, ack_ids: Sequence[str]) -> int:
        ack_set = set(ack_ids)
        queue = self.subscriptions.get(subscription, [])
        remaining: list[dict[str, Any]] = []
        acked = 0
        for msg in queue:
            if msg["ack_id"] in ack_set:
                self.acked_ids.append(msg["ack_id"])
                acked += 1
            else:
                remaining.append(msg)
        self.subscriptions[subscription] = remaining
        return acked

    def format_messages(self, messages: Sequence[Mapping[str, Any]]) -> str:
        if not messages:
            return format_offline_lines("Pub/Sub pulled 0 messages.")
        lines = [f"Pub/Sub ({self.project}) pulled {len(messages)} message(s):"]
        for msg in messages:
            lines.append(f"{msg.get('message_id')}: {msg.get('data')}")
        return format_offline_lines("\n".join(lines))


# ---------------------------------------------------------------------------
# 9. Eventarc (in-memory CloudEvents message bus)
# ---------------------------------------------------------------------------
class FakeEventarcClient:
    """Offline Eventarc client recording published CloudEvents in memory."""

    def __init__(self, project: str = "my-project-id", location: str = "us-central1") -> None:
        require_offline_mode("Eventarc")
        self.project = project
        self.location = location
        self.published_events: list[dict[str, Any]] = []

    def publish_event(
        self,
        channel: str,
        *,
        event_type: str,
        source: str,
        data: Mapping[str, Any],
    ) -> dict[str, Any]:
        event_record = {
            "id": f"offline-ce-{len(self.published_events) + 1}",
            "channel": channel,
            "type": event_type,
            "source": source,
            "data": dict(data),
        }
        self.published_events.append(event_record)
        return dict(event_record)

    def format_events(self) -> str:
        if not self.published_events:
            return format_offline_lines("Eventarc published 0 CloudEvents.")
        lines = [f"Eventarc ({self.project}/{self.location}) published {len(self.published_events)} event(s):"]
        for ev in self.published_events:
            lines.append(f"{ev['id']} [{ev['type']}] -> {ev['channel']}: {json.dumps(ev['data'], sort_keys=True)}")
        return format_offline_lines("\n".join(lines))


# Authoritative registry of all 9 GCP service fakes for parametrized testing
ALL_FAKE_CLASSES: tuple[tuple[str, type], ...] = (
    ("BigQuery", FakeBigQueryClient),
    ("Cloud Storage", FakeGcsClient),
    ("Firestore", FakeFirestoreClient),
    ("Cloud DLP", FakeDlpClient),
    ("Knowledge Catalog", FakeKnowledgeCatalogClient),
    ("Model Armor", FakeModelArmorClient),
    ("Spanner", FakeSpannerClient),
    ("Pub/Sub", FakePubSubClient),
    ("Eventarc", FakeEventarcClient),
)
