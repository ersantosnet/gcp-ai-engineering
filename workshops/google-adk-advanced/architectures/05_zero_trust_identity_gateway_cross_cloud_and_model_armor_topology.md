# ADR 05 — Zero-Trust Agent Identity, Registry, Agent Gateway, Cross-Cloud AIR, and Model Armor

- **Module Alignment:** `m05_governance_and_security` (`l05_1_agent_identity_and_least_privilege`, `l05_2_agent_registry_and_bindings`, `l05_3_agent_gateway_ingress_and_egress`, `l05_4_model_armor_defense_in_depth`)
- **Companions:** [Lecture 05](../lectures/05_zero_trust_identity_registry_gateway_and_model_armor.md) | [Cheatsheet 05](../cheatsheets/05_identity_registry_and_agent_gateway_matrix.md) | [Cheatsheet 06](../cheatsheets/06_model_armor_layers_and_endpoints.md) | [Deck 03](../slides/03_zero_trust_governance_multimodal_and_capstone_deck.md)

## 1. Architectural Context and Scope

Enterprise agents that query sensitive datasets and invoke downstream tools cannot rely on shared static service accounts, prompt-only safety instructions, or unauthenticated egress. Module 05 defines the complete zero-trust governance architecture across four layers:

1. **Non-impersonable Agent Identity & cryptographic binding (`l05_1` + conceptual CAA):** IAM Agent Identity (GA; Agent Runtime integration Preview) issues a dedicated SPIFFE principal locked at engine creation (`identity_type=AGENT_IDENTITY`), paired with zero-static-key `SecretManagerClient` retrieval and (conceptually, no org-admin lab) Context-Aware Access (CAA) auto-rotated **24-hour Google-managed X.509 certificates**, **mTLS**, and **RFC 9449 DPoP** proofs past the gateway.
2. **Centralized discovery & bindings (`l05_2`):** Google Cloud **Agent Registry** (`v1` GA) syncs writable `services/*` into read-only `agents/*`, `mcpServers/*`, and `endpoints/*`, enforces source-to-target `bindings/*`, and supports zero-touch auto-registration on Agent Runtime, Cloud Run (`--functional-type=mcp-server`), and GKE (`registry.gke.io/functional-type: "MCP_SERVER"`).
3. **Ingress/Egress Agent Gateway & Preview Cross-Cloud AIR (`l05_3`):** Distinguishes **Ingress** (`CLIENT_TO_AGENT`, strict **max 1 `CONTENT_AUTHZ`** policy -> Model Armor **XOR** NLC Semantic Governance) from **Egress** (`AGENT_TO_ANYWHERE`, **up to 4 custom authz policies** evaluated in **no guaranteed order**), enforces **Natural Language Constraints (NLC) only** for semantic governance (never CEL), and extends to multi-cloud CNCF Kubernetes via the Preview **3-Plane Cross-Cloud Agent Gateway** with satellite Envoy proxies running the **Agent Identity Runtime (AIR) sidecar**.
4. **Defense-in-depth Model Armor + Repository DLP-First Rule (`l05_4`):** Pairs ADK `2.15.0` `ModelArmorPlugin` (`google.adk.integrations.model_armor`) with a two-gap callback (`ByteDataItem` files/images + Cloud DLP tool-output de-identification) on regional endpoints (`modelarmor.<REGION>.rep.googleapis.com`). **Explicit Blueprint Notice:** Running Cloud DLP de-identification **before** regional Model Armor screening is a **repository blueprint rule**, not an official Model Armor API requirement.

## 2. Primary System Topology

### Diagram 1A — Google Cloud Defense-in-Depth & Agent Gateway Ingress/Egress Topology

