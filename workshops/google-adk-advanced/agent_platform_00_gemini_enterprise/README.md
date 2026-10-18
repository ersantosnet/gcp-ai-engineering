# Gemini Enterprise Agent Platform Deployment & Governance


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Gemini Enterprise Agent Platform Deployment & Governance** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Gemini Enterprise Agent Platform Deployment & Governance**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Gemini Enterprise Agent Platform Deployment & Governance**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

> **ADK Architecture Pillar:** **Govern & Scale** — Packaging Google ADK applications for the enterprise platform lifecycle across the 4 core pillars: **Build**, **Scale**, **Govern**, and **Optimize**.

---

## 🎯 Architectural Purpose

Moving an agent from local experimentation to mission-critical enterprise production requires a unified platform architecture:
- **Build**: Declarative agents with multi-agent orchestration, Model Context Protocol (MCP), OpenAPI tooling, and structured task contracts.
- **Scale**: Cloud-native autoscaling on **Vertex AI Agent Engine** or **Cloud Run**, resilient graph workflows, Memory Bank, and real-time audio/voice streaming.
- **Govern**: Enforcing enterprise security via **Agent Identity** (dedicated IAM Service Accounts), **Agent Gateway** (API traffic rate limiting), and **Model Armor** (prompt injection filters and sensitive data DLP masking).
- **Optimize**: Closed-loop quality engineering with **Systematic Evaluations** (`AgentEvaluator`), distributed tracing with **Cloud Trace**, and **BigQuery Agent Analytics** data warehousing.

---

## 🏗️ Platform Topology Architecture

```mermaid
flowchart TD
    subgraph ClientLayer ["1. Client & Trigger Ingress"]
        Users["Web Clients / Mobile UI"]
        Events["Pub/Sub / Eventarc Triggers"]
    end

    subgraph GovernPillar ["2. GOVERN: Ingress Gateway & Model Armor"]
        Gateway["Agent Gateway<br/>(Rate Limiting & Auth)"]
        Armor["Model Armor Sanitization<br/>(Prompt Injection & DLP PII Masking)"]
        Identity["Agent Identity<br/>(IAM Service Account)"]
    end

    subgraph ScalePillar ["3. SCALE & BUILD: Agent Runtime"]
        Runtime["Vertex AI Agent Engine / Cloud Run<br/>(google.adk.apps.App)"]
        MemoryBank["Agent Memory Bank<br/>(Cross-Session Memory)"]
        SessionsDB["Durable Database Sessions<br/>(Cloud SQL PostgreSQL)"]
    end

    subgraph OptimizePillar ["4. OPTIMIZE: Observability & Quality Flywheel"]
        Trace["Cloud Trace<br/>(Latency & Span Telemetry)"]
        BQ["BigQuery Agent Analytics<br/>(Turn Logs & Quality Metrics)"]
        Evals["AgentEvaluator<br/>(Nightly Regression Suite)"]
    end

    Users --> Gateway
    Events --> Gateway
    Gateway --> Armor
    Armor --> Runtime
    Identity -.-> Runtime
    Runtime <--> MemoryBank
    Runtime <--> SessionsDB
    Runtime --> Trace
    Runtime --> BQ
    BQ --> Evals
```

---

## 🔍 The 4 Platform Pillars Breakdown

| Platform Pillar | Enterprise Capabilities | Manifest Implementation (`deployment.yaml`) |
|---|---|---|
| **1. BUILD** | Multi-agent teams, MCP servers/clients, OpenAPI REST toolsets, structured contracts. | `spec.agentPackage: { entrypoint: "app:app", runtime: "python3.12" }` |
| **2. SCALE** | Vertex AI Agent Engine, horizontal pod autoscaling, graph workflows, Gemini Live audio. | `spec.scaling: { target: "vertex-ai-agent-engine", minReplicas: 2, maxReplicas: 50 }` |
| **3. GOVERN** | Dedicated Service Account identity, Agent Gateway throttling, Model Armor prompt sanitization, DLP masking. | `spec.governance.modelArmor: { promptInjectionFilter: "BLOCK_MEDIUM_AND_ABOVE", maskPiiEntities: [...] }` |
| **4. OPTIMIZE** | Distributed tracing, BigQuery analytics dataset export, programmatic evaluation suites. | `spec.telemetry: { cloudTrace: true, bigqueryAnalytics: true, evaluations: "0 2 * * *" }` |

---

## 💻 Code Walkthrough

### 1. Enterprise App Packaging (`app.py`)
Uses `google.adk.apps.App` to bind the root agent with resumability settings:

```python
from google.adk.apps import App, ResumabilityConfig
from agent import root_agent

app = App(
    name="gemini_enterprise_governed_app",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

### 2. Declarative Governance Manifest (`deployment.yaml`)
Specifies Agent Identity, Model Armor sanitization, autoscaling boundaries, and telemetry sinks.

### 3. Verification & Compliance Runner (`agent_noweb.py`)
Parses `deployment.yaml`, audits compliance across all 4 pillars, executes a governed test turn, and outputs a 100% verification scorecard.

---

## 🚀 How to Run

### Dual-Entry Standard Execution:

```bash
# Option A: Standalone testable verification (Platform manifest audit & turn)
uv run python agent_noweb.py

# Option B: Run via ADK CLI
adk run app:app
```

---

## 🔗 Official Documentation Links

- [Gemini Enterprise Documentation](https://docs.cloud.google.com/gemini/enterprise/docs/)
- [Vertex AI Agent Engine Overview](https://cloud.google.com/vertex-ai/generative-ai/docs/agent-engine/overview)
- [Model Armor Prompt Sanitization & DLP](https://cloud.google.com/security/model-armor/docs/overview)
- [ADK Application Packaging Guide](https://adk.dev/deploy/agent-runtime/agents-cli/)
