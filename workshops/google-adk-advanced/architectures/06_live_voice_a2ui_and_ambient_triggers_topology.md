# ADR 06 — Live Voice Streaming, Generative UI (A2UI), and Ambient Event-Driven Agents

- **Module Alignment:** `m06_multimodal_and_event_driven_agents` (`l06_1_live_voice_agent`, `l06_2_generative_ui`, `l06_3_ambient_agents_pubsub_eventarc`)
- **Companions:** [Lecture 06](../lectures/06_live_voice_generative_ui_and_ambient_event_agents.md) | [Cheatsheet 07](../cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md) | [Deck 03](../slides/03_zero_trust_governance_multimodal_and_capstone_deck.md)

## 1. Architectural Context and Scope

Text-only synchronous request-response chat covers only one fraction of enterprise agent interaction. Executives ask spoken questions during operational briefings, analysts need structured interactive KPI tables and charts rather than raw Markdown walls, and supply-chain anomalies must wake up autonomous triage agents at 02:00 without a human typing a prompt. Module 06 implements all three non-chat interaction planes on ADK `2.15.0`:

1. **Bidirectional live voice (`l06_1`):** `LiveRequestQueue` + `Runner.run_live()` with `StreamingMode.BIDI` streams `16 kHz` mono 16-bit PCM audio frames (verified deterministically from `data/thelook_voice_query.wav`) to regional **`gemini-3.8-live`** (`GOOGLE_CLOUD_REGION=us-central1`, NOT `global`), supporting voice activity detection (VAD), barge-in interruption, audio transcription, and context window compression.
2. **Generative UI / A2UI (`l06_2`):** Agents emit structured `UiWidget(id, provider, payload)` events via `tool_context.render_ui_widget()` backed by a real MCP widget provider (`ui://...`) that renders natively inside `adk web` without shipping raw untrusted HTML/JavaScript from the LLM.
3. **Ambient event-driven agents (`l06_3`):** `adk api_server` and Cloud Run deployments activate native `/apps/{app_name}/trigger/*` webhooks via `--trigger_sources pubsub,eventarc` with mandatory `--trigger_oidc_audience` (and optional `--trigger_oidc_service_accounts`) so every Pub/Sub or Eventarc push is cryptographically verified via Google-signed OIDC JWTs before invoking the agent.

## 2. Primary System Topology

```mermaid
flowchart LR
    subgraph VoiceBranch["Branch A: Bidirectional Live Voice (l06_1)"]
        WAV["Audio Client / Prerecorded WAV<br/>(16 kHz Mono 16-bit PCM)"] --> LQ["LiveRequestQueue<br/>send_realtime() / send_content()"]
        LQ <--> LIVE["Runner.run_live() (StreamingMode.BIDI)<br/>gemini-3.8-live (us-central1 Regional)"]
    end

    subgraph A2UIBranch["Branch B: Generative UI / A2UI (l06_2)"]
        WEB["adk web Client Renderer<br/>(127.0.0.1:8000)"] <--> A2AGENT["ADK Agent + MCP Widget Provider<br/>tool_context.render_ui_widget()<br/>UiWidget(id, provider='mcp', payload)"]
    end

    subgraph AmbientBranch["Branch C: Ambient Event Triggers (l06_3)"]
        BUS["Pub/Sub Topic (adk-thelook-ambient-events)<br/>& Eventarc Message Bus"] -->|"HTTPS Push + OIDC JWT"| AUTH["ADK TriggerRouter Auth Verifier<br/>--trigger_sources pubsub,eventarc<br/>--trigger_oidc_audience"]
        AUTH -->|"200 Verified (401 on Invalid)"| AMB["Headless Ambient ADK Agent<br/>/apps/{app_name}/trigger/*"]
        AMB --> SINK["BigQuery / GCS Triage Artifact"]
    end
```

## 3. Runtime Control and Data Sequence

