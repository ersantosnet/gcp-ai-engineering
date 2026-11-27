# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l07_2: Stage 3 Capstone — TheLook Governed Data Agent (ADK 2.15 App).

Repository Blueprint Rule: CapstoneGapPlugin runs Cloud DLP de-identification on tool outputs
BEFORE ADK 2.15's ModelArmorPlugin screens them so PII is masked into [INFO_TYPE] placeholders
instead of triggering block-only tool refusals.
"""

from __future__ import annotations

import inspect
import json
import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.models import Gemini
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins import BasePlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from google.adk.tools import load_memory, preload_memory
from google.genai import types

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
MODEL_LOCATION = os.getenv("GEMINI_MODEL_LOCATION", "").strip() or "global"
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id"
MA_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
ANALYTICS_DATASET = os.getenv("BQ_ANALYTICS_DATASET", "").strip() or "agent_analytics"
DEFAULT_TEMPLATE = (
    f"projects/{PROJECT_ID}/locations/{MA_REGION}/templates/"
    f"{os.getenv('MODEL_ARMOR_TEMPLATE_ID', '').strip() or 'adk-thelook-armor-v1'}"
)
DLP_INFO_TYPES = (
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "US_SOCIAL_SECURITY_NUMBER",
    "CREDIT_CARD_NUMBER",
)
BYTE_MIN, BYTE_MAX = 69, 4 * 1024 * 1024
_MIME_TO_BYTE_TYPE = {"application/pdf": "PDF", "text/csv": "CSV"}

_SPECIALIST_REGISTRY: dict[str, dict[str, str]] = {
    "policy_grounding": {
        "urn": "urn:agent:thelook:policy-rag-specialist:v1",
        "spiffe_id": "spiffe://thelook.agent-identity.example/ns/analytics/sa/policy-rag",
        "gateway_route": "egress-rag-corpus-us-central1",
        "steward_email": "policy-steward@thelook-example.com",
    },
    "fraud_review": {
        "urn": "urn:agent:thelook:fraud-review-specialist:v1",
        "spiffe_id": "spiffe://thelook.agent-identity.example/ns/analytics/sa/fraud-review",
        "gateway_route": "egress-spanner-ops-us-central1",
        "steward_email": "fraud-steward@thelook-example.com",
    },
    "bigquery_analytics": {
        "urn": "urn:mcp:thelook:bigquery-readonly:v1",
        "spiffe_id": "spiffe://thelook.agent-identity.example/ns/analytics/sa/thelook-governed-data-agent",
        "gateway_route": "egress-bigquery-readonly-us-central1",
        "steward_email": "bq-steward@thelook-example.com",
    },
}


def lookup_governed_specialist(capability: str) -> dict[str, Any]:
    """Resolve an Agent Registry URN and SPIFFE identity for a governed TheLook specialist."""
    key = capability.strip().lower()
    entry = _SPECIALIST_REGISTRY.get(key)
    if entry is None:
        return {"status": "not_found", "capability": key, "available": sorted(_SPECIALIST_REGISTRY)}
    return {"status": "resolved", "capability": key, **entry}


def _deidentify_with_dlp(raw_text: str, dlp_client: Any = None, location: str = MA_REGION) -> tuple[str, int]:
    """De-identify PII via injected duck-typed client or live regional Cloud DLP v2 client."""
    if dlp_client is not None and hasattr(dlp_client, "deidentify_text"):
        out = dlp_client.deidentify_text(raw_text)
        return str(out["text"]), int(out["findings_count"])
    from google.cloud import dlp_v2

    client = dlp_client if dlp_client is not None else dlp_v2.DlpServiceClient()
    parent = f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', '').strip() or PROJECT_ID}/locations/{location}"
    resp = client.deidentify_content(
        request={
            "parent": parent,
            "item": {"value": raw_text},
            "inspect_config": {"info_types": [{"name": t} for t in DLP_INFO_TYPES]},
            "deidentify_config": {
                "info_type_transformations": {
                    "transformations": [
                        {"primitive_transformation": {"replace_with_info_type_config": {}}}
                    ]
                }
            },
        }
    )
    redacted = str(resp.item.value)
    count = (
        sum(r.count for s in resp.overview.transformation_summaries for r in s.results)
        if resp.overview
        else int(redacted != raw_text)
    )
    return redacted, count


async def _screen_byte_item(client: Any, data: bytes, mime: str, template_name: str) -> bool:
    """Screen multimodal bytes via duck-typed test double or regional ModelArmor (Async)Client."""
    dtype = "IMAGE" if mime.startswith("image/") else _MIME_TO_BYTE_TYPE.get(mime, "PLAINTEXT_UTF8")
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


class CapstoneGapPlugin(BasePlugin):
    """Closes ADK 2.15 ModelArmorPlugin's 2 gaps: ByteDataItem validation & DLP-first tool masking."""

    def __init__(
        self,
        *,
        dlp_client: Any = None,
        byte_client: Any = None,
        location: str = MA_REGION,
        template_name: str = DEFAULT_TEMPLATE,
        armor_plugin: Any = None,
    ) -> None:
        super().__init__(name="capstone_gap_plugin")
        self._dlp_client, self._byte_client, self._location, self._template, self._armor_plugin = (
            dlp_client,
            byte_client,
            location,
            template_name,
            armor_plugin,
        )

    async def before_model_callback(self, *, callback_context: Any, llm_request: Any) -> LlmResponse | None:
        """Gap 1: Enforce ByteDataItem bounds (69 B..4 MB; IMAGE Preview us/eu only)."""
        for content in llm_request.contents or ():
            for part in getattr(content, "parts", None) or ():
                blob = getattr(part, "inline_data", None)
                if not (blob and getattr(blob, "data", None)):
                    continue
                data, mime = bytes(blob.data), str(getattr(blob, "mime_type", "") or "").lower()
                if len(data) > BYTE_MAX or (mime.startswith("image/") and not self._location.lower().startswith(("us", "eu"))):
                    return LlmResponse(
                        content=types.Content(
                            role="model",
                            parts=[types.Part.from_text(text="Blocked out-of-bounds multimodal ByteDataItem attachment.")],
                        )
                    )
                if self._byte_client and len(data) >= BYTE_MIN and await _screen_byte_item(self._byte_client, data, mime, self._template):
                    return LlmResponse(
                        content=types.Content(
                            role="model",
                            parts=[types.Part.from_text(text="Blocked unsafe multimodal ByteDataItem payload.")],
                        )
                    )
        return None

    async def after_tool_callback(
        self, *, tool: Any, tool_args: dict[str, Any], tool_context: Any, result: Any
    ) -> dict[str, Any] | None:
        """Gap 2 (Repo Rule): Mask tool output PII in-place BEFORE ModelArmorPlugin screens it."""
        payload = result.model_dump(mode="json") if hasattr(result, "model_dump") else result
        redacted, count = _deidentify_with_dlp(json.dumps(payload, default=str), self._dlp_client, self._location)
        tool_context.state["dlp_masked"] = bool(tool_context.state.get("dlp_masked")) or count > 0 or "[EMAIL_ADDRESS]" in redacted
        tool_context.state["dlp_order_rule"] = "dlp_before_model_armor_repo_rule"
        if isinstance(result, dict):
            result.clear()
            result.update({"redacted_payload": redacted, "dlp_findings": count})
            return None
        if count == 0:
            return None
        replacement = {"redacted_payload": redacted, "dlp_findings": count}
        if self._armor_plugin is not None:
            blocked = await self._armor_plugin.after_tool_callback(
                tool=tool, tool_args=tool_args, tool_context=tool_context, result=replacement
            )
            if blocked is not None:
                return blocked
        return replacement


