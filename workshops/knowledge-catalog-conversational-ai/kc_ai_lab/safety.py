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
"""Three-layer defense-in-depth safety gate: Metadata (0 B) -> Cloud DLP v2 -> Model Armor REP."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, is_dataclass
from typing import Any, Literal

from kc_ai_lab.config import KcAiConfig
from kc_ai_lab.sanitizer import sanitize_text

MODEL_ARMOR_REP_ENDPOINT_TEMPLATE: str = "modelarmor.{region}.rep.googleapis.com"
DEFAULT_DLP_INFO_TYPES: tuple[str, ...] = (
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "US_SOCIAL_SECURITY_NUMBER",
    "CREDIT_CARD_NUMBER",
)
BLOCKED_SENSITIVITY_LEVELS: frozenset[str] = frozenset(
    {"RESTRICTED_PII", "RESTRICTED", "PII_HIGH", "SECRET", "PHI"}
)
BLOCKED_TIERS: frozenset[str] = frozenset({"BRONZE_ADHOC", "RAW_TEMP", "UNCERTIFIED", "DEPRECATED"})


class _RequestPayload(dict[str, Any]):
    """Dict payload also supporting protobuf-style attribute access for SDK clients and spies."""

    def __getattr__(self, name: str) -> Any:
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc


@dataclass(frozen=True, slots=True)
class SafetyVerdict:
    """Result of Layer 1 Metadata Gate or Layer 2->3 Cloud DLP v2 -> Model Armor screening."""

    allowed: bool
    stage: Literal[
        "allow",
        "metadata_block",
        "dlp_deidentify",
        "model_armor_block",
        "error",
    ]
    dlp_findings_count: int
    redacted_text: str
    model_armor_verdict: Literal[
        "MATCH_NOT_FOUND",
        "NO_MATCH_FOUND",
        "MATCH_FOUND",
        "SKIPPED",
        "UNAVAILABLE",
    ]
    sanitized_payload: Any
    audit_trace: list[dict[str, Any]]
    reason: str = ""
    bytes_billed: int = 0


def check_metadata_gate(
    *,
    table: str,
    sensitivity: str,
    tier: str,
    is_certified: bool,
    dq_passed: bool,
) -> SafetyVerdict:
    """Layer 1 pre-execution gate blocking PII, uncertified, failing-DQ, and INFORMATION_SCHEMA at 0 B."""
    clean_table = (table or "").strip()
    clean_sens = (sensitivity or "").strip().upper()
    clean_tier = (tier or "").strip().upper()

    reasons: list[str] = []
    if not clean_table:
        reasons.append("Missing target table FQN.")
    if "information_schema" in clean_table.lower():
        reasons.append(f"INFORMATION_SCHEMA probe blocked for {clean_table!r}.")
    if clean_sens in BLOCKED_SENSITIVITY_LEVELS:
        reasons.append(f"Sensitivity {clean_sens!r} is restricted from conversational queries.")
    if clean_tier in BLOCKED_TIERS or not is_certified:
        reasons.append(
            f"Table {clean_table!r} is not certified for AI access "
            f"(tier={clean_tier or 'UNKNOWN'}, is_certified={is_certified})."
        )
    if not dq_passed:
        reasons.append(f"Auto Data Quality scorecard failed for {clean_table!r}.")

    allowed = not reasons
    reason_str = "; ".join(reasons) if reasons else "Metadata gate passed."
    trace = [
        {
            "layer": "metadata_gate",
            "table": clean_table,
            "sensitivity": clean_sens,
            "tier": clean_tier,
            "is_certified": bool(is_certified),
            "dq_passed": bool(dq_passed),
            "allowed": allowed,
            "bytes_billed": 0,
        }
    ]
    return SafetyVerdict(
        allowed=allowed,
        stage="allow" if allowed else "metadata_block",
        dlp_findings_count=0,
        redacted_text="",
        model_armor_verdict="SKIPPED",
        sanitized_payload={"table": clean_table},
        audit_trace=trace,
        reason=reason_str,
        bytes_billed=0,
    )


def _normalize_for_json(
    value: Any,
    *,
    _depth: int = 0,
    _seen: frozenset[int] = frozenset(),
) -> Any:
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
                dumped = value.model_dump()
            return _normalize_for_json(dumped, _depth=_depth + 1, _seen=next_seen)
        if is_dataclass(value):
            return _normalize_for_json(asdict(value), _depth=_depth + 1, _seen=next_seen)
        if hasattr(value, "to_dict") and callable(value.to_dict):
            return _normalize_for_json(value.to_dict(), _depth=_depth + 1, _seen=next_seen)
    if isinstance(value, Mapping):
        return {
            str(k): _normalize_for_json(v, _depth=_depth + 1, _seen=next_seen)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_normalize_for_json(item, _depth=_depth + 1, _seen=next_seen) for item in value]
    if isinstance(value, (set, frozenset)):
        items = [_normalize_for_json(item, _depth=_depth + 1, _seen=next_seen) for item in value]
        return sorted(items, key=str)
    return str(value)


def serialize_for_screening(payload: Any) -> str:
    """Deterministically serialize dicts, lists, Pydantic models, dataclasses, or scalars to text."""
    if payload is None:
        return ""
    if isinstance(payload, str):
        return payload
    if isinstance(payload, type):
        return str(payload)
    normalized = _normalize_for_json(payload)
    if isinstance(normalized, str):
        return normalized
    return json.dumps(normalized, sort_keys=True, ensure_ascii=False, default=str)


def _build_client_options(cfg: KcAiConfig, *, api_endpoint: str | None = None) -> Any:
    from google.api_core.client_options import ClientOptions

    kwargs: dict[str, Any] = {}
    if api_endpoint:
        kwargs["api_endpoint"] = api_endpoint
    if cfg.is_valid_project:
        kwargs["quota_project_id"] = cfg.project_id
    return ClientOptions(**kwargs)


def get_dlp_client(cfg: KcAiConfig) -> Any:
    """Return a Cloud DLP v2 client with quota project aligned to `cfg.project_id`."""
    from google.cloud import dlp_v2

    return dlp_v2.DlpServiceClient(client_options=_build_client_options(cfg))


def get_model_armor_client(cfg: KcAiConfig, *, api_endpoint: str | None = None) -> Any:
    """Return a regional Model Armor client targeting `modelarmor.{region}.rep.googleapis.com`."""
    from google.cloud import modelarmor_v1

    endpoint = api_endpoint or MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=cfg.resource_region)
    return modelarmor_v1.ModelArmorClient(
        client_options=_build_client_options(cfg, api_endpoint=endpoint)
    )


def _count_dlp_findings(resp: Any) -> int:
    """Sum Cloud DLP v2 transformations strictly from `overview.transformation_summaries`."""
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
    cfg: KcAiConfig,
    *,
    dlp_client: Any | None = None,
) -> tuple[str, int]:
    """De-identify PII via Cloud DLP v2 template (falling back to inline config on 404)."""
    if not text:
        return "", 0
    client = dlp_client if dlp_client is not None else get_dlp_client(cfg)
    parent = f"projects/{cfg.project_id}/locations/{cfg.resource_region}"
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
    return _extract_dlp_redacted_text(resp, fallback=text), _count_dlp_findings(resp)


def _parse_model_armor_match_state(resp: Any) -> tuple[str, bool]:
    san_res = (
        resp.get("sanitization_result")
        if isinstance(resp, Mapping)
        else getattr(resp, "sanitization_result", None)
    )
    if san_res is None:
        return "UNAVAILABLE", False

    inv_result = (
        san_res.get("invocation_result")
        if isinstance(san_res, Mapping)
        else getattr(san_res, "invocation_result", None)
    )
    inv_name = getattr(inv_result, "name", str(inv_result or "")).upper()
    if any(bad in inv_name for bad in ("FAILURE", "PARTIAL")):
        return "UNAVAILABLE", False

    state = (
        san_res.get("filter_match_state")
        if isinstance(san_res, Mapping)
        else getattr(san_res, "filter_match_state", None)
    )
    state_name = getattr(state, "name", str(state or "")).upper()
    if state_name == "MATCH_FOUND" or state == 2:
        return "MATCH_FOUND", False
    if state_name in {"NO_MATCH_FOUND", "MATCH_NOT_FOUND"} or state == 1:
        return "NO_MATCH_FOUND", True
    return "UNAVAILABLE", False


def screen_text_dlp_then_model_armor(
    payload: Any,
    cfg: KcAiConfig,
    *,
    direction: Literal["prompt", "response"] = "prompt",
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> SafetyVerdict:
    """Screen text strictly in order: Layer 2 Cloud DLP v2 BEFORE Layer 3 Regional Model Armor REP.

    Regional Model Armor templates are referenced by name only; global floor settings are never altered.
    """
    if direction not in {"prompt", "response"}:
        raise ValueError(f"`direction` must be 'prompt' or 'response', got {direction!r}.")

    raw_text = serialize_for_screening(payload)
    audit_trace: list[dict[str, Any]] = []

    try:
        redacted_text, findings_count = deidentify_with_dlp(raw_text, cfg, dlp_client=dlp_client)
        audit_trace.append(
            {
                "layer": "dlp_v2",
                "direction": direction,
                "findings_count": findings_count,
                "template": cfg.dlp_template_id,
            }
        )
    except Exception as exc:
        safe_err = sanitize_text(str(exc), project_id=cfg.project_id)
        audit_trace.append({"layer": "dlp_v2", "error": safe_err})
        return SafetyVerdict(
            allowed=False,
            stage="error",
            dlp_findings_count=0,
            redacted_text="",
            model_armor_verdict="SKIPPED",
            sanitized_payload=None,
            audit_trace=audit_trace,
            reason=f"Cloud DLP v2 screening failed (fail-closed): {safe_err}",
        )

    try:
        armor = ma_client if ma_client is not None else get_model_armor_client(cfg)
        if direction == "prompt":
            ma_req = _RequestPayload(
                name=cfg.model_armor_template_name,
                user_prompt_data=_RequestPayload(text=redacted_text),
            )
            ma_resp = armor.sanitize_user_prompt(request=ma_req)
        else:
            ma_req = _RequestPayload(
                name=cfg.model_armor_template_name,
                model_response_data=_RequestPayload(text=redacted_text),
            )
            ma_resp = armor.sanitize_model_response(request=ma_req)
        verdict_label, allowed = _parse_model_armor_match_state(ma_resp)
        audit_trace.append(
            {
                "layer": "model_armor_rep",
                "direction": direction,
                "region": cfg.resource_region,
                "template": cfg.model_armor_template_id,
                "verdict": verdict_label,
            }
        )
    except Exception as exc:
        safe_err = sanitize_text(str(exc), project_id=cfg.project_id)
        audit_trace.append({"layer": "model_armor_rep", "error": safe_err})
        return SafetyVerdict(
            allowed=False,
            stage="error",
            dlp_findings_count=findings_count,
            redacted_text=redacted_text,
            model_armor_verdict="UNAVAILABLE",
            sanitized_payload=None,
            audit_trace=audit_trace,
            reason=f"Regional Model Armor screening failed (fail-closed): {safe_err}",
        )

    if not allowed:
        stage: Literal["allow", "metadata_block", "dlp_deidentify", "model_armor_block", "error"] = (
            "model_armor_block" if verdict_label == "MATCH_FOUND" else "error"
        )
        return SafetyVerdict(
            allowed=False,
            stage=stage,
            dlp_findings_count=findings_count,
            redacted_text=redacted_text,
            model_armor_verdict=verdict_label,  # type: ignore[arg-type]
            sanitized_payload=None,
            audit_trace=audit_trace,
            reason=f"Blocked by Regional Model Armor ({verdict_label}).",
        )

    return SafetyVerdict(
        allowed=True,
        stage="dlp_deidentify" if findings_count > 0 else "allow",
        dlp_findings_count=findings_count,
        redacted_text=redacted_text,
        model_armor_verdict="NO_MATCH_FOUND",
        sanitized_payload=redacted_text,
        audit_trace=audit_trace,
        reason="Passed Cloud DLP v2 and Regional Model Armor screening.",
    )
