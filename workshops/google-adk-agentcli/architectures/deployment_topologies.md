# ☁️ Cloud Deployment Topologies: Architecture Comparison

This blueprint compares the three official Google Cloud hosting targets supported by `agents-cli`: **Agent Runtime (Vertex AI Agent Engine)**, **Google Cloud Run**, and **Google Kubernetes Engine (GKE)**.

---

## 🏛️ Topology Architectures

```mermaid
flowchart TD
    subgraph AR["Target 1: Agent Runtime (Vertex AI Agent Engine)"]
        AR_REQ["Caller / Client"] --> AR_GATE["Vertex AI API Gateway<br/>(:streamQuery endpoint)"]
        AR_GATE --> AR_CONTAINER["Managed Agent Runtime Container"]
        AR_CONTAINER --> AR_SVC["Native VertexAiSessionService<br/>(Persistent, Managed Storage)"]
        AR_CONTAINER --> AR_PASSTHROUGH["/api Passthrough<br/>(Reaches /apps/{app}/trigger/*)"]
        AR_CONTAINER --> AR_IAM["Managed Agent Service Identity (IAM)"]
    end

    subgraph CR["Target 2: Google Cloud Run (Serverless Container)"]
        CR_REQ["User / Webhook / PubSub"] --> CR_INGRESS["Cloud Run Ingress (HTTPS)"]
        CR_INGRESS --> CR_FASTAPI["Unified FastAPI App Container"]
        CR_FASTAPI --> CR_A2A["/.well-known/agent-card.json (A2A Protocol)"]
        CR_FASTAPI --> CR_TRIGGERS["/apps/{app}/trigger/pubsub & eventarc"]
        CR_FASTAPI --> CR_SQL["Cloud SQL / AlloyDB / Agent Platform Sessions"]
    end

    subgraph GKE["Target 3: Google Kubernetes Engine (Enterprise Cluster)"]
        GKE_ING["Enterprise Gateway / Load Balancer"] --> GKE_POD["Agent Pods (Autopilot / Standard)"]
        GKE_POD --> GKE_WIF["Workload Identity Federation"]
        GKE_POD --> GKE_GPU["Co-located GPUs / TPUs (Local Inference)"]
        GKE_POD --> GKE_MESH["Istio Service Mesh / Private Interconnect"]
    end
```

---

## ⚖️ Deployment Decision Matrix

| Dimension | Agent Runtime (`agent_runtime`) | Cloud Run (`cloud_run`) | GKE (`gke`) |
|---|---|---|---|
| **Primary Workload** | Managed conversational agents | API services, webhooks, event triggers | Large enterprise clusters, multi-service mesh |
| **Language Support** | Python | Any language (Docker container) | Any language (Kubernetes Pods) |
| **Scaling Dynamics** | Managed automatic auto-scaling | Concurrency scaling to zero (cost-optimal) | Horizontal Pod Autoscaler (HPA / KEDA) |
| **Session Persistence** | Native `VertexAiSessionService` | Cloud SQL, AlloyDB, or Agent Platform Sessions | Cloud SQL, AlloyDB, or Agent Platform Sessions |
| **Event Triggers** | Via Agent Engine `/api` passthrough | Native public HTTP push endpoints | Internal ingress / Kubernetes jobs |
| **OAuth User Consent** | Built-in managed OAuth (`--authorization-id`) | Requires custom reverse-proxy / auth server | Requires custom reverse-proxy / auth server |
| **Setup Complexity** | Low (single CLI command) | Medium (Dockerfile + Terraform) | High (Kubernetes manifests + networking) |
| **Best For** | Minimum ops, enterprise Gemini apps | Webhook processors, high-concurrency microservices | Strict enterprise compliance, on-prem peering |
