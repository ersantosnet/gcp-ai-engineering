# 👑 Google ADK Advanced: Enterprise Architecture & Platform Engineering


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Google ADK Advanced: Enterprise Architecture & Platform Engineering** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Google ADK Advanced: Enterprise Architecture & Platform Engineering**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Google ADK Advanced: Enterprise Architecture & Platform Engineering**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Welcome to the **Google ADK Advanced Workshop**! This workshop explores mission-critical enterprise AI agent engineering across the four foundational pillars of the **Gemini Enterprise Agent Platform**: **Build**, **Scale**, **Govern**, and **Optimize**.

---

## 🏛️ Platform Architecture Overview

```mermaid
flowchart TD
    subgraph ClientLayer ["1. Client, Triggers & Multi-Protocol Ingress"]
        WebUI["Web & Mobile Clients<br/>(A2UI Generative UI)"]
        Events["Pub/Sub & Eventarc<br/>(Ambient Cloud Triggers)"]
        A2AClient["External Agent Systems<br/>(Agent2Agent Protocol)"]
        VoiceMic["Real-Time Audio Input<br/>(Gemini Live API)"]
    end

    subgraph GovernPillar ["2. GOVERN: Ingress Gateway, Identity & Guardrails"]
        Gateway["Agent Gateway<br/>(Rate Limiting & Origin Auth)"]
        ModelArmor["Model Armor<br/>(Prompt Injection & DLP PII Masking)"]
        HITL["Payload HITL Handshake<br/>(Interactive Human Authorization)"]
        Identity["Agent Identity<br/>(IAM Service Account)"]
    end

    subgraph BuildScalePillar ["3. BUILD & SCALE: ADK Engine & Tooling Ecosystem"]
        direction TB
        AppContainer["Enterprise App Packaging (google.adk.apps.App)"]
        GraphWorkflows["Complex Graph Workflows (JoinNode & RequestInput)"]
        MCP["Model Context Protocol (McpToolset & FastMCP)"]
        OpenAPI["OpenAPI 3.0 REST Toolsets (RestApiTool)"]
        MemoryBank["Agent Memory Bank (VertexAiMemoryBankService)"]
        SessionsDB["Durable Database Sessions (SQLite / Cloud SQL)"]
    end

    subgraph OptimizePillar ["4. OPTIMIZE: Quality Engineering & Telemetry"]
        Evals["AgentEvaluator<br/>(Trajectory & Rubric LLM Judges)"]
        Trace["Cloud Trace<br/>(Distributed Span Latency)"]
        Analytics["BigQuery Agent Analytics<br/>(Turn Auditing & Quality Flywheel)"]
    end

    WebUI --> Gateway
    Events --> Gateway
    A2AClient --> Gateway
    VoiceMic --> Gateway
    Gateway --> ModelArmor
    ModelArmor --> HITL
    HITL --> AppContainer
    Identity -.-> AppContainer
    AppContainer --> GraphWorkflows
    AppContainer --> MCP
    AppContainer --> OpenAPI
    AppContainer <--> MemoryBank
    AppContainer <--> SessionsDB
    AppContainer --> Trace
    AppContainer --> Analytics
    Analytics --> Evals
```

---

## 🗺️ Complete 17-Lesson Advanced Curriculum Map

Every lesson strictly implements the **Dual-Entry Pattern**:
* **`agent.py`**: Declarative definition exporting `root_agent` (or `app`) for interactive exploration (`adk web`).
* **`agent_noweb.py`**: Executable standalone verification script testable offline (`uv run python agent_noweb.py`).
* **`README.md`**: Architectural guide with Mermaid diagrams, code walkthroughs, and official documentation links (`https://adk.dev/...`).