```mermaid
flowchart LR
    CLIENT["Client / Caller"] --> IGW["Ingress Agent Gateway (CLIENT_TO_AGENT)<br/>ext_proc FULL_DUPLEX_STREAMED<br/>Max 1 CONTENT_AUTHZ: Model Armor XOR NLC"]

    IGW --> RT["Vertex AI Agent Runtime<br/>identity_type=AGENT_IDENTITY (Creation-Time Lock)<br/>SPIFFE ID + 24h X.509 mTLS + SecretManagerClient"]

    subgraph AppGuard["App Layer Defense-in-Depth (l05_4)"]
        DLP["1. Cloud DLP De-Identification<br/>(Repo Blueprint Rule: DLP First)<br/>L2 count = sum(r.count in results)"]
        MAP["2. ADK 2.15.0 ModelArmorPlugin + 2-Gap Callback<br/>Regional REP: modelarmor.us-central1.rep.googleapis.com<br/>ByteDataItem (69B-4MB, IMAGE us/eu) + Tool-Output DLP"]
    end

    RT --> DLP
    DLP --> MAP

    MAP --> EGW["Egress Agent Gateway (AGENT_TO_ANYWHERE)<br/>Up to 4 Custom Authz Policies (Unordered Eval)<br/>IAP/UAP + Agent Registry + Model Armor + NLC Semantic Gov"]

    CR_EGR["Cloud Run Agent Egress<br/>--ambient-networking --vpc-egress=all<br/>Envoy Sidecar -> SWP + EgressRouting"] --> EGW

    REG["Agent Registry (v1)<br/>services/* -> bindings/*"] -.-> EGW
    EGW --> TARGET["Remote MCP Servers · A2A Specialists · APIs"]
```

### Diagram 1B — Preview Cross-Cloud Agent Gateway 3-Plane Topology (Satellite Envoy + AIR Sidecar)

```mermaid
flowchart TD
    subgraph P1["Plane 1: Google Cloud SaaS Management Plane"]
        SAAS["Agent Registry · Regional Model Armor · IAP<br/>Workload Identity Federation (WIF) · Cloud Observability"]
    end

    subgraph P2["Plane 2: Cross-Cloud xDS Control Plane"]
        CTRL["agent-governance-cross-cloud-controller<br/>Streams xDS Routes, Policy Config & Authz Metadata"]
    end

    subgraph P3["Plane 3: Satellite Data Plane (EKS / AKS / On-Prem CNCF K8s)"]
        ENVOY["GCPAgentGateway (networkservices.googleapis.com/v1alpha1)<br/>Satellite Envoy Proxy"]
        AIR["Agent Identity Runtime (AIR) Sidecar<br/>Brokers SPIFFE Identity, mTLS & SDS TLS Certs via WIF"]
        WORK["Remote Multi-Cloud Agent Workload"]
    end

    SAAS <--> CTRL
    CTRL -->|"xDS Stream"| ENVOY
    SAAS <-->|"WIF Token Exchange"| AIR
    AIR <-->|"SDS mTLS Certs"| ENVOY
    WORK <--> ENVOY
```

## 3. Runtime Control and Data Sequence (Conceptual SPIFFE, 24h X.509 mTLS & RFC 9449 DPoP)

*Note: Context-Aware Access (CAA) X.509/DPoP enforcement requires organization-level admin configuration and is taught conceptually here with no live org-admin lab.*

```mermaid
sequenceDiagram
    participant Runtime as Agent Runtime (AGENT_IDENTITY)
    participant EGW as Egress Agent Gateway (ext_proc)
    participant Reg as Agent Registry + NLC + Model Armor
    participant CAA as Context-Aware Access (CAA)
    participant API as Downstream Google API / MCP / A2A

    Runtime->>Runtime: Auto-provision 24h X.509 cert + sign Auth DPoP proof bound to access token
    Runtime->>EGW: Establish mTLS connection + send request with Auth DPoP proof
    EGW->>EGW: Terminate mTLS and verify SPIFFE principal:// identity
    EGW->>Reg: Evaluate up to 4 unordered policies (IAP/UAP, Registry Binding, Model Armor, NLC)
    Reg-->>EGW: ALLOW verdict
    EGW->>EGW: Mint Gateway Resource DPoP proof bound to same agent pool key
    EGW->>CAA: Forward request with both Auth DPoP and Resource DPoP proofs
    CAA->>CAA: Verify cryptographic match against Agent Identity pool key
    CAA->>API: Authorize request (zero static keys, zero impersonation)
    API-->>Runtime: Tool response -> Cloud DLP (repo rule) + Model Armor tool-output screen
```

## 4. Component, IAM, and Service Contract Table

