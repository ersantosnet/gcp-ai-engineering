# Module 10 — Lakehouse MLOps, AgentOps, AIOps & 100-Point Capstone

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Profile:** All four lessons are `LIVE-CORE` (co-located writable resources in `us-central1`; canonical Gemini models routed to `global`)
**Navigation:** [Workshop Home](../README.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Lecture 10](../lectures/10_lakehouse_mlops_agentops_aiops_and_capstone.md) · [ADR 10](../architectures/10_lakehouse_mlops_agentops_aiops_and_studio_adr.md) · [References Hub](../references/README.md)

## Overview

Modern enterprise lakehouses do not stop at SQL dashboards. Gold data products feed reproducible machine learning training jobs, power sub-second online feature serving, ground autonomous multi-agent workflows over governed Model Context Protocol (MCP) tools, and drive closed-loop operational telemetry across FinOps, Security Operations (SecOps), and automated data-quality remediation.

Module `10` completes the Google Cloud Lakehouse Architecture curriculum across four `LIVE-CORE` engineering labs, **Break-It `#15` (Part 2)**, and a **`100`-point anti-cheater capstone grader**:

1. **Lakehouse MLOps (`10.1`):** Pin training datasets to immutable Apache Iceberg snapshots (`FOR SYSTEM_TIME AS OF` and `snapshot_id`), accelerate high-throughput training reads with **Cloud Storage FUSE (`GCS FUSE`) + Hierarchical Namespace (`HNS`) + Rapid Cache**, materialize Gold data products into Vertex AI **`FeatureOnlineStore`** (`FeatureView`), monitor feature drift and skew with **`ModelMonitoringService`** (`ModelMonitoringBigQuerySource`), and walk through demand forecasting paired with customer feedback.
2. **Lakehouse AgentOps (`10.2`, Break-It `#15` Part 2):** Orchestrate Medallion-scoped **Google ADK `2.15`** graph workflows (`google.adk.workflow.Workflow`) backed by `gemini-3.8-flash` and `gemini-4-argon` on `global`, bind agents to **IAM Agent Identity** (SPIFFE ID, 3LO Auth Manager, dual attribution, Principal Access Boundary), **Context-Aware Access (`mTLS` + RFC 9449 `DPoP`)**, and **IAP for Agents**, govern the **Hosted MCP Server Fleet** and **MCP Toolbox for Databases** behind **Agent Gateway** and **Agent Registry**, implement a **5-layer indirect prompt-injection defense**, enforce **Cloud DLP v2 strictly before Regional Model Armor** (`modelarmor.us-central1.rep.googleapis.com`, never modifying project floor settings), and emit BigQuery Agent Analytics `agent_events` telemetry.
3. **Lakehouse AIOps (`10.3`):** Combine **Gemini Cloud Assist Investigations**, **FinOps Hub** and normalized **FOCUS** Cloud Billing exports, **Managed Service for Apache Airflow / Composer Agent**, **Log Analytics (`_AllLogs`)** and **Google SecOps** BigQuery audit anomaly SQL, out-of-band **Agent Anomaly Detection**, and a closed-loop **Auto-DQ failure -> OpenLineage blast-radius RCA -> Iceberg compaction / WAP branch rollback** self-healing runbook.
4. **Governed Borderless Lakehouse Capstone (`10.4`):** Synthesize four-part `P.C.N.T` Iceberg SQL (`maximum_bytes_billed >= 50 MiB`), fail-closed Knowledge Catalog FQN governance, DLP-before-Model-Armor safety screening, deterministic Medallion/TCO modeling, a compiled ADK `2.15` `Workflow` executing inside `InMemoryRunner`, and clean reverse-order ledger teardown (`remaining_active == 0`), verified by `grade.py` (`5 x 20 = 100` points).

## Production AI & Operations Topology

