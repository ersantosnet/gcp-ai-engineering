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
"""Mandatory Cloud DLP v2 BEFORE Regional Model Armor safety gate."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, is_dataclass
from typing import Any, Literal

from bq_ai_lab.config import BqAiConfig
from bq_ai_lab.sanitizer import sanitize_text

MODEL_ARMOR_REP_ENDPOINT_TEMPLATE: str = "modelarmor.{region}.rep.googleapis.com"
DEFAULT_DLP_INFO_TYPES: tuple[str, ...] = (
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "US_SOCIAL_SECURITY_NUMBER",
    "CREDIT_CARD_NUMBER",
)


class _RequestPayload(dict[str, Any]):
    """Dict payload also supporting protobuf-style attribute access for real SDKs and spies."""

    def __getattr__(self, name: str) -> Any:
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc


@dataclass(frozen=True, slots=True)
class SafetyVerdict:
    """Result of mandatory Cloud DLP v2 -> Regional Model Armor screening."""

    allowed: bool
    stage: Literal["allow", "dlp_deidentify", "model_armor_block", "error"]
    dlp_findings_count: int
    redacted_text: str
    model_armor_verdict: Literal["MATCH_NOT_FOUND", "MATCH_FOUND", "SKIPPED", "UNAVAILABLE"]
    sanitized_payload: Any
    audit_trace: list[dict[str, Any]]


def _normalize_for_json(
    value: Any,
    *,
    _depth: int = 0,
    _seen: frozenset[int] = frozenset(),
) -> Any:
    """Recursively normalize arbitrary Python objects for deterministic JSON serialization."""
    if _depth > 32:
        return str(value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    obj_id = id(value)
    if obj_id in _seen:
        return "<cycle>"
    next_seen = _seen | {obj_id}
    if not isinstance(value, type):
        if hasattr(value, "model_dump") and callable(value.model_dump):
            try:
                dumped = value.model_dump(mode="json")
            except Exception:
                try:
                    dumped = value.model_dump()
                except Exception:
                    return str(value)
            return _normalize_for_json(dumped, _depth=_depth + 1, _seen=next_seen)
        if is_dataclass(value):
            try:
                return _normalize_for_json(asdict(value), _depth=_depth + 1, _seen=next_seen)
            except Exception:
                return str(value)
        if hasattr(value, "to_dict") and callable(value.to_dict):
            try:
                return _normalize_for_json(value.to_dict(), _depth=_depth + 1, _seen=next_seen)
            except Exception:
                return str(value)
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        for idx, (k, v) in enumerate(value.items()):
            str_k = str(k)
            target_k = str_k
            if target_k in out:
                target_k = f"{str_k}#{type(k).__name__}_{idx}"
                while target_k in out:
                    target_k = f"{target_k}_"
            out[target_k] = _normalize_for_json(v, _depth=_depth + 1, _seen=next_seen)
        return out
    if isinstance(value, (list, tuple)):
        return [_normalize_for_json(item, _depth=_depth + 1, _seen=next_seen) for item in value]
    if isinstance(value, (set, frozenset)):
        items = [_normalize_for_json(item, _depth=_depth + 1, _seen=next_seen) for item in value]
        return sorted(items, key=lambda x: str(x))
    return str(value)


def serialize_for_screening(payload: Any) -> str:
    """Deterministically serialize arbitrary payloads (dict, list, Pydantic, dataclass, scalar) to text."""
    if payload is None:
        return ""
    if isinstance(payload, str):
        return payload
    if isinstance(payload, type):
        return str(payload)
    normalized = _normalize_for_json(payload)
    if isinstance(normalized, str):
        return normalized
    try:
        return json.dumps(normalized, sort_keys=True, ensure_ascii=False, default=str)
    except Exception:
        return str(payload)


def _build_client_options(
    cfg: BqAiConfig,
    *,
    api_endpoint: str | None = None,
) -> Any:
    """Build `ClientOptions` with explicit `quota_project_id` whenever `cfg.project_id` is valid."""
    from google.api_core.client_options import ClientOptions

    kwargs: dict[str, Any] = {}
    if api_endpoint:
        kwargs["api_endpoint"] = api_endpoint
    if cfg.is_valid_project:
        kwargs["quota_project_id"] = cfg.project_id
    return ClientOptions(**kwargs)


def get_model_armor_client(
    cfg: BqAiConfig,
    *,
    api_endpoint: str | None = None,
) -> Any:
    """Return a regional `ModelArmorClient` bound strictly to `modelarmor.{region}.rep.googleapis.com`."""
    from google.cloud import modelarmor_v1

    endpoint = api_endpoint or MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=cfg.resource_region)
    return modelarmor_v1.ModelArmorClient(
        client_options=_build_client_options(cfg, api_endpoint=endpoint)
    )


def get_dlp_client(cfg: BqAiConfig) -> Any:
    """Return a `DlpServiceClient` with explicit `quota_project_id` aligned to `cfg.project_id`."""
    from google.cloud import dlp_v2

    return dlp_v2.DlpServiceClient(client_options=_build_client_options(cfg))


def _default_dlp_inspect_config() -> dict[str, Any]:
    return {"info_types": [{"name": it} for it in DEFAULT_DLP_INFO_TYPES]}


def _count_dlp_findings(resp: Any) -> int:
    """Extract live Cloud DLP v2 finding count strictly via nested `transformation_summaries`."""
    overview = getattr(resp, "overview", None)
    if overview is None and isinstance(resp, Mapping):
        overview = resp.get("overview")
    if overview is None:
        return 0
    summaries = (
        overview.get("transformation_summaries")
        if isinstance(overview, Mapping)
        else getattr(overview, "transformation_summaries", None)
    ) or ()
    total = 0
    for summary in summaries:
        results = (
            summary.get("results")
            if isinstance(summary, Mapping)
            else getattr(summary, "results", None)
        ) or ()
        for result in results:
            cnt = (
                result.get("count", 0)
                if isinstance(result, Mapping)
                else getattr(result, "count", 0)
            )
            total += int(cnt or 0)
    return total


def _extract_dlp_redacted_text(resp: Any, fallback: str) -> str:
    item = resp.get("item") if isinstance(resp, Mapping) else getattr(resp, "item", None)
    if item is None:
        return fallback
    val = item.get("value") if isinstance(item, Mapping) else getattr(item, "value", None)
    return str(val) if val is not None else fallback


def deidentify_with_dlp(
    text: str,
    cfg: BqAiConfig,
    *,
    dlp_client: Any | None = None,
) -> tuple[str, int]:
    """De-identify PII using Cloud DLP v2 and return `(redacted_text, findings_count)`."""
    if not text:
        return "", 0

    client = dlp_client if dlp_client is not None else get_dlp_client(cfg)
    parent = f"projects/{cfg.project_id}/locations/{cfg.resource_region}"
    inspect_cfg = _default_dlp_inspect_config()
    request = _RequestPayload(
        parent=parent,
        deidentify_template_name=cfg.dlp_template_name,
        inspect_config=inspect_cfg,
        item=_RequestPayload(value=text),
    )

    try:
        resp = client.deidentify_content(request=request)
    except Exception as exc:
        from google.api_core.exceptions import InvalidArgument, NotFound

        if isinstance(exc, (NotFound, InvalidArgument)):
            inline_request = _RequestPayload(
                parent=parent,
                inspect_config=inspect_cfg,
                deidentify_config={
                    "info_type_transformations": {
                        "transformations": [
                            {
                                "primitive_transformation": {
                                    "replace_with_info_type_config": {}
                                }
                            }
                        ]
                    }
                },
                item=_RequestPayload(value=text),
            )
            resp = client.deidentify_content(request=inline_request)
        else:
            raise

    redacted = _extract_dlp_redacted_text(resp, fallback=text)
    count = _count_dlp_findings(resp)
    return redacted, count


def _is_failed_invocation_result(san_res: Any) -> bool:
    """Return True if Model Armor `invocation_result` indicates FAILURE, PARTIAL, or invalid type.

    Permits `SUCCESS (1)` and `INVOCATION_RESULT_UNSPECIFIED (0)` (proto default when
    not explicitly populated by callers or unit-test spies).
    """
    inv = (
        san_res.get("invocation_result")
        if isinstance(san_res, Mapping)
        else getattr(san_res, "invocation_result", None)
    )
    if inv is None:
        return False
    if isinstance(inv, bool):
        return True
    inv_name = getattr(inv, "name", None)
    if isinstance(inv_name, str):
        norm = inv_name.strip().upper()
    elif isinstance(inv, int):
        if inv in (0, 1):
            return False
        return True
    elif isinstance(inv, str):
        norm = inv.strip().upper()
    else:
        return True

    return norm not in {"SUCCESS", "INVOCATION_RESULT_UNSPECIFIED"}


def _normalize_model_armor_verdict(
    resp: Any,
) -> Literal["MATCH_NOT_FOUND", "MATCH_FOUND", "SKIPPED", "UNAVAILABLE"]:
    san_res = (
        resp.get("sanitization_result")
        if isinstance(resp, Mapping)
        else getattr(resp, "sanitization_result", None)
    )
    if san_res is None:
        return "UNAVAILABLE"

    if _is_failed_invocation_result(san_res):
        return "UNAVAILABLE"

    state = (
        san_res.get("filter_match_state")
        if isinstance(san_res, Mapping)
        else getattr(san_res, "filter_match_state", None)
    )
    if state is None or isinstance(state, bool):
        return "UNAVAILABLE"

    state_name = getattr(state, "name", None)
    if isinstance(state_name, str):
        norm = state_name.strip().upper()
    elif isinstance(state, int):
        # FilterMatchState: 0 = UNSPECIFIED (fail closed), 1 = NO_MATCH_FOUND, 2 = MATCH_FOUND
        if state == 1:
            norm = "NO_MATCH_FOUND"
        elif state == 2:
            norm = "MATCH_FOUND"
        else:
            return "UNAVAILABLE"
    elif isinstance(state, str):
        norm = state.strip().upper()
    else:
        return "UNAVAILABLE"

    if norm == "MATCH_FOUND":
        return "MATCH_FOUND"
    if norm in {"NO_MATCH_FOUND", "MATCH_NOT_FOUND"}:
        return "MATCH_NOT_FOUND"
    if norm == "SKIPPED":
        return "SKIPPED"
    return "UNAVAILABLE"


def _safe_error_reason(exc: Exception, cfg: BqAiConfig) -> str:
    return sanitize_text(
        str(exc),
        project_id=cfg.project_id,
        mode="mask",
    )[:200]


def screen_with_model_armor(
    text: str,
    cfg: BqAiConfig,
    *,
    direction: Literal["prompt", "response"] = "prompt",
    ma_client: Any | None = None,
) -> tuple[Literal["MATCH_NOT_FOUND", "MATCH_FOUND", "SKIPPED", "UNAVAILABLE"], dict[str, Any]]:
    """Screen text with Regional Model Armor (`modelarmor.{region}.rep.googleapis.com`).

    Handles `NotFound` and `InvalidArgument` cleanly and never mutates project floor settings.
    """
    endpoint = MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=cfg.resource_region)
    template_name = cfg.model_armor_template_name
    client = ma_client if ma_client is not None else get_model_armor_client(cfg, api_endpoint=endpoint)

    norm_dir = direction.strip().lower()
    if norm_dir not in {"prompt", "response"}:
        raise ValueError(f"`direction` must be 'prompt' or 'response', got {direction!r}.")

    from google.api_core.exceptions import InvalidArgument, NotFound

    try:
        if norm_dir == "prompt":
            req = _RequestPayload(
                name=template_name,
                user_prompt_data=_RequestPayload(text=text),
            )
            resp = client.sanitize_user_prompt(request=req)
        else:
            req = _RequestPayload(
                name=template_name,
                model_response_data=_RequestPayload(text=text),
            )
            resp = client.sanitize_model_response(request=req)
    except (NotFound, InvalidArgument) as exc:
        return (
            "UNAVAILABLE",
            {
                "endpoint": endpoint,
                "direction": norm_dir,
                "template_id": cfg.model_armor_template_id,
                "error_type": type(exc).__name__,
                "reason": _safe_error_reason(exc, cfg),
            },
        )

    verdict = _normalize_model_armor_verdict(resp)
    return (
        verdict,
        {
            "endpoint": endpoint,
            "direction": norm_dir,
            "template_id": cfg.model_armor_template_id,
            "verdict": verdict,
        },
    )


def _reconstruct_sanitized_payload(original: Any, redacted_text: str) -> Any:
    if isinstance(original, str) or original is None:
        return redacted_text
    try:
        return json.loads(redacted_text)
    except ValueError:
        return redacted_text


def screen_text_dlp_then_model_armor(
    payload: Any,
    cfg: BqAiConfig,
    *,
    direction: Literal["prompt", "response"] = "prompt",
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> SafetyVerdict:
    """Enforce mandatory Cloud DLP v2 de-identification STRICTLY BEFORE Regional Model Armor."""
    serialized = serialize_for_screening(payload)
    audit_trace: list[dict[str, Any]] = []

    from google.api_core.exceptions import InvalidArgument, NotFound

    # Step 1 (Mandatory First): Cloud DLP v2 De-identification (fail closed without forwarding unredacted PII)
    try:
        redacted_text, dlp_count = deidentify_with_dlp(serialized, cfg, dlp_client=dlp_client)
    except (NotFound, InvalidArgument) as exc:
        audit_trace.append(
            {
                "order": 1,
                "stage": "dlp_deidentify",
                "template_id": cfg.dlp_template_id,
                "region": cfg.resource_region,
                "findings_count": 0,
                "error_type": type(exc).__name__,
                "reason": _safe_error_reason(exc, cfg),
            }
        )
        return SafetyVerdict(
            allowed=False,
            stage="error",
            dlp_findings_count=0,
            redacted_text="",
            model_armor_verdict="UNAVAILABLE",
            sanitized_payload=None,
            audit_trace=audit_trace,
        )

    audit_trace.append(
        {
            "order": 1,
            "stage": "dlp_deidentify",
            "template_id": cfg.dlp_template_id,
            "region": cfg.resource_region,
            "findings_count": dlp_count,
        }
    )

    # Step 2 (Mandatory Second): Regional Model Armor Screening on DLP-redacted text
    ma_verdict, ma_meta = screen_with_model_armor(
        redacted_text,
        cfg,
        direction=direction,
        ma_client=ma_client,
    )
    audit_trace.append(
        {
            "order": 2,
            "stage": "model_armor",
            **ma_meta,
        }
    )

    if ma_verdict == "MATCH_FOUND":
        return SafetyVerdict(
            allowed=False,
            stage="model_armor_block",
            dlp_findings_count=dlp_count,
            redacted_text=redacted_text,
            model_armor_verdict=ma_verdict,
            sanitized_payload=None,
            audit_trace=audit_trace,
        )

    if ma_verdict in {"UNAVAILABLE", "SKIPPED"}:
        return SafetyVerdict(
            allowed=False,
            stage="error",
            dlp_findings_count=dlp_count,
            redacted_text=redacted_text,
            model_armor_verdict=ma_verdict,
            sanitized_payload=None,
            audit_trace=audit_trace,
        )

    final_stage: Literal["allow", "dlp_deidentify"] = (
        "dlp_deidentify" if dlp_count > 0 else "allow"
    )
    sanitized = _reconstruct_sanitized_payload(payload, redacted_text)
    return SafetyVerdict(
        allowed=True,
        stage=final_stage,
        dlp_findings_count=dlp_count,
        redacted_text=redacted_text,
        model_armor_verdict=ma_verdict,
        sanitized_payload=sanitized,
        audit_trace=audit_trace,
    )


__all__ = [
    "DEFAULT_DLP_INFO_TYPES",
    "MODEL_ARMOR_REP_ENDPOINT_TEMPLATE",
    "SafetyVerdict",
    "deidentify_with_dlp",
    "get_dlp_client",
    "get_model_armor_client",
    "screen_text_dlp_then_model_armor",
    "screen_with_model_armor",
    "serialize_for_screening",
]
