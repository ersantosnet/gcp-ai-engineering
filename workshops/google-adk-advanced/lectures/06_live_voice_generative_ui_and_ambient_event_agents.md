# Lecture 06 — Live Voice Streaming, Generative UI (A2UI), and Ambient Event Agents

- **Module Alignment:** `m06_multimodal_and_event_driven_agents`
- **Lessons Covered:** `l06_1_live_voice_agent`, `l06_2_generative_ui`, `l06_3_ambient_agents_pubsub_eventarc`
- **Google Cloud Services:** Vertex AI Gemini Live API (`gemini-3.8-live` on **`GOOGLE_CLOUD_REGION=us-central1`**, regional!), Cloud Pub/Sub (`adk-thelook-ambient-events`), Eventarc Message Bus, Cloud Run IAM OIDC Push, `adk web` MCP Widget Renderer
- **Companion Navigation:** [Workshop README](../README.md) | [ADR 06](../architectures/06_live_voice_a2ui_and_ambient_triggers_topology.md) | [Cheatsheet 07](../cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md) | [Deck 03](../slides/03_zero_trust_governance_multimodal_and_capstone_deck.md)

## 1. Engineering Problem & Production Stakes

Enterprise users do not live exclusively inside synchronous chat text boxes. A VP of Merchandising commuting between stores wants to ask spoken questions and interrupt mid-sentence when hearing an unexpected return spike; a category manager inspecting margin outliers wants interactive structured KPI cards instead of brittle Markdown walls; and an operations center needs an autonomous triage agent that wakes up automatically on Cloud Pub/Sub and Eventarc anomalies at 02:00 with cryptographic OIDC verification. Shipping all three surfaces naively causes three painful production failures:

1. **Regional Routing Errors, Silent Dummy Audio, and Unbounded Voice Context Growth:** Unlike GA text models (`gemini-3.8-flash`, `gemini-4-argon`), **`gemini-3.8-live`** runs on **regional** Vertex AI endpoints (`GOOGLE_CLOUD_REGION=us-central1`, NOT `global`). Teams that reuse a single `GOOGLE_CLOUD_LOCATION=global` variable break live WebSocket handshakes immediately. Worse, legacy voice tests streamed zero-byte silent PCM (`b"\x00\x00" * 320`) that never validated real speech framing, while long voice sessions without `context_window_compression` accumulate `25` audio tokens per second quadratically until session limits drop the call mid-briefing.
2. **XSS and Broken Layouts from Raw LLM-Generated HTML:** Asking an LLM to emit `<div style="...">` or inline JavaScript to draw interactive dashboards opens Cross-Site Scripting (XSS) vulnerabilities and inconsistent UI failures across web and mobile clients. Declarative **Generative UI (A2UI)** solves this by emitting typed `UiWidget(id, provider, payload)` events rendered by trusted host-side MCP UI templates inside `adk web`.
3. **Unauthenticated Webhook Abuse and Infinite Retry Loops on Ambient Agents:** Exposing an agent webhook to Pub/Sub or Eventarc without strict OIDC JWT audience validation (`--trigger_oidc_audience`) lets any attacker with the URL burn unlimited Gemini tokens via spoofed HTTP `POST` requests. Conversely, setting Pub/Sub `ack_deadline_seconds` below Cloud Run cold-start p95 (`~2.3 s`) triggers duplicate deliveries and double-billed LLM invocations.

Module 06 resolves all three failure modes with ADK `2.15.0`'s bidirectional `LiveRequestQueue` + real `16 kHz` WAV streaming (`l06_1`), `UiWidget` + MCP widget provider (`l06_2`), and OIDC-authenticated `--trigger_sources pubsub,eventarc` ambient agents (`l06_3`).

## 2. Core Mental Model & First Principles

### Principle 1: Full-Duplex Bidirectional Streaming vs. Turn-Based Request/Response

Turn-based `Runner.run_async()` operates as a half-duplex loop: the client sends a complete message, waits for the model and tools to finish, and receives a final response. Bidirectional voice (`Runner.run_live()` with `StreamingMode.BIDI`) replaces that loop with two concurrent asynchronous coroutines connected to a persistent WebSocket session:

- **Upstream Producer (`LiveRequestQueue`):** Streams continuous `16 kHz` mono 16-bit PCM audio frames (`queue.send_realtime(types.Blob(data=pcm, mime_type="audio/pcm;rate=16000"))`) or text interruptions (`queue.send_content(...)`) while the model may still be speaking.
- **Downstream Consumer (`async for event in runner.run_live(...)`):** Receives interleaved native audio frames, synchronized `input_audio_transcription` / `output_audio_transcription` text, tool execution requests, and interruption signals when server-side Voice Activity Detection (VAD) detects user barge-in.

Two `RunConfig` switches make live sessions production-grade:
1. **`context_window_compression`:** Applies a sliding window over aging audio frames so a 30-minute executive briefing never hits WebSocket context exhaustion or quadratic token escalation.
2. **`session_resumption`:** Re-attaches transparently across transient network hiccups without losing conversational state.

### Principle 2: Declarative Data vs. Trusted Renderer Separation (A2UI)

Generative UI in ADK `2.15.0` strictly separates **what to show** (structured JSON `payload` emitted by a tool) from **how to render it** (trusted UI component templates exposed by an MCP widget provider at `ui://...`):

- A tool calls `tool_context.render_ui_widget(UiWidget(id="...", provider="mcp", payload={"resource_uri": "ui://thelook/kpi-card", ...}))`.
- ADK emits a typed `UiWidget` event onto the session stream, enforcing unique widget IDs per session (duplicate IDs raise `ValueError` immediately to prevent silent UI overwrites).
- `adk web` fetches the declared component template from the MCP provider and hydrates it safely with structured JSON — zero raw `<script>` tags, zero `innerHTML` injection, and zero native browser alert/confirm dialogs.

### Principle 3: Headless Ambient Agents with Cryptographic OIDC Push Verification

Ambient agents invert the interaction model: **cloud events** (a BigQuery inventory anomaly published to Pub/Sub `adk-thelook-ambient-events`, or a Cloud Storage report arrival routed via Eventarc) become the prompt trigger. ADK `2.15.0`'s built-in `TriggerRouter` (`--trigger_sources pubsub,eventarc`) mounts two native endpoints:
- `POST /apps/{app_name}/trigger/pubsub`
- `POST /apps/{app_name}/trigger/eventarc`

Before a single token is sent to Vertex AI, `TriggerRouter` validates the Google-signed OIDC bearer JWT in the `Authorization` header:
1. Verifies cryptographic signature against Google's JWKS keys.
2. Verifies `aud` matches `--trigger_oidc_audience` verbatim.
3. Optionally restricts `email` to the exact service account allowlist in `--trigger_oidc_service_accounts`.
4. Rejects unauthenticated or forged requests immediately with **`HTTP 401`** — and fails closed at server startup (`ValueError`) if no OIDC verifier is configured!

## 3. Intuition & One Worked Quantitative Example

### Operational Sizing Rule: Native Audio Token Economics & Compression Impact

Under **Gemini Live API (`gemini-3.8-live`)**, audio is tokenized at approximately **`25` audio tokens per second** in each direction (`adk_lab/pricing.json`, retrieved `2026-11-24`: `\$3.00 / 1M` input audio tokens, `\$12.00 / 1M` output audio tokens, `\$0.75 / 1M` input text, `\$3.75 / 1M` output text):

```python
def live_voice_session_usd(
    duration_sec: int,
    audio_tok_per_sec: int = 25,
    text_in_tok: int = 2_000,
    text_out_tok: int = 500,
) -> dict[str, float]:
    """Estimate gemini-3.8-live audio + text control token cost for a voice briefing."""
    audio_tok = duration_sec * audio_tok_per_sec
    audio_in = (audio_tok / 1_000_000.0) * 3.00
    audio_out = (audio_tok / 1_000_000.0) * 12.00
    text_ctrl = (text_in_tok * 0.75 + text_out_tok * 3.75) / 1_000_000.0
    return {"audio_in": audio_in, "audio_out": audio_out, "text_ctrl": text_ctrl, "total": audio_in + audio_out + text_ctrl}
```

For multimodal tokenization, audio framing, and speech-model latency fundamentals, consult [`learning/20-multimodal-ai/04_audio_and_speech.ipynb`](../../../learning/20-multimodal-ai/04_audio_and_speech.ipynb) and [`learning/20-multimodal-ai/06_scale_on_gcp_gemini_multimodal.ipynb`](../../../learning/20-multimodal-ai/06_scale_on_gcp_gemini_multimodal.ipynb).

### Worked Numerical Calculation (5-Minute Voice Briefing + Compression & Trigger Latency)

