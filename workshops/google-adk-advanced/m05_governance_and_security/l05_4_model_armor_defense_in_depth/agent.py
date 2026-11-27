# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l05_4: ADK 2.15 ModelArmorPlugin + 2-gap companion plugin (ByteDataItem & DLP-first).

Repository Blueprint Rule: Cloud DLP de-identifies tool output BEFORE Regional Model Armor
screens it so PII is masked into [INFO_TYPE] tokens instead of causing block-only tool refusals.
This ordering is a repository engineering standard, not an official Model Armor API requirement.
"""

from __future__ import annotations

import inspect
import json
import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins import BasePlugin
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
MA_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
DEFAULT_TEMPLATE = (
    f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', '').strip() or 'my-project-id'}"
    f"/locations/{MA_REGION}/templates/"
    f"{os.getenv('MODEL_ARMOR_TEMPLATE_ID', '').strip() or 'adk-thelook-armor-v1'}"
)
DLP_TYPES = ("EMAIL_ADDRESS", "PHONE_NUMBER", "US_SOCIAL_SECURITY_NUMBER", "CREDIT_CARD_NUMBER")
MIN_BYTES, MAX_BYTES = 69, 4 * 1024 * 1024


def lookup_order_notes(order_id: str) -> dict[str, Any]:
    """Return TheLook order summary containing synthetic customer PII for DLP-first testing."""
    return {
        "order_id": order_id,
        "status": "Shipped",
        "category": "Outerwear & Coats",
        "customer_email": "ops-lead@thelook-example.com",
        "tax_id": "123-45-6789",
    }


def _deidentify_with_dlp(raw_text: str, dlp_client: Any = None) -> tuple[str, int]:
    """De-identify PII via injected duck-typed client or live regional Cloud DLP client."""
    if dlp_client is not None and hasattr(dlp_client, "deidentify_text"):
        out = dlp_client.deidentify_text(raw_text)
        return str(out["text"]), int(out["findings_count"])
    from google.cloud import dlp_v2

    resp = (dlp_client or dlp_v2.DlpServiceClient()).deidentify_content(
        request={
            "parent": f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', '').strip() or 'my-project-id'}/locations/{MA_REGION}",
            "item": {"value": raw_text},
            "inspect_config": {"info_types": [{"name": t} for t in DLP_TYPES]},
            "deidentify_config": {
                "info_type_transformations": {
                    "transformations": [{"primitive_transformation": {"replace_with_info_type_config": {}}}]
                }
            },
        }
    )
    redacted = str(resp.item.value)
    return redacted, (
        sum(r.count for s in resp.overview.transformation_summaries for r in s.results)
        if resp.overview
        else int(redacted != raw_text)
    )


async def _screen_byte_item(client: Any, data: bytes, mime: str, template_name: str) -> bool:
    """Screen multimodal bytes via duck-typed test double or regional ModelArmor (Async)Client."""
    dtype = (
        "IMAGE"
        if mime.startswith("image/")
        else {"application/pdf": "PDF", "text/csv": "CSV"}.get(mime, "PLAINTEXT_UTF8")
    )
    if hasattr(client, "sanitize_byte_data"):
        return bool(client.sanitize_byte_data(data, byte_data_type=dtype).get("verdict") == "MATCH_FOUND")
    from google.cloud import modelarmor_v1

    call = client.sanitize_user_prompt(
        request=modelarmor_v1.SanitizeUserPromptRequest(
            name=template_name,
            user_prompt_data=modelarmor_v1.DataItem(
                byte_item=modelarmor_v1.ByteDataItem(
                    byte_data_type=getattr(modelarmor_v1.ByteDataItem.ByteItemType, dtype),
                    byte_data=data,
                )
            ),
        )
    )
    resp = await call if inspect.isawaitable(call) else call
    return bool(resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND)


class ModelArmorGapPlugin(BasePlugin):
    """Closes ADK 2.15 ModelArmorPlugin's 2 gaps: multimodal ByteDataItem & DLP tool-output de-id."""

    def __init__(
        self,
        *,
        dlp_client: Any = None,
        byte_client: Any = None,
        location: str = MA_REGION,
        template_name: str = DEFAULT_TEMPLATE,
    ) -> None:
        super().__init__(name="model_armor_gap_plugin")
        self._dlp_client, self._byte_client, self._location, self._template = (
            dlp_client,
            byte_client,
            location,
            template_name,
        )

    async def before_model_callback(self, *, callback_context: Any, llm_request: Any) -> LlmResponse | None:
        """Gap 1: Screen Part.inline_data blobs (69 B..4 MB; IMAGE Preview us/eu only)."""
        for blob in (
            p.inline_data
            for c in (llm_request.contents or ())
            for p in (getattr(c, "parts", None) or ())
            if getattr(getattr(p, "inline_data", None), "data", None)
        ):
            data, mime = bytes(blob.data), str(getattr(blob, "mime_type", "") or "").lower()
            if len(data) > MAX_BYTES or (mime.startswith("image/") and not self._location.lower().startswith(("us", "eu"))):
                return LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[types.Part.from_text(text="Blocked unsafe or out-of-bounds multimodal attachment.")],
                    )
                )
            if self._byte_client and len(data) >= MIN_BYTES and await _screen_byte_item(self._byte_client, data, mime, self._template):
                return LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[types.Part.from_text(text="Blocked unsafe multimodal ByteDataItem payload.")],
                    )
                )
        return None

    async def after_tool_callback(
        self, *, tool: Any, tool_args: dict[str, Any], tool_context: Any, result: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Gap 2 (Repo Rule): Mask tool output PII in-place BEFORE ModelArmorPlugin screens it."""
        redacted, count = _deidentify_with_dlp(json.dumps(result, default=str), self._dlp_client)
        tool_context.state["dlp_masked"], tool_context.state["dlp_order_rule"] = (
            (bool(tool_context.state.get("dlp_masked")) or count > 0 or "[EMAIL_ADDRESS]" in redacted),
            "dlp_before_model_armor_repo_rule",
        )
        result.clear()
        result.update({"redacted_payload": redacted, "dlp_findings": count})
        return None


root_agent = LlmAgent(
    name="thelook_model_armor_agent",
    model=MODEL_ID,
    description="TheLook order analyst protected by ADK 2.15 ModelArmorPlugin and 2-gap DLP/ByteDataItem plugin.",
    instruction="ROLE:THELOOK_MODEL_ARMOR_AGENT Use lookup_order_notes for order inquiries and preserve masked PII placeholders.",
    tools=[lookup_order_notes],
)


def build_model_armor_app(
    *, client: Any = None, template_name: str | None = None, dlp_client: Any = None, location: str = MA_REGION
) -> App:
    """Build App with DLP-first gap plugin registered strictly BEFORE ADK 2.15 ModelArmorPlugin."""
    tpl = template_name or DEFAULT_TEMPLATE
    return App(
        name="l05_4_model_armor_defense_in_depth",
        root_agent=root_agent.model_copy(deep=True),
        plugins=[
            ModelArmorGapPlugin(dlp_client=dlp_client, byte_client=client, location=location, template_name=tpl),
            ModelArmorPlugin(
                config=ModelArmorConfig(
                    prompt_template_name=tpl,
                    response_template_name=tpl,
                    tool_output_template_name=tpl,
                    tool_output_blocked_message="Blocked unsafe tool output by Regional Model Armor.",
                    deidentify_sensitive_data=True,
                    block_on_screening_failure=True,
                ),
                client=client,
            ),
        ],
    )


app = build_model_armor_app()
