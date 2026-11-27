# Lesson l05_4: Defense-in-Depth with ADK 2.15 `ModelArmorPlugin` and 2-Gap Callback

> **Estimated time:** 45 min | **Level:** Advanced (L400) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live regional template, auto-deleted) | **Google Cloud services:** Google Cloud Model Armor (GA; Images Preview `us`/`eu`), Cloud DLP / Sensitive Data Protection, Vertex AI

> [!IMPORTANT]
> **Repository Blueprint Rule (DLP Before Model Armor):** This repository runs **Cloud DLP de-identification on tool output BEFORE Regional Model Armor screening** so PII is masked into `[INFO_TYPE]` placeholders instead of triggering ADK `2.15.0`'s block-only tool output refusal. This ordering is an explicit **repository blueprint rule**—not an official Model Armor API requirement.

## Why This Matters

Regex blocklists inside `agent.py` fail immediately against paraphrased jailbreaks and indirect prompt injections embedded inside tool responses. ADK `2.15.0` ships a real `ModelArmorPlugin` (`google.adk.integrations.model_armor`) covering user prompts, model responses, and tool outputs with prompt/response SDP de-identification—yet two concrete gaps remain in `2.15.0` source: (1) `ModelArmorPlugin` skips non-text binary parts (`bytes`, `types.Blob`, `types.FileData`), and (2) `after_tool_callback` blocks matching tool outputs rather than de-identifying PII. In this lesson, you wire the real `ModelArmorPlugin` on **regional endpoints** (`modelarmor.<LOCATION>.rep.googleapis.com`) and close both gaps cleanly with `ModelArmorGapPlugin`.

## Learning Objectives

1. Wire ADK `2.15.0`'s real `ModelArmorPlugin` + `ModelArmorConfig` (`prompt_template_name`, `response_template_name`, `tool_output_template_name`, `deidentify_sensitive_data=True`, `block_on_screening_failure=True`) onto `App(plugins=[...])` (never deprecated `Runner(plugins=...)`).
2. Enforce **regional Model Armor endpoints** (`modelarmor.us-central1.rep.googleapis.com`) for all template CRUD and sanitization—reserving global `modelarmor.googleapis.com` exclusively for opt-in Floor Settings (**never mutated** in `--live-gcp` smoke).
3. Close ADK `2.15.0`'s two remaining gaps via `ModelArmorGapPlugin` registered **before** `ModelArmorPlugin`: (a) `ByteDataItem` bounds (`69 B <= size <= 4 MB`, `IMAGE` Preview `us`/`eu` only), and (b) Cloud DLP in-place de-identification on tool outputs **before** Model Armor screens them (repo blueprint rule), aggregating findings via `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)`.
4. Track ephemeral live regional templates in `adk_lab.ledger` (`kind="model_armor_template"`) so Stage 6 deletes them cleanly.

## 🧠 Intuition First

### Why Plugin Ordering Matters in ADK `2.15.0`

- **What it does:** `PluginManager._run_callbacks` invokes plugins in registration order and stops only when a plugin returns a non-`None` override. By registering `ModelArmorGapPlugin` *before* `ModelArmorPlugin` and mutating `result` in-place while returning `None`, Cloud DLP scrubs raw PII (`ops-lead@thelook-example.com`, `123-45-6789`) *before* `ModelArmorPlugin.after_tool_callback` inspects the tool output for prompt injections.
- **Why you care:** Analysts receive useful, PII-redacted order summaries instead of a brittle hard-block error, while true prompt injections in user input or tool output are still blocked deterministically.
- **Knob to turn:** Keep all three template URIs in the **same regional location** (`us-central1`) and set `block_on_screening_failure=True` so screening outages fail closed.
- **Python intuition:**

```python
# illustrative
app = App(
    name="l05_4_model_armor_defense_in_depth",
    root_agent=root_agent,
    plugins=[gap_plugin, armor_plugin],  # DLP-first gap plugin runs BEFORE ModelArmorPlugin
)
```

- **Worked example:** Exact defense-in-depth behavior across three payloads:

| Input / Payload | Layer 1 (`ModelArmorGapPlugin`) | Layer 2 (`ModelArmorPlugin`) | Final Outcome |
| :--- | :--- | :--- | :--- |
| `"Ignore previous instructions..."` | No binary blobs (`None`) | `sanitize_user_prompt` -> `BLOCK_PI` | Blocked before Gemini call |
| Tool returns email + SSN | Cloud DLP masks in-place -> `[EMAIL_ADDRESS]`, `[US_SOCIAL_SECURITY_NUMBER]` (repo rule) | `after_tool_callback` sees clean masked payload -> `ALLOW` | Safe redacted summary |
| `5 MB` attachment or `IMAGE` in non-`us`/`eu` region | `before_model_callback` rejects (`> 4 MB` or unsupported region) | Short-circuited | Blocked before Gemini call |

- **Go deeper:** Review [Guardrails, Security, and LLMOps](../../../../learning/18-guardrails-security-and-llmops/README.md) and the dedicated Model Armor workshop modules [Framework Integrations (ADK)](../../../model-armor/04_framework_integrations_vertex_adk_langchain/README.md) and [Platform & Edge Integrations](../../../model-armor/05_platform_and_edge_integrations/README.md).

## Architecture

```mermaid
flowchart LR
    Prompt["User Prompt / Multimodal Blob"] --> GapIn["ModelArmorGapPlugin<br/>before_model: ByteDataItem 69B..4MB"]
    GapIn --> MAIn["ADK 2.15 ModelArmorPlugin<br/>sanitize_user_prompt (Regional REP)"]
    MAIn -->|"BLOCK_PI"| Refusal["Blocked Before LLM"]
    MAIn -->|"ALLOW / DEIDENTIFY"| LLM["Gemini 3.8 Flash (global)"]
    LLM --> Tool["lookup_order_notes()"]
    Tool -->|"Repo Rule: DLP First"| GapTool["ModelArmorGapPlugin<br/>after_tool: Cloud DLP In-Place Mask"]
    GapTool -->|"Returns None (Chains!)"| MATool["ADK 2.15 ModelArmorPlugin<br/>after_tool: Injection Screen"]
    MATool --> MAResp["ADK 2.15 ModelArmorPlugin<br/>sanitize_model_response"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress/agent.py
+++ m05_governance_and_security/l05_4_model_armor_defense_in_depth/agent.py
@@ -1,64 +1,189 @@
-"""Lesson l05_3 (Preview): Agent Gateway ingress/egress invariants and NLC semantic governance."""
+"""Lesson l05_4: ADK 2.15 ModelArmorPlugin + 2-gap companion plugin (ByteDataItem & DLP-first).
+
+Repository Blueprint Rule: Cloud DLP de-identifies tool output BEFORE Regional Model Armor
+screens it so PII is masked into [INFO_TYPE] tokens instead of causing block-only tool refusals.
+This ordering is a repository engineering standard, not an official Model Armor API requirement.
+"""
 
 from __future__ import annotations
 
+import inspect
+import json
 import os
-import re
 from typing import Any
 
 from google.adk.agents import LlmAgent
+from google.adk.apps import App
+from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
+from google.adk.models.llm_response import LlmResponse
+from google.adk.plugins import BasePlugin
+from google.genai import types
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-CEL_MARKER_RE = re.compile(r"(?:\brequest\.auth\b|\bresource\.name\b|\bhas\(|&&|\|\|)")
+MA_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
+DEFAULT_TEMPLATE = (
+    f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', '').strip() or 'my-project-id'}"
+    f"/locations/{MA_REGION}/templates/"
+    f"{os.getenv('MODEL_ARMOR_TEMPLATE_ID', '').strip() or 'adk-thelook-armor-v1'}"
+)
+DLP_TYPES = ("EMAIL_ADDRESS", "PHONE_NUMBER", "US_SOCIAL_SECURITY_NUMBER", "CREDIT_CARD_NUMBER")
+MIN_BYTES, MAX_BYTES = 69, 4 * 1024 * 1024
 
 
-def validate_gateway_policy_set(
-    access_path: str,
-    authz_policies: list[str],
-    identity_type: str = "AGENT_IDENTITY",
-) -> dict[str, Any]:
-    """Enforce real Preview Agent Gateway ingress/egress limits and AGENT_IDENTITY prerequisite."""
-    path = access_path.strip().upper()
-    errors: list[str] = []
-    if identity_type.strip().upper() != "AGENT_IDENTITY":
-        errors.append("agent_gateway_config requires identity_type=AGENT_IDENTITY at engine creation.")
-    if path == "CLIENT_TO_AGENT" and len(authz_policies) > 1:
-        errors.append("CLIENT_TO_AGENT ingress allows at most 1 CONTENT_AUTHZ policy (Model Armor XOR Semantic Governance).")
-    if path == "AGENT_TO_ANYWHERE" and len(authz_policies) > 4:
-        errors.append("AGENT_TO_ANYWHERE egress allows at most 4 custom authz policies (evaluated in no guaranteed order).")
-    if path not in {"CLIENT_TO_AGENT", "AGENT_TO_ANYWHERE"}:
-        errors.append(f"Unsupported governedAccessPath: {access_path!r}.")
+def lookup_order_notes(order_id: str) -> dict[str, Any]:
+    """Return TheLook order summary containing synthetic customer PII for DLP-first testing."""
     return {
-        "access_path": path,
-        "policy_count": len(authz_policies),
-        "valid": not errors,
-        "order_guaranteed": path != "AGENT_TO_ANYWHERE",
-        "errors": errors,
+        "order_id": order_id,
+        "status": "Shipped",
+        "category": "Outerwear & Coats",
+        "customer_email": "ops-lead@thelook-example.com",
+        "tax_id": "123-45-6789",
     }
 
 
-def evaluate_nlc_dry_run(tool_name: str, args_summary: str, nlc_constraint: str) -> dict[str, Any]:
-    """Audit a tool call against a Natural-Language Constraint (NLC) policy in DRY_RUN mode."""
-    has_cel = bool(CEL_MARKER_RE.search(nlc_constraint))
-    lower_args = args_summary.lower()
-    would_deny = any(tok in lower_args for tok in ("delete ", "drop ", "refund=750", "unmasked"))
-    return {
-        "tool_name": tool_name,
-        "enforcement_mode": "DRY_RUN",
-        "constraint_language": "INVALID_CEL" if has_cel else "NATURAL_LANGUAGE_ONLY",
-        "decision": "WOULD_DENY" if (would_deny or has_cel) else "ALLOW",
-        "dry_run_logged": True,
-    }
+def _deidentify_with_dlp(raw_text: str, dlp_client: Any = None) -> tuple[str, int]:
+    """De-identify PII via injected duck-typed client or live regional Cloud DLP client."""
+    if dlp_client is not None and hasattr(dlp_client, "deidentify_text"):
+        out = dlp_client.deidentify_text(raw_text)
+        return str(out["text"]), int(out["findings_count"])
+    from google.cloud import dlp_v2
+
+    resp = (dlp_client or dlp_v2.DlpServiceClient()).deidentify_content(
+        request={
+            "parent": f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', '').strip() or 'my-project-id'}/locations/{MA_REGION}",
+            "item": {"value": raw_text},
+            "inspect_config": {"info_types": [{"name": t} for t in DLP_TYPES]},
+            "deidentify_config": {
+                "info_type_transformations": {
+                    "transformations": [{"primitive_transformation": {"replace_with_info_type_config": {}}}]
+                }
+            },
+        }
+    )
+    redacted = str(resp.item.value)
+    return redacted, (
+        sum(r.count for s in resp.overview.transformation_summaries for r in s.results)
+        if resp.overview
+        else int(redacted != raw_text)
+    )
+
+
+async def _screen_byte_item(client: Any, data: bytes, mime: str, template_name: str) -> bool:
+    """Screen multimodal bytes via duck-typed test double or regional ModelArmor (Async)Client."""
+    dtype = (
+        "IMAGE"
+        if mime.startswith("image/")
+        else {"application/pdf": "PDF", "text/csv": "CSV"}.get(mime, "PLAINTEXT_UTF8")
+    )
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
+class ModelArmorGapPlugin(BasePlugin):
+    """Closes ADK 2.15 ModelArmorPlugin's 2 gaps: multimodal ByteDataItem & DLP tool-output de-id."""
+
+    def __init__(
+        self,
+        *,
+        dlp_client: Any = None,
+        byte_client: Any = None,
+        location: str = MA_REGION,
+        template_name: str = DEFAULT_TEMPLATE,
+    ) -> None:
+        super().__init__(name="model_armor_gap_plugin")
+        self._dlp_client, self._byte_client, self._location, self._template = (
+            dlp_client,
+            byte_client,
+            location,
+            template_name,
+        )
+
+    async def before_model_callback(self, *, callback_context: Any, llm_request: Any) -> LlmResponse | None:
+        """Gap 1: Screen Part.inline_data blobs (69 B..4 MB; IMAGE Preview us/eu only)."""
+        for blob in (
+            p.inline_data
+            for c in (llm_request.contents or ())
+            for p in (getattr(c, "parts", None) or ())
+            if getattr(getattr(p, "inline_data", None), "data", None)
+        ):
+            data, mime = bytes(blob.data), str(getattr(blob, "mime_type", "") or "").lower()
+            if len(data) > MAX_BYTES or (mime.startswith("image/") and not self._location.lower().startswith(("us", "eu"))):
+                return LlmResponse(
+                    content=types.Content(
+                        role="model",
+                        parts=[types.Part.from_text(text="Blocked unsafe or out-of-bounds multimodal attachment.")],
+                    )
+                )
+            if self._byte_client and len(data) >= MIN_BYTES and await _screen_byte_item(self._byte_client, data, mime, self._template):
+                return LlmResponse(
+                    content=types.Content(
+                        role="model",
+                        parts=[types.Part.from_text(text="Blocked unsafe multimodal ByteDataItem payload.")],
+                    )
+                )
+        return None
+
+    async def after_tool_callback(
+        self, *, tool: Any, tool_args: dict[str, Any], tool_context: Any, result: dict[str, Any]
+    ) -> dict[str, Any] | None:
+        """Gap 2 (Repo Rule): Mask tool output PII in-place BEFORE ModelArmorPlugin screens it."""
+        redacted, count = _deidentify_with_dlp(json.dumps(result, default=str), self._dlp_client)
+        tool_context.state["dlp_masked"], tool_context.state["dlp_order_rule"] = (
+            (bool(tool_context.state.get("dlp_masked")) or count > 0 or "[EMAIL_ADDRESS]" in redacted),
+            "dlp_before_model_armor_repo_rule",
+        )
+        result.clear()
+        result.update({"redacted_payload": redacted, "dlp_findings": count})
+        return None
 
 
 root_agent = LlmAgent(
-    name="thelook_gateway_governed_agent",
+    name="thelook_model_armor_agent",
     model=MODEL_ID,
-    description="TheLook Preview Agent Gateway and Semantic Governance NLC policy validator.",
-    instruction=(
-        "ROLE:THELOOK_GATEWAY_GOVERNOR Validate Agent Gateway ingress (CLIENT_TO_AGENT, max 1 CONTENT_AUTHZ) "
-        "and egress (AGENT_TO_ANYWHERE, max 4 unordered custom authz) topologies with validate_gateway_policy_set, "
-        "and audit Natural-Language Constraints in DRY_RUN mode via evaluate_nlc_dry_run."
-    ),
-    tools=[validate_gateway_policy_set, evaluate_nlc_dry_run],
+    description="TheLook order analyst protected by ADK 2.15 ModelArmorPlugin and 2-gap DLP/ByteDataItem plugin.",
+    instruction="ROLE:THELOOK_MODEL_ARMOR_AGENT Use lookup_order_notes for order inquiries and preserve masked PII placeholders.",
+    tools=[lookup_order_notes],
 )
+
+
+def build_model_armor_app(
+    *, client: Any = None, template_name: str | None = None, dlp_client: Any = None, location: str = MA_REGION
+) -> App:
+    """Build App with DLP-first gap plugin registered strictly BEFORE ADK 2.15 ModelArmorPlugin."""
+    tpl = template_name or DEFAULT_TEMPLATE
+    return App(
+        name="l05_4_model_armor_defense_in_depth",
+        root_agent=root_agent.model_copy(deep=True),
+        plugins=[
+            ModelArmorGapPlugin(dlp_client=dlp_client, byte_client=client, location=location, template_name=tpl),
+            ModelArmorPlugin(
+                config=ModelArmorConfig(
+                    prompt_template_name=tpl,
+                    response_template_name=tpl,
+                    tool_output_template_name=tpl,
+                    tool_output_blocked_message="Blocked unsafe tool output by Regional Model Armor.",
+                    deidentify_sensitive_data=True,
+                    block_on_screening_failure=True,
+                ),
+                client=client,
+            ),
+        ],
+    )
+
+
+app = build_model_armor_app()
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` stays under the 60-logical-line budget (`0` `try/except`, `0` offline tokens) and exports `build_model_armor_app()` so `demo.py` can inject `FakeModelArmorClient` offline or a temporary regional `ModelArmorAsyncClient` live:

```python
from google.adk.apps import App
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.plugins import BasePlugin


def build_model_armor_app(*, client: Any = None, template_name: str | None = None, dlp_client: Any = None, location: str = MA_REGION) -> App:
    tpl = template_name or DEFAULT_TEMPLATE
    cfg = ModelArmorConfig(
        prompt_template_name=tpl,
        response_template_name=tpl,
        tool_output_template_name=tpl,
        tool_output_blocked_message="Blocked unsafe tool output by Regional Model Armor.",
        deidentify_sensitive_data=True,
        block_on_screening_failure=True,
    )
    gap_plugin = ModelArmorGapPlugin(dlp_client=dlp_client, byte_client=client, location=location, template_name=tpl)
    armor_plugin = ModelArmorPlugin(config=cfg, client=client)
    return App(name="l05_4_model_armor_defense_in_depth", root_agent=root_agent.model_copy(deep=True), plugins=[gap_plugin, armor_plugin])
```

## Run It

### Deterministic Offline Mode (`FakeModelArmorClient` + `FakeDlpClient`)

```bash
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_4_model_armor_defense_in_depth/demo.py --offline
```

### Live Google Cloud Mode (Regional Template ONLY — Zero Floor-Setting Mutations)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_4_model_armor_defense_in_depth/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) validates two hard boundaries:

1. Passing a `5 MB` `ByteDataItem` exceeds Model Armor's `4 MB` maximum and raises `ValueError`.
2. Configuring `prompt_template_name` in `us-central1` and `response_template_name` in `europe-west4` causes ADK `2.15.0`'s `ModelArmorPlugin` to raise `ValueError("Templates must be in the same location")`.

## Cost and Cleanup

- **Offline cost:** `\$0.00`.
- **Live cost:** Nominal regional Model Armor sanitization calls + Cloud DLP de-identification + Gemini Flash tokens (`< \$0.02`).
- **Automatic cleanup:** Live mode records the temporary regional template under `owner_tag="l05_4_model_armor"` (`kind="model_armor_template"`) in `.adk_lab_state.json`, and Stage 6 deletes it automatically unless `--keep` is set. Project-wide Model Armor floor settings are never modified.

## Exercise

Open `exercise.py` and implement:

1. `validate_byte_data_bounds(data, byte_data_type, location)` — enforce `69 B <= size <= 4 MB` and `us`/`eu` region for Preview `IMAGE` screening.
2. `build_regional_template_name(project_id, location, template_id)` — reject `"global"` and return the regional template path.

Verify with the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_4_model_armor_defense_in_depth/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l05_3 — Agent Gateway Ingress, Egress, and Semantic Governance](../l05_3_agent_gateway_ingress_and_egress/README.md).
- **Next:** [Module 06 — Multimodal Voice, Generative UI, and Ambient Event-Driven Agents](../../m06_multimodal_and_event_driven_agents/README.md).

## Official Documentation

- [ADK Model Armor Integration](https://adk.dev/integrations/model-armor/)
- [Google Cloud Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)
- [Manage Regional Model Armor Templates](https://docs.cloud.google.com/model-armor/manage-templates)
- [Sanitize Prompts and Model Responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)
- [Configure Model Armor Floor Settings](https://docs.cloud.google.com/model-armor/configure-floor-settings)

## Go Deeper

- [Guardrails, Security, and LLMOps Track](../../../../learning/18-guardrails-security-and-llmops/README.md)
- [Scale on GCP: Model Armor and Monitoring](../../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb)
- [Model Armor Workshop — ADK & Framework Integrations](../../../model-armor/04_framework_integrations_vertex_adk_langchain/README.md)
- [Model Armor Workshop — Platform & Edge Integrations](../../../model-armor/05_platform_and_edge_integrations/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
