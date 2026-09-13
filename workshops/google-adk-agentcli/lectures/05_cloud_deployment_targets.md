# Lecture 05: Production Deployment Across 3 Google Cloud Targets

In Lecture 05, we explore **Phase 5 (Deploy)**: deploying validated ADK agents to production infrastructure across Google Cloud's three official hosting targets.

---

## 1. The Three Hosting Targets

`agents-cli` natively provisions, packages, and deploys agents to three distinct architectures:

### 1. Vertex AI Agent Runtime (`agent_runtime`)
* **Architecture**: Fully managed serverless execution engine purpose-built for AI agents (formerly known as Agent Engine).
* **Key Advantages**:
  - **Zero Container Ops**: No Dockerfile or Kubernetes cluster to maintain; deployed directly via the `vertexai` reasoning engines API.
  - **Native Session State**: Automatically backed by `VertexAiSessionService` for durable, managed cross-turn persistence.
  - **Built-in Agent Identity**: Integrated with Google Cloud IAM for least-privilege service-to-service calls.
  - **Managed OAuth 2.0**: Native user consent flow (`--authorization-id`) allowing agents to call user-scoped Google APIs (Drive, Gmail, Calendar).

### 2. Google Cloud Run (`cloud_run`)
* **Architecture**: Managed serverless container platform with automatic request concurrency and scale-to-zero.
* **Key Advantages**:
  - **Public HTTPS Endpoints**: Perfect for receiving inbound webhooks, Pub/Sub push messages, and Eventarc triggers.
  - **Multi-Language Support**: Packages any language or custom binaries into a container image.
  - **Cost Optimal**: Inactive instances scale down to 0, incurring zero compute cost when idle.

### 3. Google Kubernetes Engine (`gke`)
* **Architecture**: Enterprise container orchestration platform running Autopilot or Standard clusters.
* **Key Advantages**:
  - **Co-located Hardware**: Run agents directly alongside dedicated GPU/TPU nodes hosting local models.
  - **Complex Networking**: Direct integration with private enterprise service meshes (Istio), VPC Service Controls, and cross-cloud VPNs.

---

## 2. The Deployment Workflow

Deploying with `agents-cli` involves four structured steps:

### Step 1: Provision Infrastructure (Terraform)
```bash
agents-cli infra single-project --project $PROJECT_ID
```
This applies the modular Terraform code in `deployment/terraform/single-project/`, setting up:
* The Agent's dedicated Service Account.
* Telemetry storage buckets (for Cloud Logging and prompt dumps).
* BigQuery datasets (for Agent Analytics).

### Step 2: Validate Deployment Manifests
```bash
agents-cli deploy --dry-run
```

### Step 3: Execute Deployment
```bash
# Request human approval before deploying
agents-cli deploy
```

### Step 4: Verify Health & Monitor Status
```bash
# Check status on long-running deployments
agents-cli deploy --status
```
