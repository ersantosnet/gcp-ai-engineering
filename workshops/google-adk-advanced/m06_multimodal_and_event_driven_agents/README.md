# Module 06: Multimodal Voice, Generative UI, and Ambient Event-Driven Agents

> **Estimated time:** 2.0–2.5 hours | **Level:** Advanced (L300) | **Lessons:** 3 | **Scenario:** TheLook Analyst Stage 3

## Overview

Modern enterprise agents do not live solely inside synchronous text chat boxes. Operations leaders query live KPIs hands-free over bidirectional voice, explore interactive KPI widgets rendered directly inside `adk web`, and deploy autonomous ambient agents that wake up automatically when Pub/Sub or Eventarc emits an inventory anomaly. Module 06 extends the **TheLook Analyst** across all three production interaction modes using real ADK `2.15.0` APIs:

1. **Bidirectional Live Voice Streaming (`l06_1`):** Streams real `16 kHz` mono 16-bit PCM frames from `data/thelook_voice_query.wav` into ADK `LiveRequestQueue` + `runner.run_live(...)` with `RunConfig(streaming_mode=StreamingMode.BIDI, ...)` and regional `gemini-3.8-live` (`us-central1`, never `global`).
2. **Generative UI via MCP AppBridge (`l06_2`):** Emits valid `UiWidget(id=..., provider="mcp", payload={"resource_uri": "ui://thelook/kpi-card", ...})` objects through `tool_context.render_ui_widget(...)` (replacing the broken legacy `provider="a2ui"` pattern).
3. **Ambient Event-Driven Triggers (`l06_3`):** Mounts ADK `2.15.0`'s real `TriggerRouter` (`get_fast_api_app(..., trigger_sources=["pubsub", "eventarc"], trigger_oidc_audience=...)`), handling OIDC-authenticated `POST /apps/{app_name}/trigger/pubsub` and `/trigger/eventarc` pushes and using `session.state["trigger_delivery"]` (`TRIGGER_DELIVERY_STATE_KEY`) for idempotent redelivery handling.

## Module Architecture

```mermaid
flowchart TB
    Voice["Prerecorded / Mic PCM<br/>16 kHz Mono (l06_1)"] -->|"LiveRequestQueue<br/>StreamingMode.BIDI"| LiveAgent["thelook_live_voice_agent<br/>gemini-3.8-live (us-central1)"]
    Chat["Analyst Web Session (l06_2)"] -->|"tool_context.render_ui_widget"| UIAgent["thelook_generative_ui_agent<br/>UiWidget(provider='mcp', ui://...)"]
    PS["Cloud Pub/Sub Push"] -->|"OIDC + /trigger/pubsub"| TriggerApp["ADK 2.15 TriggerRouter<br/>(l06_3 — FastAPI)"]
    EA["Eventarc CloudEvent"] -->|"OIDC + /trigger/eventarc"| TriggerApp
    TriggerApp -->|"session.state['trigger_delivery']"| Ambient["thelook_ambient_triage_agent<br/>Idempotent Event Audit"]
```

## Lesson Progression

| # | Lesson | Core ADK 2.15 APIs | Google Cloud Services | Mode & Live Smoke | Time |
| :-: | :--- | :--- | :--- | :--- | :-: |
| 6.1 | [`l06_1_live_voice_agent`](l06_1_live_voice_agent/README.md) | `LiveRequestQueue`, `runner.run_live()`, `RunConfig(streaming_mode=StreamingMode.BIDI)`, `data/thelook_voice_query.wav` | Gemini Live API (`gemini-3.8-live`, `us-central1`) | GA · Optional live | 35 min |
| 6.2 | [`l06_2_generative_ui`](l06_2_generative_ui/README.md) | `UiWidget(provider="mcp", payload={"resource_uri": "ui://..."})`, `tool_context.render_ui_widget()` | Vertex AI Gemini | GA · Offline / `adk web` | 30 min |
| 6.3 | [`l06_3_ambient_agents_pubsub_eventarc`](l06_3_ambient_agents_pubsub_eventarc/README.md) | `get_fast_api_app(..., trigger_sources=["pubsub", "eventarc"], trigger_oidc_audience=...)`, `TRIGGER_DELIVERY_STATE_KEY` | Cloud Pub/Sub, Eventarc, Cloud Run | GA · **In `live_smoke.txt`** | 40 min |

## Interaction Pattern Decision Matrix

| Pattern | Trigger Mechanism | Transport & Auth | State / Idempotency Key | Regional / Endpoint Requirement |
| :--- | :--- | :--- | :--- | :--- |
| Live Voice (`l06_1`) | Real-time PCM audio stream | Bidirectional WebSocket (`StreamingMode.BIDI`) | Active `LiveRequestQueue` session | **Regional `us-central1` ONLY** (`gemini-3.8-live` does not serve on `global`) |
| Generative UI (`l06_2`) | Tool invocation in interactive chat | `UiWidget(provider="mcp", payload={"resource_uri": "ui://..."})` | Unique `widget.id` per event actions | Standard `gemini-3.8-flash` (`global`) |
| Ambient Agent (`l06_3`) | Unattended Pub/Sub / Eventarc push | HTTPS `POST /apps/{app}/trigger/{source}` + OIDC verifier | `session.state["trigger_delivery"]` (`subscription:id` or `event_source:id`) | Regional Pub/Sub / Eventarc + `global` Gemini |

