# Lecture 06: Gemini Enterprise Catalog & A2A Protocol Federation

In Lecture 06, we explore **Phase 6 (Publish)**: registering deployed agents into enterprise catalogs so employees, business systems, and other autonomous agents can discover and invoke them.

---

## 1. Why Register in Gemini Enterprise?

Deploying an agent as a standalone URL is only half the battle. In an enterprise:
* Employees need a central interface (such as Gemini Enterprise Chat) to find agents.
* Other microservices and agents need standardized schemas to invoke your agent programmatically.
* Central IT administrators need access governance, audit logging, and authorization controls.

`agents-cli publish gemini-enterprise` handles this registration automatically.

---

## 2. The Two Registration Modes

Depending on your deployment target, `agents-cli` supports two registration modes:

### Mode 1: Native ADK Registration (Agent Runtime)
When deployed to **Vertex AI Agent Runtime**, Gemini Enterprise invokes your agent natively via the `:streamQuery` endpoint on the reasoning engine resource.
* Under the hood, this routes directly into `AdkApp.streaming_agent_run_with_events()`.
* It provides end-to-end IAM authentication and supports OAuth 2.0 user delegation.

```bash
agents-cli publish gemini-enterprise \
  --registration-type adk \
  --agent-runtime-id projects/123/locations/us-central1/reasoningEngines/456 \
  --gemini-enterprise-app-id projects/123/locations/global/collections/default_collection/engines/my-app \
  --display-name "Enterprise Billing Auditor" \
  --description "Audits corporate invoices against ERP systems"
```

### Mode 2: A2A Protocol Registration (Cloud Run & GKE)
When deployed to **Cloud Run** or **GKE**, the agent is registered over the open **Agent-to-Agent (A2A)** protocol.
* Every project scaffolded by `agents-cli` automatically exposes an Agent Card at:
  `https://<service-url>/a2a/app/.well-known/agent-card.json`
* The publishing command fetches this JSON card to discover the agent's tools, schemas, and capabilities automatically.

```bash
agents-cli publish gemini-enterprise \
  --agent-card-url https://my-agent.run.app/a2a/app/.well-known/agent-card.json \
  --gemini-enterprise-app-id projects/123/locations/global/collections/default_collection/engines/my-app
```

### Required Permissions for A2A on Cloud Run:
Ensure the Google Discovery Engine service account has the invoker role on your Cloud Run service:
```bash
gcloud run services add-iam-policy-binding my-agent \
  --member="serviceAccount:service-${PROJECT_NUMBER}@gcp-sa-discoveryengine.iam.gserviceaccount.com" \
  --role="roles/run.servicesInvoker"
```
