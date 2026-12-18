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
"""Fail-closed 3-layer defense-in-depth safety gate: Trust Gate (0 B) -> Cloud DLP v2 -> Model Armor REP."""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping
from dataclasses import dataclass, fields, is_dataclass
from typing import Any, Literal

from okf_lab.attestation import (
    SqlGuardError,
    canonicalize_googlesql,
    check_fqn_allowed,
    extract_sql_table_fqns,
)
from okf_lab.config import OkfConfig
from okf_lab.sanitizer import sanitize_text

MODEL_ARMOR_REP_ENDPOINT_TEMPLATE: str = "modelarmor.{region}.rep.googleapis.com"
DEFAULT_DLP_INFO_TYPES: tuple[str, ...] = (
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "US_SOCIAL_SECURITY_NUMBER",
    "CREDIT_CARD_NUMBER",
)
SPOTLIGHT_OPEN: str = "<<<OKF_UNTRUSTED_CONTENT>>>"
SPOTLIGHT_CLOSE: str = "<<<END_OKF_UNTRUSTED_CONTENT>>>"

_ALLOWED_CONCEPT_STATUSES: frozenset[str] = frozenset({"stable", "draft"})
_ALLOWED_TRUST_TIERS: frozenset[str] = frozenset({"human-reviewed", "machine-confirmed"})


class _RequestPayload(dict[str, Any]):
    """Dictionary payload also supporting attribute access for SDK clients and test spies."""

    def __getattr__(self, name: str) -> Any:
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc


@dataclass(frozen=True, slots=True)
class SafetyVerdict:
    """Result of Layer 1 Trust/SQL Gate or Layer 2->3 Cloud DLP v2 -> Model Armor REP screening."""

    allowed: bool
    stage: Literal[
        "allow",
        "trust_gate_block",
        "dlp_deidentify",
        "model_armor_block",
        "error",
    ]
    dlp_findings_count: int
    redacted_text: str
    model_armor_verdict: Literal[
        "NO_MATCH_FOUND",
        "MATCH_FOUND",
        "SKIPPED",
        "UNAVAILABLE",
    ]
    sanitized_payload: Any
    audit_trace: list[dict[str, Any]]
    reason: str = ""
    bytes_billed: int = 0


def spotlight_untrusted_text(text: str, *, source_label: str = "external_okf") -> str:
    """Wrap untrusted OKF/web content in spotlighting delimiters after neutralizing embedded tags."""
    safe_inner = str(text)
    safe_inner = safe_inner.replace(SPOTLIGHT_OPEN, "[NEUTRALIZED_OKF_OPEN]")
    safe_inner = safe_inner.replace(SPOTLIGHT_CLOSE, "[NEUTRALIZED_OKF_CLOSE]")
    clean_label = str(source_label or "external_okf").replace("\n", " ").strip()
    return f"{SPOTLIGHT_OPEN}\n[source={clean_label}]\n{safe_inner}\n{SPOTLIGHT_CLOSE}"


def check_trust_gate(
    *,
    concept_status: str = "stable",
    trust_tier: str = "human-reviewed",
    require_attested: bool = False,
    attested_ok: bool | None = None,
    sql: str | None = None,
    allowed_projects: Collection[str] | None = None,
    allow_unverified: bool = False,
) -> SafetyVerdict:
    """Layer 1 (0 B billed) fail-closed trust, lifecycle, attestation, and SQL/FQN gate."""
    norm_status = str(concept_status or "").strip().lower()
    norm_tier = str(trust_tier or "").strip().lower()
    reasons: list[str] = []

    if norm_status not in _ALLOWED_CONCEPT_STATUSES:
        reasons.append(
            f"Concept status {concept_status!r} is blocked (only stable/draft concepts are permitted)."
        )

    permitted_tiers = (
        _ALLOWED_TRUST_TIERS | {"unverified"} if allow_unverified else _ALLOWED_TRUST_TIERS
    )
    if norm_tier not in permitted_tiers:
        reasons.append(
            f"Trust tier {trust_tier!r} is blocked (allow_unverified={allow_unverified})."
        )

    if require_attested and attested_ok is not True:
        reasons.append(
            f"Attestation is required but not verified (attested_ok={attested_ok!r})."
        )

    extracted_fqns: list[str] = []
    if sql is not None and str(sql).strip():
        try:
            canonicalize_googlesql(sql)
            extracted_fqns = extract_sql_table_fqns(sql)
            effective_projects = () if allowed_projects is None else allowed_projects
            for fqn in extracted_fqns:
                check_fqn_allowed(fqn, effective_projects)
        except (SqlGuardError, ValueError) as exc:
            reasons.append(f"SQL trust gate rejected query: {exc}")

    allowed = not reasons
    trace = [
        {
            "layer": "trust_gate",
            "concept_status": norm_status,
            "trust_tier": norm_tier,
            "require_attested": bool(require_attested),
            "attested_ok": attested_ok,
            "extracted_fqns": extracted_fqns,
            "allowed": allowed,
            "bytes_billed": 0,
        }
    ]
    return SafetyVerdict(
        allowed=allowed,
        stage="allow" if allowed else "trust_gate_block",
        dlp_findings_count=0,
        redacted_text="",
        model_armor_verdict="SKIPPED",
        sanitized_payload={"concept_status": norm_status, "trust_tier": norm_tier},
        audit_trace=trace,
        reason="; ".join(reasons) if reasons else "Layer 1 trust gate passed.",
        bytes_billed=0,
    )


