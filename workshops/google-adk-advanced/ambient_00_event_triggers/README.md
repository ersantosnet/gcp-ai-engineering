# ⚡ Lesson: Ambient Agents in ADK - Event-Based Triggers


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **⚡ Lesson: Ambient Agents in ADK - Event-Based Triggers** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **⚡ Lesson: Ambient Agents in ADK - Event-Based Triggers**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **⚡ Lesson: Ambient Agents in ADK - Event-Based Triggers**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In interactive chat systems, an agent only acts when a human types a prompt. In enterprise cloud operations, however, systems need **Ambient Agents**: background, autonomous processes that trigger automatically in response to cloud events, message queues, scheduled jobs, or infrastructure telemetry.

In this lesson, you will learn how to configure and deploy Ambient Agents in Google ADK using **`adk api_server --trigger_sources "pubsub,eventarc"`** and process inbound asynchronous events.

---

## 🌟 Architecture & Event Trigger Flow

When trigger sources are enabled, the ADK API server exposes dedicated webhook endpoints (`/apps/{app_name}/trigger/pubsub` and `/apps/{app_name}/trigger/eventarc`). The server automatically handles decoding, spins up an isolated session per event, invokes the agent, and acknowledges delivery:

```mermaid
sequenceDiagram
    autonumber
    actor Publisher as Cloud Storage / Pub/Sub / Eventarc
    participant Server as ADK API Server (--trigger_sources)
    participant Session as SessionService (Auto-Generated UUID)
    participant Agent as AmbientEventProcessor
    participant Tool as record_event_audit()

    Publisher->>Server: HTTP POST /apps/my_agent/trigger/pubsub (Base64 Data)
    Note over Server: Decodes Base64 JSON payload
    Server->>Session: Generate isolated session-UUID
    Server->>Agent: Run agent with decoded event payload
    Agent->>Tool: record_event_audit(event_type, resource_id, status)
    Tool-->>Agent: Audit confirmed (AUDIT-EVT-77192)
    Agent-->>Server: Final event processing report
    Server-->>Publisher: HTTP 200 OK (Event Acknowledged!)
    
    opt Failure & Exponential Backoff
        Note over Server: On 500 Error, Pub/Sub / Eventarc retries with backoff
    end
```

---

## 🔑 Key Concepts

### 1. Enabling Ambient Triggers in `adk api_server`
Trigger endpoints are activated using the `--trigger_sources` flag:
```bash
adk api_server --trigger_sources "pubsub,eventarc" path/to/your/agent
```

### 2. Supported Ingestion Endpoints
* **Google Cloud Pub/Sub**: Pushed to `/apps/{app_name}/trigger/pubsub`. The server automatically extracts and Base64-decodes `message.data`.
* **Eventarc CloudEvents**: Pushed to `/apps/{app_name}/trigger/eventarc` (e.g. `google.cloud.storage.object.v1.finalized`).
* **Cloud Scheduler**: Cron schedules targeting the Eventarc or HTTP trigger endpoints.

### 3. Automatic Session Lifecycle
Unlike human chat sessions where a user maintains a continuous conversation ID, ambient triggers automatically generate a fresh session UUID per event to ensure strict isolation and concurrency safety.

### 4. Acknowledgment Semantics
* **HTTP 200**: Signals successful processing; Pub/Sub acknowledges and dequeues the message.
* **HTTP 500**: Signals an unhandled failure; Cloud Pub/Sub or Eventarc triggers automatic exponential backoff retries.

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative definition of `AmbientEventProcessor` and audit logging tool.
* [`simulate_event.py`](./simulate_event.py): Utility demonstrating how Pub/Sub push payloads are formatted and Base64-decoded.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner simulating the full trigger ingestion lifecycle offline.

---

## 🚀 How to Run

### 1. Standalone Simulation Runner (`agent_noweb.py`)
Run the headless runner:
```bash
cd ambient_00_event_triggers
uv run python agent_noweb.py
```
Watch it construct a Pub/Sub push payload, decode the Cloud Storage event, instantiate a session UUID, and process the audit.

### 2. Launching with `adk api_server`
To run as a live background trigger server:
```bash
uv run adk api_server --trigger_sources "pubsub,eventarc" .
```

---

## 📚 Official Documentation & References

* [Google ADK Ambient Agents & Triggers](https://adk.dev/events/)
* [Google Cloud Pub/Sub Push Subscriptions](https://cloud.google.com/pubsub/docs/push)
* [Google Cloud Eventarc CloudEvents](https://cloud.google.com/eventarc/docs)
