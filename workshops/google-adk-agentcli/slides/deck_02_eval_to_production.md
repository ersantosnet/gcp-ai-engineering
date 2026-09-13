---
marp: true
theme: default
paginate: true
header: "Google ADK + Agents CLI Workshop | Lecture 2"
footer: "Google Cloud AI Engineering"
---

# Google ADK + Agents CLI & Agent Skills
## Part 2: Productionizing, Deploying, & Governing Agents
### From Tested Prototype to Enterprise Cloud Scale

---

# Transitioning to Production: `scaffold enhance`

When prototype logic is verified, add production infrastructure in-place:
```bash
agents-cli scaffold enhance . --deployment-target cloud_run
agents-cli scaffold enhance . --cicd-runner github_actions
```

**What Gets Injected?**
- Production Dockerfile optimized for high concurrency
- Terraform IaC in `deployment/terraform/`
- CI/CD workflow automation for GitHub Actions or Cloud Build
- FastAPI server wrapper (`app/fast_api_app.py`)

---

# The 3 Google Cloud Hosting Targets

| Target | Architecture | Best For |
|---|---|---|
| **Agent Runtime** | Managed Serverless Engine | Zero ops, native session state, managed OAuth |
| **Cloud Run** | Serverless Container | Webhooks, Pub/Sub push, scale-to-zero, A2A |
| **GKE** | Kubernetes Pods / Mesh | Dedicated GPUs/TPUs, complex enterprise VPCs |

---

# Target 1: Vertex AI Agent Runtime

- **Serverless Purpose-Built Execution**:
  - No container infrastructure to maintain.
  - Native `VertexAiSessionService` for durable multi-turn state.
  - Built-in IAM service identity.
- **Enterprise OAuth 2.0 Support**:
  - Direct user-consent delegation (`--authorization-id`) to access Google Drive, Gmail, or Calendar on behalf of users.

---

# Target 2: Google Cloud Run

- **High-Concurrency Serverless Containers**:
  - Automatically scales from zero to thousands of instances.
  - Inactive instances incur zero compute cost.
- **Public Inbound Event Endpoints**:
  - Perfect for Cloud Pub/Sub push subscriptions and Eventarc triggers.
  - Exposes `/.well-known/agent-card.json` for open A2A federation.

---

# Publishing to Gemini Enterprise

Centralized discoverability and enterprise governance:
```bash
# Agent Runtime registration
agents-cli publish gemini-enterprise \
  --registration-type adk \
  --agent-runtime-id $RUNTIME_ID \
  --gemini-enterprise-app-id $APP_ID

# Cloud Run A2A protocol registration
agents-cli publish gemini-enterprise \
  --agent-card-url https://my-agent.run.app/a2a/app/.well-known/agent-card.json \
  --gemini-enterprise-app-id $APP_ID
```

---

# Enterprise Observability: 3 Tiers

1. **Cloud Trace (OpenTelemetry)**:
   - Spans: `invocation` → `agent_run` → `call_llm` → `execute_tool`.
   - Diagnose latency bottlenecks in real time.
2. **Prompt-Response Logging**:
   - Regulatory auditing of raw prompts and tool responses in GCS.
3. **BigQuery Agent Analytics (`--bq-analytics`)**:
   - Structured tabular turn metrics in BigQuery.
   - Looker Studio dashboards tracking cost, token burn, and tool accuracy.

---

# The 3-Way AST Upgrade Lifecycle

Keep boilerplate up-to-date with newer `agents-cli` releases:
```bash
# Preview AST merge without applying
agents-cli scaffold upgrade --dry-run

# Auto-apply non-conflicting improvements
agents-cli scaffold upgrade --auto-approve
```

- Upgrades Terraform, Dockerfile, and scaffolding plumbing.
- **Guarantees custom business logic in `app/agent.py` is preserved**.

---

# Production Readiness Checklist

Before going live:
- [ ] Evaluation suite passes with >90% trajectory match
- [ ] Code formatted and linted (`agents-cli lint`)
- [ ] Service account granted least-privilege IAM roles
- [ ] Telemetry infrastructure provisioned (`infra single-project`)
- [ ] Agent registered in Gemini Enterprise catalog
- [ ] Liveness & readiness probes verified
