# Custom Production Microservice Deployment with FastAPI & SSE Streaming


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Custom Production Microservice Deployment with FastAPI & SSE Streaming** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Custom Production Microservice Deployment with FastAPI & SSE Streaming**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Custom Production Microservice Deployment with FastAPI & SSE Streaming**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

> **ADK Architecture Pillar:** **Optimize** — Packaging Google ADK agents into standalone, enterprise-ready asynchronous microservices served with FastAPI, Uvicorn, and Server-Sent Events (SSE).

---

## 🎯 Architectural Purpose

While `adk web` provides a local UI for rapid prototyping, production cloud architectures (Cloud Run, GKE, App Engine) require a robust REST & SSE microservice:
1. **Container Orchestration**: Kubernetes liveness and readiness probes (`/health`) to manage autoscaling and pod eviction.
2. **Real-Time Streaming**: Server-Sent Events (`POST /chat`) to stream tool invocations and token chunks to frontend web clients without WebSocket complexity.
3. **Session Lifecycle Management**: Explicit REST endpoints (`POST /sessions`) decoupling session provisioning from turn execution.
4. **Production ASGI Stack**: High-throughput asynchronous serving via `uvicorn` and `gunicorn` with horizontal scaling.

---

## 🏗️ Architecture & SSE Streaming Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Client as Frontend Web Client / App
    participant LB as Cloud Load Balancer / Ingress
    participant Fast as FastAPI Microservice (uvicorn)
    participant Runner as ADK Runner Instance
    participant Agent as FinOps Agent
    participant Gemini as Vertex AI Gemini Model

    Note over LB, Fast: Kubernetes Health Probes periodically ping GET /health (HTTP 200)

    Client->>Fast: POST /sessions (user_id="finops_01")
    Fast-->>Client: HTTP 200 {"session_id": "uuid..."}

    Client->>Fast: POST /chat (session_id, message="What is our spend?")
    Fast->>Runner: runner.run_async()
    Runner->>Gemini: Stream prompt
    Gemini-->>Runner: FunctionCall(get_cloud_cost_summary)
    
    Fast-->>Client: SSE data: {"event": "tool_call", "name": "get_cloud_cost_summary"}
    Runner->>Agent: Execute get_cloud_cost_summary()
    Agent-->>Runner: Tool Response ($12,450.75)
    Fast-->>Client: SSE data: {"event": "tool_response", ...}
    
    Runner->>Gemini: Send tool output
    Gemini-->>Runner: Token chunks
    Fast-->>Client: SSE data: {"event": "message", "text": "Your spend is $12,450..."}
    Fast-->>Client: SSE data: {"event": "done"}
```

---

## 🔍 Core Endpoints Specification

| Endpoint | Method | Protocol / Type | Purpose |
|---|---|---|---|
| `/health` | `GET` | JSON (`application/json`) | Liveness & readiness health probe for Kubernetes/Cloud Run orchestration. |
| `/sessions` | `POST` | JSON (`application/json`) | Explicit session provisioning and persistence mapping. |
| `/chat` | `POST` | SSE (`text/event-stream`) | Asynchronous token and tool event streaming with low latency. |

---

## 💻 Code Walkthrough

### 1. Declarative Agent (`agent.py`)
Equipped with domain tools (`get_cloud_cost_summary`):

```python
from google.adk.agents import Agent

root_agent = Agent(
    name="finops_microservice_agent",
    model="gemini-3.8-flash",
    description="Enterprise FinOps assistant providing real-time cloud cost analytics.",
    instruction="When asked about cloud costs, invoke `get_cloud_cost_summary`.",
    tools=[get_cloud_cost_summary],
)
```

### 2. FastAPI Server (`server.py`)
Exposes health checks and streams runner events using `StreamingResponse`:

```python
@app.post("/chat")
async def chat_endpoint(req: ChatRequest) -> StreamingResponse:
    return StreamingResponse(
        sse_event_generator(req),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
```

### 3. Standalone In-Process Integration Runner (`agent_noweb.py`)
Validates `/health`, provisions a session via `/sessions`, streams SSE messages via `/chat`, and parses the live SSE envelopes.

---

## 🚀 How to Run

### Dual-Entry Standard Execution:

```bash
# Option A: Standalone testable verification (In-process FastAPI TestClient)
uv run python agent_noweb.py

# Option B: Run live Uvicorn microservice
uv run uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

---

## 🔗 Official Documentation Links

- [Google ADK FastAPI Deployment Guide](https://adk.dev/deploy/agent-runtime/agents-cli/)
- [FastAPI Streaming Responses & SSE](https://fastapi.tiangolo.com/advanced/custom-response/#streamingresponse)
- [Deploying Python Microservices to Cloud Run](https://cloud.google.com/run/docs/quickstarts/build-and-deploy/deploy-python-service)
