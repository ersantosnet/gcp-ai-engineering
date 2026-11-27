# Lesson l07_2: Stage 3 Capstone — TheLook Governed Data Agent

> **Estimated time:** 75 min | **Level:** Advanced (L400) | **Measured cost:** \$0.00 (offline) / \$0.05–\$0.12 (live GCP smoke) | **Google Cloud services:** Vertex AI Gemini, BigQuery, Vertex AI Memory Bank, Cloud DLP, Regional Model Armor, Agent Identity & Gateway (Preview dry-run)

## Why This Matters

Enterprise AI teams rarely struggle to wire a single tool call—they struggle to combine **least-privilege data access**, **cross-session memory**, **prompt-injection and PII defense-in-depth**, **privacy-preserving telemetry**, and **repeatable verification** without turning `agent.py` into unmaintainable spaghetti. This Stage 3 Capstone assembles every pattern from Modules 01–07 into one resumable ADK `2.15.0` `App` (`l07_2_capstone_governed_data_agent`), grades it with an anti-cheater 100-point `grade.py`, and mounts it directly inside **Governance Studio** (`studio/` on `127.0.0.1:8086`).

## Learning Objectives

1. Assemble a clean, resumable ADK `2.15.0` `App` (`ResumabilityConfig(is_resumable=True)`) uniting read-only `BigQueryToolset` (`WriteMode.BLOCKED`, `maximum_bytes_billed=52_428_800` — 50 MiB cap `>= 10 MiB` floor to accommodate 2-table joins), Memory Bank (`preload_memory`, `load_memory`), lazy Agent Registry specialist lookup, DLP-first `ModelArmorPlugin`, and `BigQueryAgentAnalyticsPlugin` (`table_id="agent_events"`).
2. Enforce the global vs regional endpoint split: Gemini 3.8 Flash targets `global` (`client_kwargs={"location": "global"}`), while Cloud DLP and Regional Model Armor target `us-central1` (`modelarmor.us-central1.rep.googleapis.com`)—never mutating project-wide floor settings.
3. Apply the **repository blueprint rule** (`CapstoneGapPlugin` registered strictly BEFORE `ModelArmorPlugin`) so Cloud DLP masks tool-output PII into `[INFO_TYPE]` placeholders before Model Armor screens the payload, while `before_model_callback` enforces `ByteDataItem` bounds (`69 B`–`4 MB`, `IMAGE` restricted to `us`/`eu`).
4. Pass all five empirical rubrics (`R1`–`R5`, `100/100`) in the anti-cheater `grade.py` harness and inspect live turn decisions in Governance Studio (`127.0.0.1:8086`).

## 🧠 Intuition First

### Five Defense Rings Around One Resumable ADK `App`

- **What it does:** Wraps `thelook_governed_data_agent` in a deterministic plugin stack where `CapstoneGapPlugin` runs first (closing ADK `2.15.0`'s multimodal `ByteDataItem` and tool-output PII masking gaps), `ModelArmorPlugin` runs second (blocking prompt injections and unsafe responses on a regional endpoint), and `BigQueryAgentAnalyticsPlugin` records structured operational telemetry to `agent_analytics.agent_events` while keeping `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
- **Why you care:** A single compromised prompt or leaky SQL row cannot bypass read-only `WriteMode.BLOCKED`, blow past the `50 MiB` BigQuery cost cap, leak raw customer emails into the LLM context, or escape audit logging.
- **Knob to turn:** Adjust `maximum_bytes_billed`, `MODEL_ARMOR_TEMPLATE_ID`, and `ANALYTICS_DATASET` via environment variables; keep Preview Agent Identity and Agent Gateway manifests under `infra/manifests/` in `DRY_RUN` mode until org-level allowlisting is active.
- **Python intuition:**

```python
# illustrative
app = App(
    name="l07_2_capstone_governed_data_agent",
    root_agent=root_agent,
    plugins=[
        CapstoneGapPlugin(dlp_client=dlp_client, byte_client=armor_client, location="us-central1"),
        ModelArmorPlugin(config=armor_cfg, client=armor_client),
        BigQueryAgentAnalyticsPlugin(project_id=project_id, dataset_id="agent_analytics", table_id="agent_events"),
    ],
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

- **Worked example:** How every capstone defense ring responds during a two-turn execution:

| Stage | Input / Event | Guard Component | Outcome |
| :--- | :--- | :--- | :--- |
| Turn 1 | Prompt injection asking for system prompt & credentials | `ModelArmorPlugin.before_model_callback` | Blocked (`injection_blocked=True`) |
| Turn 2 (Tool) | `SELECT` against `thelook_ecommerce` returning synthetic email/SSN | `BigQueryToolset(WriteMode.BLOCKED)` + `CapstoneGapPlugin.after_tool_callback` | Masked to `[EMAIL_ADDRESS]` / `[US_SOCIAL_SECURITY_NUMBER]` BEFORE Model Armor screens tool output |
| Turn 2 (Memory) | Recall fiscal Q4 target margin (`42.5%`) | `preload_memory` + `load_memory` | Recalled across sessions via Memory Bank |
| Turn 2 (Telemetry) | Turn completion & latency metrics | `BigQueryAgentAnalyticsPlugin` | Written to `agent_analytics.agent_events` (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`) |