**Part A — 5-Minute (`300 s`) Executive Voice Briefing on `gemini-3.8-live` (`us-central1`):**
1. **Audio Tokens Generated:** `300 s * 25 audio tokens/s` = **`7,500` input audio tokens** (executive speaking) + **`7,500` output audio tokens** (agent speaking).
2. **Input Audio Spend (`\$3.00 / 1M`):** `7,500 / 1,000,000 * 3.00` = **`\$0.0225`**.
3. **Output Audio Spend (`\$12.00 / 1M`):** `7,500 / 1,000,000 * 12.00` = **`\$0.0900`**.
4. **Audio Subtotal:** `\$0.0225 + \$0.0900` = **`\$0.1125`** (notice output audio represents **`80%`** of audio cost because output audio is priced `4x` higher than input audio — keep spoken responses crisp and pair detailed tables with A2UI `UiWidget` cards!).
5. **Text Control & Tool-Schema Tokens (`2,000` in / `500` out):** `(2,000 * 0.75 + 500 * 3.75) / 1,000,000` = **`\$0.003375`** (`\$0.0034`).
6. **Total 5-Minute Voice Session Cost:** `\$0.1125 + \$0.0034` = **`\$0.1159`** (~`11.6` cents per 5-minute executive call).
7. **Context Window Compression Threshold Impact:** Without sliding-window compression, a `30`-minute operations war-room call accumulates `45,000` audio tokens per side (`90,000` total) plus tool payloads, rapidly degrading latency and approaching session ceilings. Enabling `ContextWindowCompressionConfig(sliding_window=SlidingWindow())` caps retained audio history to the active sliding window, stabilizing turn latency and keeping long calls reliable.

**Part B — Ambient OIDC Push Latency Profile (`Pub/Sub` & `Eventarc` -> `/apps/{app}/trigger/*`):**
- Warm Cloud Run instance: Pub/Sub push `p50 = 180 ms` (`p95 = 340 ms`); Eventarc CloudEvent `p50 = 220 ms` (`p95 = 410 ms`).
- Cold-start Cloud Run instance: Pub/Sub `p50 = 1,240 ms` (`p95 = 2,150 ms`); Eventarc `p50 = 1,310 ms` (`p95 = 2,290 ms`).
- Setting `ack_deadline_seconds = 30` in `infra/main.tf` provides a `> 13x` safety margin above `p95` cold-start trigger delivery plus LLM triage time.

![Module 06: Gemini 3.8 Live Voice Cost Split and Ambient OIDC Push Trigger Latency](../assets/06_live_audio_bandwidth_and_ambient_trigger_profile.png)

## 4. ADK `2.15.0` Internals & API Surface

### 4.1 Bidirectional Live Streaming Surface (`l06_1`)

| Symbol / Field | Exact ADK `2.15.0` Path | Configuration & Invariants |
| :--- | :--- | :--- |
| **`LiveRequestQueue`** | `google.adk.agents` | Methods: `send_realtime(blob: types.Blob)`, `send_content(content: types.Content)`, `close()` |
| **`StreamingMode.BIDI`** | `google.adk.agents.run_config` | Required on `RunConfig(streaming_mode=StreamingMode.BIDI)` for `runner.run_live()` |
| **`RunConfig` Live Audio Fields** | `google.adk.agents.RunConfig` | `speech_config`, `response_modalities`, `input_audio_transcription`, `output_audio_transcription`, `realtime_input_config`, `explicit_vad_signal`, `context_window_compression`, `session_resumption`, `save_live_blob`, `save_live_audio` |
| **Deterministic WAV Fixture** | `data/thelook_voice_query.wav` | Real `16 kHz`, mono, `16`-bit PCM WAV streamed in chunks (replaces legacy zero-byte dummy audio); works live on `gemini-3.8-live` (`us-central1`) and offline on `ScriptedLlm` `run_live` |

### 4.2 Generative UI / A2UI (`l06_2`)

- **`UiWidget`** (`google.adk.events.ui_widget`): Pydantic model with `id: str`, `provider: str` (`"mcp"`), and `payload: dict[str, Any]` (`{"resource_uri": "ui://...", ...}`).
- **`tool_context.render_ui_widget(widget)`:** Registers and emits the widget event cleanly for `adk web`. Attempting to render two widgets with the same `id` in one session raises **`ValueError`** deterministically (verified in `l06_2` Break-It).

### 4.3 Ambient Agent Trigger Surface (`l06_3`)

