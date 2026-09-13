# ☁️ Deployment Decision Matrix: Agent Runtime vs Cloud Run vs GKE

A comprehensive comparison matrix to help engineering teams select the optimal deployment target for Google ADK agents.

---

## 📊 Feature Comparison Matrix

| Capability | Vertex AI Agent Runtime | Google Cloud Run | Google Kubernetes Engine (GKE) |
|---|---|---|---|
| **Underlying Tech** | Managed Serverless Reasoning Engine | Managed Serverless Containers | Managed Kubernetes Pods & Nodes |
| **CLI Flag** | `--deployment-target agent_runtime` | `--deployment-target cloud_run` | `--deployment-target gke` |
| **Supported Languages** | Python | Any language via Docker container | Any language via Docker container |
| **Auto-scaling** | Built-in managed concurrency | Scale to 0 to thousands in seconds | HPA, VPA, Node Auto-provisioning |
| **Default Session Persistence** | Native `VertexAiSessionService` | In-Memory (Dev), Cloud SQL, AlloyDB | In-Memory (Dev), Cloud SQL, AlloyDB |
| **Gemini Enterprise Publish** | Native ADK (`:streamQuery`) | A2A Protocol (`agent-card.json`) | A2A Protocol (`agent-card.json`) |
| **OAuth 2.0 User Consent** | Built-in (`--authorization-id`) | Requires custom auth proxy | Requires custom auth proxy |
| **Event Triggers (Pub/Sub)** | Via `/api` passthrough URL | Direct public HTTPS push URL | Internal ingress / Knative |
| **Networking & Security** | Private Service Connect (PSC-I), VPC-SC | VPC Connector, Direct VPC Egress, IAP | Enterprise VPC, Istio Mesh, Calico |
| **Cost Model** | vCPU/RAM-hours when active | Per-request / instance-second | Node pool hourly rate + compute |
| **Operations Overhead** | Minimal (Zero container ops) | Low (Docker build + deploy) | High (Cluster maintenance & manifests) |

---

## 🎯 When to Choose Which Target

* **Choose Agent Runtime when:**
  - You want the fastest, zero-ops path to production for Python ADK agents.
  - You require native OAuth 2.0 user consent (e.g. agent acting on behalf of a Google Workspace user).
  - You want managed session persistence without managing database instances.

* **Choose Cloud Run when:**
  - You have variable, bursty traffic and want true scale-to-zero cost savings.
  - You are processing asynchronous event webhooks (Cloud Pub/Sub push, Eventarc, GitHub webhooks).
  - You are exposing your agent over the open A2A protocol to external clients.

* **Choose GKE when:**
  - Your organization has standardized on Kubernetes infrastructure and GitOps (ArgoCD/Flux).
  - You need to co-locate open-source LLMs on local GPUs/TPUs alongside your ADK agent.
  - You have complex private VPC peering and bespoke enterprise compliance policies.