| # | Lesson Directory | Primary Architectural Focus | Reference Pillar |
| :---: | :--- | :--- | :---: |
| **00** | [`task_mode_00_delegation`](./task_mode_00_delegation/README.md) | Enforcing strict Pydantic schemas via auto-generated `request_task` and `finish_task`. | **Build** |
| **01** | [`custom_agent_00_base_agent`](./custom_agent_00_base_agent/README.md) | Bespoke control flow, fallback pyramids, and async streaming subclassing `BaseAgent`. | **Build** |
| **02** | [`hitl_01_payload_confirmation`](./hitl_01_payload_confirmation/README.md) | Two-stage structured Human-in-the-Loop approval requesting data (PINs, codes). | **Govern** |
| **03** | [`a2a_00_server`](./a2a_00_server/README.md) | Exposing ADK agents as standard HTTP microservices via `to_a2a()` and `agent-card.json`. | **Build** |
| **04** | [`a2a_01_client`](./a2a_01_client/README.md) | Consuming remote A2A microservices over HTTP via `RemoteA2aAgent` client proxies. | **Build** |
| **05** | [`mcp_00_client_toolset`](./mcp_00_client_toolset/README.md) | Model Context Protocol client consuming stdio/SSE tool servers via `McpToolset`. | **Build** |
| **06** | [`mcp_01_server`](./mcp_01_server/README.md) | Exposing native ADK tools as an open MCP tool server using `FastMCP`. | **Build** |
| **07** | [`a2ui_00_generative_ui`](./a2ui_00_generative_ui/README.md) | Agent-to-User Interface: Emitting declarative `UiWidget` blueprints for rich clients. | **Build** |
| **08** | [`workflow_01_complex_graph_suspension`](./workflow_01_complex_graph_suspension/README.md) | Non-linear DAG workflows with parallel branches, `JoinNode`, and `RequestInput` suspension. | **Scale** |
| **09** | [`ambient_00_event_triggers`](./ambient_00_event_triggers/README.md) | Ambient agents reacting to Cloud Pub/Sub and Eventarc triggers via `adk api_server`. | **Govern** |
| **10** | [`openapi_00_rest_toolset`](./openapi_00_rest_toolset/README.md) | Automated REST tool generation parsing OpenAPI 3.0 JSON specifications. | **Build** |
| **11** | [`sessions_00_database_persistence`](./sessions_00_database_persistence/README.md) | Durable session persistence across cold container boots via `DatabaseSessionService`. | **Scale** |
| **12** | [`memory_00_long_term_memory`](./memory_00_long_term_memory/README.md) | Cross-session persistent knowledge retrieval via Agent Memory Bank & `LoadMemoryTool`. | **Scale** |
| **13** | [`live_00_audio_voice_streaming`](./live_00_audio_voice_streaming/README.md) | Low-latency bidirectional multimodal audio/voice streaming using `LiveRequestQueue`. | **Scale** |
| **14** | [`evaluation_00_agent_evaluator`](./evaluation_00_agent_evaluator/README.md) | Systematic testing beyond vibes: Trajectory matching & LLM-as-a-judge rubrics. | **Optimize** |
| **15** | [`deploy_00_fastapi_server`](./deploy_00_fastapi_server/README.md) | Custom FastAPI microservice with Server-Sent Events (SSE) and `/health` probes. | **Optimize** |
| **16** | [`agent_platform_00_gemini_enterprise`](./agent_platform_00_gemini_enterprise/README.md) | Enterprise platform packaging (`App`), Model Armor, and `deployment.yaml` governance. | **Scale & Govern** |

---

## 🛠️ Prerequisites & Setup

1. **Python 3.12+** (managed via `uv`).
2. **Install Workshop Dependencies**:
   ```bash
   uv sync
   ```
3. **Google Cloud Authentication**:
   ```bash
   gcloud auth application-default login
   ```

---

## 🚀 How to Run

### Option A: Interactive Web UI (`adk web`)
Launch the visual development UI to interact with any agent:
```bash
adk web
```

### Option B: Standalone Terminal Runner (`agent_noweb.py`)
Run the self-contained offline verification script in any lesson directory:
```bash
cd mcp_00_client_toolset
uv run python agent_noweb.py
```

---

## 🔗 Enterprise Documentation Links Reference

| Pillar | Architectural Domain | Documentation Reference |
|---|---|---|
| **Build** | Agent2Agent (A2A) Protocol | [https://adk.dev/a2a/](https://adk.dev/a2a/) |
| **Build** | Model Context Protocol (MCP) | [https://adk.dev/integrations/mcp/](https://adk.dev/integrations/mcp/) |
| **Build** | OpenAPI Toolset | [https://adk.dev/integrations/openapi/](https://adk.dev/integrations/openapi/) |
| **Build** | Task Mode Contracts | [https://adk.dev/agents/task-mode/](https://adk.dev/agents/task-mode/) |
| **Build** | A2UI Generative UI | [https://adk.dev/integrations/a2ui/](https://adk.dev/integrations/a2ui/) |
| **Scale** | Complex Graph Workflows & Suspension | [https://adk.dev/workflows/](https://adk.dev/workflows/) |
| **Scale** | Database Session Persistence | [https://adk.dev/sessions/database/](https://adk.dev/sessions/database/) |
| **Scale** | Vertex AI Memory Bank | [https://adk.dev/memory/](https://adk.dev/memory/) |
| **Scale** | Gemini Live API Audio Streaming | [https://adk.dev/live/](https://adk.dev/live/) |
| **Govern** | Ambient Agents & Event Triggers | [https://adk.dev/deployment/ambient/](https://adk.dev/deployment/ambient/) |
| **Govern** | Advanced Payload HITL | [https://adk.dev/tools-custom/confirmation/](https://adk.dev/tools-custom/confirmation/) |
| **Optimize** | Agent Evaluation & LLM Judges | [https://adk.dev/evaluation/](https://adk.dev/evaluation/) |
| **Optimize** | FastAPI Server Deployment | [https://adk.dev/deployment/fastapi/](https://adk.dev/deployment/fastapi/) |
| **Platform** | Gemini Enterprise Agent Platform | [https://docs.cloud.google.com/gemini/enterprise/docs/](https://docs.cloud.google.com/gemini/enterprise/docs/) |