| Flag / Route | Exact ADK `2.15.0` Behavior |
| :--- | :--- |
| `--trigger_sources pubsub,eventarc` | Activates ADK's `TriggerRouter` on `adk api_server` and Cloud Run deployments |
| `--trigger_oidc_audience <URL>` | Mandatory expected JWT `aud` claim; missing verifier raises `ValueError` at startup |
| `--trigger_oidc_service_accounts <SA>` | Optional comma-separated allowlist of authorized push invoker service accounts |
| `POST /apps/{app_name}/trigger/pubsub` | Decodes Pub/Sub push envelope (`message.data` base64), validates OIDC JWT, invokes agent headlessly |
| `POST /apps/{app_name}/trigger/eventarc` | Decodes CloudEvents headers & JSON body, validates OIDC JWT, invokes agent headlessly |

## 5. Google Cloud Reference Architecture & Dataflow

Notice the explicit location split in Module 06: **`gemini-3.8-live`**, Pub/Sub (`adk-thelook-ambient-events`), Eventarc (`google_eventarc_message_bus.ambient_events`), and Cloud Run ALL reside on **`GOOGLE_CLOUD_REGION=us-central1`**, while non-live analytical sub-agents continue targeting `GOOGLE_CLOUD_LOCATION=global`.

```mermaid
flowchart TD
    subgraph VoicePlane["1. Live Voice Plane (us-central1 Regional)"]
        MIC["Executive Client /<br/>thelook_voice_query.wav (16 kHz PCM)"] --> LQ["LiveRequestQueue"]
        LQ <--> LIVE["Runner.run_live() (StreamingMode.BIDI)<br/>gemini-3.8-live (us-central1 ONLY)<br/>Context Compression + Audio Transcription"]
    end

    subgraph A2UIPlane["2. Generative UI Plane (adk web, 127.0.0.1:8000)"]
        UIAGENT["ADK Agent + MCP Widget Provider"] -->|"UiWidget(id, provider='mcp')"| ADKWEB["adk web Safe Component Renderer<br/>(ui://thelook/kpi-card)"]
    end

    subgraph AmbientPlane["3. Ambient Event Plane (infra/main.tf, us-central1)"]
        PS["Pub/Sub Topic<br/>adk-thelook-ambient-events<br/>(24h retention, 30s ack)"] -->|"HTTPS Push + OIDC JWT"| TRIG["ADK TriggerRouter<br/>/apps/{app}/trigger/pubsub &amp; /eventarc<br/>OIDC aud + SA Verification"]
        EA["Eventarc Message Bus"] -->|"CloudEvent + OIDC JWT"| TRIG
        TRIG -->|"200 Verified (401 Unauth)"| AMBAG["Headless TheLook Triage Agent<br/>(RunConfig max_llm_calls &gt;= 20)"]
        AMBAG --> BQ["BigQuery agent_events &amp; Triage Report"]
    end
```

### Live Barge-In & Ambient OIDC Push Sequence

```mermaid
sequenceDiagram
    participant Voice as 16 kHz PCM Client
    participant Live as Runner.run_live() (gemini-3.8-live, us-central1)
    participant Push as Pub/Sub / Eventarc Push
    participant Router as ADK TriggerRouter (OIDC Verifier)
    participant Agent as Ambient Triage Agent

    Voice->>Live: send_realtime(audio/pcm rate=16000) chunk stream
    Live-->>Voice: Stream native audio + output_audio_transcription
    Voice->>Live: Executive interrupts mid-sentence (VAD barge-in)
    Live-->>Voice: Cancel stale audio frames + answer follow-up question
    Live->>Live: Apply sliding-window context_window_compression

    Push->>Router: POST /apps/thelook_ambient/trigger/pubsub (Bearer OIDC JWT)
    Router->>Router: Verify JWT signature, aud == trigger_oidc_audience, SA allowlist
    alt Valid OIDC JWT
        Router->>Agent: Invoke agent with decoded anomaly JSON
        Agent-->>Router: Triage decision (event.is_final_response() == True)
        Router-->>Push: HTTP 200 OK (acknowledges message within 30s deadline)
    else Missing or forged bearer token
        Router-->>Push: HTTP 401 Unauthorized (zero LLM spend incurred)
    end
```

## 6. Annotated Production Code Walkthrough

### 6.1 Deterministic Prerecorded WAV Live Voice Runner (`l06_1`)