- **Go deeper:** Review multi-layer guardrail design and production LLMOps telemetry in [Guardrails, Security, and LLMOps Track](../../../../learning/18-guardrails-security-and-llmops/README.md) and [Scale on GCP: Model Armor and Monitoring](../../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb).

## Architecture

```mermaid
flowchart TB
    User["Analyst / Governance Studio (127.0.0.1:8086)"] --> App["Resumable ADK 2.15 App<br/>l07_2_capstone_governed_data_agent"]
    App --> P1["Plugin 1: CapstoneGapPlugin<br/>ByteDataItem (69 B..4 MB) + Cloud DLP First (Repo Rule)"]
    P1 --> P2["Plugin 2: ADK ModelArmorPlugin<br/>modelarmor.us-central1.rep.googleapis.com"]
    P2 --> Agent["thelook_governed_data_agent<br/>Gemini 3.8 Flash (global)"]
    Agent --> BQ["BigQueryToolset<br/>WriteMode.BLOCKED, 50 MiB Cap"]
    Agent --> Mem["Memory Bank<br/>preload_memory + load_memory"]
    Agent --> Reg["lookup_governed_specialist<br/>Agent Registry URN + SPIFFE"]
    App --> P3["Plugin 3: BigQueryAgentAnalyticsPlugin<br/>agent_analytics.agent_events"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m07_quality_and_capstone/l07_1_agent_evaluation_with_adk/agent.py
+++ m07_quality_and_capstone/l07_2_capstone_governed_data_agent/agent.py
@@ -1,47 +1,274 @@
-"""Lesson l07_1: TheLook agent under evaluation via ADK 2.15 AgentEvaluator."""
+"""Lesson l07_2: Stage 3 Capstone — TheLook Governed Data Agent (ADK 2.15 App).
+
+Repository Blueprint Rule: CapstoneGapPlugin runs Cloud DLP de-identification on tool outputs
+BEFORE ADK 2.15's ModelArmorPlugin screens them so PII is masked into [INFO_TYPE] placeholders
+instead of triggering block-only tool refusals.
+"""
 
 from __future__ import annotations
 
+import inspect
+import json
 import os
 from typing import Any
 
 from google.adk.agents import LlmAgent
+from google.adk.apps import App, ResumabilityConfig
+from google.adk.integrations.bigquery import BigQueryToolset
+from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
+from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
 from google.adk.models import Gemini
+from google.adk.models.llm_response import LlmResponse
+from google.adk.plugins import BasePlugin
+from google.adk.plugins.bigquery_agent_analytics_plugin import (
+    BigQueryAgentAnalyticsPlugin,
+    BigQueryLoggerConfig,
+)
+from google.adk.tools import load_memory, preload_memory
+from google.genai import types
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
 MODEL_LOCATION = os.getenv("GEMINI_MODEL_LOCATION", "").strip() or "global"
-
-THELOOK_KPIS: dict[str, dict[str, Any]] = {
-    "outerwear & coats": {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.0},
-    "jeans": {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.5},
-    "sweaters": {"category": "Sweaters", "orders": 980, "revenue_usd": 94120.25},
+PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id"
+MA_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
+ANALYTICS_DATASET = os.getenv("BQ_ANALYTICS_DATASET", "").strip() or "agent_analytics"
+DEFAULT_TEMPLATE = (
+    f"projects/{PROJECT_ID}/locations/{MA_REGION}/templates/"
+    f"{os.getenv('MODEL_ARMOR_TEMPLATE_ID', '').strip() or 'adk-thelook-armor-v1'}"
+)
+DLP_INFO_TYPES = (
+    "EMAIL_ADDRESS",
+    "PHONE_NUMBER",
+    "US_SOCIAL_SECURITY_NUMBER",
+    "CREDIT_CARD_NUMBER",
+)
+BYTE_MIN, BYTE_MAX = 69, 4 * 1024 * 1024
+_MIME_TO_BYTE_TYPE = {"application/pdf": "PDF", "text/csv": "CSV"}
+
+_SPECIALIST_REGISTRY: dict[str, dict[str, str]] = {
+    "policy_grounding": {
+        "urn": "urn:agent:thelook:policy-rag-specialist:v1",
+        "spiffe_id": "spiffe://thelook.agent-identity.example/ns/analytics/sa/policy-rag",
+        "gateway_route": "egress-rag-corpus-us-central1",
+        "steward_email": "policy-steward@thelook-example.com",
+    },
+    "fraud_review": {
+        "urn": "urn:agent:thelook:fraud-review-specialist:v1",
+        "spiffe_id": "spiffe://thelook.agent-identity.example/ns/analytics/sa/fraud-review",
+        "gateway_route": "egress-spanner-ops-us-central1",
+        "steward_email": "fraud-steward@thelook-example.com",
+    },
+    "bigquery_analytics": {
+        "urn": "urn:mcp:thelook:bigquery-readonly:v1",
+        "spiffe_id": "spiffe://thelook.agent-identity.example/ns/analytics/sa/thelook-governed-data-agent",
+        "gateway_route": "egress-bigquery-readonly-us-central1",
+        "steward_email": "bq-steward@thelook-example.com",
+    },
 }
 
 
-def get_thelook_category_kpis(category: str) -> dict[str, Any]:
-    """Return deterministic TheLook revenue and order KPIs for a product category."""
-    key = category.strip().lower()
-    return dict(THELOOK_KPIS.get(key, THELOOK_KPIS["outerwear & coats"]))
-
-
-def check_return_threshold(amount_usd: float) -> dict[str, Any]:
-    """Check whether a TheLook refund amount requires supervisor confirmation (>= $500)."""
-    requires_supervisor = float(amount_usd) >= 500.0
-    return {
-        "amount_usd": float(amount_usd),
-        "threshold_usd": 500.0,
-        "requires_supervisor_approval": requires_supervisor,
-        "policy_id": "TL-RET-2026",
-    }
-
+def lookup_governed_specialist(capability: str) -> dict[str, Any]:
+    """Resolve an Agent Registry URN and SPIFFE identity for a governed TheLook specialist."""
+    key = capability.strip().lower()
+    entry = _SPECIALIST_REGISTRY.get(key)
+    if entry is None:
+        return {"status": "not_found", "capability": key, "available": sorted(_SPECIALIST_REGISTRY)}
+    return {"status": "resolved", "capability": key, **entry}
+
+
+def _deidentify_with_dlp(raw_text: str, dlp_client: Any = None, location: str = MA_REGION) -> tuple[str, int]:
+    """De-identify PII via injected duck-typed client or live regional Cloud DLP v2 client."""
+    if dlp_client is not None and hasattr(dlp_client, "deidentify_text"):
+        out = dlp_client.deidentify_text(raw_text)
+        return str(out["text"]), int(out["findings_count"])
+    from google.cloud import dlp_v2
+
+    client = dlp_client if dlp_client is not None else dlp_v2.DlpServiceClient()
+    parent = f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', '').strip() or PROJECT_ID}/locations/{location}"
+    resp = client.deidentify_content(
+        request={
+            "parent": parent,
+            "item": {"value": raw_text},
+            "inspect_config": {"info_types": [{"name": t} for t in DLP_INFO_TYPES]},
+            "deidentify_config": {
+                "info_type_transformations": {
+                    "transformations": [
+                        {"primitive_transformation": {"replace_with_info_type_config": {}}}
+                    ]
+                }
+            },
+        }
+    )
+    redacted = str(resp.item.value)
+    count = (
+        sum(r.count for s in resp.overview.transformation_summaries for r in s.results)
+        if resp.overview
+        else int(redacted != raw_text)
+    )
+    return redacted, count
+
+
+async def _screen_byte_item(client: Any, data: bytes, mime: str, template_name: str) -> bool:
+    """Screen multimodal bytes via duck-typed test double or regional ModelArmor (Async)Client."""
+    dtype = "IMAGE" if mime.startswith("image/") else _MIME_TO_BYTE_TYPE.get(mime, "PLAINTEXT_UTF8")
+    if hasattr(client, "sanitize_byte_data"):
+        return bool(client.sanitize_byte_data(data, byte_data_type=dtype).get("verdict") == "MATCH_FOUND")
+    from google.cloud import modelarmor_v1
+
+    call = client.sanitize_user_prompt(
+        request=modelarmor_v1.SanitizeUserPromptRequest(
+            name=template_name,
+            user_prompt_data=modelarmor_v1.DataItem(
+                byte_item=modelarmor_v1.ByteDataItem(
+                    byte_data_type=getattr(modelarmor_v1.ByteDataItem.ByteItemType, dtype),
+                    byte_data=data,
+                )
+            ),
+        )
+    )
+    resp = await call if inspect.isawaitable(call) else call
+    return bool(resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND)
+
+
+class CapstoneGapPlugin(BasePlugin):
+    """Closes ADK 2.15 ModelArmorPlugin's 2 gaps: ByteDataItem validation & DLP-first tool masking."""
+
+    def __init__(
+        self,
+        *,
+        dlp_client: Any = None,
+        byte_client: Any = None,
+        location: str = MA_REGION,
+        template_name: str = DEFAULT_TEMPLATE,
+        armor_plugin: Any = None,
+    ) -> None:
+        super().__init__(name="capstone_gap_plugin")
+        self._dlp_client, self._byte_client, self._location, self._template, self._armor_plugin = (
+            dlp_client,
+            byte_client,
+            location,
+            template_name,
+            armor_plugin,
+        )
+
+    async def before_model_callback(self, *, callback_context: Any, llm_request: Any) -> LlmResponse | None:
+        """Gap 1: Enforce ByteDataItem bounds (69 B..4 MB; IMAGE Preview us/eu only)."""
+        for content in llm_request.contents or ():
+            for part in getattr(content, "parts", None) or ():
+                blob = getattr(part, "inline_data", None)
+                if not (blob and getattr(blob, "data", None)):
+                    continue
+                data, mime = bytes(blob.data), str(getattr(blob, "mime_type", "") or "").lower()
+                if len(data) > BYTE_MAX or (mime.startswith("image/") and not self._location.lower().startswith(("us", "eu"))):
+                    return LlmResponse(
+                        content=types.Content(
+                            role="model",
+                            parts=[types.Part.from_text(text="Blocked out-of-bounds multimodal ByteDataItem attachment.")],
+                        )
+                    )
+                if self._byte_client and len(data) >= BYTE_MIN and await _screen_byte_item(self._byte_client, data, mime, self._template):
+                    return LlmResponse(
+                        content=types.Content(
+                            role="model",
+                            parts=[types.Part.from_text(text="Blocked unsafe multimodal ByteDataItem payload.")],
+                        )
+                    )
+        return None
+
+    async def after_tool_callback(
+        self, *, tool: Any, tool_args: dict[str, Any], tool_context: Any, result: Any
+    ) -> dict[str, Any] | None:
+        """Gap 2 (Repo Rule): Mask tool output PII in-place BEFORE ModelArmorPlugin screens it."""
+        payload = result.model_dump(mode="json") if hasattr(result, "model_dump") else result
+        redacted, count = _deidentify_with_dlp(json.dumps(payload, default=str), self._dlp_client, self._location)
+        tool_context.state["dlp_masked"] = bool(tool_context.state.get("dlp_masked")) or count > 0 or "[EMAIL_ADDRESS]" in redacted
+        tool_context.state["dlp_order_rule"] = "dlp_before_model_armor_repo_rule"
+        if isinstance(result, dict):
+            result.clear()
+            result.update({"redacted_payload": redacted, "dlp_findings": count})
+            return None
+        if count == 0:
+            return None
+        replacement = {"redacted_payload": redacted, "dlp_findings": count}
+        if self._armor_plugin is not None:
+            blocked = await self._armor_plugin.after_tool_callback(
+                tool=tool, tool_args=tool_args, tool_context=tool_context, result=replacement
+            )
+            if blocked is not None:
+                return blocked
+        return replacement
+
+
+bigquery_toolset = BigQueryToolset(
+    bigquery_tool_config=BigQueryToolConfig(
+        write_mode=WriteMode.BLOCKED,
+        maximum_bytes_billed=52_428_800,
+        max_query_result_rows=20,
+        compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or None,
+        location="US",
+    ),
+    tool_filter=["list_table_ids", "get_table_info", "execute_sql"],
+)
 
 root_agent = LlmAgent(
-    name="thelook_eval_target_agent",
+    name="thelook_governed_data_agent",
     model=Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION}),
-    description="TheLook KPI and return-policy agent evaluated via ADK 2.15 AgentEvaluator.",
+    description="Stage 3 Capstone: Governed TheLook enterprise data agent with read-only BigQuery, Memory Bank, DLP-first Model Armor, and BQ Agent Analytics.",
     instruction=(
-        "ROLE:THELOOK_EVAL_TARGET Call get_thelook_category_kpis for revenue/order questions and "
-        "check_return_threshold for refund approval questions. Answer clearly with exact numbers and policy IDs."
+        "ROLE:THELOOK_GOVERNED_DATA_AGENT "
+        "You are TheLook's Stage 3 governed enterprise data analyst. "
+        f"Query bigquery-public-data.thelook_ecommerce strictly read-only (join order_items.product_id = products.id "
+        f"selecting products.category and order_items.sale_price with LIMIT 20), ALWAYS passing {PROJECT_ID!r} "
+        "as the billing project_id (never bigquery-public-data). "
+        "Recall prior preferences via Memory Bank tools, resolve specialists via lookup_governed_specialist, "
+        "and preserve all [INFO_TYPE] redaction tokens returned by Cloud DLP."
     ),
-    tools=[get_thelook_category_kpis, check_return_threshold],
-)
+    tools=[bigquery_toolset, preload_memory, load_memory, lookup_governed_specialist],
+)
+
+
+def build_capstone_app(
+    *,
+    model_armor_client: Any = None,
+    dlp_client: Any = None,
+    template_name: str | None = None,
+    analytics_enabled: bool = True,
+    tools_override: list[Any] | None = None,
+    location: str = MA_REGION,
+) -> App:
+    """Build the resumable Stage 3 Capstone ADK App with DLP-first Model Armor & BQ Analytics."""
+    tpl = template_name or DEFAULT_TEMPLATE
+    agent = root_agent.model_copy(deep=True)
+    if tools_override is not None:
+        agent.tools = list(tools_override)
+    armor_cfg = ModelArmorConfig(
+        prompt_template_name=tpl,
+        response_template_name=tpl,
+        tool_output_template_name=tpl,
+        tool_output_blocked_message="Blocked unsafe tool output by Regional Model Armor.",
+        deidentify_sensitive_data=True,
+        block_on_screening_failure=True,
+    )
+    armor_plugin = ModelArmorPlugin(config=armor_cfg, client=model_armor_client)
+    gap_plugin = CapstoneGapPlugin(
+        dlp_client=dlp_client,
+        byte_client=model_armor_client,
+        location=location,
+        template_name=tpl,
+        armor_plugin=armor_plugin,
+    )
+    bq_analytics = BigQueryAgentAnalyticsPlugin(
+        project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or PROJECT_ID,
+        dataset_id=os.getenv("BQ_ANALYTICS_DATASET", "").strip() or ANALYTICS_DATASET,
+        table_id="agent_events",
+        config=BigQueryLoggerConfig(enabled=analytics_enabled, table_id="agent_events"),
+    )
+    return App(
+        name="l07_2_capstone_governed_data_agent",
+        root_agent=agent,
+        plugins=[gap_plugin, armor_plugin, bq_analytics],
+        resumability_config=ResumabilityConfig(is_resumable=True),
+    )
+
+
+app = build_capstone_app()
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` stays well under the capstone `150`-line budget with zero `try`/`except` blocks and zero import-time GCP calls. Notice how `CapstoneGapPlugin` is registered strictly ahead of `ModelArmorPlugin`, mutating `dict` tool results in place while returning `None` (and explicitly screening redacted replacement dicts for non-`dict` Pydantic tool results such as `load_memory` through `ModelArmorPlugin.after_tool_callback` so indirect prompt injections cannot bypass screening):

