# ADR 10 — Lakehouse MLOps, AgentOps, AIOps, Capstone Grader & Studio Architecture

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Status:** Accepted (Production Reference Architecture — Module `10` & Showcase Studio)
**Date:** `2026-11-26`
**Scope:** [`10_lakehouse_mlops_agentops_aiops_and_capstone/`](../10_lakehouse_mlops_agentops_aiops_and_capstone/README.md) · [Lecture 10](../lectures/10_lakehouse_mlops_agentops_aiops_and_capstone.md) · `studio/` (`127.0.0.1:8092`)
**Navigation:** [Architectures Hub](./README.md) · [Blueprint 00](./00_gold_standard_workshop_blueprint.md) · [References Hub](../references/README.md)

## 1. Context & Problem Statement

Connecting machine learning pipelines, autonomous AI agents, automated operations, and an interactive architecture console to an enterprise Google Cloud Lakehouse introduces five compounding risks:

1. **Training-Serving Skew & Ephemeral Inputs:** Mutable staging directories break ML auditability, slow GPU/TPU epochs via object-store prefix listing overhead, and hide feature distribution shifts until downstream business metrics erode.
2. **Agent Privilege Creep & Token Theft:** Autonomous agents sharing static service accounts or bearing unconstrained OAuth tokens amplify indirect prompt injections buried inside unstructured lakehouse columns into cross-project data exfiltration.
3. **Unchecked PII Egress to Guardrail Services:** Sending unredacted user prompts or structured tool payloads directly to content-safety filters leaks raw PII into screening calls, while mutating project-wide Model Armor floor settings creates silent blast radius across unrelated workloads.
4. **Disconnected FinOps, SecOps & Data Reliability Loops:** When Cloud Billing exports, audit logs, and Auto-DQ failures sit in separate silos, small-file degradation, runaway token usage, and suspicious access to high-sensitivity tables go undetected for hours.
5. **Shallow Verification & Unsafe Demo Frontends:** Hardcoded static tests give false confidence on agent safety pipelines, and carelessly deployed developer UIs expose SSRF, XSS, or accidental public binding (`0.0.0.0`).

## 2. Architectural Decision

We standardize a unified, regionally anchored **MLOps + AgentOps + AIOps + Showcase Studio** architecture over the `us-central1` writable Lakehouse spine (with canonical Gemini inference routed to `global` and read-only public datasets isolated in `US`):

### 2.1 Lakehouse MLOps Standard (`10.1`)

- **Immutable Snapshot Pinning:** Require every production training manifest to record the exact Apache Iceberg `snapshot_id` (and corresponding BigQuery `FOR SYSTEM_TIME AS OF` timestamp) and attach a named Iceberg Tag when retention exceeds the `5`-day default Lakehouse auto-GC horizon.
- **High-Throughput POSIX Reads:** Standardize GPU/TPU training ingestion on **Cloud Storage FUSE (`GCS FUSE`)** backed by **Hierarchical Namespace (`HNS`)** buckets (atomic checkpoint renames, up to `8x` initial QPS) and zonal **Rapid Cache** SSD caching in the compute zone.
- **Unified Feature Serving & Drift Monitoring:** Publish curated Gold Data Products into Vertex AI **`FeatureOnlineStore`** via **`FeatureView`** (`FetchFeatureValues`, `StreamingFetchFeatureValues`, `FeatureViewDirectWrite`, and `SearchNearestEntities` on Optimized stores). Monitor online skew and drift via **`ModelMonitoringService`** (`ModelMonitor` + `ModelMonitoringJob` reading `ModelMonitoringBigQuerySource` over training snapshots and `VertexEndpointLogs`), firing alerts at `PSI >= 0.10` (warning) and `PSI >= 0.25` (critical).

### 2.2 Zero-Trust Lakehouse AgentOps Standard (`10.2`)