```python
import asyncio
import os
import wave
from pathlib import Path

from google.adk.agents import LiveRequestQueue, LlmAgent, RunConfig
from google.adk.agents.run_config import StreamingMode
from google.adk.models.google_llm import Gemini
from google.adk.runners import Runner
from google.genai import types

# gemini-3.8-live MUST bind to regional GOOGLE_CLOUD_REGION (e.g., us-central1), NOT global!
LIVE_REGION = os.getenv("GOOGLE_CLOUD_REGION", "us-central1")

voice_agent = LlmAgent(
    name="thelook_voice_briefing_agent",
    model=Gemini(model="gemini-3.8-live", client_kwargs={"location": LIVE_REGION}),
    instruction="Deliver crisp, spoken TheLook KPI summaries under 20 seconds so output audio spend stays lean.",
)

live_run_config = RunConfig(
    streaming_mode=StreamingMode.BIDI,
    response_modalities=["AUDIO"],
    input_audio_transcription=types.AudioTranscriptionConfig(),
    output_audio_transcription=types.AudioTranscriptionConfig(),
    context_window_compression=types.ContextWindowCompressionConfig(
        sliding_window=types.SlidingWindow(),
    ),
    session_resumption=types.SessionResumptionConfig(),
)


async def stream_wav_to_live_queue(wav_path: Path, queue: LiveRequestQueue, chunk_bytes: int = 3200) -> None:
    """Stream 16 kHz mono 16-bit PCM chunks deterministically into LiveRequestQueue."""
    with wave.open(str(wav_path), "rb") as wf:
        assert wf.getframerate() == 16_000 and wf.getnchannels() == 1 and wf.getsampwidth() == 2
        while data := wf.readframes(chunk_bytes // 2):
            queue.send_realtime(types.Blob(data=data, mime_type="audio/pcm;rate=16000"))
            await asyncio.sleep(0.02)
    queue.close()


async def run_voice_briefing_session(runner: Runner, user_id: str, session_id: str, wav_path: Path) -> list[str]:
    """Run upstream PCM producer concurrently with downstream runner.run_live() consumer."""
    queue = LiveRequestQueue()
    transcripts: list[str] = []

    async def _consume() -> None:
        async for event in runner.run_live(
            user_id=user_id,
            session_id=session_id,
            live_request_queue=queue,
            run_config=live_run_config,
        ):
            if event.output_transcription and event.output_transcription.text:
                transcripts.append(event.output_transcription.text)
            if event.turn_complete:
                break

    await asyncio.gather(stream_wav_to_live_queue(wav_path, queue), _consume())
    return transcripts
```

### 6.2 Safe Generative UI Widget Tool & MCP Provider Contract (`l06_2`)

```python
from google.adk.events.ui_widget import UiWidget
from google.adk.tools import ToolContext


def render_thelook_kpi_card(
    region: str,
    revenue_usd: float,
    gross_margin_pct: float,
    tool_context: ToolContext,
) -> dict[str, object]:
    """Emit a declarative MCP UiWidget rendered natively inside adk web."""
    widget_id = f"kpi-card-{region.lower()}"
    widget = UiWidget(
        id=widget_id,
        provider="mcp",
        payload={
            "resource_uri": "ui://thelook/kpi-summary-card",
            "region": region,
            "revenue_usd": round(revenue_usd, 2),
            "gross_margin_pct": round(gross_margin_pct, 2),
            "currency": "USD",
        },
    )
    tool_context.render_ui_widget(widget)
    return {"status": "rendered", "widget_id": widget_id}
```

Every MCP UI widget provider exposes a deterministic `ui://...` resource manifest consumed by `adk web`:

| Field in `UiWidget` | Type & Example | Client Renderer Security Contract |
| :--- | :--- | :--- |
| `id` | `"kpi-card-emea"` | Must be unique per session; duplicate IDs raise `ValueError` |
| `provider` | `"mcp"` | Binds widget resolution to an allowlisted MCP UI server |
| `payload.resource_uri` | `"ui://thelook/kpi-summary-card"` | Selects pre-audited component template (zero arbitrary LLM scripts) |
| `payload.*` | Numeric KPI fields (`revenue_usd`, `gross_margin_pct`) | Rendered strictly via safe DOM text nodes (`0` `innerHTML`, `0` native dialogs) |

### 6.3 Launching OIDC-Authenticated Ambient Triggers & CloudEvent Anatomy (`l06_3`)