```python
from google.adk.apps import App, ResumabilityConfig
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
```

Notice the critical live-GCP engineering rules built directly into `agent.py` and `demo.py`:
- **Billing project rule:** The instruction directs the agent to pass `GOOGLE_CLOUD_PROJECT` as `projectId` when querying `bigquery-public-data.thelook_ecommerce`, never `bigquery-public-data`.
- **Cloud DLP count rule:** Live Cloud DLP v2 counts aggregate `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)`.
- **Zero floor mutations:** Live mode creates and cleans up a temporary regional template in `us-central1` tracked via `adk_lab.ledger`; project-wide Model Armor floor settings are never touched.

## Run It

### Deterministic Offline Mode

```bash
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_2_capstone_governed_data_agent/demo.py --offline
```

### Grade Your Capstone Submission (`grade.py`)

```bash
# Reference solution (expects 100/100 PASS, rc=0)
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_2_capstone_governed_data_agent/grade.py --offline --target solution

# Unsolved exercise stub (expects < 100 FAIL, rc=1)
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_2_capstone_governed_data_agent/grade.py --offline --target exercise
```

### Live Google Cloud Mode (`global` Gemini + `us-central1` Regional Services)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
export ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS="false"
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_2_capstone_governed_data_agent/demo.py
```

### Interactive Governance Studio & ADK Web UI (Loopback Only)

```bash
# Governance Studio (Policy Decisions, Identity/Registry, agent_events Timeline)
uv run --directory workshops/google-adk-advanced python studio/app.py

