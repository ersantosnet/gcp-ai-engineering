# Cheatsheet 05 — Agent Identity (SPIFFE), Agent Registry, and Agent Gateway Matrix

- **Module Alignment:** `m05_governance_and_security` (`l05_1`–`l05_3`)
- **Companions:** [Lecture 05](../lectures/05_zero_trust_identity_registry_gateway_and_model_armor.md) | [ADR 05](../architectures/05_zero_trust_identity_gateway_cross_cloud_and_model_armor_topology.md) | [Cheatsheet 06](./06_model_armor_layers_and_endpoints.md)

## 1. Agent Identity SPIFFE Principal Formats & Creation-Time Lock (`l05_1`)

Agent Identity is **GA in IAM** and **Preview in Agent Runtime integration**. It issues a dedicated, non-impersonable per-agent principal with zero static keys and dual user+agent attribution on 3-legged OAuth (3LO).

| Principal Scope | Exact SPIFFE URI Template (Use Placeholders — Never Hardcode 12-Digit Numbers!) |
| :--- | :--- |
| **Org-Scoped Agent** | `principal://agents.global.org-ORGANIZATION_ID.system.id.goog/resources/aiplatform/projects/PROJECT_NUMBER/locations/LOCATION/reasoningEngines/ENGINE_ID` |
| **Project-Scoped (No Org)** | `principal://agents.global.proj-PROJECT_NUMBER.system.id.goog/resources/aiplatform/projects/PROJECT_NUMBER/locations/LOCATION/reasoningEngines/ENGINE_ID` |
| **Project Principal Set** | `principalSet://agents.global.org-ORGANIZATION_ID.system.id.goog/attribute.platformContainer/aiplatform/projects/PROJECT_NUMBER` |

> [!CAUTION]
> **Mandatory Creation-Time Lock:** You MUST declare `identity_type=types.IdentityType.AGENT_IDENTITY` (Vertex SDK `v1beta1`) or `{"identity_type": "AGENT_IDENTITY"}` in `.agent_engine_config.json` **at engine creation**. It cannot be added retroactively, and deleting + recreating the engine mints a new `ENGINE_ID` that invalidates previous IAM bindings.

- **Auto-provisioned base roles:** `roles/aiplatform.agentDefaultAccess`, `roles/aiplatform.agentContextEditor`, `roles/serviceusage.serviceUsageConsumer`.
- **ADK `2.15.0` Identity & Secret helpers:**
  ```python
  from google.adk.auth.credential_manager import CredentialManager
  from google.adk.integrations.agent_identity import GcpAuthProvider, GcpAuthProviderScheme
  from google.adk.integrations.secret_manager import SecretManagerClient

  CredentialManager.register_auth_provider(GcpAuthProvider())
  secret_client = SecretManagerClient()
  token = secret_client.get_secret("projects/PROJECT_ID/secrets/adk-thelook-demo-secret/versions/latest")
  ```

## 2. Context-Aware Access: 24h X.509 mTLS & RFC 9449 DPoP (Conceptual, No Lab)

Enabled by default on Agent Identity runtimes (org-admin configuration; taught conceptually without a lab):

| Cryptographic Layer | Mechanism | Security Guarantee |
| :--- | :--- | :--- |
| **24-Hour X.509 Certificate** | Auto-provisioned, auto-rotated every 24h by Google | Eliminates static key management and long-lived credential theft |
| **mTLS to APIs & Gateway** | Mutual TLS handshake authenticated by the 24h cert | Cryptographically proves agent runtime origin on every hop |
| **RFC 9449 DPoP Past Gateway** | Runtime signs **authorization DPoP proof** bound to token; Egress Gateway mints **resource DPoP proof** | Context-Aware Access (CAA) verifies both DPoP proofs against the same agent pool key, preventing bearer-token replay even past TLS termination |
| **Opt-Out Env Vars (Not Recommended)** | `GOOGLE_API_ENABLE_RUNTIME_BOUND_TOKEN=false`, `GOOGLE_API_PREVENT_AGENT_TOKEN_SHARING_FOR_GCP_SERVICES=False` | Diagnostic fallback only — leave enabled in production |

## 3. Google Cloud Agent Registry (`v1` GA; Skills & Remote MCP `v1alpha` Preview) (`l05_2`)

| Concept | Specification & Commands |
| :--- | :--- |
| **Data Model** | Writable `services/*` (max `10 KB` `agent-card.json` or `toolspec.json`) syncs read-only discovery collections `agents/*`, `mcpServers/*`, `endpoints/*` |
| **URN Formats** | `urn:agent:...`, `urn:mcp:...`, `urn:endpoint:...`, `urn:skill:...` |
| **Bindings (`bindings/*`)** | Map source agent URN -> target MCP/A2A URN with `--auth-provider-binding` and OAuth scopes |
| **Auto-Registration** | Agent Runtime (zero-touch); Cloud Run (`--functional-type=mcp-server`); GKE annotation (`registry.gke.io/functional-type: "MCP_SERVER"`) |
| **ADK `2.15.0` Client** | `AgentRegistry(project_id, location)` methods: `get_remote_a2a_agent()`, `get_mcp_toolset()`, `search_agents()`, `search_mcp_servers()` |

## 4. Agent Gateway Ingress vs. Egress Matrix (Preview) (`l05_3`)

