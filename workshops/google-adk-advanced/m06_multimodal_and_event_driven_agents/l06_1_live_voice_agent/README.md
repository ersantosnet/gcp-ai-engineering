# Lesson l06_1: Bidirectional Live Voice Agent (`LiveRequestQueue` + `gemini-3.8-live`)

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live audio turn) | **Google Cloud services:** Vertex AI Gemini Live API (`gemini-3.8-live` in `us-central1`)

## Why This Matters

Retail operations leaders on warehouse floors or executive calls need low-latency, interruptible voice access to TheLook KPIs without waiting for multi-second speech-to-text -> LLM -> text-to-speech pipelines. ADK `2.15.0`'s bidirectional Live API (`LiveRequestQueue` + `runner.run_live()`) streams `16 kHz` mono 16-bit PCM frames directly to **`gemini-3.8-live`** in a regional Vertex AI endpoint (`us-central1`, **not** `global`), returning synthesized voice responses (`voice_name="Puck"`) with built-in tool calling.

## Learning Objectives

1. Bind `gemini-3.8-live` explicitly to a regional Vertex AI endpoint (`GOOGLE_CLOUD_REGION=us-central1`) via `Gemini(model=LIVE_MODEL_ID, client_kwargs={"location": LIVE_REGION})`, avoiding the `global` endpoint error for Live API models.
2. Read and validate real `16 kHz` mono 16-bit PCM chunks (`640 B` = `20 ms` frames) from `data/thelook_voice_query.wav` instead of passing silent dummy zero-bytes.
3. Configure `RunConfig(streaming_mode=StreamingMode.BIDI, speech_config=..., response_modalities=...)` and drive `LiveRequestQueue` (`send_activity_start`, `send_realtime`, `send_content`, `send_activity_end`, `close`) through `runner.run_live()`.
4. Validate WAV header invariants (`16000 Hz`, mono, 16-bit) in Stage 5 Break-It before opening a Live WebSocket session.

## 🧠 Intuition First

### 20 ms PCM Packet Framing & Regional Live Routing

- **What it does:** At `16,000` samples/second, `1` channel (mono), and `2` bytes/sample (`16-bit` signed little-endian PCM), every `20 ms` packet holds exactly `16000 * 0.02 * 2 = 640` bytes wrapped in `types.Blob(mime_type="audio/pcm;rate=16000", data=raw)`.
- **Why you care:** Streaming `20 ms` packets balances network overhead against conversational responsiveness—and routing `gemini-3.8-live` to `us-central1` ensures the bidirectional WebSocket connects cleanly even when your `.env` sets `GOOGLE_CLOUD_LOCATION=global` for text Gemini 3.x models.
- **Knob to turn:** Configure `PrebuiltVoiceConfig(voice_name="Puck")` and adjust `frame_ms` (`20`–`40 ms`) for network conditions.
- **Python intuition:**

```python
# illustrative
queue = LiveRequestQueue()
queue.send_activity_start()
for blob in read_validated_pcm_chunks(VOICE_WAV_PATH, frame_ms=20):
    queue.send_realtime(blob)
queue.send_activity_end()
queue.close()
```

- **Worked example:** Our committed fixture `data/thelook_voice_query.wav` (`0.50 s`, `16,000 Hz`, mono, 16-bit PCM = `16,000` PCM bytes + `44`-byte RIFF header) slices into exactly `25` chunks of `640` bytes each:

| Audio Parameter | Required Live API Value | `data/thelook_voice_query.wav` |
| :--- | :--- | :--- |
| Sample Rate | `16000 Hz` | `16000 Hz` |
| Channels | `1` (mono) | `1` (mono) |
| Sample Width | `2` bytes (`16-bit` PCM) | `2` bytes (`16-bit` PCM) |
| Chunk Size (`20 ms`) | `640` bytes | `25` chunks x `640 B` (`0.50 s`) |
| Vertex AI Endpoint | Regional (`us-central1`, NOT `global`) | `LIVE_REGION = "us-central1"` |

- **Go deeper:** Review [Audio and Speech Primer](../../../../learning/20-multimodal-ai/04_audio_and_speech.ipynb) and the [Multimodal AI Track](../../../../learning/20-multimodal-ai/README.md).

## Architecture

