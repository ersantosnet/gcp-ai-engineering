# Long-Term Cross-Session Memory with Memory Bank

> **ADK Architecture Pillar:** **Scale** — Bridging conversational isolation by providing durable, semantic cross-session memory retrieval via the Agent Memory Bank (`VertexAiMemoryBankService` & `InMemoryMemoryService`).

---

## 🎯 Architectural Purpose

In traditional agent systems, conversations are strictly isolated to individual sessions. Once a session ends, all context, user preferences, and architectural decisions are lost.

The **Agent Memory Bank** enables agents to:
1. **Retain Knowledge Across Sessions**: Index completed sessions into a durable semantic memory store.
2. **On-Demand Recall (`load_memory`)**: Equip agents with tools to query historical interactions dynamically when relevant.
3. **Turn Preloading (`preload_memory`)**: Automatically inject relevant historical facts into the prompt before the model generates a response.
4. **Enterprise Scaling**: Seamlessly swap local testing stores (`InMemoryMemoryService`) with managed cloud infrastructure (`VertexAiMemoryBankService` on Vertex AI Agent Engine).

---

## 🏗️ Architecture & Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User as Principal Architect
    participant S1 as Session 1 (Q3 Tech Review)
    participant MB as Agent Memory Bank (Vertex AI / InMemory)
    participant S2 as Session 2 (Q4 Kickoff - New Session ID)
    participant Agent as Memory Architect Agent

    User->>S1: "ADR-2026-04: We decided to standardize on Google Cloud Pub/Sub & BigQuery Iceberg."
    S1->>S1: Turn Completed & Logged
    S1->>MB: add_session_to_memory(session_1)
    MB->>MB: Extract, vectorize, and index memories

    Note over S1, S2: ⏳ Days Later — New Session Started (Blank State) ⏳

    User->>S2: "What data ingestion and lakehouse storage decisions did we make?"
    S2->>Agent: Run turn with Runner(memory_service=MB)
    Agent->>MB: Tool Call: load_memory("data ingestion lakehouse storage")
    MB-->>Agent: Returns ADR-2026-04 (Pub/Sub + BigQuery Iceberg)
    Agent-->>User: "In your prior review, you decided to use Google Cloud Pub/Sub and BigQuery Iceberg tables."
```

---

## 🔍 Core Component Breakdown

| Component | Class / Tool | Description |
|---|---|---|
| **Local Memory Engine** | `InMemoryMemoryService` | In-memory semantic memory store for fast local iteration and unit testing. |
| **Enterprise Cloud Bank** | `VertexAiMemoryBankService` | Fully managed, production-grade memory bank running on Google Cloud Vertex AI Agent Engine. |
| **Enterprise RAG Memory** | `VertexAiRagMemoryService` | Managed memory service integrated with Vertex AI RAG corpora. |
| **On-Demand Memory Tool** | `LoadMemoryTool` (`load_memory`) | Model tool allowing the agent to formulate queries and retrieve memories on demand. |
| **Preload Memory Tool** | `PreloadMemoryTool` (`preload_memory`) | System tool that automatically retrieves and injects memory context before model inference. |

---

## 💻 Code Walkthrough

### 1. Declarative Agent (`agent.py`)
Equips the agent with the official `load_memory` tool:

```python
from google.adk.agents import Agent
from google.adk.tools import load_memory

root_agent = Agent(
    name="memory_architect_agent",
    model="gemini-2.5-flash",
    description="An AI enterprise architect assistant with access to persistent cross-session memory.",
    instruction=(
        "You are an enterprise AI architect. You have access to a long-term Memory Bank. "
        "Whenever the user asks about prior discussions, project decisions, or past sessions, "
        "always use the `load_memory` tool to search and retrieve relevant past context."
    ),
    tools=[load_memory],
)
```

### 2. Standalone Verification Runner (`agent_noweb.py`)
Demonstrates the full memory lifecycle:
1. Creates Session 1 and appends historical Architecture Decision Records (ADRs).
2. Indexes Session 1 into the Memory Bank via `await memory_service.add_session_to_memory(session_1)`.
3. Creates brand-new Session 2 with a fresh UUID and zero session state.
4. Performs semantic memory retrieval across session boundaries and answers the user query.

---

## 🚀 How to Run

### Dual-Entry Standard Execution:

```bash
# Option A: Standalone testable verification (Cross-session memory lifecycle)
uv run python agent_noweb.py

# Option B: Run in ADK Web UI
adk web
```

---

## 🔗 Official Documentation Links

- [Google ADK Memory Services Guide](https://adk.dev/memory/)
- [Vertex AI Agent Engine Documentation](https://cloud.google.com/vertex-ai/generative-ai/docs/agent-engine/overview)
- [Vertex AI RAG Service Integration](https://cloud.google.com/vertex-ai/generative-ai/docs/rag-overview)