| Attribute | Ingress Gateway (`CLIENT_TO_AGENT`) | Egress Gateway (`AGENT_TO_ANYWHERE`) |
| :--- | :--- | :--- |
| **Purpose** | Governs inbound caller traffic into an Agent Runtime (`streamQuery`) | Governs outbound agent calls to MCP servers, A2A specialists, and external APIs |
| **Policy Slot Hard Limit** | **Max `1` `CONTENT_AUTHZ` policy** (Model Armor **XOR** Semantic Governance — cannot share ingress!) | **Up to `4` custom authz policies**, evaluated in **no guaranteed order** (IAP/UAP, Registry, Model Armor, NLC) |
| **Transport & Scale** | `ext_proc` + `FULL_DUPLEX_STREAMED`; up to `5,000` registered resources/gateway | `ext_proc` + `FULL_DUPLEX_STREAMED`; billed at `15,000` calls per `\$0.085` vCPU-hr |
| **Identity Prerequisite** | `agent_gateway_config.client_to_agent_config.agent_gateway` strictly requires `identity_type="AGENT_IDENTITY"` | `agent_gateway_config.agent_to_anywhere_config.agent_gateway` strictly requires `identity_type="AGENT_IDENTITY"` |
| **Cloud Run Egress Flags** | N/A | `gcloud run deploy --ambient-networking --vpc-egress=all --functional-type=agent --identity-type=agent-identity` (Envoy sidecar -> SWP + `EgressRouting`) |

### Semantic Governance Policies (Preview) — NLC ONLY (Never CEL!)

```bash
# Deploy in DRY_RUN first; Natural Language Constraints (NLC) ONLY — CEL belongs to IAM UAP / IAP!
gcloud beta ai semantic-governance-policies create thelook-egress-nlc \
  --location=us-central1 \
  --mode=DRY_RUN \
  --natural-language-constraint="Deny any tool call exporting customer email addresses or unaggregated PII outside thelook_ecommerce."
```

- **Important Distinction:** Semantic Governance evaluates **Natural Language Constraints (NLC)** with an LLM (`ALLOW` / `DENY`). **CEL** expressions belong to IAM Unified Access Policies and IAP (`iap.resources.egressViaIAP`), NEVER Semantic Governance policies.

## 5. Preview Cross-Cloud Agent Gateway (3-Plane + AIR Sidecar)

| Plane | Deployed Component | Role in Multi-Cloud Governance |
| :--- | :--- | :--- |
| **1. SaaS Management Plane** | Agent Registry, Model Armor, IAP, WIF, Cloud Observability | Central catalog, security policies, identity trust root, and unified audit logs |
| **2. Cross-Cloud xDS Control Plane** | `agent-governance-cross-cloud-controller` | Pushes dynamic xDS routing and authz policy state to remote clusters |
| **3. Satellite Data Plane** | `GCPAgentGateway` (`networkservices.googleapis.com/v1alpha1`) Envoy Proxy + **Agent Identity Runtime (AIR) Sidecar** | Runs on EKS / AKS / on-prem CNCF K8s; AIR brokers SPIFFE identities, mTLS, and SDS TLS certificates via WIF |

## 6. Copy-Paste Creation-Time, Registry, and Gateway Recipes

### Creation-Time `.agent_engine_config.json` (Cannot Be Added Retroactively)

```json
{
  "identity_type": "AGENT_IDENTITY",
  "agent_gateway_config": {
    "client_to_agent_config": {
      "agent_gateway": "projects/PROJECT_ID/locations/us-central1/agentGateways/thelook-ingress-gw"
    },
    "agent_to_anywhere_config": {
      "agent_gateway": "projects/PROJECT_ID/locations/us-central1/agentGateways/thelook-egress-gw"
    }
  }
}
```

### Agent Registry Discovery & Cloud Run Egress Commands

```python
from google.adk.integrations.agent_registry import AgentRegistry

registry = AgentRegistry(project_id=project_id, location="us-central1")
mcp_tools = registry.get_mcp_toolset(mcp_server_name="thelook-bq-mcp")
remote_agent = registry.get_remote_a2a_agent(agent_name="thelook-margin-specialist")
discovered = registry.search_agents(query="thelook margin")
```

```bash
# Cloud Run auto-registration as MCP server in Agent Registry (v1)
gcloud run deploy thelook-mcp \
  --region=us-central1 --functional-type=mcp-server --no-allow-unauthenticated

# Cloud Run agent egress routing through Agent Gateway (Limited Preview)
gcloud run deploy thelook-egress-agent \
  --region=us-central1 --ambient-networking --vpc-egress=all \
  --functional-type=agent --identity-type=agent-identity
```

## 7. Quick Governance Checklist

- Verify `identity_type=AGENT_IDENTITY` is set before first deployment; recreate changes the SPIFFE ID and breaks existing IAM grants.
- Enforce at most **1 `CONTENT_AUTHZ`** policy on `CLIENT_TO_AGENT` ingress (Model Armor XOR NLC Semantic Governance); place additional policies (up to **4**, unordered) on `AGENT_TO_ANYWHERE` egress.
- Deploy every NLC Semantic Governance policy in `--mode=DRY_RUN` first and keep CEL exclusively inside IAM Unified Access Policies / IAP (`iap.resources.egressViaIAP`).

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