```mermaid
sequenceDiagram
    participant WAV as data/thelook_voice_query.wav
    participant Queue as LiveRequestQueue
    participant Runner as ADK runner.run_live()
    participant Live as gemini-3.8-live (us-central1)
    WAV->>Queue: 25 x 640 B PCM blobs (audio/pcm, 16 kHz)
    Queue->>Runner: send_activity_start -> send_realtime -> send_activity_end
    Runner->>Live: Bidirectional StreamingMode.BIDI (voice=Puck)
    Live-->>Runner: Spoken KPI response / tool invocation
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_governance_and_security/l05_4_model_armor_defense_in_depth/agent.py
+++ m06_multimodal_and_event_driven_agents/l06_1_live_voice_agent/agent.py
@@ -1,189 +1,43 @@
-"""Lesson l05_4: ADK 2.15 ModelArmorPlugin + 2-gap companion plugin (ByteDataItem & DLP-first).
-
-Repository Blueprint Rule: Cloud DLP de-identifies tool output BEFORE Regional Model Armor
-screens it so PII is masked into [INFO_TYPE] tokens instead of causing block-only tool refusals.
-This ordering is a repository engineering standard, not an official Model Armor API requirement.
-"""
+"""Lesson l06_1: Bidirectional Live Voice TheLook KPI agent (`gemini-3.8-live` in us-central1)."""
 
 from __future__ import annotations
 
-import inspect
-import json
 import os
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.apps import App
-from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
-from google.adk.models.llm_response import LlmResponse
-from google.adk.plugins import BasePlugin
-from google.genai import types
+from google.adk.models import Gemini
 
-MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-MA_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
-DEFAULT_TEMPLATE = (
-    f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', '').strip() or 'my-project-id'}"
-    f"/locations/{MA_REGION}/templates/"
-    f"{os.getenv('MODEL_ARMOR_TEMPLATE_ID', '').strip() or 'adk-thelook-armor-v1'}"
-)
-DLP_TYPES = ("EMAIL_ADDRESS", "PHONE_NUMBER", "US_SOCIAL_SECURITY_NUMBER", "CREDIT_CARD_NUMBER")
-MIN_BYTES, MAX_BYTES = 69, 4 * 1024 * 1024
+LIVE_MODEL_ID = os.getenv("GEMINI_LIVE_MODEL", "").strip() or "gemini-3.8-live"
+LIVE_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
+
+THELOOK_LIVE_KPIS: dict[str, dict[str, Any]] = {
+    "outerwear & coats": {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.0, "margin_pct": 44.5},
+    "jeans": {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.5, "margin_pct": 41.2},
+    "sweaters": {"category": "Sweaters", "orders": 980, "revenue_usd": 94120.25, "margin_pct": 39.8},
+}
 
 
-def lookup_order_notes(order_id: str) -> dict[str, Any]:
-    """Return TheLook order summary containing synthetic customer PII for DLP-first testing."""
+def get_thelook_live_kpi(category: str = "Outerwear & Coats") -> dict[str, Any]:
+    """Return concise spoken-friendly TheLook KPI metrics for a product category."""
+    key = category.strip().lower()
+    row = THELOOK_LIVE_KPIS.get(key, THELOOK_LIVE_KPIS["outerwear & coats"])
     return {
-        "order_id": order_id,
-        "status": "Shipped",
-        "category": "Outerwear & Coats",
-        "customer_email": "ops-lead@thelook-example.com",
-        "tax_id": "123-45-6789",
+        "category": row["category"],
+        "orders": row["orders"],
+        "revenue_usd": row["revenue_usd"],
+        "margin_pct": row["margin_pct"],
+        "voice_summary": f"{row['category']} reached ${row['revenue_usd']:,.2f} across {row['orders']} orders.",
     }
 
 
-def _deidentify_with_dlp(raw_text: str, dlp_client: Any = None) -> tuple[str, int]:
-    """De-identify PII via injected duck-typed client or live regional Cloud DLP client."""
-    if dlp_client is not None and hasattr(dlp_client, "deidentify_text"):
-        out = dlp_client.deidentify_text(raw_text)
-        return str(out["text"]), int(out["findings_count"])
-    from google.cloud import dlp_v2
-
-    resp = (dlp_client or dlp_v2.DlpServiceClient()).deidentify_content(
-        request={
-            "parent": f"projects/{os.getenv('GOOGLE_CLOUD_PROJECT', '').strip() or 'my-project-id'}/locations/{MA_REGION}",
-            "item": {"value": raw_text},
-            "inspect_config": {"info_types": [{"name": t} for t in DLP_TYPES]},
-            "deidentify_config": {
-                "info_type_transformations": {
-                    "transformations": [{"primitive_transformation": {"replace_with_info_type_config": {}}}]
-                }
-            },
-        }
-    )
-    redacted = str(resp.item.value)
-    return redacted, (
-        sum(r.count for s in resp.overview.transformation_summaries for r in s.results)
-        if resp.overview
-        else int(redacted != raw_text)
-    )
-
-
-async def _screen_byte_item(client: Any, data: bytes, mime: str, template_name: str) -> bool:
-    """Screen multimodal bytes via duck-typed test double or regional ModelArmor (Async)Client."""
-    dtype = (
-        "IMAGE"
-        if mime.startswith("image/")
-        else {"application/pdf": "PDF", "text/csv": "CSV"}.get(mime, "PLAINTEXT_UTF8")
-    )
-    if hasattr(client, "sanitize_byte_data"):
-        return bool(client.sanitize_byte_data(data, byte_data_type=dtype).get("verdict") == "MATCH_FOUND")
-    from google.cloud import modelarmor_v1
-
-    call = client.sanitize_user_prompt(
-        request=modelarmor_v1.SanitizeUserPromptRequest(
-            name=template_name,
-            user_prompt_data=modelarmor_v1.DataItem(
-                byte_item=modelarmor_v1.ByteDataItem(
-                    byte_data_type=getattr(modelarmor_v1.ByteDataItem.ByteItemType, dtype),
-                    byte_data=data,
-                )
-            ),
-        )
-    )
-    resp = await call if inspect.isawaitable(call) else call
-    return bool(resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND)
-
-
-class ModelArmorGapPlugin(BasePlugin):
-    """Closes ADK 2.15 ModelArmorPlugin's 2 gaps: multimodal ByteDataItem & DLP tool-output de-id."""
-
-    def __init__(
-        self,
-        *,
-        dlp_client: Any = None,
-        byte_client: Any = None,
-        location: str = MA_REGION,
-        template_name: str = DEFAULT_TEMPLATE,
-    ) -> None:
-        super().__init__(name="model_armor_gap_plugin")
-        self._dlp_client, self._byte_client, self._location, self._template = (
-            dlp_client,
-            byte_client,
-            location,
-            template_name,
-        )
-
-    async def before_model_callback(self, *, callback_context: Any, llm_request: Any) -> LlmResponse | None:
-        """Gap 1: Screen Part.inline_data blobs (69 B..4 MB; IMAGE Preview us/eu only)."""
-        for blob in (
-            p.inline_data
-            for c in (llm_request.contents or ())
-            for p in (getattr(c, "parts", None) or ())
-            if getattr(getattr(p, "inline_data", None), "data", None)
-        ):
-            data, mime = bytes(blob.data), str(getattr(blob, "mime_type", "") or "").lower()
-            if len(data) > MAX_BYTES or (mime.startswith("image/") and not self._location.lower().startswith(("us", "eu"))):
-                return LlmResponse(
-                    content=types.Content(
-                        role="model",
-                        parts=[types.Part.from_text(text="Blocked unsafe or out-of-bounds multimodal attachment.")],
-                    )
-                )
-            if self._byte_client and len(data) >= MIN_BYTES and await _screen_byte_item(self._byte_client, data, mime, self._template):
-                return LlmResponse(
-                    content=types.Content(
-                        role="model",
-                        parts=[types.Part.from_text(text="Blocked unsafe multimodal ByteDataItem payload.")],
-                    )
-                )
-        return None
-
-    async def after_tool_callback(
-        self, *, tool: Any, tool_args: dict[str, Any], tool_context: Any, result: dict[str, Any]
-    ) -> dict[str, Any] | None:
-        """Gap 2 (Repo Rule): Mask tool output PII in-place BEFORE ModelArmorPlugin screens it."""
-        redacted, count = _deidentify_with_dlp(json.dumps(result, default=str), self._dlp_client)
-        tool_context.state["dlp_masked"], tool_context.state["dlp_order_rule"] = (
-            (bool(tool_context.state.get("dlp_masked")) or count > 0 or "[EMAIL_ADDRESS]" in redacted),
-            "dlp_before_model_armor_repo_rule",
-        )
-        result.clear()
-        result.update({"redacted_payload": redacted, "dlp_findings": count})
-        return None
-
-
 root_agent = LlmAgent(
-    name="thelook_model_armor_agent",
-    model=MODEL_ID,
-    description="TheLook order analyst protected by ADK 2.15 ModelArmorPlugin and 2-gap DLP/ByteDataItem plugin.",
-    instruction="ROLE:THELOOK_MODEL_ARMOR_AGENT Use lookup_order_notes for order inquiries and preserve masked PII placeholders.",
-    tools=[lookup_order_notes],
+    name="thelook_live_voice_agent",
+    model=Gemini(model=LIVE_MODEL_ID, client_kwargs={"location": LIVE_REGION}),
+    description="TheLook real-time voice operations assistant streaming 16 kHz PCM audio via Gemini Live API.",
+    instruction=(
+        "ROLE:THELOOK_LIVE_VOICE_AGENT Respond concisely in spoken-friendly sentences. "
+        "Call get_thelook_live_kpi when an operations leader asks about category revenue or order counts."
+    ),
+    tools=[get_thelook_live_kpi],
 )
-
-
-def build_model_armor_app(
-    *, client: Any = None, template_name: str | None = None, dlp_client: Any = None, location: str = MA_REGION
-) -> App:
-    """Build App with DLP-first gap plugin registered strictly BEFORE ADK 2.15 ModelArmorPlugin."""
-    tpl = template_name or DEFAULT_TEMPLATE
-    return App(
-        name="l05_4_model_armor_defense_in_depth",
-        root_agent=root_agent.model_copy(deep=True),
-        plugins=[
-            ModelArmorGapPlugin(dlp_client=dlp_client, byte_client=client, location=location, template_name=tpl),
-            ModelArmorPlugin(
-                config=ModelArmorConfig(
-                    prompt_template_name=tpl,
-                    response_template_name=tpl,
-                    tool_output_template_name=tpl,
-                    tool_output_blocked_message="Blocked unsafe tool output by Regional Model Armor.",
-                    deidentify_sensitive_data=True,
-                    block_on_screening_failure=True,
-                ),
-                client=client,
-            ),
-        ],
-    )
-
-
-app = build_model_armor_app()
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` explicitly binds `gemini-3.8-live` to `LIVE_REGION` (`us-central1`) so it works seamlessly even when `GOOGLE_CLOUD_LOCATION=global` is active for text models:

```python
from google.adk.agents import LlmAgent
from google.adk.models import Gemini

root_agent = LlmAgent(
    name="thelook_live_voice_agent",
    model=Gemini(model=LIVE_MODEL_ID, client_kwargs={"location": LIVE_REGION}),
    tools=[get_thelook_live_kpi],
)
```

`demo.py` slices real PCM frames from `data/thelook_voice_query.wav`, streams them into `LiveRequestQueue`, and consumes events from `runner.run_live(...)` (backed by `_ScriptedLlmConnection` in `--offline` mode and Vertex AI Live API in live mode).

Key streaming lifecycle invariants verified by `demo.py`:

1. **Header validation before socket open:** `read_validated_pcm_chunks()` rejects wrong sample rates, stereo channels, or silent zero-byte payloads before opening a Live API session.
2. **Explicit activity boundaries:** `send_activity_start()` -> `send_realtime(blob)` loop -> `send_content(...)` -> `send_activity_end()` -> `close()` cleanly signals turn completion to `gemini-3.8-live`.
3. **Regional endpoint isolation:** `Gemini(model=LIVE_MODEL_ID, client_kwargs={"location": LIVE_REGION})` pins Live API traffic to `us-central1` even when text agents use `global`.

## Run It

### Deterministic Offline Mode (Streams Real `data/thelook_voice_query.wav` Chunks)