```mermaid
flowchart TB
    subgraph Data["Lakehouse Foundation (us-central1 Writable + US Public Reference)"]
        ICE["Apache Iceberg Tables (P.C.N.T)<br/>Snapshot-Pinned Time Travel & WAP"]
        GCS["GCS HNS Bucket + Rapid Cache<br/>(GCS FUSE High-Throughput Reads)"]
        GOLD["Certified Gold Data Products<br/>(BigQuery + Iceberg)"]
    end

    subgraph MLOps["10.1 Lakehouse MLOps"]
        FS["Vertex AI FeatureOnlineStore<br/>(FeatureView Sync & Direct Write)"]
        MM["ModelMonitoringService<br/>(Skew, Drift & PSI Alerts)"]
    end

    subgraph AgentOps["10.2 Lakehouse AgentOps (Break-It #15b)"]
        ID["IAM Agent Identity (SPIFFE / 3LO / PAB)<br/>+ CAA (mTLS + DPoP) + IAP for Agents"]
        REG["Agent Registry (URNs, Services,<br/>Bindings & Skill Scanning)"]
        GW["Agent Gateway + Hosted MCP Fleet<br/>& MCP Toolbox for Databases"]
        ADK["ADK 2.15 Workflow<br/>(gemini-3.8-flash / gemini-4-argon @ global)"]
        SAFE["Cloud DLP v2 -> Regional Model Armor<br/>(modelarmor.us-central1.rep.googleapis.com)"]
    end

    subgraph AIOps["10.3 Lakehouse AIOps & SecOps"]
        FIN["FOCUS Billing Export + FinOps Hub<br/>+ Pub/Sub Budget Circuit Breakers"]
        SEC["Log Analytics (_AllLogs) + SecOps<br/>(BYOBQ / secops_linked_datalake)"]
        LOOP["Auto-DQ -> OpenLineage RCA -><br/>Iceberg Compaction / WAP Rollback"]
    end

    subgraph Cap["10.4 Capstone & Showcase Studio"]
        GRADER["100-Point Anti-Cheater Grader<br/>(R1-R5 x 20 pts, Nonce Spies)"]
        STUDIO["Lakehouse Architecture Studio<br/>(Loopback 127.0.0.1:8092)"]
    end

    ICE --> GCS --> MLOps
    GOLD --> FS --> MM
    ID --> GW --> ADK
    REG --> GW
    GOLD --> GW
    ADK --> SAFE
    SAFE --> SEC
    ADK --> FIN
    MM --> LOOP
    SEC --> LOOP
    LOOP --> ICE
    ADK --> GRADER
    GOLD --> STUDIO
```

## Lesson Roadmap

| Lesson | Exec Tag | Break-It | Core Capabilities & Deliverables |
| :--- | :---: | :---: | :--- |
| [**10.1 — Lakehouse MLOps: Iceberg Snapshots, GCS FUSE, Feature Store & Model Monitoring**](./10.1_lakehouse_mlops_snapshots_gcs_fuse_and_feature_store/README.md) ([`demo.ipynb`](./10.1_lakehouse_mlops_snapshots_gcs_fuse_and_feature_store/demo.ipynb)) | `LIVE-CORE` | — | Snapshot-pinned training reproducibility (`ml_datasets` concepts, `FOR SYSTEM_TIME AS OF`, `snapshot_id`), `GCS FUSE` + `HNS` + `Rapid Cache` high-throughput reads, Gold Data Product -> `FeatureOnlineStore` (`FeatureView`), `ModelMonitoringService` (`ModelMonitoringBigQuerySource`) feature drift/skew (`PSI`), and demand-forecasting workflow. |
| [**10.2 — Lakehouse AgentOps: ADK 2.15, Agent Identity, MCP Fleet, Agent Registry & Safety**](./10.2_lakehouse_agentops_adk2_agent_identity_mcp_and_safety/README.md) ([`demo.ipynb`](./10.2_lakehouse_agentops_adk2_agent_identity_mcp_and_safety/demo.ipynb)) | `LIVE-CORE` | **#15b** | Medallion-scoped ADK `2.15` `Workflow` (`gemini-3.8-flash` / `gemini-4-argon`), IAM Agent Identity (`SPIFFE` + `3LO` + `PAB`), CAA (`mTLS` + `DPoP`), IAP for Agents, Hosted MCP Server Fleet + MCP Toolbox behind Agent Gateway & Agent Registry, 5-layer indirect prompt-injection defense, Credential Vending + DLP-before-Model-Armor, and `agent_events` telemetry. **Break-It `#15` (Part 2):** PII & indirect prompt injection with vs. without DLP-before-Model-Armor. |
| [**10.3 — Lakehouse AIOps: Cloud Assist, FOCUS FinOps, SecOps Log Analytics & Self-Healing**](./10.3_lakehouse_aiops_cloud_assist_log_analytics_and_self_healing/README.md) ([`demo.ipynb`](./10.3_lakehouse_aiops_cloud_assist_log_analytics_and_self_healing/demo.ipynb)) | `LIVE-CORE` | — | Gemini Cloud Assist Investigations & FinOps Hub, `FOCUS` immutable billing export, CUDs, Pub/Sub budget circuit breakers, Composer Agent, Log Analytics (`_AllLogs`) + SecOps (`udm_events` / `secops_linked_datalake.events`) anomaly SQL, YARA-L 2.0 & Agentic SOC, 3-layer Agent Anomaly Detection, and closed-loop Auto-DQ -> OpenLineage RCA -> Iceberg compaction / WAP rollback. |
| [**10.4 — Capstone: Governed Borderless Lakehouse Platform (`100`-Point Grader)**](./10.4_capstone_governed_borderless_lakehouse_platform/README.md) ([`demo.ipynb`](./10.4_capstone_governed_borderless_lakehouse_platform/demo.ipynb)) | `LIVE-CORE` | — | End-to-end governed platform uniting 4-part `P.C.N.T` guarded SQL (`>= 50 MiB` floor), fail-closed Knowledge Catalog FQN guard, DLP-before-Model-Armor screening, deterministic Medallion TCO analysis, compiled ADK `2.15` `Workflow` (`InMemoryRunner`), and ledger teardown verified by `grade.py` (`R1`–`R5`, `5 x 20 = 100` pts). |

