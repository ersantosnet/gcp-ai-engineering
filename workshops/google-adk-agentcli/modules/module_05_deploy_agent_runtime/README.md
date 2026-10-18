# Module 05A: Deploying to Vertex AI Agent Runtime (Reasoning Engine)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Module 05A: Deploying to Vertex AI Agent Runtime (Reasoning Engine)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Module 05A: Deploying to Vertex AI Agent Runtime (Reasoning Engine)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Module 05A: Deploying to Vertex AI Agent Runtime (Reasoning Engine)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-agentcli`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Welcome to Module 05A of the **Zero-to-Hero Google ADK & `agents-cli` Workshop**.

This module demonstrates how to deploy an autonomous ADK agent to **Google Cloud Vertex AI Agent Runtime** (formerly Vertex AI Reasoning Engine), Google Cloud's fully managed, serverless execution environment designed specifically for reasoning models and agentic workflows.

---

## 🏗️ Architectural Overview

Vertex AI Agent Runtime provides an enterprise-grade execution fabric that abstracts away infrastructure management, container building, and cluster scaling:

```mermaid
flowchart TD
    subgraph DeveloperWorkstation ["Developer Workstation"]
        CLI["agents-cli deploy agent-runtime"]
        LocalAgent["ADK Agent Code<br/>(agent.py)"]
        Spec[".agents-cli-spec.md"]
    end

    subgraph GoogleCloudPlatform ["Google Cloud Platform"]
        subgraph Staging ["Staging & Packaging"]
            GCS["Cloud Storage Bucket<br/>(gs://staging-bucket/agent.pkl)"]
        end

        subgraph VertexRuntime ["Vertex AI Agent Runtime"]
            Engine["Reasoning Engine Service<br/>(Serverless Auto-Scaling)"]
            SessionSvc["VertexAiSessionService<br/>(Managed Long-Term State)"]
        end

        subgraph GeminiVertex ["Vertex AI Gemini Models"]
            GeminiPro["gemini-4-argon"]
            GeminiFlash["gemini-3.8-flash"]
        end
    end

    CLI -->|"1. Packages dependencies & code"| GCS
    CLI -->|"2. Provisions Reasoning Engine"| Engine
    Engine -->|"Loads code & weights"| GCS
    Engine <-->|"Read / Write Sessions"| SessionSvc
    Engine <-->|"Queries & Tool Calling"| GeminiPro
```

---

## 🔑 Key Concepts & Architectural Advantages

| Feature | Vertex AI Agent Runtime | Traditional Server / VM |
| :--- | :--- | :--- |
| **Infrastructure** | Serverless, zero cluster management | Kubernetes or VM cluster management |
| **State Management** | Native `VertexAiSessionService` persistence | External Redis, PostgreSQL, or DynamoDB |
| **Authentication** | Google Cloud IAM service account tokens | Custom API keys or external secrets |
| **Tool Execution** | Isolated sandboxed tool calls | Custom microservices or container sandbox |
| **Scale-to-Zero** | Automatic billing freeze during idle periods | Manual node autoscaling policies |

---

## 🛠️ CLI Deployment Command Reference

Deploying to Agent Runtime using `agents-cli` is a one-step operation that inspects your local environment, resolves dependencies, stages artifacts in GCS, and registers the Reasoning Engine resource:

```bash
agents-cli deploy agent-runtime \
  --project my-gcp-project-id \
  --region us-central1 \
  --staging-bucket gs://my-agent-staging-bucket \
  --service-account agent-runner@my-gcp-project-id.iam.gserviceaccount.com \
  --display-name "Enterprise Customer Support Agent"
```

### Useful CLI Flags
- `--project`: Target Google Cloud Project ID.
- `--region`: GCP Region (e.g. `us-central1`, `europe-west4`).
- `--staging-bucket`: GCS bucket for code serialization and wheel packaging.
- `--service-account`: Dedicated IAM Service Account assigned to the reasoning engine.
- `--env-vars`: Comma-separated environment variables to inject into the runtime.

---

## 📂 Module Structure

```
modules/module_05_deploy_agent_runtime/
├── README.md             # This architecture & deployment guide
├── .env                  # Environment configuration template
├── agent.py              # Serverless customer support agent with IAM & session handling
└── agent_noweb.py        # Offline verification runner simulating Reasoning Engine deployment
```

---

## 🚀 Hands-On Walkthrough

### 1. Configure Environment
Inspect and set your GCP credentials in `.env`:
```bash
cp .env.example .env  # Or edit .env directly
```

Ensure the following variables are configured:
```ini
GOOGLE_GENAI_USE_VERTEXAI=true
PROJECT_ID=your-project-id
LOCATION=us-central1
STAGING_BUCKET=gs://your-agent-staging-bucket
```

### 2. Verify Packaging & Execution Locally (No Web Required)
Run the offline verification runner:
```bash
uv run python agent_noweb.py
```
This tests:
1. Environment pre-flight check (Vertex AI API, Cloud Storage, IAM principal validation).
2. Agent initialization with managed session state abstractions.
3. Order tracking and customer policy verification tools.
4. Reasoning Engine deployment packaging simulation.

### 3. Deploy to Live Cloud Environment
When authenticated to GCP (`gcloud auth application-default login`):
```bash
agents-cli deploy agent-runtime \
  --project $PROJECT_ID \
  --region $LOCATION \
  --staging-bucket $STAGING_BUCKET
```

---

## 💡 Best Practices for Agent Runtime

1. **Keep Imports Lean**: Ensure third-party dependencies are specified in `pyproject.toml` so `agents-cli` builds the remote wheel archive cleanly.
2. **Use Managed Sessions**: Leverage `VertexAiSessionService` rather than local memory to ensure conversation state persists across reasoning engine replicas.
3. **Least-Privilege IAM**: Grant the agent's service account only the roles it strictly needs (e.g., `roles/aiplatform.user`, `roles/storage.objectViewer`).
