# Real-Time Multimodal Voice & Audio Streaming with Gemini Live API


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Real-Time Multimodal Voice & Audio Streaming with Gemini Live API** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Real-Time Multimodal Voice & Audio Streaming with Gemini Live API**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Real-Time Multimodal Voice & Audio Streaming with Gemini Live API**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, and `GOOGLE_CLOUD_LOCATION=us-central1` for `gemini-3.8-live`).

---

> **ADK Architecture Pillar:** **Scale** — Low-latency, bidirectional real-time audio and voice streaming using the Gemini Live API (`google.adk.live`) with concurrent tool execution and Voice Activity Detection (VAD).

---

## 🎯 Architectural Purpose

Traditional LLM interactions rely on turn-based, request-response cycles:
1. User records audio or types text.
2. Audio is transcribed (STT).
3. LLM generates entire response.
4. Text-to-Speech (TTS) synthesizes audio.

This introduces multi-second latency, prohibits interruptions, and prevents continuous ambient interaction.

The **Gemini Live API** in Google ADK provides:
- **Sub-Second Bidirectional Streaming**: Raw audio streams directly into the model over WebSockets/gRPC.
- **Native Audio Generation**: The model natively generates outbound audio tokens without separate TTS pipelines.
- **Voice Activity Detection (VAD) & Natural Interruption**: When a user speaks, the server automatically interrupts model generation.
- **Real-Time Concurrent Tool Calling**: The model calls external tools mid-stream while maintaining voice conversational flow.

---

## 🏗️ Architecture & Streaming Sequence

```mermaid
sequenceDiagram
    autonumber
    actor User as SRE Operator (Voice)
    participant Mic as Client Audio Input
    participant Queue as LiveRequestQueue
    participant Runner as ADK Runner (run_live)
    participant Gemini as Gemini Live API (BIDI)
    participant Speaker as Client Audio Output

    User->>Mic: "Check the status of cluster prod-us-central1"
    Mic->>Queue: send_activity_start()
    Mic->>Queue: send_realtime(Blob: audio/pcm 16kHz)
    Mic->>Queue: send_content("Check the status of cluster prod-us-central1")
    Mic->>Queue: send_activity_end()
    
    Queue->>Runner: Asynchronous streaming iterator
    Runner->>Gemini: Bidirectional WebSocket Stream
    Gemini->>Runner: FunctionCall(check_cluster_status)
    Runner->>Runner: Execute check_cluster_status tool
    Runner->>Gemini: FunctionResponse(cluster healthy)
    
    Gemini-->>Runner: Outbound Audio Stream (PCM 24kHz)
    Runner-->>Speaker: Stream audio chunks (Voice 'Puck')
    Speaker-->>User: "Cluster prod-us-central1 is fully healthy with 24 ready nodes."
```

---

## 🔍 Core Component Breakdown

| Component | Class / Method | Description |
|---|---|---|
| **Request Queue** | `LiveRequestQueue` | Thread-safe async queue decoupling client audio ingestion from model inference. |
| **Real-Time Frame** | `queue.send_realtime(blob)` | Streams raw audio chunks (`audio/pcm;rate=16000`) into the queue. |
| **Live Runner** | `runner.run_live(...)` | Asynchronous generator streaming inbound events, function calls, and outbound audio. |
| **Voice Persona** | `SpeechConfig(voice_name="Puck")` | Configures model voice synthesis timbre, pitch, and delivery persona. |
| **Activity Framing** | `send_activity_start() / end()` | Signals conversational boundaries and Voice Activity Detection (VAD) triggers. |

---

## 💻 Code Walkthrough

### 1. Declarative Agent (`agent.py`)
Configures the agent with speech settings and an operations tool:

```python
from google.adk.agents import Agent
from google.adk.models.google_llm import Gemini
from google.genai import types

speech_config = types.SpeechConfig(
    voice_config=types.VoiceConfig(
        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Puck")
    )
)

root_agent = Agent(
    name="voice_operations_agent",
    model=Gemini(model=os.getenv("GEMINI_LIVE_MODEL", "gemini-3.8-live"), speech_config=speech_config),
    description="Real-time multimodal operations assistant configured for voice.",
    instruction="Provide concise spoken responses suitable for voice streaming.",
    tools=[check_cluster_status],
)
```

### 2. Standalone Verification Runner (`agent_noweb.py`)
Demonstrates the client-side streaming producer/consumer pipeline:
1. Spawns an asynchronous audio producer feeding PCM frames into `LiveRequestQueue`.
2. Connects to `runner.run_live(...)`.
3. Handles outbound audio events (`audio/pcm;rate=24000`), text transcripts, and tool calls.

---

## 🚀 How to Run

### Dual-Entry Standard Execution:

```bash
# Option A: Standalone testable verification (Simulated bidirectional audio loop)
uv run python agent_noweb.py

# Option B: Run in ADK Web UI (Voice mode enabled in browser)
adk web
```

---

## 🔗 Official Documentation Links

- [Google ADK Live Streaming Guide](https://adk.dev/live/)
- [Gemini Multimodal Live API Overview](https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/live-api)
- [Gemini Live Audio Specifications](https://ai.google.dev/gemini-api/docs/live)