- **Graph-Compiled ADK `2.15` Workflows:** Mandate `google.adk.workflow.Workflow` (`START`, explicit `Edge`s, `FunctionNode`s, `LlmAgent`) scoped by Medallion tier (`bronze` ops-only, `silver` steward/PR-gated, `gold` certified `DataProducts` read-only). Pin canonical models exclusively (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2` on `global`; `gemini-3.8-live` on `us-central1`).
- **Four-Layer Zero-Trust Identity:** Replace shared service accounts for deployed agents with **IAM Agent Identity** (SPIFFE ID, auto-rotated X.509, `PAB`, and `AuthProvider` `2LO`/`3LO` delegation with dual audit attribution), enforce **Context-Aware Access (`mTLS` + RFC 9449 `DPoP`)** end-to-end across Agent Gateway termination, enforce **IAP for Agents** (`UAP` allow/deny) on ingress and egress, and request table-scoped **Credential Vending** (`X-Iceberg-Access-Delegation: vended-credentials`) plus `x-goog-user-project`.
- **Centralized Agent Registry & MCP Fleet Governance:** Register and discover agents, the **Hosted MCP Server Fleet** (`BigQuery`, all three Knowledge Catalog MCPs [`dataplex/mcp`, `dataplex/mcp/data-products`, `datalineage/mcp`], `Managed Spark`, `Composer`, `Policy Analyzer`, `IAM`, `Org Policy`, and global `agentregistry.googleapis.com/mcp`), and custom **MCP Toolbox for Databases** deployments in **Agent Registry**. Remember Google-managed MCP servers live exclusively in `global` and require `roles/mcp.toolUser`. Enforce `scanningConfig.policy = "ENABLED_BLOCKING"` on `Skill` resources via a custom Organization Policy constraint, and centralize manually registered `Service` and `Binding` resources in the Cross-Project Management Boundary management project.
- **Mandatory Ordered Safety Gate:** Enforce **Cloud DLP v2 strictly BEFORE Regional Model Armor** (`lakehouse_lab.safety.screen_text_dlp_then_model_armor()`) on both inbound prompts and serialized outbound tool payloads (including Pydantic models, dataclasses, lists, and dicts) using template-level calls against `modelarmor.us-central1.rep.googleapis.com` co-located with Agent Gateway. **Never mutate project-wide Model Armor `FloorSetting` resources.** Emit structured telemetry to BigQuery `agent_events` via `BigQueryAgentAnalyticsPlugin`.

### 2.3 Closed-Loop AIOps, FinOps & SecOps Standard (`10.3`)

- **Normalized FinOps (`FOCUS`) & Token Cost Levers:** Export Cloud Billing to the zero-storage-cost immutable **FOCUS** linked dataset (`gcp_billing_immutable_<ID>_<Location>`) queried strictly through insulating BigQuery views, pair with **FinOps Hub** and **Gemini Cloud Assist** recommendations, layer Resource-Based and Compute Flexible CUDs, wire **Pub/Sub programmatic budgets** (and Spend Caps on eligible projects), and exploit Flex PayGo (`50%` off `gemini-3.8-flash`), Context Caching (up to `90%` off), and Batch Inference (`50%` off; `95%` stacked with implicit caching on Gemini 3+).
- **Security Data Lakehouse & Agentic SOC:** Combine BigQuery **Log Analytics (`_AllLogs`)** with **Google SecOps** BigQuery export (BYOBQ `datalake.udm_events` on Standard/Enterprise; Advanced Linked Dataset `secops_linked_datalake.events` with `< 5`-minute target freshness partitioned on `hour_time_bucket` on Enterprise Plus), correlating `GCP_CLOUDAUDIT`, `GCP_BIGQUERY_CONTEXT`, `GCP_IAM_CONTEXT`, and `GCP_DLP_CONTEXT` alongside YARA-L 2.0 rules and Agentic SOC triage (`TIN`, Threat Hunt Agent, DEA MCP).
- **Out-of-Band Anomaly Detection & Self-Healing:** Run **Online Monitors** and three-layer **Agent Anomaly Detection** asynchronously over OpenTelemetry streams. Automate a bounded recovery loop: `Auto-DQ / PSI / Latency Failure -> FQN-Guarded OpenLineage Blast-Radius BFS -> Iceberg Compaction (v3 DV / 256 MB) or WAP Branch Rollback -> Re-Verify or Escalate to Cloud Assist Investigation`.

### 2.4 Anti-Cheater Capstone Grader & Loopback Studio Standard (`10.4` & `studio/`)

- **5×20-Point Runtime Proof Grader (`10.4/grade.py`):** Evaluate `R1` (AST/anti-fake), `R2` (4-part `P.C.N.T` guarded SQL + `50 MiB` floor + cross-location guard + deterministic TCO), `R3` (fail-closed `INFORMATION_SCHEMA` FQN guard + catalog nonce), `R4` (strict `dlp -> model_armor` ordering + real-payload nonce anti-harvest + `@functools.wraps` `FunctionTool` schema preservation), and `R5` (observed `InMemoryRunner` execution of an ADK `2.15` `Workflow` + isolated ledger teardown to `remaining_active == 0`). Default bare `python grade.py` to `--live --target solution` with `--offline` using `CapstoneOfflineResponder(BaseLlm)` and non-banned spy classes (`NonceDlpSpy`, `ModelArmorSpy`, `RecordingBqSpy`, `RecordingCatalogSpy`).
- **Loopback Showcase Studio (`127.0.0.1:8092`):** Bind FastAPI strictly to `STUDIO_HOST = "127.0.0.1"` on port `8092` (never `0.0.0.0`), expose `GET /`, `GET /api/health`, `GET /health`, and five `POST /api/tab{1..5}/*` routes sharing Pydantic `extra="forbid"` schemas in `lakehouse_lab/schemas.py`. Enforce strict CSP (`default-src 'self'`, zero `unsafe-inline`/`unsafe-eval`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, sliding-window rate limiting, GCS allowlist/SSRF `HTTP 422` validation, `HTTP 200` with `fqn_guard_allowed: false` on valid-syntax `INFORMATION_SCHEMA` FQNs, visibly badged `OFFLINE PREVIEW` isolation (`studio/preview_fixtures.py`), pure `textContent`/`createElement` DOM rendering, and non-blocking inline/toast UI feedback (zero native browser dialogs).

## 3. Integrated Control & Data Plane Topology

```mermaid
flowchart TB
    subgraph Client["User & Operator Interfaces"]
        NB["5-Runtime Notebooks<br/>(Colab / Enterprise / Workbench / BQ Studio)"]
        UI["Lakehouse Architecture Studio<br/>(FastAPI + Vanilla SPA @ 127.0.0.1:8092)"]
        CLI["10.4/grade.py CLI<br/>(--live default | --offline CI)"]
    end

    subgraph Identity["Zero-Trust Perimeter (us-central1 + global MCP)"]
        SPIFFE["IAM Agent Identity (SPIFFE / 3LO / PAB)<br/>+ CAA (mTLS + DPoP)"]
        REG["Agent Registry (v1 + global MCP)<br/>& Cross-Project Boundary"]
        GW["Agent Gateway + IAP for Agents (UAP)"]
    end

    subgraph Runtime["Execution & Safety Core"]
        ADK["ADK 2.15 Workflow (InMemoryRunner)<br/>gemini-3.8-flash / gemini-4-argon @ global"]
        DLP["1. Cloud DLP v2 De-Identify<br/>(us-central1 Template)"]
        MA["2. Regional Model Armor<br/>(modelarmor.us-central1.rep.googleapis.com)"]
        GUARD["sql_guard (>= 50 MiB, Readonly)<br/>+ validate_dataplex_fqn (Fail-Closed)"]
    end

    subgraph Platform["Lakehouse, ML & Ops Backends"]
        LH["Iceberg REST (P.C.N.T) + GCS HNS<br/>+ Rapid Cache + BigQuery Native"]
        ML["FeatureOnlineStore &<br/>ModelMonitoringService"]
        OPS["agent_events + _AllLogs + SecOps<br/>+ FOCUS Billing + Auto-DQ Loop"]
        LEDGER["fcntl.flock Resource Ledger<br/>(Reverse-Order Teardown = 0)"]
    end

    NB --> SPIFFE
    UI --> GUARD
    CLI --> ADK
    SPIFFE --> GW
    REG --> GW
    GW --> ADK
    ADK --> DLP --> MA
    ADK --> GUARD --> LH
    LH --> ML
    ADK --> OPS
    ML --> OPS
    OPS -. "Compact / WAP Rollback" .-> LH
    ADK --> LEDGER
```

## 4. Considered Alternatives & Rejection Rationale

| Alternative | Strengths | Why Rejected |
| :--- | :--- | :--- |
| **Shared Service Accounts with Long-Lived Keys for AI Agents** | Familiar batch setup | Violates Org Policy key bans, loses dual user/agent audit attribution, allows cross-workload credential reuse, and lacks runtime-bound `mTLS` + `DPoP` replay protection. |
| **Model Armor Before Cloud DLP v2 (or Floor-Setting Mutations)** | Single guardrail step if only blocking attacks | Exposes raw PII in Model Armor request payloads/logs; modifying project-wide floor settings impacts unrelated workloads outside the workshop or team boundary. |
| **Self-Hosted Feature Cache + Ad-Hoc Training CSV Exports** | Full manual control | Breaks Iceberg snapshot lineage, introduces training-serving skew, duplicates storage, and adds operational patching burden compared to `GCS FUSE` + `HNS` + `Rapid Cache` and `FeatureOnlineStore`. |
| **Static Regex / Mock-Output Capstone Grading** | Fast and easy to write | Trivial to game with hardcoded return dictionaries, reversed DLP/Armor calls, dummy-email nonce harvesting, or no-op runners. |
| **Legacy Wrapper Agents or Local JVM Spark in Studio/Labs** | Matches older tutorials | Deprecated agent wrappers lack deterministic graph compilation (`Workflow`/`Edge`/`FunctionNode`), and local JVM bundles bloat CI/Colab runtimes instead of teaching cloud-native Lakehouse execution. |

## 5. Operational Limits, Studio Contract & Governance Matrix

| Component | Pinned Architectural Constraint | Verification Mechanism |
| :--- | :--- | :--- |
| **Iceberg Auto-GC vs. ML Tags** | Default auto-GC expires unreferenced snapshots after `5` days (`history.expire.max-snapshot-age-ms`); named release tags override expiry. | `10.1` snapshot training manifest + quarterly tag pruning audit. |
| **`GCS FUSE` + `HNS` + `Rapid Cache`** | `hierarchical_namespace.enabled = true`, UBLA enabled, enforced PAP, zonal SSD Rapid Cache matching compute zone, `metadata-cache.ttl-secs = -1` on pinned reads. | `infra/main.tf` + `10.1/demo.py` mount spec validation. |
| **Agent Registry MCP & Skills** | Google-managed MCP servers register in `global` (`roles/mcp.toolUser` required); manual `toolspec.json` `<= 10 KB`; `SkillRevision` ZIP `<= 1 MB` compressed / `<= 10 MB` uncompressed / `<= 1 MB` per file; `ENABLED_BLOCKING` scan default. | Custom Org Policy constraint on `agentregistry.googleapis.com/Skill` + `10.2` MCP fleet matrix. |
| **Agent Gateway & Model Armor** | Gateway, Model Armor templates (`modelarmor.us-central1.rep.googleapis.com`), and IAP authorization policies co-located in `us-central1`; zero project `FloorSetting` mutations. | `lakehouse_lab.safety.screen_text_dlp_then_model_armor()` + `10.4/grade.py` Gate `R4`. |
| **Cloud Billing `FOCUS` & Budgets** | Zero-storage immutable linked dataset queried via BigQuery views; multi-region backfills from start of prior month (`<= 5` days); spend caps alert at `50%`/`80%`/`100%`; Pub/Sub notifications require `>= 1` threshold + email option. | `10.3/demo.sql` view wrapper + FinOps Hub checks. |
| **Google SecOps BigQuery Export** | `BYOBQ` (`datalake.udm_events`) on Standard/Enterprise; Advanced Linked Dataset (`secops_linked_datalake.events`, `< 5 min` target freshness, partitioned by `hour_time_bucket`) on Enterprise Plus; YARA-L 2.0 max window `14` days. | `10.3/solution.sql` partition-filtered correlation queries. |
| **Showcase Studio (`127.0.0.1:8092`)** | Strict loopback bind (`STUDIO_HOST = "127.0.0.1"`), `GET /`, `/api/health`, `/health`, five `POST /api/tab{1..5}/*` routes with `ConfigDict(extra="forbid")`, `600 req / 60s` sliding-window limiter (`max 256` clients). | `tests/test_studio_app.py` + `tests/test_e2e_contracts.py` Tier 4. |

### 5.1 Studio HTTP Security & Input Validation Contract

1. **Mandatory Response Headers:** Every response carries `Content-Security-Policy` (`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and `Permissions-Policy`.
2. **Error & Guard Separation (`HTTP 422` vs. `HTTP 200`):** Disallowed GCS buckets, URL/SSRF schemes (`http://`, `https://`, `file://`, `169.254.169.254`, `metadata.google.internal`), and traversal strings (`..`, `%2e%2e`, `\`, null byte) fail schema validation with **`HTTP 422`**. A syntactically valid BigQuery/Iceberg FQN containing an `INFORMATION_SCHEMA` segment returns **`HTTP 200`** on Tab 4 with `fqn_guard_allowed: false`, an explanatory `fqn_guard_reason`, and `entry: {}` without calling `CatalogServiceClient.get_entry()`.
3. **Method & Frontend Hardening:** Only `GET`, `POST`, and `HEAD` are permitted (`HTTP 405` otherwise); static frontend JS uses exclusively `textContent`, `createElement`, and `replaceChildren` with non-blocking inline banners and toast notifications.

## 6. Consequences, Risks & Mitigations

- **Positive Consequences:**
  - Deterministic training reproducibility across Iceberg tags, sub-10 ms online feature delivery, and quantifiable `PSI` drift triggers.
  - End-to-end defense against indirect prompt injection, PII leaks, and stolen agent tokens without touching project-wide Model Armor floors.
  - Fast (`< 0.5s`) offline capstone verification in CI paired with genuine live-GCP grading via `--live`.
- **Operational Risks & Mitigations:**
  - *Tag-Retention Storage Growth:* Pinned Iceberg training tags block auto-GC on referenced Parquet files. **Mitigation:** Attach release expiration metadata and run quarterly tag pruning after model retirement.
  - *Global vs. Regional MCP Misconfiguration:* Querying Google-managed MCP servers in `us-central1` instead of `global` returns `NOT_FOUND`, whereas Model Armor requires same-region gateway/template co-location. **Mitigation:** Pin Google-managed MCP discovery to `global` and regional Model Armor templates/gateways to `us-central1` inside IaC.
  - *Skill Scanning Cost Transition:* Agent Registry automated `SkillRevision` scanning transitions from free to `\$8.00` per 1M input tokens on January 1, 2027. **Mitigation:** Keep `SkillRevision` bundles concise and exempt non-sensitive experimental sandboxes via Resource Manager tags where approved.
  - *FOCUS Schema Evolution & Billing Lag:* Preview FOCUS exports can add columns and Pub/Sub budget hooks lag real-time usage slightly. **Mitigation:** Query FOCUS exclusively via views and enforce BigQuery `maximum_bytes_billed` (`>= 50 MiB` floor) plus reservations for hard in-flight query protection.

## 7. Compliance & Verification Checklist

- [ ] Every ML training job records `snapshot_id` + `FOR SYSTEM_TIME AS OF` timestamp and tags release snapshots.
- [ ] All deployed agents use IAM Agent Identity (`SPIFFE` + `PAB`), CAA (`mTLS` + `DPoP`), and IAP for Agents with read-only MCP `tool_filter` allowlists.
- [ ] Cloud DLP v2 executes strictly before Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`) on both inbound prompts and outbound serialized payloads with zero floor-setting edits.
- [ ] Google-managed MCP servers are queried in `global` with `roles/mcp.toolUser`; custom `Skill` resources enforce `ENABLED_BLOCKING`.
- [ ] `10.4/grade.py --offline --target solution` scores `100/100`, `exercise.py` and synthetic cheaters score `< 100`, and isolated ledger teardown ends at `remaining_active == 0`.
- [ ] Showcase Studio binds strictly to `127.0.0.1:8092` with strict CSP, `HTTP 422` SSRF validation, `HTTP 200` fail-closed `INFORMATION_SCHEMA` guard, and zero native browser alerts or unsafe DOM sinks.

## 8. Official Documentation Links

- [Forecast Demand & Analyze Customer Feedback Lakehouse Tutorial](https://docs.cloud.google.com/lakehouse/docs/forecast-demand-customer-feedback-tutorial)
- [Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview)
- [Manage MCP Tools in Agent Registry](https://docs.cloud.google.com/agent-registry/manage-mcp-tools)
- [Compare IAM Agent Identity and Service Accounts](https://docs.cloud.google.com/iam/docs/compare-agent-identity-service-accounts)
- [Context-Aware Access for Agent Security](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security)
- [Identity-Aware Proxy (IAP) for Agents](https://docs.cloud.google.com/iap/docs/agent-overview)
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)
- [Cloud Billing FOCUS Export Setup](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-focus-setup)
- [Google SecOps BigQuery Export](https://docs.cloud.google.com/chronicle/docs/reports/bigquery-export)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
