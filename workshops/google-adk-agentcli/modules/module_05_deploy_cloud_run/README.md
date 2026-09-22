# Module 05B: Deploying to Google Cloud Run (Containers & Event Triggers)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Module 05B: Deploying to Google Cloud Run (Containers & Event Triggers)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Module 05B: Deploying to Google Cloud Run (Containers & Event Triggers)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 05B: Deploying to Google Cloud Run (Containers & Event Triggers)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-agentcli`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Welcome to Module 05B of the **Zero-to-Hero Google ADK & `agents-cli` Workshop**.

This module covers deploying an autonomous ADK agent to **Google Cloud Run**, Google's fully managed serverless container platform. It highlights container packaging, concurrency tuning, health checks, and **event-driven invocation via Pub/Sub push subscriptions**.

---

## 🏗️ Architectural Overview

```mermaid
flowchart TD
    subgraph EventSources ["Event & Client Ingestion"]
        WebClient["HTTP REST / Webhook Client"]
        PubSubTopic["Google Cloud Pub/Sub Topic<br/>(orders-topic)"]
        Scheduler["Cloud Scheduler<br/>(Hourly Cron)"]
    end

    subgraph CloudRunService ["Google Cloud Run Service (Agent Container)"]
        direction TB
        Ingress["Cloud Run Ingress & TLS Termination"]
        
        subgraph FastAPI ["ADK FastAPI / Starlette Engine"]
            HealthEndpoint["GET /healthz"]
            ChatEndpoint["POST /run"]
            PubSubEndpoint["POST /apps/{app}/trigger/pubsub"]
        end

        subgraph CoreAgent ["Autonomous Agent Instance"]
            SecurityGuard["Auth & Payload Validator"]
            AgentLogic["Inventory & Notification Agent"]
            Tools["Notification & Restock Tools"]
        end
    end

    subgraph GoogleCloudServices ["Cloud Integrations"]
        Gemini["Gemini 2.5 Flash"]
        CloudLogging["Cloud Logging & Trace"]
    end

    WebClient -->|"Direct HTTPS POST"| ChatEndpoint
    PubSubTopic -->|"Push Subscription"| PubSubEndpoint
    Scheduler -->|"Cron Trigger"| PubSubEndpoint

    PubSubEndpoint --> SecurityGuard
    ChatEndpoint --> SecurityGuard
    SecurityGuard --> AgentLogic
    AgentLogic <--> Tools
    AgentLogic <--> Gemini
    AgentLogic --> CloudLogging
```

---

## 🔑 Key Features of Cloud Run for ADK Agents

1. **True Scale-to-Zero**: Zero idle cost when no agent requests are being processed.
2. **High Concurrency**: Cloud Run can process up to 80 concurrent agent sessions per container instance, dramatically reducing cold start overhead.
3. **Event-Driven Triggers**: Built-in support for Pub/Sub push triggers (`/apps/{app}/trigger/pubsub`) and Cloud Storage object finalization events.
4. **Custom Binaries & Libraries**: Freedom to install system dependencies (e.g. `ffmpeg`, `poppler`, custom C++ wheels) via `Dockerfile`.

---

## 🛠️ CLI Deployment Command Reference

Deploying to Cloud Run with `agents-cli` orchestrates container building via Cloud Build and provisions the service:

```bash
agents-cli deploy cloudrun \
  --project my-gcp-project-id \
  --region us-central1 \
  --service-name enterprise-cloudrun-agent \
  --concurrency 80 \
  --min-instances 0 \
  --max-instances 10 \
  --allow-unauthenticated false
```

### Useful CLI Flags
- `--service-name`: Name of the Cloud Run service.
- `--concurrency`: Max concurrent requests per container instance (recommended: `40`-`80` for I/O bound LLM streaming).
- `--min-instances`: Keep 1 instance warm to eliminate cold starts in production, or set `0` for dev/staging.
- `--allow-unauthenticated`: Control whether public invocations are accepted or require IAM authentication.

---

## 📂 Module Structure

```
modules/module_05_deploy_cloud_run/
├── README.md             # This architecture & deployment guide
├── Dockerfile            # Production-hardened container specification
├── .env                  # Environment configuration template
├── agent.py              # Cloud Run event agent with Pub/Sub & Webhook handling
└── agent_noweb.py        # Offline runner simulating Pub/Sub push trigger ingestion
```

---

## 🚀 Hands-On Walkthrough

### 1. Build and Test Locally Without Web / Container
Run the offline verification runner to test event envelope unpacking and tool logic:
```bash
uv run python agent_noweb.py
```
This tests:
1. Direct tool execution (inventory check, alert dispatch).
2. Base64-encoded Pub/Sub push envelope decoding.
3. Agent event processing and structured JSON response formatting.

### 2. Local Docker Container Verification
Test the container build locally (requires Docker installed):
```bash
docker build -t cloudrun-agent:dev .
docker run -p 8080:8080 --env-file .env cloudrun-agent:dev
```
Verify the health check endpoint:
```bash
curl http://localhost:8080/healthz
```

### 3. Deploy to Live Google Cloud Run
Authenticate and deploy:
```bash
gcloud auth application-default login
agents-cli deploy cloudrun \
  --project $PROJECT_ID \
  --region $LOCATION \
  --service-name inventory-event-agent
```