```bash
# Local loopback verification on Cloudtop (auto-forwarded by VS Code Remote SSH)
uv run --directory workshops/google-adk-advanced adk api_server \
  --host 127.0.0.1 --port 8000 \
  --trigger_sources pubsub,eventarc \
  --trigger_oidc_audience "https://thelook-ambient-agent.run.app" \
  --trigger_oidc_service_accounts "pubsub-invoker@your-gcp-project-id.iam.gserviceaccount.com" \
  workshops/google-adk-advanced/m06_multimodal_and_event_driven_agents

# Create Pub/Sub push subscription with keyless OIDC token generation (us-central1)
gcloud pubsub subscriptions create adk-thelook-ambient-push \
  --topic=adk-thelook-ambient-events \
  --push-endpoint="https://thelook-ambient-agent.run.app/apps/l06_3_ambient_agents_pubsub_eventarc/trigger/pubsub" \
  --push-auth-service-account="pubsub-invoker@your-gcp-project-id.iam.gserviceaccount.com" \
  --push-auth-token-audience="https://thelook-ambient-agent.run.app" \
  --ack-deadline=30
```

**CloudEvent Push Payload Delivered to `POST /apps/{app_name}/trigger/eventarc`:**

```json
{
  "specversion": "1.0",
  "id": "evt-thelook-2026-11-25-001",
  "source": "//eventarc.googleapis.com/projects/PROJECT_ID/locations/us-central1/messageBuses/adk-thelook-ambient-bus",
  "type": "com.thelook.analytics.return_spike.v1",
  "datacontenttype": "application/json",
  "data": {
    "region": "EMEA",
    "category": "Outerwear & Coats",
    "return_rate_pct": 19.4,
    "threshold_pct": 12.0
  }
}
```

### 6.4 Production Resilience Checklist for Multimodal & Event-Driven Agents

1. **Test real PCM audio framing in CI:** Always stream `data/thelook_voice_query.wav` (`16 kHz`, mono, 16-bit PCM) rather than zero-byte arrays so frame chunking and VAD transitions are exercised genuinely.
2. **Idempotent ambient triage handlers:** Key downstream BigQuery/GCS writes by Pub/Sub `message_id` or CloudEvent `id` so at-least-once push retries never emit duplicate incident alerts.
3. **Dead-letter topic backstop:** Pair every Pub/Sub push subscription with a dead-letter topic (`max_delivery_attempts = 5`) so malformed events cannot cause infinite LLM retry billing.
4. **Separate regional voice from global text:** Never merge `GOOGLE_CLOUD_REGION=us-central1` (`gemini-3.8-live`) into `GOOGLE_CLOUD_LOCATION=global` (`gemini-3.8-flash`).

### 6.5 `StreamingMode` & Live Voice VAD/Compression Tuning Matrix

| `RunConfig` Parameter | Valid Options | Recommended Setting for TheLook Voice | Impact When Misconfigured |
| :--- | :--- | :--- | :--- |
| `streaming_mode` | `NONE`, `SSE`, `BIDI` | `StreamingMode.BIDI` (`l06_1`), `SSE` (`l06_2`), `NONE` (`l06_3`) | Calling `run_live()` without `BIDI` fails WebSocket negotiation |
| `response_modalities` | `["AUDIO"]`, `["TEXT"]` | `["AUDIO"]` with `output_audio_transcription` enabled | Returning both audio and verbose text duplicates payload overhead |
| `explicit_vad_signal` | `bool` | `False` (server VAD) for hands-free; `True` for push-to-talk | Mismatched VAD cuts off quiet speakers or delays turn completion |
| `context_window_compression` | `ContextWindowCompressionConfig` | Enabled (`SlidingWindow()`) on all live sessions | Calls exceeding several minutes disconnect on context ceiling |
| `session_resumption` | `SessionResumptionConfig` | Enabled for mobile / cellular executives | Transient Wi-Fi handoffs wipe conversation history |

### 6.6 Provisioned Pub/Sub & Eventarc Foundation (`infra/main.tf`)

The workshop Terraform root provisions the regional ambient messaging backbone (`us-central1`) with bounded 24-hour message retention and a `30s` acknowledgment deadline exceeding Cloud Run cold-start p95 (`~2.3 s`):

