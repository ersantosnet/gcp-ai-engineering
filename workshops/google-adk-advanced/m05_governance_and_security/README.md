# Module 05: Governance, Zero-Trust Identity, Agent Gateway, and Model Armor

> **Estimated time:** 2.5–3.0 hours | **Level:** Advanced (L300–L400) | **Lessons:** 4 (IAM/Registry GA, Agent Gateway Preview dry-run, Model Armor 2.15 GA) | **Scenario:** TheLook Analyst Stage 3

## Overview

Enterprise AI deployments cannot rely on shared service accounts, static JSON keys, or prompt-only safety rules. Module 05 wraps the **TheLook Analyst** in four production defense-in-depth layers on Google Cloud:

1. **Agent Identity & Least Privilege (`l05_1`):** Creation-time `identity_type=AGENT_IDENTITY`, SPIFFE principal templates, `GcpAuthProvider` / `GcpAuthProviderScheme`, and lazy `SecretManagerClient` secret retrieval with zero static key files.
2. **Agent Registry & URN Bindings (`l05_2`):** `AgentRegistry` (`v1` GA) URN bindings (`urn:agent:...` -> `urn:mcp:...`), Cloud Run `--functional-type=mcp-server` and GKE `registry.gke.io/functional-type: "MCP_SERVER"` auto-registration, and fail-closed binding revocation.
3. **Agent Gateway Ingress/Egress & Semantic Governance (`l05_3`, Preview):** `CLIENT_TO_AGENT` ingress (max **1** `CONTENT_AUTHZ` policy) vs. `AGENT_TO_ANYWHERE` egress (up to **4** unordered custom `ext_proc` `FULL_DUPLEX_STREAMED` policies), Cloud Run `--ambient-networking --vpc-egress=all --functional-type=agent --identity-type=agent-identity`, and Natural-Language-Only (`NLC`, never CEL) Semantic Governance policies starting in `DRY_RUN`.
4. **Model Armor Defense-in-Depth (`l05_4`):** ADK `2.15.0`'s real `ModelArmorPlugin` (`google.adk.integrations.model_armor`) on **regional endpoints** (`modelarmor.<LOCATION>.rep.googleapis.com`) paired with a compact 2-gap callback closing ADK `2.15.0`'s two remaining limits (`ByteDataItem` `69 B`–`4 MB` / Preview `us`/`eu` images, and Cloud DLP de-identification on tool output **before** Model Armor—explicitly labeled as a **repository blueprint rule**).

## Module Architecture

```mermaid
flowchart TB
    Client["Analyst / Caller"] -->|"CLIENT_TO_AGENT<br/>Max 1 CONTENT_AUTHZ"| InGW["Agent Gateway Ingress<br/>(Preview — l05_3)"]
    InGW --> Agent["TheLook Governed Agent<br/>identity_type=AGENT_IDENTITY (l05_1)"]
    Agent -->|"Lazy Secret Lookup"| SM["Secret Manager<br/>(l05_1)"]
    Agent -->|"URN Binding Resolution"| Reg["Agent Registry<br/>urn:agent -> urn:mcp (l05_2)"]
    Agent -->|"Tool Output: DLP First (Repo Rule)"| DLP["Cloud DLP De-ID<br/>(l05_4)"]
    DLP -->|"Regional REP Endpoint"| MA["ADK 2.15 ModelArmorPlugin<br/>+ ByteDataItem Callback (l05_4)"]
    MA -->|"AGENT_TO_ANYWHERE<br/>Up to 4 Unordered ext_proc"| EgGW["Agent Gateway Egress<br/>+ NLC DRY_RUN (l05_3)"]
```

## Lesson Progression