def _normalize_for_json(
    value: Any,
    *,
    _depth: int = 0,
    _seen: frozenset[int] = frozenset(),
) -> Any:
    if _depth > 32:
        raise ValueError("Payload exceeds maximum screening serialization depth (32).")
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    obj_id = id(value)
    if obj_id in _seen:
        return "<cycle>"
    next_seen = _seen | {obj_id}
    if not isinstance(value, type):
        model_fields = getattr(type(value), "model_fields", None)
        if isinstance(model_fields, Mapping):
            out_model: dict[str, Any] = {}
            for field_name in model_fields:
                out_model[str(field_name)] = _normalize_for_json(
                    getattr(value, field_name, None),
                    _depth=_depth + 1,
                    _seen=next_seen,
                )
            extra = getattr(value, "__pydantic_extra__", None)
            if isinstance(extra, Mapping):
                for extra_k, extra_v in extra.items():
                    out_model[str(extra_k)] = _normalize_for_json(
                        extra_v,
                        _depth=_depth + 1,
                        _seen=next_seen,
                    )
            return out_model
        if is_dataclass(value):
            return {
                f.name: _normalize_for_json(
                    getattr(value, f.name),
                    _depth=_depth + 1,
                    _seen=next_seen,
                )
                for f in fields(value)
            }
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
    """Deterministically serialize dicts, lists, Pydantic v2 models, dataclasses, sets, and scalars."""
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


def _build_client_options(cfg: OkfConfig, *, api_endpoint: str | None = None) -> Any:
    from google.api_core.client_options import ClientOptions

    kwargs: dict[str, Any] = {}
    if api_endpoint:
        kwargs["api_endpoint"] = api_endpoint
    if cfg.is_valid_project:
        kwargs["quota_project_id"] = cfg.project_id
    return ClientOptions(**kwargs)


def _get_dlp_client(cfg: OkfConfig) -> Any:
    from google.cloud import dlp_v2

    return dlp_v2.DlpServiceClient(client_options=_build_client_options(cfg))


def _get_model_armor_client(cfg: OkfConfig, *, api_endpoint: str | None = None) -> Any:
    from google.cloud import modelarmor_v1

    endpoint = api_endpoint or MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=cfg.resource_region)
    return modelarmor_v1.ModelArmorClient(
        client_options=_build_client_options(cfg, api_endpoint=endpoint)
    )


def _count_dlp_findings(resp: Any) -> int:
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


def _extract_dlp_redacted_text(resp: Any) -> str:
    if resp is None:
        raise RuntimeError("Cloud DLP v2 returned an empty response.")
    if isinstance(resp, Mapping):
        item = resp.get("item")
    else:
        pb = getattr(resp, "_pb", None)
        if pb is not None and hasattr(pb, "HasField"):
            try:
                if not pb.HasField("item"):
                    raise RuntimeError("Cloud DLP v2 response is missing `item`.")
            except ValueError:
                pass
        item = getattr(resp, "item", None)
    if item is None:
        raise RuntimeError("Cloud DLP v2 response is missing `item`.")
    if isinstance(item, Mapping):
        if "value" not in item or item["value"] is None:
            raise RuntimeError("Cloud DLP v2 response `item` is missing `value`.")
        val = item["value"]
    else:
        val = getattr(item, "value", None)
        if val is None:
            raise RuntimeError("Cloud DLP v2 response `item` is missing `value`.")
    return str(val)


