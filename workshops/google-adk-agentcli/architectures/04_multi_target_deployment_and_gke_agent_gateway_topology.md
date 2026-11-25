# Architecture 04 — Multi-Target Deployment Topology & Preview GKE Agent Gateway

- **Module Alignment:** `m04_deployment_targets` (`l04_1_deploy_to_agent_runtime`, `l04_2_deploy_to_cloud_run_with_triggers`, `l04_3_deploy_to_gke`)
- **CLI & SDK Versions:** `google-agents-cli==1.15.0` + `google-adk==2.15.0` (`networking.gke.io/v1` Preview CRDs)
- **Companion Navigation:** [Track Blueprint](./00_agentcli_track_blueprint.md) | [Lecture 04](../lectures/04_deployment_targets_runtime_cloud_run_and_gke_gateway.md) | [Cheatsheet 03](../cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md) | [Slide Deck 02](../slides/02_terraform_wif_cicd_and_multi_target_deploy_deck.md)

## Architectural Context & Constraints

Real enterprises rarely standardize on a single compute substrate across every AI agent. Customer-facing copilots favor serverless managed sessions on **Vertex AI Agent Runtime**; event-driven analytical workers and custom ASGI webhooks favor **Cloud Run** with Identity-Aware Proxy (IAP), Cloud SQL, and Pub/Sub OIDC triggers; and regulated platform teams with existing Kubernetes clusters and private VPC mesh requirements deploy on **GKE Autopilot** fronted by the **Preview GKE Agent Gateway**. Module 04 demonstrates how a single `reference_app/` deploys cleanly across all three targets via `agents-cli deploy` (`agents-cli==1.15.0`).

Five verified operational invariants govern multi-target deployment:

1. **Unified Manifest-Driven `agents-cli deploy` (`1.15.0`):** `agents-cli deploy` reads `deployment_target` from `agents-cli-manifest.yaml` unless overridden via `-d/--deployment-target [agent_runtime|cloud_run|gke]`. Version `1.15.0` adds first-class security and governance flags: `--agent-gateway-ingress`, `--agent-gateway-egress`, `--key` (Cloud KMS CMEK on Agent Runtime creation), `--ingress [all|internal|internal-and-cloud-load-balancing]`, `--agent-identity`/`--no-agent-identity`, `--update-labels`, `--timeout [1<=x<=3600]`, `--skip-preflight`, and `--no-wait` / `--status`.
2. **Global Model Endpoint from Regional Compute:** All three targets run regionally in `us-central1` while `reference_app/` initializes `Gemini(model=..., client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")})` so GA Gemini 3.x/4 inference routes cleanly to `global`.
3. **Agent Runtime Active-Compute Billing & Managed Sessions:** Agent Runtime exposes `:streamQuery`, pairs natively with `VertexAiSessionService` and `VertexAiMemoryBankService`, and bills only active turn compute (`\$0.085/vCPU-hr`) and memory (`\$0.009/GiB-hr`) — costing `\$8.87/month` at `100,000` turns (`2.5s` active/turn, `1 vCPU`, `4 GiB RAM`, `1.5 GiB` storage) while idle turns bill `\$0.00`.
4. **Hardened Cloud Run Container & Event Triggers:** Absorbing legacy `deploy_00_fastapi_server`, `l04_2` serves ADK through ASGI (`get_fast_api_app`), exposes `/health` (never reserved Cloud Run health endpoints), excludes `.env` via `.dockerignore` (never baking secrets into images), supports `--iap` for human users and Google-signed Pub/Sub OIDC push to `/apps/{app}/trigger/pubsub` (`--trigger_oidc_audience`) for ambient analytics alerts.
5. **GKE Autopilot & Preview GKE Agent Gateway CRDs (`networking.gke.io/v1`):** `l04_3` validates Org-Policy GKE Autopilot (`adk-agentcli-vpc` with Private Google Access, Workload Identity, `enable_gke_autopilot = false` per R5) plus three Preview Kubernetes CRDs: `GCPAgentGateway` (promotes a standard Kubernetes `Gateway`), `GCPAuthzPolicy` (L7 identity and fine-grained MCP `tools/list` / `tools/call` RBAC), and `GCPExtensionBinding` (binds regional Model Armor via `ext_proc` `FULL_DUPLEX_STREAMED`). Ingress supports at most **1** `CONTENT_AUTHZ` policy (Model Armor XOR Semantic Governance); egress supports up to **4** custom authorization policies evaluated in unordered fashion.

## Primary System Topology