| Component | Exact Configuration / Endpoint / URI | Hard Limits & Mandatory Rules |
| :--- | :--- | :--- |
| **SPIFFE Agent Identity** | Org: `principal://agents.global.org-ORGANIZATION_ID.system.id.goog/resources/aiplatform/projects/PROJECT_NUMBER/locations/LOCATION/reasoningEngines/ENGINE_ID`<br/>Project: `principal://agents.global.proj-PROJECT_NUMBER.system.id.goog/...`<br/>Set: `principalSet://agents.global.org-ORGANIZATION_ID.system.id.goog/attribute.platformContainer/aiplatform/projects/PROJECT_NUMBER` | MUST set `identity_type=AGENT_IDENTITY` at engine creation (`.agent_engine_config.json` or SDK `v1beta1`); cannot be retrofitted; recreate mints a new SPIFFE ID; auto-grants `roles/aiplatform.agentDefaultAccess`, `roles/aiplatform.agentContextEditor`, `roles/serviceusage.serviceUsageConsumer` |
| **ADK Identity & Secrets** | `CredentialManager.register_auth_provider(GcpAuthProvider())`, `GcpAuthProviderScheme` (`google.adk.integrations.agent_identity`), `SecretManagerClient` (`google.adk.integrations.secret_manager`) | Zero static SA JSON keys; grant `roles/secretmanager.secretAccessor` scoped to specific secret versions |
| **Agent Registry (`v1`)** | `AgentRegistry(project_id, location)` (`google.adk.integrations.agent_registry`) | Writable `services/*` (`<= 10 KB` card/spec) syncs `agents/*`, `mcpServers/*`, `endpoints/*`; auto-reg on Agent Runtime, Cloud Run (`--functional-type=mcp-server`), GKE (`registry.gke.io/functional-type: "MCP_SERVER"`) |
| **Agent Gateway (Preview)** | `agent_gateway_config` (`client_to_agent_config` & `agent_to_anywhere_config`); Cloud Run `--ambient-networking --vpc-egress=all --functional-type=agent --identity-type=agent-identity` | Requires `AGENT_IDENTITY`; `ext_proc` + `FULL_DUPLEX_STREAMED`; up to `5,000` resources/gateway; billed at `15,000` calls per `\$0.085` vCPU-hr; **Ingress max 1 `CONTENT_AUTHZ`**; **Egress max 4 custom authz (unordered)** |
| **Semantic Governance (Preview)** | `gcloud beta ai semantic-governance-policies create` | **NLC ONLY** evaluated by an LLM (`ALLOW`/`DENY`, deploy `DRY_RUN` first); **NOT CEL** (CEL belongs to IAM Unified Access Policies / `iap.resources.egressViaIAP`) |
| **Model Armor (`l05_4`)** | `ModelArmorPlugin(config=ModelArmorConfig(...))` (`google.adk.integrations.model_armor`) | Regional `modelarmor.<LOCATION>.rep.googleapis.com` (PSC required in VPC) for ALL templates/sanitize; global `modelarmor.googleapis.com` **exclusively** for Floor Settings (HTTP `403` on templates); `ByteDataItem` `69 B`–`4 MB`, `65,536` tokens, `< 3` words `NO_MATCH_FOUND`, `IMAGE` Preview `us`/`eu` only; `SdpAdvancedConfig` `0.5 MB` |

## 5. Trade-Offs and Anti-Patterns

| Architectural Decision | Trade-Off | Mandatory Guardrail |
| :--- | :--- | :--- |
| **Ingress vs. Egress Policy Placement** | Ingress supports only 1 `CONTENT_AUTHZ` policy (cannot combine Model Armor and NLC on ingress) | Place deterministic Model Armor on ingress (fast ~42 ms prompt-injection block) and run NLC Semantic Governance + IAP/Registry on egress |
| **Cloud DLP Before Model Armor (Repo Rule)** | Adds ~18 ms per turn and an explicit DLP callback | Explicitly label as a **repository blueprint rule**; guarantees raw PII is stripped before Model Armor logs or LLM synthesis, and closes the `2.15.0` `ModelArmorPlugin` tool-output de-id gap |
| **Unordered Egress Policy Evaluation** | Up to 4 egress custom authz policies evaluate with no guaranteed sequence | Author each egress policy to be commutative and fail-closed on denial |