| # | Lesson | Core ADK 2.15 & GCP APIs | Stage & Live Smoke | Time |
| :-: | :--- | :--- | :--- | :-: |
| 5.1 | [`l05_1_agent_identity_and_least_privilege`](l05_1_agent_identity_and_least_privilege/README.md) | `AGENT_IDENTITY`, SPIFFE, `GcpAuthProvider`, `GcpAuthProviderScheme`, lazy `SecretManagerClient` | IAM GA · Agent Runtime Preview | 35 min |
| 5.2 | [`l05_2_agent_registry_and_bindings`](l05_2_agent_registry_and_bindings/README.md) | `AgentRegistry`, URN bindings (`urn:agent:` -> `urn:mcp:`), Cloud Run & GKE auto-registration | GA (`v1`) | 35 min |
| 5.3 | [`l05_3_agent_gateway_ingress_and_egress`](l05_3_agent_gateway_ingress_and_egress/README.md) | `CLIENT_TO_AGENT` (<=1), `AGENT_TO_ANYWHERE` (<=4 unordered), `agent_gateway_config`, NLC `DRY_RUN` | Preview (tested labeled dry-run) | 40 min |
| 5.4 | [`l05_4_model_armor_defense_in_depth`](l05_4_model_armor_defense_in_depth/README.md) | `ModelArmorPlugin`, `ModelArmorConfig`, regional REP templates, 2-gap `ByteDataItem` + DLP callback | GA (Images Preview `us`/`eu`) · **In `live_smoke.txt`** | 45 min |

## Mandatory Security & Repository Invariants

- **Creation-Time Agent Identity Lock (`l05_1`, `l05_3`):** `identity_type=AGENT_IDENTITY` MUST be configured when creating an Agent Engine; it cannot be added retroactively, and `agent_gateway_config` requires it.
- **Lazy Import Discipline (`l05_1`, `l05_2`):** Both `SecretManagerClient()` and `AgentRegistry(project_id, location)` call `google.auth.default()` in `__init__`. Always instantiate them inside tool calls or runtime factories—never at module top level in `agent.py`.
- **Ingress vs. Egress Policy Limits (`l05_3`):** An ingress gateway accepts at most **1** `CONTENT_AUTHZ` policy (Model Armor and Semantic Governance cannot share an ingress gateway). An egress gateway supports up to **4** custom authz policies evaluated in **no guaranteed order**. Semantic Governance uses **Natural-Language Constraints (NLC) only**—never CEL.
- **Repository Blueprint Rule — DLP Before Model Armor (`l05_4`):** Running Cloud DLP de-identification on tool output *before* Regional Model Armor screening is an explicit **repository blueprint rule** (not an official Model Armor API requirement) that masks PII into `[INFO_TYPE]` tokens instead of triggering ADK `2.15.0`'s block-only tool output refusal.
- **Regional Endpoints & Floor-Setting Safety (`l05_4`):** Template CRUD and prompt/response sanitization always target regional `modelarmor.<LOCATION>.rep.googleapis.com` (`us-central1`). Global `modelarmor.googleapis.com` is used strictly for opt-in project-wide floor settings and is **never mutated** in `--live-gcp` smoke runs.

## Companion Reference Hub Artifacts

- **Deep-Dive Lecture:** [Lecture 05 — Zero-Trust Identity, Registry, Gateway & Model Armor](../lectures/05_zero_trust_identity_registry_gateway_and_model_armor.md)
- **Architecture Decision Record:** [Architecture 05 — Zero-Trust Identity, Gateway, Cross-Cloud & Model Armor Topology](../architectures/05_zero_trust_identity_gateway_cross_cloud_and_model_armor_topology.md)
- **Cheatsheets:** [Cheatsheet 05 — Identity, Registry & Gateway Matrix](../cheatsheets/05_identity_registry_and_agent_gateway_matrix.md) and [Cheatsheet 06 — Model Armor Layers & Endpoints](../cheatsheets/06_model_armor_layers_and_endpoints.md)
- **Slide Deck:** [Deck 03 — Zero-Trust Governance, Multimodal & Capstone](../slides/03_zero_trust_governance_multimodal_and_capstone_deck.md)
- **Validated Manifests:** [`infra/manifests/`](../infra/manifests/agent_engine_identity_config.json)

## Governance Control Plane Decision Matrix