```mermaid
flowchart TD
    DISPATCH["agents-cli deploy (1.15.0)<br/>agents-cli-manifest.yaml or -d target<br/>--secrets --update-labels --no-wait --status"]

    subgraph T1["Target 1: Vertex AI Agent Runtime (us-central1)"]
        AR_EP["Reasoning Engine (:streamQuery)<br/>--agent-identity & --key (CMEK)"]
        AR_SES["VertexAiSessionService + Memory Bank<br/>($0.30/GiB-mo storage; idle compute $0)"]
        AR_GW["--agent-gateway-ingress / --agent-gateway-egress"]
    end

    subgraph T2["Target 2: Cloud Run (us-central1)"]
        CR_IAP["IAP (--iap) & Pub/Sub OIDC Push<br/>/apps/thelook/trigger/pubsub"]
        CR_APP["Hardened FastAPI ASGI Container<br/>/health probe, zero .env in image"]
        CR_SQL["Cloud SQL Sessions + Secret Manager"]
    end

    subgraph T3["Target 3: GKE Autopilot + Preview Agent Gateway"]
        GKE_GW["Kubernetes Gateway + GCPAgentGateway<br/>(networking.gke.io/v1, Preview)"]
        GKE_POL["GCPAuthzPolicy (MCP tools/call RBAC)<br/>+ GCPExtensionBinding (Model Armor ext_proc)"]
        GKE_POD["GKE Autopilot Pod (Custom VPC + PGA)<br/>Workload Identity -> adk-agentcli-rt SA"]
    end

    GLB["Vertex AI Global Endpoint<br/>gemini-3.8-flash + BigQuery thelook_ecommerce"]

    DISPATCH --> AR_EP
    DISPATCH --> CR_APP
    DISPATCH --> GKE_POD
    AR_GW --> AR_EP
    AR_EP --> AR_SES
    AR_EP --> GLB
    CR_IAP --> CR_APP
    CR_APP --> CR_SQL
    CR_APP --> GLB
    GKE_GW --> GKE_POL --> GKE_POD --> GLB
```

## Execution Sequence

```mermaid
sequenceDiagram
    participant Client as Caller / MCP Client
    participant GW as GKE Gateway + GCPAgentGateway (Preview)
    participant Authz as GCPAuthzPolicy (L7 MCP RBAC)
    participant MA as GCPExtensionBinding -> Regional Model Armor (ext_proc)
    participant Pod as GKE Autopilot Pod (reference_app/)
    participant GCP as Vertex AI (global) & BigQuery

    Client->>GW: HTTPS request or MCP tools/call payload
    GW->>Authz: Evaluate caller identity & allowed MCP tool name
    alt Unauthorized tool or identity
        Authz-->>Client: HTTP 403 Forbidden (blocked before pod)
    else Authorized
        GW->>MA: Stream payload via ext_proc FULL_DUPLEX_STREAMED
        alt Prompt injection or policy violation
            MA-->>Client: HTTP 403 Blocked by Model Armor template
        else Clean payload
            GW->>Pod: Forward verified request to reference_app/ container
            Pod->>GCP: Query BigQuery thelook_ecommerce & generate_content (global)
            GCP-->>Pod: Grounded response
            Pod-->>Client: Stream response with OTel trace context
        end
    end
```

## Key Trade-Offs & Alternatives Matrix

| Criterion | Vertex AI Agent Runtime | Cloud Run | GKE Autopilot + Preview Agent Gateway |
| :--- | :--- | :--- | :--- |
| **Operational overhead** | Lowest (fully managed runtime & sessions) | Low (container + ASGI + optional Cloud SQL) | Medium–High (Kubernetes CRDs, VPC/PGA, Gateway API) |
| **Cost at `100k` turns/mo** | `\$8.87/mo` (idle turns unbilled) | `~\$20/mo` (scale-to-zero) / `~\$42/mo` (`--min-instances=1`) | `~\$80–\$110/mo` (2-replica HA baseline) |
| **Zero-trust ingress** | Agent Identity + `--agent-gateway-ingress` | `--iap` + `--ingress internal-and-cloud-load-balancing` | `GCPAgentGateway` + `GCPAuthzPolicy` + `GCPExtensionBinding` |
| **Event-driven triggers** | API / scheduled callers | Native Pub/Sub OIDC push (`--trigger_oidc_audience`) | Knative / Pub/Sub consumer pods or Gateway ingress |
| **CMEK & private DNS** | `--key` (create-only), `--network-attachment`, `--dns-peering-domain` | Cloud Run VPC Connector / Direct VPC egress | Native Private Google Access VPC & GKE CMEK |
| **R5 Workshop Smoke** | **Live smoke (`l04_1`)** | **Live smoke (`l04_2`)** | **Terraform validate + dry-run only (`l04_3`)** |