## Companion Reference Hub Artifacts

- **Deep-Dive Lecture:** [Lecture 06 — Live Voice, Generative UI & Ambient Event-Driven Agents](../lectures/06_live_voice_generative_ui_and_ambient_event_agents.md)
- **Architecture Decision Record:** [Architecture 06 — Live Voice, Generative UI & Ambient Triggers Topology](../architectures/06_live_voice_a2ui_and_ambient_triggers_topology.md)
- **Quick-Reference Cheatsheet:** [Cheatsheet 07 — Live Voice, Generative UI, Ambient & Evaluation](../cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md)
- **Slide Deck:** [Deck 03 — Zero-Trust Governance, Multimodal & Capstone](../slides/03_zero_trust_governance_multimodal_and_capstone_deck.md)
- **Committed Audio Fixture:** [`data/thelook_voice_query.wav`](../data/thelook_voice_query.wav) (`16000 Hz`, mono, 16-bit PCM)

## Running Module 06 Locally

```bash
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_1_live_voice_agent/demo.py --offline
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_2_generative_ui/demo.py --offline
uv run --directory workshops/google-adk-advanced python m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc/demo.py --offline

# Interactive browser testing (renders MCP UiWidget cards in adk web)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Common Pitfalls Caught in Module 06

- **Zero-byte audio or `global` endpoint on Live API (`l06_1`):** `gemini-3.8-live` requires a regional Vertex AI endpoint (`us-central1`) and valid `16 kHz` mono 16-bit PCM frames—never silent dummy bytes or `GOOGLE_CLOUD_LOCATION=global`.
- **Legacy `provider="a2ui"` widgets (`l06_2`):** ADK `2.15.0` renders MCP AppBridge UI widgets with `provider="mcp"` and a `ui://` resource URI emitted via `tool_context.render_ui_widget(widget)`; duplicate widget IDs raise `ValueError`.
- **Unprotected `/trigger/*` endpoints (`l06_3`):** Enabling `trigger_sources` without setting `trigger_oidc_audience` or `trigger_auth_verifier` raises `ValueError` at startup so ambient endpoints fail closed.

## Production Deployment & Verification Notes

### Live Voice Audio Framing (`l06_1`)
- The committed fixture `data/thelook_voice_query.wav` (`16000 Hz`, mono, 16-bit PCM, `0.50 s` = `25` chunks x `640 B`) verifies non-silent PCM chunking offline and live.
- Always configure `Gemini(model="gemini-3.8-live", client_kwargs={"location": "us-central1"})` so Live sessions connect regionally even when `GOOGLE_CLOUD_LOCATION=global` is active for text Gemini models.

### MCP AppBridge Widget Contract (`l06_2`)
- Every widget emitted in ADK `2.15.0` uses `provider="mcp"` with `payload["resource_uri"]` starting with `"ui://"`.
- Calling `tool_context.render_ui_widget(widget)` guarantees unique `widget.id` validation inside each turn's `EventActions`.

### Ambient OIDC Push Security (`l06_3`)
- Deploy ambient services to Cloud Run with `--trigger_sources pubsub,eventarc --trigger_oidc_audience <AUDIENCE> --trigger_oidc_service_accounts <SA_EMAIL>`.
- Always derive idempotency keys from `session.state["trigger_delivery"]` (`subscription + id` for Pub/Sub; `event_source + id` for Eventarc) so at-least-once retries never trigger duplicate actions.

## Module Readiness Checklist

- [ ] Streamed real `16 kHz` PCM chunks from `data/thelook_voice_query.wav` through `LiveRequestQueue` and `runner.run_live()`.
- [ ] Emitted and serialized `UiWidget(provider="mcp", payload={"resource_uri": "ui://thelook/kpi-card", ...})` and verified duplicate ID rejection.
- [ ] Tested real ADK `TriggerRouter` rejecting unauthenticated requests (`401`), accepting authenticated Pub/Sub & Eventarc envelopes (`200`), and raising `ValueError` when OIDC auth is omitted.

## Cost & Teardown Summary

| Lesson | Offline Cost | Live Cloud Cost Drivers | Ephemeral Resources Cleaned in Stage 6 |
| :--- | :---: | :--- | :--- |
| `l06_1_live_voice_agent` | `\$0.00` | `gemini-3.8-live` audio tokens (`us-central1`, `< \$0.02`) | None (local temp WAV removed in `finally:`) |
| `l06_2_generative_ui` | `\$0.00` | Single-turn `gemini-3.8-flash` (`< \$0.01`) | None |
| `l06_3_ambient_agents_pubsub_eventarc` | `\$0.00` | Single Pub/Sub publish/pull + Flash turn (`< \$0.01`) | Ephemeral Pub/Sub topic & subscription (`owner_tag="l06_3_ambient"`) |

## Go Deeper

- [Multimodal AI Track](../../../learning/20-multimodal-ai/README.md)
- [Audio and Speech Primer](../../../learning/20-multimodal-ai/04_audio_and_speech.ipynb)
- [Scale on GCP: ADK and Agent Runtime](../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
