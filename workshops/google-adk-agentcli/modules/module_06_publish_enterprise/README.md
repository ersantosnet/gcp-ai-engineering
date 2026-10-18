# Module 06: Publishing to Gemini Enterprise & Agent Registry


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Module 06: Publishing to Gemini Enterprise & Agent Registry** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Module 06: Publishing to Gemini Enterprise & Agent Registry**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Module 06: Publishing to Gemini Enterprise & Agent Registry**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-agentcli`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Welcome to Module 06 of the **Zero-to-Hero Google ADK & `agents-cli` Workshop**.

This module explores how to publish and register autonomous ADK agents with **Gemini Enterprise** (the enterprise ecosystem that surfaces custom AI agents directly within Google Workspace, Gemini web apps, and internal company portals) and manage them via **Google Cloud Agent Registry**.

---

## 🏗️ Architectural Overview

Gemini Enterprise supports two distinct registration paradigms:

```mermaid
flowchart TD
    subgraph DeployedService ["Deployed Agent Service (Cloud Run / Agent Runtime)"]
        DirectEndpoint["ADK Streaming Endpoint<br/>POST /apps/hr-agent:streamQuery"]
        CardEndpoint["A2A Agent Card Spec<br/>GET /.well-known/agent-card.json"]
    end

    subgraph RegistrationModes ["Registration Modes via agents-cli"]
        ModeADK["ADK Native Mode<br/>(inspects deployment metadata)"]
        ModeA2A["A2A Protocol Mode<br/>(Agent Card schema validation)"]
    end

    subgraph EnterpriseControlPlane ["Gemini Enterprise & Agent Registry"]
        Registry["Google Cloud Agent Registry<br/>(Fleet Governance, IAM, Audit)"]
        GeminiApp["Gemini Enterprise Chat Portal"]
        Workspace["Google Workspace<br/>(Docs, Gmail, Drive)"]
    end

    DirectEndpoint --> ModeADK
    CardEndpoint --> ModeA2A

    ModeADK -->|"agents-cli publish gemini-enterprise"| Registry
    ModeA2A -->|"agents-cli publish gemini-enterprise --mode a2a"| Registry

    Registry --> GeminiApp
    Registry --> Workspace
```

---

## ⚖️ ADK Native Mode vs. A2A Protocol Mode

| Feature | ADK Native Mode (`--registration-mode adk`) | A2A Protocol Mode (`--registration-mode a2a`) |
| :--- | :--- | :--- |
| **Best For** | Pure ADK agents deployed on Cloud Run or Agent Runtime | Cross-framework or multi-vendor agent interoperability |
| **Contract** | ADK `/apps/{app}:streamQuery` protocol | Formal `agent-card.json` schema specification |
| **Discovery** | Auto-detected from deployment metadata | Explicitly declared capabilities, skills, and tools |
| **Security** | Google Cloud IAM Bearer tokens | OAuth2 / OIDC Bearer tokens with custom scopes |

---

## 📜 The A2A Agent Card (`agent_card.json`)

The **Agent-to-Agent (A2A)** specification uses a JSON manifest located at `/.well-known/agent-card.json` that describes what the agent can do, its owner, supported modalities, and invocation endpoints:

```json
{
  "spec_version": "1.0.0",
  "agent_id": "enterprise-benefits-advisor",
  "name": "Enterprise Benefits & HR Advisor",
  "description": "Helps enterprise employees navigate health plans, 401(k) matching, and leave policies.",
  "provider": {
    "organization": "Acme Corp HR Engineering",
    "contact_email": "hr-ai@acme.example.com"
  },
  "capabilities": {
    "streaming": true,
    "modalities": ["text"],
    "supported_protocols": ["a2a-v1", "adk-streamquery-v1"]
  },
  "endpoints": {
    "query": "https://benefits-agent-xyz-uc.a.run.app/apps/hr-agent:streamQuery",
    "card": "https://benefits-agent-xyz-uc.a.run.app/.well-known/agent-card.json"
  }
}
```

---

## 🛠️ CLI Publishing Command Reference

```bash
# Register via ADK mode using auto-detected Cloud Run deployment:
agents-cli publish gemini-enterprise \
  --project my-gcp-project-id \
  --location us-central1 \
  --registration-mode adk \
  --agent-name enterprise-benefits-advisor

# Register via A2A mode using explicit agent card:
agents-cli publish gemini-enterprise \
  --project my-gcp-project-id \
  --location us-central1 \
  --registration-mode a2a \
  --agent-card agent_card.json
```

### Fleet Management Commands
```bash
# List all published enterprise agents
agents-cli publish gemini-enterprise list --project $PROJECT_ID

# Inspect agent registration details
agents-cli publish gemini-enterprise describe --agent-name enterprise-benefits-advisor

# Unregister an agent
agents-cli publish gemini-enterprise delete --agent-name enterprise-benefits-advisor
```

---

## 📂 Module Structure

```
modules/module_06_publish_enterprise/
├── README.md             # This architecture & publishing guide
├── agent_card.json       # Formal A2A specification manifest
├── .env                  # Environment configuration template
├── agent.py              # HR Benefits Advisor agent with enterprise tools
└── agent_noweb.py        # Offline validator verifying Agent Card schema & reasoning
```

---

## 🚀 Hands-On Walkthrough

### 1. Validate Agent Card Schema & Agent Logic Offline
Run the offline verification runner:
```bash
uv run python agent_noweb.py
```
This tests:
1. Validating `agent_card.json` against the required A2A schema fields.
2. Executing HR policy & 401(k) benefits lookup tools.
3. Simulating conversational multi-turn inquiry.

### 2. Publish to Gemini Enterprise
Once your agent is deployed to Cloud Run or Agent Runtime:
```bash
agents-cli publish gemini-enterprise \
  --project $PROJECT_ID \
  --registration-mode a2a \
  --agent-card agent_card.json
```
Verify registration:
```bash
agents-cli publish gemini-enterprise list --project $PROJECT_ID
```