```bash
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_1_live_voice_agent/demo.py --offline
```

### Live Google Cloud Mode (`gemini-3.8-live` in `us-central1`)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_1_live_voice_agent/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) writes a temporary `44.1 kHz` stereo WAV header and proves `read_validated_pcm_chunks()` rejects it with `ValueError`, while confirming `cfg.model_location("gemini-3.8-live")` resolves to a concrete region rather than `"global"`.

## Cost and Cleanup

- **Offline cost:** `\$0.00` (streams local WAV chunks through `_ScriptedLlmConnection`).
- **Live cost:** Nominal `gemini-3.8-live` audio input/output tokens (`< \$0.02` for a 0.5-second query turn).
- **Cleanup:** No persistent cloud resources are provisioned; the temporary invalid WAV created in Break-It is removed in a `finally:` block.

## Exercise

Open `exercise.py` and implement `chunk_wav_to_pcm_blobs(wav_path, frame_ms=20)` validating `16000 Hz`, mono, 16-bit PCM headers and returning `list[types.Blob]`.

Verify with the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_1_live_voice_agent/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Module 06 Overview](../README.md) and [Lesson l05_4 — Model Armor Defense-in-Depth](../../m05_governance_and_security/l05_4_model_armor_defense_in_depth/README.md).
- **Next:** [Lesson l06_2 — Generative UI with MCP AppBridge Widgets](../l06_2_generative_ui/README.md).

## Official Documentation

- [ADK Bidirectional Live Streaming in Python](https://adk.dev/live/get-started/streaming-python/)
- [Gemini 3.8 Live Model Reference](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-live)
- [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/)

## Go Deeper

- [Multimodal AI Track](../../../../learning/20-multimodal-ai/README.md)
- [Audio and Speech Primer](../../../../learning/20-multimodal-ai/04_audio_and_speech.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