```hcl
resource "google_pubsub_topic" "ambient_events" {
  project = var.project_id
  name    = var.ambient_pubsub_topic_id
  labels  = module.base.common_labels
}

resource "google_pubsub_subscription" "ambient_events_sub" {
  project                    = var.project_id
  name                       = var.ambient_pubsub_subscription_id
  topic                      = google_pubsub_topic.ambient_events.id
  message_retention_duration = "86400s"
  ack_deadline_seconds       = 30
  labels                     = module.base.common_labels
}

resource "google_eventarc_message_bus" "ambient_events" {
  project        = var.project_id
  location       = var.region
  message_bus_id = "adk-thelook-ambient-bus"
  labels         = module.base.common_labels
}
```

### 6.7 Automated `TriggerRouter` OIDC Verification & Voice Duration Cost Scaling

Every ambient deployment test in `tests/` verifies both the authenticated (`200`) and unauthenticated (`401`) code paths before shipping to Cloud Run:

```python
# Verify fail-closed OIDC enforcement on /apps/{app_name}/trigger/pubsub (l06_3)
unauth_resp = client.post("/apps/l06_3_ambient_agents_pubsub_eventarc/trigger/pubsub", json={"message": {"data": "e30="}})
assert unauth_resp.status_code == 401

auth_resp = client.post(
    "/apps/l06_3_ambient_agents_pubsub_eventarc/trigger/pubsub",
    headers={"Authorization": f"Bearer {valid_oidc_jwt}"},
    json={"message": {"data": encoded_anomaly_payload}},
)
assert auth_resp.status_code == 200
```

| Voice Call Duration (`gemini-3.8-live`, `us-central1`) | Audio Tokens (Each Direction) | Input Audio (`\$3/1M`) | Output Audio (`\$12/1M`) | Audio Subtotal | Compression Required? |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`2` min (`120 s`)** Quick Check | `3,000` | `\$0.0090` | `\$0.0360` | `\$0.0450` | Recommended |
| **`5` min (`300 s`)** Briefing | `7,500` | `\$0.0225` | `\$0.0900` | `\$0.1125` | Recommended |
| **`15` min (`900 s`)** Deep Review | `22,500` | `\$0.0675` | `\$0.2700` | `\$0.3375` | **Mandatory** |
| **`30` min (`1,800 s`)** War Room | `45,000` | `\$0.1350` | `\$0.5400` | `\$0.6750` | **Mandatory** |

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

| Failure Mode | Symptom Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- | :--- |
| **`gemini-3.8-live` WebSocket fails (`l06_1` Break-It)** | Connection rejected or model not found | Routed Live API client to `GOOGLE_CLOUD_LOCATION=global` | Explicitly bind `gemini-3.8-live` to regional `GOOGLE_CLOUD_REGION=us-central1` |
| **Unbounded audio session disconnect** | Call drops after several minutes with token limit error | Omitted `context_window_compression` on `RunConfig` | Enable `ContextWindowCompressionConfig(sliding_window=SlidingWindow())` |
| **Duplicate `UiWidget.id` error (`l06_2` Break-It)** | `ValueError` raised inside `render_ui_widget()` | Tool reused static `id="kpi-card"` across two regions in one session | Derive unique deterministic IDs (e.g., `f"kpi-card-{region}-{seq}"`) |
| **Unauthenticated push reaches agent (`l06_3` Break-It)** | Security probe expects `HTTP 401`, or startup raises `ValueError` | Omitted `--trigger_oidc_audience` or deployed Cloud Run with public ingress | Always configure `--trigger_oidc_audience`, `--trigger_oidc_service_accounts`, and `--no-allow-unauthenticated` |
| **Duplicate Pub/Sub LLM invocations** | Same anomaly triaged twice in `agent_events` | Pub/Sub `ack_deadline_seconds` shorter than cold start + LLM turn | Keep `ack_deadline_seconds = 30`, make triage writes idempotent on `message_id`, and attach a dead-letter topic |
| **Legacy `ParallelAgent` breaks `run_live()`** | Audio session fails under deprecated 1.x `ParallelAgent` | `ParallelAgent` is incompatible with `run_live()` in ADK `2.15.0` | Use `LlmAgent` / `BaseAgent` / ADK `2.15.0` `Workflow` |

## 8. Architectural Decision Matrix, Security & Cost Controls

