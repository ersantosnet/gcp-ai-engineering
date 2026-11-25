# Cheatsheet 07 — Live Voice, Generative UI (A2UI), Ambient Triggers, Eval, and Governance Studio

- **Module Alignment:** `m06_multimodal_and_event_driven_agents` (`l06_1`–`l06_3`), `m07_quality_and_capstone` (`l07_1`–`l07_2`), and `studio/` (`127.0.0.1:8086`)
- **Companions:** [Lecture 06](../lectures/06_live_voice_generative_ui_and_ambient_event_agents.md) | [Lecture 07](../lectures/07_agent_evaluation_stage3_capstone_and_governance_studio.md) | [Cheatsheets Index](./README.md)

## 1. Bidirectional Live Voice Streaming (`l06_1`)

> [!IMPORTANT]
> **`gemini-3.8-live` is REGIONAL (`GOOGLE_CLOUD_REGION=us-central1`)** — do NOT send Live API WebSocket connections to `GOOGLE_CLOUD_LOCATION=global`. Pricing (`2026-11-24`): `\$0.75/\$3.75` text and `\$3.00/\$12.00` audio per 1M tokens (`~25` audio tokens/sec -> `\$0.1125` audio per 5-minute session).

| Symbol / `RunConfig` Field | Exact Import / Type | Purpose |
| :--- | :--- | :--- |
| `LiveRequestQueue` | `google.adk.agents` | Async queue feeding PCM audio (`send_realtime(Blob)`) and text (`send_content(Content)`) into `runner.run_live()` |
| `streaming_mode` | `StreamingMode.BIDI` (`google.adk.agents.run_config`) | Activates full-duplex WebSocket streaming with barge-in |
| `response_modalities` | `list[str]` (`["AUDIO"]` or `["TEXT"]`) | Selects native audio synthesis vs. text-only replies |
| `speech_config` | `types.SpeechConfig` | Sets prebuilt voice name and audio locale |
| `input_audio_transcription` / `output_audio_transcription` | `types.AudioTranscriptionConfig()` | Captures synchronized text transcripts alongside audio frames |
| `realtime_input_config` / `explicit_vad_signal` | VAD & activity controls | Tunes server-side voice activity detection vs. push-to-talk signaling |
| `context_window_compression` | `types.ContextWindowCompressionConfig` | Sliding-window compression preventing unbounded multi-minute audio context growth |
| `session_resumption` | `types.SessionResumptionConfig` | Reconnects transient WebSocket drops without resetting conversation history |

```python
from google.adk.agents import LiveRequestQueue, RunConfig
from google.adk.agents.run_config import StreamingMode
from google.genai import types

queue = LiveRequestQueue()
live_cfg = RunConfig(
    streaming_mode=StreamingMode.BIDI,
    response_modalities=["AUDIO"],
    input_audio_transcription=types.AudioTranscriptionConfig(),
    output_audio_transcription=types.AudioTranscriptionConfig(),
    context_window_compression=types.ContextWindowCompressionConfig(
        sliding_window=types.SlidingWindow(),
    ),
)
# Stream 16 kHz mono 16-bit PCM chunks from data/thelook_voice_query.wav:
queue.send_realtime(types.Blob(data=pcm_bytes, mime_type="audio/pcm;rate=16000"))
queue.close()
```

## 2. Generative UI / A2UI (`UiWidget`) (`l06_2`)

| Component | Exact ADK `2.15.0` Import | Contract & Guardrails |
| :--- | :--- | :--- |
| `UiWidget` | `google.adk.events.ui_widget` | Fields: `id: str` (must be unique per session — duplicate ID raises `ValueError`), `provider: str` (`"mcp"`), `payload: dict[str, Any]` (`{"resource_uri": "ui://...", ...}`) |
| `tool_context.render_ui_widget(widget)` | Method on `ToolContext` | Emits declarative widget event rendered natively in `adk web` without injecting raw untrusted HTML/JS |

## 3. Ambient Event-Driven Triggers (`l06_3`)

| CLI Flag (`adk api_server` / `adk deploy cloud_run`) | Requirement & Purpose |
| :--- | :--- |
| `--trigger_sources pubsub,eventarc` | Registers `POST /apps/{app_name}/trigger/pubsub` and `POST /apps/{app_name}/trigger/eventarc` routes |
| `--trigger_oidc_audience <SERVICE_URL>` | **Mandatory:** Verifies Google-signed OIDC JWT `aud` claim on every incoming push request (returns `401` on invalid/missing bearer token; missing verifier fails closed at startup) |
| `--trigger_oidc_service_accounts <SA_EMAIL>` | Optional allowlist restricting pushes to the dedicated keyless Pub/Sub or Eventarc invoker service account |

```bash
uv run --directory workshops/google-adk-advanced adk api_server \
  --host 127.0.0.1 --port 8000 \
  --trigger_sources pubsub,eventarc \
  --trigger_oidc_audience "https://thelook-ambient-service.run.app" \
  workshops/google-adk-advanced/m06_multimodal_and_event_driven_agents
```

