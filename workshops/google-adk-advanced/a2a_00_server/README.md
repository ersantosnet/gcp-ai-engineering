# 🌐 Lesson: Agent2Agent (A2A) Protocol - Server

In standard ADK pipelines, agents share memory and run within the same Python process. However, in enterprise microservice architectures, agents often live in **separate services, repositories, or different languages** (Python, Go, Java, TypeScript).

The **Agent2Agent (A2A) Protocol** is an open standard allowing agents to discover each other, read capability cards, and exchange messages over HTTP.

In this lesson, you will learn how to convert an ADK agent into a standalone A2A microservice using **`to_a2a()`**.

---

## 🌟 Key Concept

The `to_a2a(agent)` utility wraps any ADK agent into a standard Starlette ASGI application:

```python
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import LlmAgent

agent = LlmAgent(
    name="CurrencyExchangeAgent",
    model="gemini-2.5-flash",
    description="Provides real-time currency conversion rates."
)

app = to_a2a(agent, host="localhost", port=8001, protocol="http")
```

When served with `uvicorn`:
1. It automatically publishes the **Agent Card** at `/.well-known/agent-card.json`.
2. External client agents (or other ADK instances) fetch this card to understand the agent's name, description, capabilities, and schema endpoints.
3. It exposes RPC endpoints to receive turns and stream back standardized A2A events.

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `a2a_00_server`.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner script:
```bash
uv run python agent_noweb.py
```
This script tests local agent execution, launches the ASGI application in-memory, and fetches `/.well-known/agent-card.json`.