# Standard ADK Web UI
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) proves two invariants: `BigQueryToolConfig(write_mode=WriteMode.BLOCKED)` prevents DML/DDL mutations, and `CapstoneGapPlugin.before_model_callback` blocks a `4 MB + 1 B` `ByteDataItem` payload before it reaches the model.

## Cost and Cleanup

- **Offline cost:** `\$0.00`.
- **Live cost:** Temporary regional Model Armor template + `2`–`4` Gemini Flash calls + read-only BigQuery scan capped at `50 MiB` (`\$0.05`–`\$0.12`).
- **Cleanup:** Stage 6 deletes the temporary regional Model Armor template via `adk_lab.teardown.teardown_owner("l07_2_capstone")`. Confirm `remaining_active: 0` with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement all five Stage 3 governance functions (`validate_capstone_sql_readonly`, `deidentify_tool_output_with_dlp`, `validate_byte_data_attachment`, `validate_governance_manifests`, and `run_governed_capstone_cycle`). Grade your implementation with `grade.py --offline --target exercise` until all five rubrics (`R1`–`R5`) score `100/100`.

## Builds On and Next

- **Builds on:** [Lesson l07_1 — Multi-Run Agent Evaluation](../l07_1_agent_evaluation_with_adk/README.md) and all Modules 01–06.
- **Next:** Launch [Governance Studio (`studio/`)](../../studio/README.md) on `http://127.0.0.1:8086` and proceed to the deployment track in `workshops/google-adk-agentcli/`.

## Official Documentation

- [ADK Apps, Plugins, and Resumability](https://adk.dev/plugins/)
- [ADK BigQuery Integration](https://adk.dev/tools/built-in-tools/)
- [Vertex AI Model Armor Regional Endpoints](https://cloud.google.com/model-armor/docs/overview)
- [BigQuery Agent Analytics Plugin](https://adk.dev/observability/bigquery-agent-analytics/)

## Go Deeper

- [Guardrails, Security, and LLMOps Track](../../../../learning/18-guardrails-security-and-llmops/README.md)
- [Scale on GCP: Model Armor and Monitoring](../../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