def deidentify_with_dlp(
    text: str,
    cfg: OkfConfig,
    *,
    dlp_client: Any | None = None,
) -> tuple[str, int]:
    """De-identify PII via Cloud DLP v2 regional template (falling back to inline config on 404)."""
    if not text:
        return "", 0
    client = dlp_client if dlp_client is not None else _get_dlp_client(cfg)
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
    return _extract_dlp_redacted_text(resp), _count_dlp_findings(resp)


def _is_explicit_invocation_success(inv_result: Any) -> bool:
    """Require explicit Model Armor InvocationResult.SUCCESS (`1` / `'SUCCESS'`); reject UNSPECIFIED/PARTIAL/FAILURE."""
    if inv_result is None or isinstance(inv_result, bool):
        return False
    enum_name = getattr(inv_result, "name", None)
    if isinstance(enum_name, str):
        return enum_name.upper() == "SUCCESS"
    if isinstance(inv_result, int):
        return inv_result == 1
    if isinstance(inv_result, str):
        return inv_result.strip().upper() == "SUCCESS"
    return False


def _parse_model_armor_match_state(
    resp: Any,
) -> tuple[Literal["NO_MATCH_FOUND", "MATCH_FOUND", "UNAVAILABLE"], bool]:
    if resp is None:
        return "UNAVAILABLE", False

    # Detect unset `sanitization_result` on both mappings and proto-plus messages.
    if isinstance(resp, Mapping):
        san_res = resp.get("sanitization_result")
    else:
        pb = getattr(resp, "_pb", None)
        if pb is not None and hasattr(pb, "HasField"):
            try:
                if not pb.HasField("sanitization_result"):
                    return "UNAVAILABLE", False
            except ValueError:
                pass
        san_res = getattr(resp, "sanitization_result", None)

    if san_res is None:
        return "UNAVAILABLE", False

    inv_result = (
        san_res.get("invocation_result")
        if isinstance(san_res, Mapping)
        else getattr(san_res, "invocation_result", None)
    )
    if not _is_explicit_invocation_success(inv_result):
        return "UNAVAILABLE", False

    state = (
        san_res.get("filter_match_state")
        if isinstance(san_res, Mapping)
        else getattr(san_res, "filter_match_state", None)
    )
    if isinstance(state, bool) or state is None:
        return "UNAVAILABLE", False
    state_name = getattr(state, "name", None)
    if isinstance(state_name, str):
        norm_state = state_name.upper()
    elif isinstance(state, str):
        norm_state = state.strip().upper()
    else:
        norm_state = ""

    if norm_state == "MATCH_FOUND" or (isinstance(state, int) and state == 2):
        return "MATCH_FOUND", False
    if norm_state in {"NO_MATCH_FOUND", "MATCH_NOT_FOUND"} or (isinstance(state, int) and state == 1):
        return "NO_MATCH_FOUND", True
    return "UNAVAILABLE", False


def screen_text_dlp_then_model_armor(
    payload: Any,
    cfg: OkfConfig,
    *,
    direction: Literal["prompt", "response"] = "prompt",
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> SafetyVerdict:
    """Screen payload strictly in causal order: Layer 2 Cloud DLP v2 BEFORE Layer 3 Model Armor REP."""
    if direction not in {"prompt", "response"}:
        raise ValueError(f"`direction` must be 'prompt' or 'response', got {direction!r}.")

    audit_trace: list[dict[str, Any]] = []

    try:
        raw_text = serialize_for_screening(payload)
    except Exception as exc:
        safe_err = sanitize_text(str(exc), project_id=cfg.project_id)
        audit_trace.append({"layer": "serialize", "error": safe_err})
        return SafetyVerdict(
            allowed=False,
            stage="error",
            dlp_findings_count=0,
            redacted_text="",
            model_armor_verdict="SKIPPED",
            sanitized_payload=None,
            audit_trace=audit_trace,
            reason=f"Payload serialization failed before screening (fail-closed): {safe_err}",
        )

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
        armor = ma_client if ma_client is not None else _get_model_armor_client(cfg)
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
        stage: Literal["allow", "trust_gate_block", "dlp_deidentify", "model_armor_block", "error"] = (
            "model_armor_block" if verdict_label == "MATCH_FOUND" else "error"
        )
        return SafetyVerdict(
            allowed=False,
            stage=stage,
            dlp_findings_count=findings_count,
            redacted_text=redacted_text,
            model_armor_verdict=verdict_label,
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
