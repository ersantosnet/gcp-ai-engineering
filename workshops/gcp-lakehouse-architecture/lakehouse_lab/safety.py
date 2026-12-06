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
"""Mandatory Cloud DLP v2 strictly BEFORE Regional Model Armor safety gate.

Never mutates project-wide Model Armor floor settings; binds solely to template-level
regional endpoints (`modelarmor.{region}.rep.googleapis.com`). Fails closed whenever
Cloud DLP v2 or Model Armor returns empty, malformed, error, or skipped results.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, is_dataclass
from typing import Any, Literal

from lakehouse_lab.config import DEFAULT_RESOURCE_REGION, LakehouseConfig, safe_int_repr
from lakehouse_lab.sanitizer import sanitize_text

MODEL_ARMOR_REP_ENDPOINT_TEMPLATE: str = "modelarmor.{region}.rep.googleapis.com"
DEFAULT_DLP_INFO_TYPES: tuple[str, ...] = (
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "US_SOCIAL_SECURITY_NUMBER",
    "CREDIT_CARD_NUMBER",
)
_MAX_DLP_COUNT_BITS: int = 332  # ~100 decimal digits
_MAX_DLP_COUNT_STR_LEN: int = 32
_ALLOWED_DLP_RESULT_CODES: frozenset[str] = frozenset(
    {"", "SUCCESS", "TRANSFORMATION_RESULT_CODE_UNSPECIFIED"}
)
_ALLOWED_FILTER_EXEC_STATES: frozenset[str] = frozenset(
    {"EXECUTION_SUCCESS", "FILTER_EXECUTION_STATE_UNSPECIFIED", "SUCCESS"}
)

ArmorVerdict = Literal["MATCH_NOT_FOUND", "MATCH_FOUND", "UNAVAILABLE"]


class DlpScreeningError(RuntimeError):
    """Raised when Cloud DLP v2 returns an empty, malformed, or error transformation response."""


class _RequestPayload(dict[str, Any]):
    """Dict payload supporting both mapping-key and protobuf-style attribute access."""

    def __getattr__(self, name: str) -> Any:
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc


@dataclass(frozen=True, slots=True)
class SafetyVerdict:
    """Outcome of mandatory Cloud DLP v2 -> Regional Model Armor screening."""

    allowed: bool
    stage: Literal["allow", "dlp_deidentify", "model_armor_block", "error"]
    dlp_findings_count: int
    redacted_text: str
    model_armor_verdict: ArmorVerdict
    sanitized_payload: Any
    audit_trace: list[dict[str, Any]]


def _safe_str(value: Any) -> str:
    if isinstance(value, int) and not isinstance(value, bool):
        return safe_int_repr(value)
    try:
        return str(value)
    except ValueError:
        return f"<unstringifiable:{type(value).__name__}>"


def _normalize_for_json(
    value: Any,
    *,
    _depth: int = 0,
    _seen: frozenset[int] = frozenset(),
) -> Any:
    if _depth > 32:
        return _safe_str(value)
    if value is None or isinstance(value, (str, bool, float)):
        return value
    if isinstance(value, int):
        return safe_int_repr(value) if value.bit_length() > 350 else value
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
                    return _safe_str(value)
            return _normalize_for_json(dumped, _depth=_depth + 1, _seen=next_seen)
        if is_dataclass(value):
            try:
                return _normalize_for_json(asdict(value), _depth=_depth + 1, _seen=next_seen)
            except Exception:
                return _safe_str(value)
        if hasattr(value, "to_dict") and callable(value.to_dict):
            try:
                return _normalize_for_json(value.to_dict(), _depth=_depth + 1, _seen=next_seen)
            except Exception:
                return _safe_str(value)
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        for idx, (key, val) in enumerate(value.items()):
            str_key = _safe_str(key)
            target = str_key
            if target in out:
                target = f"{str_key}#{type(key).__name__}_{idx}"
                while target in out:
                    target = f"{target}_"
            out[target] = _normalize_for_json(val, _depth=_depth + 1, _seen=next_seen)
        return out
    if isinstance(value, (list, tuple)):
        return [_normalize_for_json(item, _depth=_depth + 1, _seen=next_seen) for item in value]
    if isinstance(value, (set, frozenset)):
        items = [_normalize_for_json(item, _depth=_depth + 1, _seen=next_seen) for item in value]
        return sorted(items, key=_safe_str)
    return _safe_str(value)


def serialize_for_screening(payload: Any) -> str:
    """Serialize dict, list, Pydantic model, dataclass, or scalar payloads safely to text."""
    if payload is None:
        return ""
    if isinstance(payload, str):
        return payload
    if isinstance(payload, type):
        return _safe_str(payload)
    normalized = _normalize_for_json(payload)
    if isinstance(normalized, str):
        return normalized
    try:
        return json.dumps(normalized, sort_keys=True, ensure_ascii=False, default=_safe_str)
    except Exception:
        return _safe_str(normalized)


def _client_options(
    *,
    api_endpoint: str | None = None,
    quota_project_id: str | None = None,
) -> Any:
    from google.api_core.client_options import ClientOptions

    kwargs: dict[str, Any] = {}
    if api_endpoint:
        kwargs["api_endpoint"] = api_endpoint
    if quota_project_id:
        kwargs["quota_project_id"] = quota_project_id
    return ClientOptions(**kwargs)


def get_dlp_client(cfg: LakehouseConfig | None = None) -> Any:
    """Return a Cloud DLP v2 GAPIC client with optional caller `quota_project_id`."""
    from google.cloud import dlp_v2

    quota_proj = cfg.project_id if (cfg is not None and cfg.is_valid_project) else None
    return dlp_v2.DlpServiceClient(client_options=_client_options(quota_project_id=quota_proj))


def get_model_armor_client(
    region: str = DEFAULT_RESOURCE_REGION,
    *,
    cfg: LakehouseConfig | None = None,
    api_endpoint: str | None = None,
) -> Any:
    """Return a Regional Model Armor client bound to `modelarmor.{region}.rep.googleapis.com`."""
    from google.cloud import modelarmor_v1

    clean_region = (region or "").strip().lower()
    if not clean_region or clean_region == "global":
        clean_region = cfg.region if cfg is not None else DEFAULT_RESOURCE_REGION
    endpoint = api_endpoint or MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=clean_region)
    quota_proj = cfg.project_id if (cfg is not None and cfg.is_valid_project) else None
    return modelarmor_v1.ModelArmorClient(
        client_options=_client_options(api_endpoint=endpoint, quota_project_id=quota_proj)
    )


def _validate_dlp_result_code(code: Any) -> None:
    if code is None:
        return
    if isinstance(code, bool):
        raise DlpScreeningError("Cloud DLP transformation summary reported invalid boolean code.")
    code_name = getattr(code, "name", None)
    if isinstance(code_name, str):
        if code_name.strip().upper() not in _ALLOWED_DLP_RESULT_CODES:
            raise DlpScreeningError(f"Cloud DLP transformation failed with code {code_name!r}.")
        return
    if isinstance(code, int):
        if code not in (0, 1):
            raise DlpScreeningError(f"Cloud DLP transformation failed with code {code}.")
        return
    if isinstance(code, str):
        if code.strip().upper() not in _ALLOWED_DLP_RESULT_CODES:
            raise DlpScreeningError(f"Cloud DLP transformation failed with code {code!r}.")
        return
    raise DlpScreeningError(f"Cloud DLP transformation reported unknown code type {type(code).__name__}.")


def _parse_dlp_count(raw_count: Any) -> int:
    if raw_count is None:
        return 0
    if isinstance(raw_count, bool):
        raise DlpScreeningError("Cloud DLP summary count cannot be a boolean.")
    if isinstance(raw_count, int):
        if raw_count < 0 or raw_count.bit_length() > _MAX_DLP_COUNT_BITS:
            raise DlpScreeningError("Cloud DLP summary count is negative or exceeds safe bounds.")
        return raw_count
    if isinstance(raw_count, str):
        cleaned = raw_count.strip()
        if (
            not cleaned
            or len(cleaned) > _MAX_DLP_COUNT_STR_LEN
            or not cleaned.isascii()
            or not cleaned.isdigit()
        ):
            raise DlpScreeningError("Cloud DLP summary count string is invalid or oversized.")
        return int(cleaned)
    raise DlpScreeningError(f"Cloud DLP summary count has invalid type {type(raw_count).__name__}.")


def _count_dlp_findings(resp: Any) -> int:
    """Sum Cloud DLP v2 findings while failing closed on error codes or invalid counts."""
    overview = resp.get("overview") if isinstance(resp, Mapping) else getattr(resp, "overview", None)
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
            code = (
                result.get("code")
                if isinstance(result, Mapping)
                else getattr(result, "code", None)
            )
            _validate_dlp_result_code(code)
            raw_cnt = (
                result.get("count", 0)
                if isinstance(result, Mapping)
                else getattr(result, "count", 0)
            )
            total += _parse_dlp_count(raw_cnt)
    return total


def _extract_dlp_text(resp: Any) -> str:
    """Extract redacted text strictly from a populated Cloud DLP v2 response (never fails open)."""
    if resp is None:
        raise DlpScreeningError("Cloud DLP returned an empty (None) response.")
    pb = getattr(resp, "_pb", None)
    if pb is not None and hasattr(pb, "HasField") and not pb.HasField("item"):
        raise DlpScreeningError("Cloud DLP response omitted required `item` payload.")
    item = resp.get("item") if isinstance(resp, Mapping) else getattr(resp, "item", None)
    if item is None:
        raise DlpScreeningError("Cloud DLP response omitted `item`.")
    item_pb = getattr(item, "_pb", None)
    if item_pb is not None and hasattr(item_pb, "WhichOneof"):
        oneof = item_pb.WhichOneof("data_item")
        if oneof is not None and oneof != "value":
            raise DlpScreeningError(f"Cloud DLP returned unsupported item kind {oneof!r}.")
        if oneof is None:
            raise DlpScreeningError("Cloud DLP response `item` omitted `value`.")
    val = item.get("value") if isinstance(item, Mapping) else getattr(item, "value", None)
    if not isinstance(val, str):
        raise DlpScreeningError("Cloud DLP response `item.value` is missing or non-string.")
    return val


def deidentify_with_dlp(
    text: str,
    cfg: LakehouseConfig,
    *,
    dlp_client: Any | None = None,
) -> tuple[str, int]:
    """De-identify PII via Cloud DLP v2 and return `(redacted_text, findings_count)`.

    Raises `DlpScreeningError` if Cloud DLP returns an empty, malformed, error-coded,
    or invalid-count response so raw PII is never forwarded downstream.
    """
    if not text:
        return "", 0

    client = dlp_client if dlp_client is not None else get_dlp_client(cfg)
    parent = f"projects/{cfg.project_id}/locations/{cfg.region}"
    inspect_cfg = {"info_types": [{"name": it} for it in DEFAULT_DLP_INFO_TYPES]}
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
            inline_req = _RequestPayload(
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
            resp = client.deidentify_content(request=inline_req)
        else:
            raise

    redacted = _extract_dlp_text(resp)
    count = _count_dlp_findings(resp)
    if redacted == "" and count == 0:
        raise DlpScreeningError(
            "Cloud DLP returned empty text with zero transformation findings for non-empty input."
        )
    return redacted, count


def _is_failed_invocation(san_res: Any) -> bool:
    """Reject Model Armor `invocation_result` values other than None, 0, 1, SUCCESS, UNSPECIFIED."""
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
        return inv not in (0, 1)
    elif isinstance(inv, str):
        norm = inv.strip().upper()
    else:
        return True
    return norm not in {"SUCCESS", "INVOCATION_RESULT_UNSPECIFIED"}


def _is_failed_execution_state(exec_state: Any) -> bool:
    if exec_state is None:
        return False
    if isinstance(exec_state, bool):
        return True
    name = getattr(exec_state, "name", None)
    if isinstance(name, str):
        return name.strip().upper() not in _ALLOWED_FILTER_EXEC_STATES
    if isinstance(exec_state, int):
        return exec_state not in (0, 1)
    if isinstance(exec_state, str):
        return exec_state.strip().upper() not in _ALLOWED_FILTER_EXEC_STATES
    return True


def _parse_match_state(state: Any) -> ArmorVerdict:
    if state is None or isinstance(state, bool):
        return "UNAVAILABLE"
    state_name = getattr(state, "name", None)
    if isinstance(state_name, str):
        norm = state_name.strip().upper()
    elif isinstance(state, int):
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
    return "UNAVAILABLE"


def _scan_nested_filter_results(root: Any) -> tuple[bool, bool]:
    """Recursively inspect `filter_results`; return `(saw_match_found, saw_unavailable)`."""
    saw_match = False
    saw_unavailable = False
    seen: set[int] = set()
    stack: list[tuple[Any, int]] = [(root, 0)]

    while stack:
        node, depth = stack.pop()
        if node is None or isinstance(node, (str, bytes, int, float, bool)):
            continue
        if depth > 16:
            saw_unavailable = True
            continue
        node_id = id(node)
        if node_id in seen:
            continue
        seen.add(node_id)

        if isinstance(node, Mapping):
            if "invocation_result" in node and _is_failed_invocation(node):
                saw_unavailable = True
            if "execution_state" in node and _is_failed_execution_state(node.get("execution_state")):
                saw_unavailable = True
            for mkey in ("match_state", "filter_match_state"):
                if mkey in node and node[mkey] is not None:
                    parsed = _parse_match_state(node[mkey])
                    if parsed == "MATCH_FOUND":
                        saw_match = True
                    elif parsed == "UNAVAILABLE":
                        saw_unavailable = True
            for child in node.values():
                stack.append((child, depth + 1))
            continue

        if isinstance(node, (list, tuple)):
            for child in node:
                stack.append((child, depth + 1))
            continue

        # Support both proto-plus messages (`_pb.ListFields()`) and plain objects (`__dict__`)
        pb = getattr(node, "_pb", None)
        if pb is not None and hasattr(pb, "ListFields"):
            for field_desc, _raw in pb.ListFields():
                fname = field_desc.name
                fval = getattr(node, fname, None)
                if fname == "invocation_result" and _is_failed_invocation(node):
                    saw_unavailable = True
                elif fname == "execution_state" and _is_failed_execution_state(fval):
                    saw_unavailable = True
                elif fname in {"match_state", "filter_match_state"}:
                    parsed = _parse_match_state(fval)
                    if parsed == "MATCH_FOUND":
                        saw_match = True
                    elif parsed == "UNAVAILABLE":
                        saw_unavailable = True
                else:
                    stack.append((fval, depth + 1))
            continue

        attrs = getattr(node, "__dict__", None)
        if isinstance(attrs, dict):
            if "invocation_result" in attrs and _is_failed_invocation(node):
                saw_unavailable = True
            if "execution_state" in attrs and _is_failed_execution_state(attrs["execution_state"]):
                saw_unavailable = True
            for mkey in ("match_state", "filter_match_state"):
                if mkey in attrs and attrs[mkey] is not None:
                    parsed = _parse_match_state(attrs[mkey])
                    if parsed == "MATCH_FOUND":
                        saw_match = True
                    elif parsed == "UNAVAILABLE":
                        saw_unavailable = True
            for val in attrs.values():
                stack.append((val, depth + 1))

    return saw_match, saw_unavailable


def _normalize_armor_verdict(resp: Any) -> ArmorVerdict:
    san_res = (
        resp.get("sanitization_result")
        if isinstance(resp, Mapping)
        else getattr(resp, "sanitization_result", None)
    )
    if san_res is None or _is_failed_invocation(san_res):
        return "UNAVAILABLE"

    state = (
        san_res.get("filter_match_state")
        if isinstance(san_res, Mapping)
        else getattr(san_res, "filter_match_state", None)
    )
    top_verdict = _parse_match_state(state)

    filter_results = (
        san_res.get("filter_results")
        if isinstance(san_res, Mapping)
        else getattr(san_res, "filter_results", None)
    )
    if filter_results:
        saw_match, saw_unavailable = _scan_nested_filter_results(filter_results)
        if saw_match:
            return "MATCH_FOUND"
        if saw_unavailable:
            return "UNAVAILABLE"

    return top_verdict


def _screen_with_model_armor_meta(
    text: str,
    cfg: LakehouseConfig,
    *,
    armor_client: Any | None = None,
    direction: Literal["prompt", "response"] = "prompt",
) -> tuple[ArmorVerdict, dict[str, Any]]:
    norm_dir = direction.strip().lower()
    if norm_dir not in {"prompt", "response"}:
        raise ValueError(f"`direction` must be 'prompt' or 'response', got {direction!r}.")

    endpoint = MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=cfg.region)
    client = (
        armor_client
        if armor_client is not None
        else get_model_armor_client(cfg.region, cfg=cfg, api_endpoint=endpoint)
    )

    from google.api_core.exceptions import InvalidArgument, NotFound

    try:
        if norm_dir == "prompt":
            req = _RequestPayload(
                name=cfg.model_armor_template_name,
                user_prompt_data=_RequestPayload(text=text),
            )
            resp = client.sanitize_user_prompt(request=req)
        else:
            req = _RequestPayload(
                name=cfg.model_armor_template_name,
                model_response_data=_RequestPayload(text=text),
            )
            resp = client.sanitize_model_response(request=req)
    except (NotFound, InvalidArgument) as exc:
        reason = sanitize_text(str(exc), project_id=cfg.project_id, mode="mask")[:200]
        return (
            "UNAVAILABLE",
            {
                "endpoint": endpoint,
                "direction": norm_dir,
                "template_id": cfg.model_armor_template_id,
                "error_type": type(exc).__name__,
                "reason": reason,
            },
        )

    verdict = _normalize_armor_verdict(resp)
    return (
        verdict,
        {
            "endpoint": endpoint,
            "direction": norm_dir,
            "template_id": cfg.model_armor_template_id,
            "verdict": verdict,
        },
    )


def screen_with_model_armor(
    text: str,
    cfg: LakehouseConfig,
    *,
    armor_client: Any | None = None,
    direction: Literal["prompt", "response"] = "prompt",
) -> ArmorVerdict:
    """Screen text with Regional Model Armor without modifying project floor settings."""
    verdict, _ = _screen_with_model_armor_meta(
        text,
        cfg,
        armor_client=armor_client,
        direction=direction,
    )
    return verdict


def _reconstruct_payload(original: Any, redacted_text: str) -> Any:
    if isinstance(original, str) or original is None:
        return redacted_text
    try:
        return json.loads(redacted_text)
    except ValueError:
        return redacted_text


def screen_text_dlp_then_model_armor(
    payload: Any,
    cfg: LakehouseConfig,
    *,
    dlp_client: Any | None = None,
    armor_client: Any | None = None,
    direction: Literal["prompt", "response"] = "prompt",
) -> SafetyVerdict:
    """Enforce Cloud DLP v2 de-identification strictly BEFORE Regional Model Armor."""
    serialized = serialize_for_screening(payload)
    audit_trace: list[dict[str, Any]] = []

    from google.api_core.exceptions import InvalidArgument, NotFound

    # Stage 1 (Strictly First): Cloud DLP v2 de-identification (fail closed before Model Armor)
    try:
        redacted_text, dlp_count = deidentify_with_dlp(serialized, cfg, dlp_client=dlp_client)
    except (NotFound, InvalidArgument, DlpScreeningError) as exc:
        reason = sanitize_text(str(exc), project_id=cfg.project_id, mode="mask")[:200]
        audit_trace.append(
            {
                "order": 1,
                "stage": "dlp_deidentify",
                "region": cfg.region,
                "template_id": cfg.dlp_template_id,
                "findings_count": 0,
                "error_type": type(exc).__name__,
                "reason": reason,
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
            "region": cfg.region,
            "template_id": cfg.dlp_template_id,
            "findings_count": dlp_count,
        }
    )

    # Stage 2 (Strictly Second): Regional Model Armor on DLP-redacted text only
    ma_verdict, ma_meta = _screen_with_model_armor_meta(
        redacted_text,
        cfg,
        armor_client=armor_client,
        direction=direction,
    )
    audit_trace.append({"order": 2, "stage": "model_armor", **ma_meta})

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

    if ma_verdict == "UNAVAILABLE":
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
    return SafetyVerdict(
        allowed=True,
        stage=final_stage,
        dlp_findings_count=dlp_count,
        redacted_text=redacted_text,
        model_armor_verdict=ma_verdict,
        sanitized_payload=_reconstruct_payload(payload, redacted_text),
        audit_trace=audit_trace,
    )


__all__ = [
    "DEFAULT_DLP_INFO_TYPES",
    "MODEL_ARMOR_REP_ENDPOINT_TEMPLATE",
    "ArmorVerdict",
    "DlpScreeningError",
    "SafetyVerdict",
    "deidentify_with_dlp",
    "get_dlp_client",
    "get_model_armor_client",
    "screen_text_dlp_then_model_armor",
    "screen_with_model_armor",
    "serialize_for_screening",
]