```mermaid
sequenceDiagram
    participant Audio as WAV / Voice Client
    participant Live as Runner.run_live() + gemini-3.8-live (us-central1)
    participant PubSub as Pub/Sub or Eventarc Push
    participant Trig as ADK TriggerRouter (/apps/{app}/trigger/*)
    participant Agent as Ambient TheLook Triage Agent

    Note over Audio,Live: Part 1 — Bidirectional Live Audio Session
    Audio->>Live: LiveRequestQueue.send_realtime(pcm_16khz_chunk)
    Live-->>Audio: VAD detects speech end -> streams audio + output_audio_transcription
    Audio->>Live: User barge-in chunk -> interrupts current audio turn cleanly
    Live->>Live: Context window compression trims older audio frames

    Note over PubSub,Agent: Part 2 — Verified Ambient OIDC Push Invocation
    PubSub->>Trig: POST /apps/thelook/trigger/pubsub (Authorization: Bearer <OIDC JWT>)
    Trig->>Trig: Verify Google OIDC signature, aud == trigger_oidc_audience, and SA allowlist
    alt Valid OIDC Token
        Trig->>Agent: Invoke agent headlessly with decoded CloudEvent / Pub/Sub payload
        Agent-->>Trig: Completed triage response (event.is_final_response())
        Trig-->>PubSub: HTTP 200 OK (acknowledges delivery)
    else Missing or Invalid OIDC Token
        Trig-->>PubSub: HTTP 401 Unauthorized (rejects before model invocation)
    end
```

## 4. Component, IAM, and Service Contract Table

| Component | Exact ADK `2.15.0` Symbol / CLI Flag | Configuration & Security Contract |
| :--- | :--- | :--- |
| **Live Streaming Queue** | `LiveRequestQueue` (`google.adk.agents`), `StreamingMode.BIDI` (`google.adk.agents.run_config`) | Must route `gemini-3.8-live` to **regional** `GOOGLE_CLOUD_REGION=us-central1` (NOT `global`); configure `response_modalities`, `speech_config`, `input_audio_transcription`, `output_audio_transcription`, `realtime_input_config`, `context_window_compression`, and `session_resumption` on `RunConfig` |
| **Deterministic Audio Test** | `data/thelook_voice_query.wav` (`16 kHz`, mono, 16-bit PCM) | Replaces legacy zero-byte dummy PCM; works identically in live `gemini-3.8-live` tests and offline `ScriptedLlm` `run_live` runs |
| **Generative UI Widget** | `UiWidget(id, provider, payload)` (`google.adk.events.ui_widget`), `tool_context.render_ui_widget()` | `provider="mcp"` with `payload={"resource_uri": "ui://...", ...}`; duplicate widget IDs raise `ValueError`; client renders declarative data safely with zero raw LLM `<script>` execution |
| **Ambient Trigger Server** | `adk api_server` / `adk deploy cloud_run` with `--trigger_sources pubsub,eventarc`, `--trigger_oidc_audience <URL>`, `--trigger_oidc_service_accounts <SA>` | Exposes `POST /apps/{app_name}/trigger/pubsub` and `/trigger/eventarc`; fails closed (`ValueError` at startup if OIDC verifier missing; HTTP `401` on invalid/missing bearer JWT) |
| **Pub/Sub & Eventarc IaC** | `infra/main.tf` (`google_pubsub_topic.ambient_events`, `google_eventarc_message_bus.ambient_events`) | 24-hour retention (`86400s`), `30s` ack deadline, keyless push invoker SA granted `roles/run.invoker` only |

## 5. Trade-Offs and Anti-Patterns

| Interaction Mode | Latency / Cost Profile | Best Use Case |
| :--- | :--- | :--- |
| **`StreamingMode.NONE` (Turn-Based)** | Lowest audio/streaming overhead; standard text pricing (`\$0.75/\$3.75` per 1M on `gemini-3.8-flash`) | Automated API workflows, batch triage, and ambient triggers |
| **`StreamingMode.SSE` (Server-Sent Events)** | Progressive token rendering over unidirectional HTTP | Interactive web dashboards and A2UI `UiWidget` updates |
| **`StreamingMode.BIDI` (`gemini-3.8-live`)** | Sub-second voice turn-taking + barge-in; `\$3.00/1M` input audio & `\$12.00/1M` output audio (`\$0.1125` audio per 5-min session) | Real-time executive voice briefings and spoken anomaly drill-downs |

