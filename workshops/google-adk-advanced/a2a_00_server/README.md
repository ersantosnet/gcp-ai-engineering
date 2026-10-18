# Agent2Agent (A2A) Protocol - Server Microservice


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Agent2Agent (A2A) Protocol - Server Microservice** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Agent2Agent (A2A) Protocol - Server Microservice**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Agent2Agent (A2A) Protocol - Server Microservice**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

> **ADK Architecture Pillar:** **Build** — Decoupling agents across network boundaries by exposing ADK agents as standalone HTTP/REST microservices implementing the open **Agent2Agent (A2A)** specification.

---

## 🎯 Architectural Purpose

In enterprise systems, AI agents rarely live inside a single monolithic Python runtime:
1. **Multi-Language Fleets**: Agents written in Python, Go, Java, or TypeScript need to interact seamlessly.
2. **Independent Lifecycle & Scaling**: Different agent teams maintain separate microservices, deployment pipelines, and scaling characteristics.
3. **Automated Discovery**: Upstream agents need to discover remote capabilities dynamically by querying standardized metadata cards.

The **Agent2Agent (A2A) Protocol** defines an open standard where agents publish an **Agent Card** at `/.well-known/agent-card.json` and receive conversational tasks over standard HTTP/JSON-RPC.

Google ADK provides `to_a2a(agent)` to wrap any ADK agent into a production-grade Starlette/ASGI application.

---

## 🏗️ Architecture & Server Protocol Flow

```mermaid
flowchart TD
    subgraph Client ["Client Agent (Remote Caller)"]
        DiscoveryReq["GET /.well-known/agent-card.json"]
        TaskReq["POST /a2a/v1/tasks/send"]
    end

    subgraph A2AServer ["A2A Microservice (to_a2a)"]
        CardEndpoint["Starlette ASGI App<br/>(Publish Agent Card)"]
        TaskEndpoint["RPC Turn Dispatcher"]
        ADKRunner["ADK Runner Instance"]
        AgentCore["LlmAgent Core Logic"]
    end

    DiscoveryReq --> CardEndpoint
    CardEndpoint -.->|"Returns Agent Card JSON"| DiscoveryReq
    TaskReq --> TaskEndpoint
    TaskEndpoint --> ADKRunner
    ADKRunner --> AgentCore
    AgentCore --> ADKRunner
    ADKRunner --> TaskEndpoint
    TaskEndpoint -.->|"Streams A2A Event Stream"| TaskReq
```

---

## 🔍 Core Component Breakdown

| Component | Function / Class | Purpose |
|---|---|---|
| **A2A Wrapper** | `to_a2a(agent, host=..., port=...)` | Converts an ADK agent into a Starlette ASGI microservice. |
| **Agent Card** | `/.well-known/agent-card.json` | Public metadata specifying agent identity, description, capabilities, and schema endpoints. |
| **ASGI Engine** | `uvicorn.run(a2a_app)` | Production asynchronous HTTP server hosting the A2A endpoints. |

---

## 💻 Code Walkthrough

### 1. Wrapping the Agent (`agent.py`)

```python
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import Agent

currency_agent = Agent(
    name="CurrencyExchangeAgent",
    model="gemini-3.8-flash",
    description="Provides real-time currency conversion rates.",
    instruction="Convert currency amounts between USD, EUR, GBP, and JPY.",
)

# Wrap into Starlette ASGI application
a2a_app = to_a2a(
    currency_agent,
    host="localhost",
    port=8001,
    protocol="http",
)
```

---

## 🚀 How to Run

### Dual-Entry Standard Execution:

```bash
# Option A: Standalone testable verification (In-process ASGI server & agent card test)
uv run python agent_noweb.py

# Option B: Run live A2A microservice with Uvicorn
uv run python -m uvicorn agent:a2a_app --port 8001 --reload
```

---

## 🔗 Official Documentation Links

- [Google ADK A2A Protocol Guide](https://adk.dev/a2a/)
- [A2A Specification & Agent Cards](https://adk.dev/a2a/)
- [Deploying ASGI Services on Cloud Run](https://cloud.google.com/run/docs/quickstarts/build-and-deploy/deploy-python-service)
