# Agent2Agent (A2A) Protocol - Distributed Client Proxy


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Agent2Agent (A2A) Protocol - Distributed Client Proxy** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Agent2Agent (A2A) Protocol - Distributed Client Proxy**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Agent2Agent (A2A) Protocol - Distributed Client Proxy**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

> **ADK Architecture Pillar:** **Build** — Connecting distributed agents over HTTP networks using `RemoteA2aAgent` to seamlessly delegate tasks across disparate cloud microservices.

---

## 🎯 Architectural Purpose

In lesson `a2a_00_server`, you learned how to expose an agent as an independent A2A HTTP microservice. In this lesson, you will learn how a local coordinator agent discovers and delegates tasks to that remote agent using **`RemoteA2aAgent`**.

With `RemoteA2aAgent`:
1. **Network Transparency**: The coordinator interacts with the remote agent as if it were a local in-process sub-agent.
2. **Dynamic Capability Adoption**: The client fetches `/.well-known/agent-card.json` upon initialization, automatically discovering the remote agent's description, tools, and schema.
3. **Cross-Service Routing**: The LLM coordinator automatically evaluates user intent and routes sub-tasks across network boundaries.

---

## 🏗️ Architecture & Network Delegation Sequence

```mermaid
sequenceDiagram
    autonumber
    actor User as International Traveler
    participant Coord as Local Travel Coordinator (Port 8000)
    participant Proxy as RemoteA2aAgent Client Proxy
    participant Server as Remote A2A Currency Microservice (Port 8001)

    Note over Proxy, Server: Initialization: Proxy fetches Agent Card from Server
    Proxy->>Server: GET /.well-known/agent-card.json
    Server-->>Proxy: Returns {"name": "CurrencyAgent", "capabilities": [...]}

    User->>Coord: "How much is 250 EUR in USD for my Tokyo trip?"
    Coord->>Coord: Evaluates intent -> Identifies CurrencyAgent capability
    Coord->>Proxy: transfer_to_agent("Convert 250 EUR to USD")
    Proxy->>Server: HTTP POST /a2a/v1/tasks/send
    Server->>Server: Executes Currency Conversion Engine
    Server-->>Proxy: HTTP Response: "250 EUR is approximately 272.50 USD"
    Proxy-->>Coord: Passes result back into coordinator context
    Coord-->>User: "250 EUR converts to approximately 272.50 USD."
```

---

## 🔍 Core Component Breakdown

| Component | Class / Setting | Purpose |
|---|---|---|
| **Remote Proxy** | `RemoteA2aAgent` | Client-side agent proxy that handles HTTP networking and serializes turns into A2A protocol packets. |
| **Agent Card URL** | `agent_card="http://localhost:8001/..."` | Location of the remote service's well-known manifest. |
| **Sub-Agent Binding** | `sub_agents=[remote_agent]` | Attaches the remote agent into the coordinator's delegation tree. |

---

## 💻 Code Walkthrough

### 1. Client Configuration (`agent.py`)

```python
from google.adk.agents import Agent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent

# Connect to the remote A2A microservice
remote_currency_agent = RemoteA2aAgent(
    name="RemoteCurrencyAgent",
    agent_card="http://localhost:8001/.well-known/agent-card.json",
    description="Remote currency exchange calculation microservice.",
)

# Attach remote proxy to local coordinator
root_agent = Agent(
    name="TravelCoordinator",
    model="gemini-2.5-flash",
    instruction="Coordinate travel itineraries and delegate financial conversions to RemoteCurrencyAgent.",
    sub_agents=[remote_currency_agent],
)
```

---

## 🚀 How to Run

### Step 1: Launch the Remote A2A Server
In your first terminal:
```bash
cd ../a2a_00_server
uv run python -m uvicorn agent:a2a_app --port 8001
```

### Step 2: Execute Client Agent
In your second terminal:
```bash
# Option A: Standalone testable offline runner (Tests discovery and fallback simulation)
uv run python agent_noweb.py

# Option B: Run in ADK Web UI
adk web
```

---

## 🔗 Official Documentation Links

- [Google ADK RemoteA2aAgent Guide](https://adk.dev/a2a/client/)
- [Distributed Multi-Agent Architectures](https://adk.dev/agents/distributed/)
- [A2A Protocol Wire Specification](https://adk.dev/a2a/specification/)