**Prohibited Anti-Patterns:**
- Pointing `gemini-3.8-live` at `GOOGLE_CLOUD_LOCATION=global` instead of regional `GOOGLE_CLOUD_REGION=us-central1`.
- Deploying `--trigger_sources pubsub,eventarc` without `--trigger_oidc_audience` or allowing unauthenticated public ingress (`--allow-unauthenticated`) on trigger endpoints.
- Streaming zero-byte silent buffers in voice tests instead of a valid `16 kHz` PCM WAV file, or letting an LLM emit raw `innerHTML` instead of declarative `UiWidget` payloads.

## 6. Security, Org-Policy, and Cost Guardrails

- **OIDC push authentication:** Always require `--trigger_oidc_audience` matching the Cloud Run service URL and restrict `--trigger_oidc_service_accounts` to the dedicated Pub/Sub/Eventarc invoker service account (verified via `401` negative tests in `l06_3`).
- **Voice session cost bounds:** Enable `context_window_compression` on `RunConfig` for sessions exceeding a few minutes so accumulated audio history does not grow quadratically, and enforce idle session timeouts.
- **Safe client rendering:** `UiWidget` separates structured JSON payloads from host UI templates, preventing XSS and eliminating browser native alert/confirm dialogs.
- **Cold-start vs. retry budgeting:** Keep Pub/Sub `ack_deadline_seconds = 30` (above the `~2.3 s` Cloud Run cold-start p95) and configure dead-letter topics in production so poison messages cannot trigger infinite LLM retries.

### Canonical ADK `2.15.0` Live, A2UI, and Ambient Trigger Configuration

```python
from google.adk.agents import LiveRequestQueue, RunConfig
from google.adk.agents.run_config import StreamingMode
from google.adk.events.ui_widget import UiWidget
from google.genai import types

# 1. Bidirectional voice RunConfig (gemini-3.8-live requires GOOGLE_CLOUD_REGION=us-central1)
live_cfg = RunConfig(
    streaming_mode=StreamingMode.BIDI,
    response_modalities=["AUDIO"],
    input_audio_transcription=types.AudioTranscriptionConfig(),
    output_audio_transcription=types.AudioTranscriptionConfig(),
    context_window_compression=types.ContextWindowCompressionConfig(
        sliding_window=types.SlidingWindow(),
    ),
)

# 2. Generative UI declarative widget emitted from a tool via MCP provider
widget = UiWidget(
    id="thelook-kpi-card-01",
    provider="mcp",
    payload={"resource_uri": "ui://thelook/kpi-summary", "region": "EMEA", "gross_margin_pct": 42.8},
)
```

```bash
# 3. Ambient agent API server with mandatory OIDC audience verification (loopback locally)
uv run --directory workshops/google-adk-advanced adk api_server \
  --host 127.0.0.1 --port 8000 \
  --trigger_sources pubsub,eventarc \
  --trigger_oidc_audience "https://thelook-ambient-service.run.app" \
  --trigger_oidc_service_accounts "pubsub-invoker@your-gcp-project-id.iam.gserviceaccount.com" \
  workshops/google-adk-advanced/m06_multimodal_and_event_driven_agents
```

### Failure Modes and Diagnostics

| Symptom | Root Cause | Remediation |
| :--- | :--- | :--- |
| `404` / unsupported endpoint on `gemini-3.8-live` | Sent Live WebSocket request to `global` | Route `gemini-3.8-live` to regional `GOOGLE_CLOUD_REGION=us-central1` |
| `ValueError` rendering second `UiWidget` | Reused an existing `UiWidget.id` in the same session | Assign deterministic unique widget IDs per rendered card |
| `401 Unauthorized` on Pub/Sub push | `aud` claim mismatch against `--trigger_oidc_audience` | Align subscription push OIDC audience exactly with service URL |

## 7. Official Documentation References

- [ADK Live Bidirectional Streaming in Python](https://adk.dev/live/get-started/streaming-python/)
- [Vertex AI Gemini 3.8 Live Model Card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-live)
- [ADK Generative UI (A2UI) Integration](https://adk.dev/integrations/a2ui/)
- [ADK Ambient Event-Driven Agents](https://adk.dev/runtime/ambient-agents/)
- [ADK Runtime RunConfig Reference](https://adk.dev/runtime/runconfig/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