## 4. Systematic Evaluation with `AgentEvaluator` & `MultiRunConfig` (`l07_1`)

Use **ONLY public ADK `2.15.0` evaluation APIs** — never import private internal evaluator classes.

| Class / Field | Exact ADK `2.15.0` Import | Usage Notes |
| :--- | :--- | :--- |
| `AgentEvaluator.evaluate_eval_set(...)` | `google.adk.evaluation.agent_evaluator` | Executes `.evalset.json` trajectories and rubric assertions; raises `AssertionError` on regression |
| `MultiRunConfig` | `google.adk.evaluation.eval_config` | Fields: `num_runs`, `max_crashed_runs`, `cross_run_scoring`, `cross_run_scoring_by_metric`, `cross_run_criteria`, `custom_methods` |
| Statistical variance reduction | `CI_half_width ~ 1 / sqrt(num_runs)` | `num_runs=5` over `20` golden cases cuts 95% pass-rate CI width by `2.24x` (`±15.6 pp` -> `±7.0 pp`) for `~\$0.51` on `gemini-3.8-flash` |

## 5. Governance Studio (`studio/app.py` on `127.0.0.1:8086`)

| Route | Method | Response | Key Contract |
| :--- | :---: | :---: | :--- |
| `/health` | `GET` | JSON | Returns `status="ok"`, `host="127.0.0.1"`, `port=8086`, `mounted_agent="l07_2_capstone_governed_data_agent"` (Cloud Run-safe probe path) |
| `/` | `GET` | HTML | Overview dashboard linking all 3 views + turn-screening form updating inline `role="status"` banner |
| `/policies` & `/api/policies` | `GET` | HTML / JSON | View 1: DLP-before-Model-Armor (repo rule) turn verdicts, regional endpoint, `floor_settings_mutated: false` |
| `/identity` | `GET` | HTML | View 2: SPIFFE Agent Identity URI, creation-time lock status, and Agent Registry source -> target bindings |
| `/events` | `GET` | HTML | View 3: 17-column BigQuery `agent_events` timeline (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`) |

**Key `get_fast_api_app` TestClient Rule:** In `studio/app.py:create_app()`, pass `web=False, host="127.0.0.1", port=8086` and leave `bind_host=None` so Starlette `TestClient` (`Host: testserver`) passes HTTP `200`, while `uvicorn.run(app, host="127.0.0.1", port=8086)` strictly enforces loopback. Keep zero native browser dialogs (`alert`/`confirm`/`prompt`) across `studio/**`.

## 6. Copy-Paste `AgentEvaluator` & Governance Studio Recipes

```python
from google.adk.evaluation.agent_evaluator import AgentEvaluator
from google.adk.evaluation.eval_config import EvalConfig, MultiRunConfig

# Public ADK 2.15.0 evaluation API (NEVER reference private internal evaluator facades)
eval_cfg = EvalConfig(
    criteria={
        "tool_trajectory_avg_score": 1.0,
        "response_match_score": 0.80,
    },
    multi_run_config=MultiRunConfig(
        num_runs=5,
        max_crashed_runs=0,
    ),
)

await AgentEvaluator.evaluate_eval_set(
    agent_module="m07_quality_and_capstone.l07_2_capstone_governed_data_agent",
    eval_set=eval_set,
    eval_config=eval_cfg,
    num_runs=5,
)
```

```bash
# Run Governance Studio locally on loopback (VS Code Remote SSH auto-forwards :8086)
ADK_OFFLINE=1 uv run --directory workshops/google-adk-advanced python -m studio.app

# Verify all Studio routes, loopback host guard, and zero native browser dialogs
workshops/google-adk-advanced/.venv/bin/pytest workshops/google-adk-advanced/tests/test_studio.py -q

# Grade Capstone Stage 3 against solution.py (must score 100/100) and exercise.py (< 100, rc=1)
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_2_capstone_governed_data_agent/grade.py --offline --target solution.py
```

## 7. Quick Troubleshooting Matrix

| Symptom | Root Cause | Immediate Fix |
| :--- | :--- | :--- |
| `gemini-3.8-live` WebSocket fails to connect | Routed to `GOOGLE_CLOUD_LOCATION=global` | Bind `gemini-3.8-live` strictly to `GOOGLE_CLOUD_REGION=us-central1` |
| `TestClient(app).get("/health")` returns `421` / `403` | Passed `bind_host="127.0.0.1"` to `get_fast_api_app()` | Leave `bind_host=None` inside `create_app()` and bind `127.0.0.1` in `uvicorn.run()` |
| Pub/Sub push trigger returns `401` | Missing or mismatched `--trigger_oidc_audience` | Match `--trigger_oidc_audience` verbatim to the Cloud Run service URL |
| Single-run eval flakes randomly in CI | Evaluated with `num_runs=1` (`±15.6 pp` CI half-width) | Use `MultiRunConfig(num_runs=5)` (`±7.0 pp`, `~\$0.51` on `gemini-3.8-flash`) |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