**Prohibited Anti-Patterns:**
- Calling `sanitizeUserPrompt` or template APIs on global `modelarmor.googleapis.com` (returns HTTP `403`) or calling regional REP from a VPC via Private Google Access instead of Private Service Connect (causes 404/TLS failures).
- Mutating project-wide Model Armor Floor Settings during automated `--live-gcp` smoke runs.
- Writing CEL expressions inside Semantic Governance policies (only Natural Language Constraints are accepted).
- Counting DLP findings via `s.count` instead of `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)` (`L2`).

## 6. Security, Org-Policy, and Cost Guardrails

- **Never disable CAA defaults in production:** Opt-out variables (`GOOGLE_API_ENABLE_RUNTIME_BOUND_TOKEN=false`, `GOOGLE_API_PREVENT_AGENT_TOKEN_SHARING_FOR_GCP_SERVICES=False`) exist only for emergency diagnostics and weaken DPoP/mTLS binding.
- **Fail-closed screening:** Keep `ModelArmorConfig(block_on_screening_failure=True)` so transient screening outages fail closed rather than passing uninspected payloads.
- **Predictable security cost:** At `15,000` calls per `\$0.085` vCPU-hr, Agent Gateway callout compute costs `\$0.0057` per `1,000` governed turns (`< \$0.01/1k` turns), while full 5-layer defense-in-depth adds `~250 ms` per turn.

### Cross-Cloud Gateway 3-Plane & AIR Sidecar Responsibility Matrix

| Plane | Control / Runtime Component | Core Security Responsibility |
| :--- | :--- | :--- |
| **Plane 1 — SaaS Management** | Agent Registry, Regional Model Armor, IAP, WIF, Cloud Observability | Single source of truth for agent/MCP catalog, security policies, identity trust roots, and centralized telemetry |
| **Plane 2 — Cross-Cloud Control** | `agent-governance-cross-cloud-controller` | Compiles Registry bindings and NLC/Model Armor policies into xDS streams pushed to remote satellite gateways |
| **Plane 3 — Satellite Data Plane** | `GCPAgentGateway` (`networkservices.googleapis.com/v1alpha1`) Envoy Proxy + **AIR Sidecar** | Enforces mTLS, policy callouts, and SPIFFE identity / SDS TLS certificate rotation via WIF on EKS, AKS, or on-prem K8s |

### Canonical ADK `2.15.0` Regional Model Armor + Repo DLP-First Rule Pattern

```python
from google.adk.apps import App
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin

# Repository Blueprint Rule (NOT an official Model Armor API requirement):
# Run Cloud DLP de-identification BEFORE regional Model Armor screening, and count findings via:
#   findings = sum(r.count for s in resp.overview.transformation_summaries for r in s.results)
model_armor_plugin = ModelArmorPlugin(
    config=ModelArmorConfig(
        prompt_template_name="projects/PROJECT_ID/locations/us-central1/templates/thelook-prompt",
        response_template_name="projects/PROJECT_ID/locations/us-central1/templates/thelook-response",
        tool_output_template_name="projects/PROJECT_ID/locations/us-central1/templates/thelook-tool",
        block_on_screening_failure=True,
        deidentify_sensitive_data=False,  # Handled first by Cloud DLP per repository blueprint rule
    ),
    client=regional_model_armor_client,  # api_endpoint="modelarmor.us-central1.rep.googleapis.com"
)

app = App(name="thelook_zero_trust", root_agent=root_agent, plugins=[model_armor_plugin])
```

## 7. Official Documentation References

- [IAM Agent Identity Overview](https://docs.cloud.google.com/iam/docs/agent-identity-overview)
- [Context-Aware Access for Agent Security](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security)
- [Google Cloud Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview)
- [Agent Gateway Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/agent-gateway-overview)
- [Cross-Cloud Agent Gateway Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agents/governance/agent-gateway-cross-cloud/overview)
- [Configure Semantic Governance Policies](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/policies/configure-semantic-governance)
- [ADK Model Armor Integration](https://adk.dev/integrations/model-armor/)
- [Model Armor: Sanitize Prompts and Responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)
- [Model Armor and Agent Gateway Integration](https://docs.cloud.google.com/model-armor/model-armor-agent-gateway-integration)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