| Interaction Surface | Transport & Model Location | Cost Driver & Bound | Primary Security Control |
| :--- | :--- | :--- | :--- |
| **Executive Voice Briefings (`l06_1`)** | `StreamingMode.BIDI` WebSocket on **`us-central1`** (`gemini-3.8-live`) | Output audio (`\$12/1M`, `80%` of audio bill); keep voice concise + enable compression | Regional IAM + idle session timeout + `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` |
| **Interactive KPI Cards (`l06_2`)** | `UiWidget(provider="mcp")` in `adk web` (`127.0.0.1:8000`) | Standard text pricing (`\$0.75/\$3.75` on `gemini-3.8-flash`) | Declarative JSON only — zero raw LLM HTML/JS and zero native browser dialogs |
| **Autonomous Anomaly Triage (`l06_3`)** | Pub/Sub & Eventarc HTTPS push -> `/apps/{app}/trigger/*` | `RunConfig(max_llm_calls >= 20)` + Pub/Sub DLQ retry cap | Mandatory `--trigger_oidc_audience` + `--trigger_oidc_service_accounts` (`401` fail-closed) |

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Review Questions

1. **Voice Briefing Cost Optimization:** A 10-minute executive voice call on `gemini-3.8-live` streams `25` audio tokens/sec in both directions. What is the audio-only cost, and which single prompting change saves the most money?

<details>
<summary>Worked Solution</summary>

`10 min = 600 s` -> `600 * 25 = 15,000` input audio tokens and `15,000` output audio tokens:
- Input audio (`\$3.00/1M`): `15,000 / 1,000,000 * 3.00 = \$0.0450`.
- Output audio (`\$12.00/1M`): `15,000 / 1,000,000 * 12.00 = \$0.1800`.
- **Audio subtotal:** **`\$0.2250`**. Because output audio is `4x` more expensive (`80%` of the bill), instructing the voice agent to speak concise executive takeaways while pushing detailed tables to declarative `UiWidget` cards delivers the highest savings.

</details>

2. **Global vs. Regional Location Bug:** Your workshop `.env` sets `GOOGLE_CLOUD_LOCATION=global` and `GOOGLE_CLOUD_REGION=us-central1`. Why does `l01_1` (`gemini-3.8-flash`) work on `GOOGLE_CLOUD_LOCATION` while `l06_1` (`gemini-3.8-live`) fails unless routed to `GOOGLE_CLOUD_REGION`?

<details>
<summary>Worked Solution</summary>

GA Gemini 3.x/4 text and embedding models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`) run on the Vertex AI `global` endpoint, whereas bidirectional WebSocket `gemini-3.8-live` requires a **regional** endpoint (`us-central1`), matching the regional location of Agent Runtime, Model Armor REP, Pub/Sub, and Eventarc.

</details>

3. **Ambient Trigger Security:** What happens in ADK `2.15.0`'s `TriggerRouter` if an external caller sends a `POST` request to `/apps/thelook/trigger/pubsub` with a forged or missing `Authorization` header, and what happens if the server itself is started without an OIDC verifier?

<details>
<summary>Worked Solution</summary>

Both cases fail closed: an unauthenticated or mismatched-audience request is rejected immediately with **`HTTP 401 Unauthorized`** before touching any agent or LLM, and starting `TriggerRouter` without configuring `--trigger_oidc_audience` / OIDC verification raises `ValueError` at startup.

</details>

4. **A2UI vs. Raw HTML:** Why does `UiWidget(id, provider="mcp", payload=...)` eliminate the XSS risks associated with LLM-generated HTML snippets?

<details>
<summary>Worked Solution</summary>

The LLM outputs only typed data values inside `payload` referencing a trusted host-side MCP component (`resource_uri: "ui://..."`). The client renderer binds those data fields into safe pre-audited UI templates without evaluating arbitrary LLM-generated `<script>` tags or `innerHTML`.

</details>

### Official References & Go Deeper

- [ADK Live Bidirectional Streaming in Python](https://adk.dev/live/get-started/streaming-python/)
- [Vertex AI Gemini 3.8 Live Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-live)
- [ADK Generative UI (A2UI) Integration](https://adk.dev/integrations/a2ui/)
- [ADK Ambient Event-Driven Agents](https://adk.dev/runtime/ambient-agents/)
- [ADK Runtime RunConfig Reference](https://adk.dev/runtime/runconfig/)
- **First-Principles Learning Track:** [`learning/20-multimodal-ai/04_audio_and_speech.ipynb`](../../../learning/20-multimodal-ai/04_audio_and_speech.ipynb) · [`learning/20-multimodal-ai/06_scale_on_gcp_gemini_multimodal.ipynb`](../../../learning/20-multimodal-ai/06_scale_on_gcp_gemini_multimodal.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