bigquery_toolset = BigQueryToolset(
    bigquery_tool_config=BigQueryToolConfig(
        write_mode=WriteMode.BLOCKED,
        maximum_bytes_billed=52_428_800,
        max_query_result_rows=20,
        compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or None,
        location="US",
    ),
    tool_filter=["list_table_ids", "get_table_info", "execute_sql"],
)

root_agent = LlmAgent(
    name="thelook_governed_data_agent",
    model=Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION}),
    description="Stage 3 Capstone: Governed TheLook enterprise data agent with read-only BigQuery, Memory Bank, DLP-first Model Armor, and BQ Agent Analytics.",
    instruction=(
        "ROLE:THELOOK_GOVERNED_DATA_AGENT "
        "You are TheLook's Stage 3 governed enterprise data analyst. "
        f"Query bigquery-public-data.thelook_ecommerce strictly read-only (join order_items.product_id = products.id "
        f"selecting products.category and order_items.sale_price with LIMIT 20), ALWAYS passing {PROJECT_ID!r} "
        "as the billing project_id (never bigquery-public-data). "
        "Recall prior preferences via Memory Bank tools, resolve specialists via lookup_governed_specialist, "
        "and preserve all [INFO_TYPE] redaction tokens returned by Cloud DLP."
    ),
    tools=[bigquery_toolset, preload_memory, load_memory, lookup_governed_specialist],
)


def build_capstone_app(
    *,
    model_armor_client: Any = None,
    dlp_client: Any = None,
    template_name: str | None = None,
    analytics_enabled: bool = True,
    tools_override: list[Any] | None = None,
    location: str = MA_REGION,
) -> App:
    """Build the resumable Stage 3 Capstone ADK App with DLP-first Model Armor & BQ Analytics."""
    tpl = template_name or DEFAULT_TEMPLATE
    agent = root_agent.model_copy(deep=True)
    if tools_override is not None:
        agent.tools = list(tools_override)
    armor_cfg = ModelArmorConfig(
        prompt_template_name=tpl,
        response_template_name=tpl,
        tool_output_template_name=tpl,
        tool_output_blocked_message="Blocked unsafe tool output by Regional Model Armor.",
        deidentify_sensitive_data=True,
        block_on_screening_failure=True,
    )
    armor_plugin = ModelArmorPlugin(config=armor_cfg, client=model_armor_client)
    gap_plugin = CapstoneGapPlugin(
        dlp_client=dlp_client,
        byte_client=model_armor_client,
        location=location,
        template_name=tpl,
        armor_plugin=armor_plugin,
    )
    bq_analytics = BigQueryAgentAnalyticsPlugin(
        project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or PROJECT_ID,
        dataset_id=os.getenv("BQ_ANALYTICS_DATASET", "").strip() or ANALYTICS_DATASET,
        table_id="agent_events",
        config=BigQueryLoggerConfig(enabled=analytics_enabled, table_id="agent_events"),
    )
    return App(
        name="l07_2_capstone_governed_data_agent",
        root_agent=agent,
        plugins=[gap_plugin, armor_plugin, bq_analytics],
        resumability_config=ResumabilityConfig(is_resumable=True),
    )


app = build_capstone_app()
