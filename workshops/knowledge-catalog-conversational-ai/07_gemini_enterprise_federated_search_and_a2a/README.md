# Module 07 — Gemini Enterprise, Federated Search & A2A

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

Module 07 distributes governed BigQuery Data Agents, Knowledge Catalog semantics, and custom ADK agents across an entire organization through **Gemini Enterprise**. You configure the app-level Assistant **Enable Knowledge Catalog** toggle, compare first-party per-user auth (`IAM` / `OAuth 2.1`) against third-party and A2A `OAuth 2.0`, publish agents via **A2A (`v0.3` compat)** into the **Agent Gallery**, enforce centralized MCP and agent governance through **Agent Registry** and **Agent Gateway**, and verify generated claims with **`CheckGroundingClient`** before rendering declarative **A2UI (`v0.8`/`v0.9`)** surfaces.

## Module Architecture

```mermaid
flowchart LR
    EMP["Employee in Gemini Enterprise App"] --> AST["Assistant (Enable Knowledge Catalog Toggle)"]
    AST -->|"1P Federated MCP (IAM / OAuth 2.1)"| DC["BigQuery / Spanner / Cloud SQL / AlloyDB"]
    AST -->|"Agent Gallery (Private/Enabled/Suspended/Disabled)"| GW["Agent Gateway + Agent Registry"]
    GW -->|"StreamableHTTP MCP"| MCP["Hosted KC MCP & Custom MCP Servers"]
    GW -->|"A2A v0.3 (/v1/card, /v1/message:send|stream)"| A2A["Data Agents & Cloud Run ADK Apps"]
    A2A -->|"X-Serverless-Authorization (OIDC) + Authorization (OAuth 2.0)"| RUN["Managed Agent Runtime"]
    RUN --> CG["CheckGroundingClient (<=200 facts, 4,096 tok)"]
    CG --> UI["Declarative A2UI (v0.8 / v0.9) Surface"]
```

## Lessons

| Lesson | Topic | Key Contracts & Guardrails | Artifacts |
| :--- | :--- | :--- | :--- |
| [07.1 — Assistant Knowledge Catalog Toggle & Federated Auth](./07.1_assistant_knowledge_catalog_toggle_and_federated_auth/README.md) | App-level KC toggle (Preview), federated auth split, dual-AlloyDB caveat, Org Policy, regional alignment | 1P IAM/`OAuth 2.1` vs 3P/A2A `OAuth 2.0`, `constraints/discoveryengine.managed.allowedDataSources`, `validate_regional_alignment` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| [07.2 — Publishing Data Agents, A2A & Agent Gallery](./07.2_publishing_data_agents_a2a_and_agent_gallery/README.md) | A2A (`v0.3` compat) publishing, dual-header Cloud Run auth, Gallery states, edition quotas | `agents-cli >= 1.15.0`, `X-Serverless-Authorization` OIDC, `Private`/`Enabled`/`Suspended`/`Disabled`, `Standard=1`/`Plus=10`/`Frontline=0` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| [07.3 — Agent Registry, Gateway & MCP Governance](./07.3_agent_registry_gateway_and_mcp_governance/README.md) | Centralized MCP governance, direct-A2A bypass risk, `StreamableHTTP`, connector vs. Data Agent | `GET {url}/v1/card`, `POST {url}/v1/message:send` and `:stream`, `StreamableHTTPConnectionParams`, `HOSTED_MCP_ENDPOINTS` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| [07.4 — CheckGroundingClient & A2UI Bridge](./07.4_check_grounding_client_and_a2ui_bridge/README.md) | Claim-level grounding verification & declarative UI bridge | Keyword-only `CheckGroundingClient`, `FactChunk`, `GroundingLimits(max_facts=200)`, `4,096`-token cap, A2UI `v0.8`/`v0.9` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |

## Authentication & Governance Quick Reference

Every enterprise integration crosses a distinct identity boundary; mixing them up causes silent privilege escalation or `401`/`403` failures.

| Path | Protocol / Header | Identity Scope | Key Risk to Prevent |
| :--- | :--- | :--- | :--- |
| **1P Data Cloud MCP (Federated)** | IAM pass-through or `OAuth 2.1` | Per-user | Falling back to a shared service account removes row/column security |
| **AlloyDB API-only `v1alpha`** | `AUTH_MODE_SERVICE_ACCOUNT` | Shared SA | Exposes rows across users unless isolated (contrast with console 1P federated connector) |
| **3P Connectors & A2A Calls** | `Authorization: Bearer` (`OAuth 2.0`) | Per-user delegated | Over-broad scopes or static credentials shared across teams |
| **Cloud Run Invoker Hop** | `X-Serverless-Authorization` (OIDC) | Caller service identity | Replacing `Authorization` drops end-user `OAuth 2.0` claims |
| **Direct A2A (Ungoverned)** | Direct HTTPS to agent endpoint | Bypasses Gateway | Skips Agent Gateway rate limits, audit logs, and Model Armor policies |

## Prerequisites

1. Complete Module 06 (or review `kc_ai_lab/ca_client.py` and `kc_ai_lab/catalog_ops.py`).
2. All `--print-plan` and `--dry-run` checks run offline with zero licensed Gemini Enterprise tenant required.
3. For optional live Gemini Enterprise app checks, configure `GEMINI_ENTERPRISE_APP_ID` and `GEMINI_ENTERPRISE_LOCATION` in `.env` and enable `discoveryengine.googleapis.com` and `agentregistry.googleapis.com`.

## Official Documentation

| Resource | Link |
| :--- | :--- |
| Connect Knowledge Catalog in Gemini Enterprise | [docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-knowledge-catalog](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-knowledge-catalog) |
| Agent Gallery | [docs.cloud.google.com/gemini/enterprise/docs/agent-gallery](https://docs.cloud.google.com/gemini/enterprise/docs/agent-gallery) |
| Agent Registry Overview | [docs.cloud.google.com/agent-registry/overview](https://docs.cloud.google.com/agent-registry/overview) |
| Grounding Check API (`groundingConfigs/check`) | [docs.cloud.google.com/gemini/enterprise/docs/reference/rest/v1/projects.locations.groundingConfigs/check](https://docs.cloud.google.com/gemini/enterprise/docs/reference/rest/v1/projects.locations.groundingConfigs/check) |
| Knowledge Catalog MCP Overview | [docs.cloud.google.com/knowledge-catalog/docs/mcp-overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