| Security Objective | Control Mechanism | Where Enforced | Launch Stage |
| :--- | :--- | :--- | :---: |
| Eliminate static service account keys & shared identities | `identity_type=AGENT_IDENTITY` + SPIFFE principal + `GcpAuthProvider` | Agent Runtime creation + IAM | IAM GA · Runtime Preview |
| Fetch partner API tokens without `.env` secrets | Lazy `SecretManagerClient(location=...).get_secret(...)` | Runtime tool invocation | GA |
| Govern which agents may call which MCP/A2A tools | `AgentRegistry` URN bindings (`urn:agent:` -> `urn:mcp:`) + auth providers | Agent Registry (`v1`) | GA |
| Enforce perimeter content inspection & NLC tool policies | Agent Gateway (`CLIENT_TO_AGENT` <= 1; `AGENT_TO_ANYWHERE` <= 4) + NLC `DRY_RUN` | Cloud Network Services / Cloud Run | Preview (Dry-Run Tested) |
| Block prompt injections, screen images (`<= 4 MB`), mask tool PII | ADK `2.15.0` `ModelArmorPlugin` + 2-gap callback (DLP-first repo rule) | In-process ADK `App` plugin + Regional REP | GA (Images Preview `us`/`eu`) |

## Running Module 05 Locally

```bash
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_1_agent_identity_and_least_privilege/demo.py --offline
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_2_agent_registry_and_bindings/demo.py --offline
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress/demo.py --offline
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_4_model_armor_defense_in_depth/demo.py --offline
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Module Readiness Checklist

- [ ] Verified `l05_1` SPIFFE template, `GcpAuthProviderScheme`, lazy `SecretManagerClient`, and dual-credential `ValueError`.
- [ ] Verified `l05_2` URN validation, Cloud Run/GKE auto-registration metadata, and lazy `AgentRegistry` empty-arg `ValueError`.
- [ ] Verified `l05_3` Preview dry-run manifests (`CLIENT_TO_AGENT <= 1`, `AGENT_TO_ANYWHERE <= 4`, `AGENT_IDENTITY`, NLC-only `DRY_RUN`).
- [ ] Verified `l05_4` ADK `2.15.0` `ModelArmorPlugin`, DLP-before-Model-Armor tool output masking, `ByteDataItem` bounds (`69 B`–`4 MB`), and regional template teardown with zero floor-setting mutations.

## Regional Endpoints & Common Pitfalls

| Pitfall | Root Cause | Fix Enforced in Module 05 |
| :--- | :--- | :--- |
| `AgentLoader` fails in CI with missing ADC | `SecretManagerClient()` or `AgentRegistry()` instantiated at module import time | Instantiate lazily inside tool functions (`l05_1`, `l05_2`) |
| `ModelArmorPlugin` raises `Templates must be in the same location` | Mixing `us-central1` and `europe-west4` (or `global`) template URIs | Resolve all 3 templates in `GOOGLE_CLOUD_REGION` (`us-central1`) |
| Model Armor `403` on template creation | Targeting global `modelarmor.googleapis.com` instead of regional REP | Always use `modelarmor.<REGION>.rep.googleapis.com` for templates and sanitization |
| Ingress Agent Gateway rejects policy bundle | Attaching both Model Armor and Semantic Governance to `CLIENT_TO_AGENT` | Keep ingress `<= 1` `CONTENT_AUTHZ`; place multi-policy checks on `AGENT_TO_ANYWHERE` (`<= 4`) |
| Semantic Governance syntax rejected | Writing CEL (`request.auth.claims`) instead of natural language | Use Natural-Language Constraints (NLC) in `DRY_RUN`; reserve CEL for IAM UAP |

## Go Deeper

- [Guardrails, Security, and LLMOps Track](../../../learning/18-guardrails-security-and-llmops/README.md)
- [Model Armor Workshop — ADK & Framework Integrations](../../model-armor/04_framework_integrations_vertex_adk_langchain/README.md)
- [ADK Subagent Permissions Demo](../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