## Preview GKE Agent Gateway CRD Contract (`networking.gke.io/v1`)

When deploying on GKE Autopilot, three Kubernetes Custom Resource Definitions promote a standard Gateway API resource into an identity-aware Agent Gateway enforcing MCP tool RBAC and inline Model Armor screening without modifying agent Python code:

```yaml
apiVersion: networking.gke.io/v1
kind: GCPAgentGateway
metadata:
  name: thelook-agent-gateway
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: Gateway
    name: thelook-external-gw
---
apiVersion: networking.gke.io/v1
kind: GCPExtensionBinding
metadata:
  name: thelook-model-armor-ingress
spec:
  targetRef:
    group: networking.gke.io
    kind: GCPAgentGateway
    name: thelook-agent-gateway
  producerExtension: "modelarmor.us-central1.rep.googleapis.com"
  processingMode: FULL_DUPLEX_STREAMED
```

| CRD (`networking.gke.io/v1`) | Direction | Cardinality & Ordering Limit | Primary Control |
| :--- | :--- | :--- | :--- |
| **`GCPAgentGateway`** | Ingress & Egress | 1 per target `gateway.networking.k8s.io/v1` `Gateway` | Promotes Gateway to agent-aware L7 proxy |
| **`GCPAuthzPolicy`** | Ingress & Egress | Egress supports up to `4` custom authz policies (unordered evaluation) | Enforces caller identity and MCP `tools/list` / `tools/call` allowlists |
| **`GCPExtensionBinding`** | Ingress (`ext_proc`) | Ingress allows max `1` `CONTENT_AUTHZ` policy (Model Armor XOR Semantic Governance) | Streams prompts/responses through regional Model Armor templates |

## Production Guardrails & Anti-Patterns

- **Never Use Positional Deploy Subcommands:** Always rely on `agents-cli-manifest.yaml` or pass `-d agent_runtime`, `-d cloud_run`, or `-d gke`.
- **Cloud Run Container Hygiene:** Exclude `.env` in `.dockerignore`, inject secrets exclusively via `--secrets`, expose `/health` for startup/liveness probes, bind the container ASGI app to `$PORT` (`8080`) inside Cloud Run while keeping local developer commands bound to `127.0.0.1`, and set `--min-instances=0` for dev or `>= 1` for latency-sensitive prod.
- **Gateway Cardinality Constraints:** Never attach both Model Armor and Semantic Governance to the same ingress gateway (max **1** `CONTENT_AUTHZ` policy on ingress); on egress gateways (up to **4** custom authz policies), design policies to be order-independent because evaluation order is not guaranteed.
- **DNS Peering Placeholders:** In documentation and Terraform examples for `--dns-peering-domain`, always use RFC-safe placeholders such as `'my-internal.corp.example.com.'`.
- **R5 Cost Safety:** Keep `enable_gke_autopilot = false` in workshop automation; test GKE Autopilot and Preview GKE Agent Gateway manifests with `terraform validate` and Kubernetes schema dry-runs unless an explicit live cluster budget is approved.

## Official Documentation References

- [ADK Deployment Overview](https://adk.dev/deploy/)
- [ADK Deploy to Agent Runtime](https://adk.dev/deploy/agent-runtime/)
- [ADK Deploy Agent Runtime with Agents CLI](https://adk.dev/deploy/agent-runtime/agents-cli/)
- [ADK Deploy Agent Runtime Reference](https://adk.dev/deploy/agent-runtime/deploy/)
- [ADK Test Deployed Agent Runtime](https://adk.dev/deploy/agent-runtime/test/)
- [ADK Deploy to Cloud Run](https://adk.dev/deploy/cloud-run/)
- [ADK Deploy to GKE](https://adk.dev/deploy/gke/)
- [Cloud Run Deploy ADK Agent Guide](https://docs.cloud.google.com/run/docs/ai/build-and-deploy-ai-agents/deploy-adk-agent)
- [Enabling IAP on Cloud Run](https://docs.cloud.google.com/iap/docs/enabling-cloud-run)
- [Pub/Sub Push Subscriptions](https://docs.cloud.google.com/pubsub/docs/push)
- [GKE Agent Workloads Concepts](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/machine-learning/agent-workloads)
- [GKE Agent Gateway Overview (Preview)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/gke-overview)
- [Set Up GKE Agent Gateway Ingress (Preview)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-gke-ingress)
- [Set Up GKE Agent Gateway Egress (Preview)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-gke-egress)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