## Prerequisites & Guardrails

1. **Completed Foundation:** Verified `us-central1` writable spine from [`00_setup_and_gcp_lakehouse_compass.ipynb`](../00_setup_and_gcp_lakehouse_compass.ipynb) and seeded tables from [`data/seed_lakehouse_tables.sql`](../data/seed_lakehouse_tables.sql).
2. **Model Routing & Safety Rules:** Route `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, and `gemini-embedding-2` to `global`, while keeping BigQuery, GCS, Knowledge Catalog, Cloud DLP v2, and Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`) co-located in `us-central1`. Never modify project-wide Model Armor floor settings.
3. **Billing & Dual-Location Discipline:** Every guarded BigQuery execution enforces `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor; `100 MiB` default) and never mixes read-only `US` public datasets directly in a single SQL join against `us-central1` writable tables.
4. **Offline Zero-Cost Verification:** All four lesson `demo.py` and `solution.py` scripts exit `0` under `--print-plan` (`\$0`, zero credentials), and `10.4/grade.py --offline --target solution` scores `100/100` using deterministic per-run cryptographic nonce spies.

## Companion Reference Material & Sibling Workshops

- **Textbook Lecture:** [Lecture 10 — Lakehouse MLOps, AgentOps, AIOps & Capstone](../lectures/10_lakehouse_mlops_agentops_aiops_and_capstone.md)
- **Architecture Decision Record:** [ADR 10 — Lakehouse MLOps, AgentOps, AIOps & Studio Architecture](../architectures/10_lakehouse_mlops_agentops_aiops_and_studio_adr.md)
- **Math Intuition Bridges:** [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md) · [Probability & Information](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [MCP & A2A Protocols](../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) · [Prompt Injection Lab](../../../learning/18-guardrails-security-and-llmops/02_prompt_injection_lab.ipynb) · [Observability with OpenTelemetry](../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb)
- **Sibling Deep-Dive Workshops:** [Agent Platform MLOps](../../agent-platform-mlops/README.md) · [Apache Spark ML](../../apache-spark-ml/README.md) · [Model Armor Security](../../model-armor/README.md) · [Google ADK Basics](../../google-adk-basics/README.md) · [Google ADK Advanced](../../google-adk-advanced/README.md) · [BigQuery AI, ML & BigFrames](../../bigquery-ai-ml-bigframes/README.md)

## Official Documentation Links

- [Forecast Demand & Analyze Customer Feedback Lakehouse Tutorial](https://docs.cloud.google.com/lakehouse/docs/forecast-demand-customer-feedback-tutorial)
- [Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview)
- [Manage MCP Tools in Agent Registry](https://docs.cloud.google.com/agent-registry/manage-mcp-tools)
- [Import & Govern Custom MCP Servers in Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/import-govern-mcp-server-agent-registry)
- [Compare IAM Agent Identity and Service Accounts](https://docs.cloud.google.com/iam/docs/compare-agent-identity-service-accounts)
- [Context-Aware Access for Agent Security](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security)
- [Identity-Aware Proxy (IAP) for Agents](https://docs.cloud.google.com/iap/docs/agent-overview)
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)
- [Sanitize Prompts and Responses with Model Armor](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)
- [Cloud Billing FOCUS Export Setup](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-focus-setup)
- [FinOps Hub Overview](https://docs.cloud.google.com/billing/docs/how-to/finops-hub)
- [Google SecOps BigQuery Export](https://docs.cloud.google.com/chronicle/docs/reports/bigquery-export)
- [Google SecOps UDM Overview](https://docs.cloud.google.com/chronicle/docs/event-processing/udm-overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
