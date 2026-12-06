---
marp: true
theme: default
paginate: true
---

# Deck 04 — Migration, Unified Semantics, Conversational BI, AI Ops & Capstone

**Google Cloud Lakehouse Architecture Mastery (`Modules 08–10` + `Studio :8092`)**

- **Scope:** Zero-Downtime CDC Migration (`08.1`–`08.4`) · Unified Semantic Layer, Conversational BI & Gemini Enterprise (`09.1`–`09.4`) · MLOps, AgentOps, AIOps & 100-pt Capstone (`10.1`–`10.4`)
- **Break-It Labs:** `#13` (`DELTA_LAKE_CDC` S3 Reject) · `#14` (STS Deletion Gap) · `#15a` (Ungrounded SQL Hallucination) · `#15b` (DLP-Before-Model-Armor)
- **Canonical Models:** `gemini-3.8-flash` · `gemini-3.5-flash-lite` · `gemini-4-argon` · `gemini-embedding-2` (`global`) · `gemini-3.8-live` (`us-central1`)
- **Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) (`Apache-2.0` · `Copyright 2026 Eri Santos`)
- **Companions:** [Cheatsheet 07](../cheatsheets/07_borderless_federation_and_migration_matrix.md) · [Cheatsheet 08](../cheatsheets/08_semantic_layer_mlops_agentops_and_aiops_reference.md) · [Decision Canvas 09](../cheatsheets/09_lakehouse_architecture_decision_canvas.md)

<!-- Speaker note: Bring the entire curriculum together: safe zero-downtime migration, governed AI-ready semantics, production AgentOps/AIOps, Studio live demo, and the 100-point graded capstone. -->

---

## Slide 2 — Migration Assessment, SQL Translator & Parity (`08.1`)

- **Step 1 — Assessment:** Inventory table sizes, update/CDC frequency, legacy Hive SerDes, views/UDFs, and target `us-central1` co-location plan.
- **Step 2 — Automated SQL Transpilation:** Batch & Interactive **BigQuery SQL Translator** covering Databricks SQL, Snowflake, Hive, Redshift, and Teradata.
- **Step 3 — Three-Layer Parity Validation Gate:**
  1. **Row-Count Parity:** Exact per-partition counts (`source == target`).
  2. **Aggregate Parity:** `SUM`, `MIN`, `MAX`, `COUNT(DISTINCT)`, and null-ratio diffs within numeric tolerance.
  3. **Row-Hash Parity:** Deterministic `FARM_FINGERPRINT` canonical-row XOR/digest comparison catching silent string/timezone drift.

<!-- Speaker note: Never cut over on row counts alone — timezone truncation and decimal rounding silently break financial reports unless hash parity catches them. -->

---

## Slide 3 — Zero-Downtime CDC Migration & Hive Endpoint (`08.2`–`08.3` · Break-It `#13`–`#14`)

| Tool / Path | Best For | Break-It Trap & Verified Fix |
| :--- | :--- | :--- |
| **`register-table`** | Iceberg already on `gs://` | Zero byte copy; requires `roles/biglake.admin`. |
| **Dataflow `ICEBERG_CDC`** *(Beam `2.77.0+`)* | Cross-cloud Iceberg incremental CDC | `merge-on-read` + `equality_columns`; Job Builder YAML `IcebergAddFiles` (GCS Parquet) vs. `CopyFilesToGCS`. |
| **Dataflow `DELTA_LAKE_CDC`** | Delta Lake CDF batch sync | **Break-It `#13`:** Rejects direct Amazon S3 URIs! Stage via STS to `gs://`, enable `delta.enableChangeDataFeed = true`, reconcile schema drift manually. |
| **STS (`tsop-agent`) + Hive Catalog Endpoint** | On-prem Hadoop / HDFS / Cloudera + S3 SQS / Event Grid | **Break-It `#14`:** Event-driven STS **does not mirror source deletions** automatically — run scheduled reconciliation sweeps! Check `spark-hive-limitations`. |
| **Metastore Migration + BQ DTS** | Dataproc Metastore / external HMS / Redshift / SaaS | `gcloud beta metastore services migrations start`; freeze DDL during final delta. |

<!-- Speaker note: Walk through 08.2/beam_pipeline.yaml to show how IcebergAddFiles avoids copying bytes when Parquet already sits in GCS. -->

---

## Slide 4 — Cutover Blueprints & Egress Break-Even (`08.4`)

```mermaid
flowchart LR
    G1["Gate 1: Discovery<br/>& Formula #4 TCO"] --> G2["Gate 2: Bulk Load +<br/>CDC & Shadow Reads"]
    G2 --> G3["Gate 3: 7-14 Day<br/>3-Layer Parity Sign-Off"]
    G3 --> G4["Gate 4: Flip Consumers<br/>& Warm Rollback Close"]
```

- **Formula #4 (`cross_cloud_egress_breakeven`):**
  - Compares `federated_monthly_usd` (uncached scan egress + cache storage) vs. `replicated_monthly_usd` (GCS Standard `$0.02/GiB-mo` + `10%` monthly CDC delta).
  - Internet egress (`$0.09/GiB`) vs. **Cross-Cloud Interconnect (`$0.02/GiB`)** shifts the break-even cache hit rate dramatically (illustrative `2026-11-26` list rates).
- **Cutover Rule:** Keep rollback fallback warm across **one full month-end financial close** before decommissioning legacy Databricks, AWS, Snowflake, or Fabric compute.

<!-- Speaker note: Use Studio Tab 3 to toggle use_cci=true/false and slide cache_hit_rate from 0.20 to 0.85 live in front of the class. -->

---

## Slide 5 — Unified Semantic Layer & Context Sets (`09.1`)

- **Why Unify Semantics?** Separate definitions across dashboards, notebooks, and AI agents produce conflicting answers to "What was Q3 net revenue?"
- **Three Composable Pillars:**
  1. **Looker LookML:** Models, Views, Explores, incremental PDTs, `datagroup_trigger`, `access_grant`, user attributes — Looker composes governed SQL from Gemini's selected fields/filters.
  2. **dbt MetricFlow:** Git-versioned YAML metric graph synced into Knowledge Catalog via Managed Connectivity.
  3. **Knowledge Studio `Context Sets` (`EntryGroup.type = "context-set"`):** Five structured slots (`agents`, `table-context`, `concept`, `knowledge-base`, `learnings`).
- **`lookupContext` MCP Tool:** Fetches up to **`10` resources** in `yaml`, `json`, or `xml` within a soft **`context_budget`** token cap.

<!-- Speaker note: Highlight that LookML hides fields marked hidden: yes from Conversational Analytics, keeping raw internal surrogate keys out of generated queries. -->

---

## Slide 6 — Conversational Analytics & Looker Agentic Workflows (`09.2` · Break-It `#15a`)

- **BigQuery Conversational Analytics (`geminidataanalytics.googleapis.com`):** Queries BigQuery Native, 4-part **`P.C.N.T`** Iceberg REST, and cross-cloud tables under caller IAM.
- **Looker Data Agents & Agentic Workflows *(Preview)*:**
  - **Explore Data Agents:** Connect up to **`5` Explores** + custom glossary instructions + **verified ("golden") queries** + optional sandboxed Python Advanced Analytics.
  - **Dashboard Data Agents:** Git-versioned (`is_dashboard_agent: yes`); note LookML dashboard agents do not support verified queries.
  - **Triggered & Scheduled Workflows:** Poll on `15m`/`30m`/hourly/daily/weekly/monthly schedules with optional **Key driver analysis** -> email, Slack, or mobile app.
- **Break-It `#15a` (SQL Hallucination):** Ungrounded prompts guess ambiguous joins and exclude refund adjustments. Grounding with **Context Sets + golden queries** and running automated SQL-equivalence evals eliminates metric drift.

<!-- Speaker note: Mention developer-side Data Agent Kit (DAK) as a complementary IDE skill pack — production business users go through Conversational Analytics, Looker, and Gemini Enterprise. -->

---

## Slide 7 — Gemini Enterprise, Studio Prep & Governed BI (`09.3`–`09.4`)

- **Gemini Enterprise Federated Query Mode:** Zero-copy MCP + automatic Knowledge Catalog grounding, custom MCP data stores, Workflow Builder, Agent Gallery, and workforce identity (`acl_info`).
  - Protect `discoveryengine.googleapis.com` inside VPC-SC.
  - **Trace Explorer Span Chain:**
    `/AssistantService.StreamAssist` -> `invoke_agent` -> `execute_tool federated_search` -> `apply_guardrail`
- **Self-Service Governed BI & Notebooks (`09.4`):**
  - **BigQuery Studio Data Preparation** (AI visual cleaning + auto-lineage) & **Data Canvas**.
  - **Colab Enterprise / BigFrames** over Iceberg (`ga4_obfuscated_sample_ecommerce`).
  - **Connected Sheets & Looker Studio Pro:** Preserve dynamic DLP `DataPolicy` v2 masking, Policy Tags, and RLS (note: Looker connector cannot reach Looker instances inside a VPC-SC perimeter).

<!-- Speaker note: Emphasize that trace spans make every federated search and guardrail decision auditable for security and compliance teams. -->

---

## Slide 8 — Lakehouse MLOps: Reproducibility & Feature Serving (`10.1`)

| MLOps Stage | Lakehouse Mechanism | Key Benefit |
| :--- | :--- | :--- |
| **Dataset Pinning** | Iceberg `snapshot_id` / tag (`ml_datasets`) | Exact bit-level training reproducibility for audits |
| **Training Read I/O** | **GCS FUSE** + **`HNS`** + **Rapid Cache** | High-throughput concurrent reads for GPU/TPU workers |
| **Feature Serving** | Gold `DataProduct` -> **`FeatureOnlineStore`** (`FeatureView`) | Sub-10ms online serving matching batch training |
| **Drift Detection** | **`ModelMonitoringService`** (`ModelMonitoringBigQuerySource`) | Automated feature skew & drift alerts against baseline |

- **End-to-End Tutorial Reference:** Demand forecasting & customer feedback synthesis uniting structured sales time series with unstructured reviews on one Lakehouse.
- **Gemini Cost Levers:** Implicit/explicit Context Caching (up to `90%` off), Flex PayGo & Batch Inference (`50%` off; stacks on Gemini 3+ for up to `95%` off cached input tokens), and Provisioned Throughput (`GSU`).

<!-- Speaker note: Remind learners that pinning a mutable table name is NOT reproducible ML — always log the Iceberg snapshot_id alongside model hyperparameters. -->

---

## Slide 9 — AgentOps: ADK `2.15`, MCP Fleet & Safety Gate (`10.2` · Break-It `#15b`)

```mermaid
flowchart LR
    P["Prompt / Tool Output"] --> DLP["1. Cloud DLP v2<br/>deidentify_content"]
    DLP -->|"Redacted Only"| MA["2. Regional Model Armor<br/>us-central1.rep.googleapis.com"]
    MA -->|"Clean"| ADK["3. ADK 2.15 Workflow<br/>IAM Agent Identity + CAA"]
    ADK --> MCP["Agent Gateway + Registry<br/>Hosted MCP Fleet"]
```

- **Break-It `#15b` (Mandatory Order):** **Cloud DLP v2 strictly BEFORE Regional Model Armor** (never mutate project-wide floor settings!). Raw PII is scrubbed before Model Armor or Gemini sees the string; prompt injection halts SQL execution immediately.
- **Five-Layer Defense:** (1) Gold-only scoping, (2) Safe non-`dict` serialization, (3) DLP on prompts & tool outputs, (4) Model Armor `sanitize_user_prompt` + `sanitize_model_response`, (5) Read-only `sql_guard` (`>= 50 MiB`) + fail-closed `INFORMATION_SCHEMA` FQN guard.
- **Hosted MCP Fleet & Agent Registry:** `agentregistry.googleapis.com/mcp` (`20` tools, OAuth only), `roles/mcp.toolUser`, `toolspec.json <= 10 KB`, Skill scanning `ENABLED_BLOCKING`, `agent_events` telemetry.

<!-- Speaker note: Remind Python engineers to preserve FunctionTool._get_declaration() schema with @functools.wraps(fn) whenever wrapping ADK 2.15 tools. -->

---

## Slide 10 — Lakehouse AIOps & Self-Healing Loop (`10.3`)

```mermaid
flowchart LR
    DQ["Auto-DQ Failure /<br/>_AllLogs Anomaly"] --> RCA["search_lineage MCP +<br/>Cloud Assist Investigations"]
    RCA -->|"Small-File SLA Breach"| CMP["Trigger Iceberg<br/>256 MB Compaction"]
    RCA -->|"Corrupt Batch"| RB["Iceberg WAP Rollback<br/>to Last Verified Tag"]
    RB --> Mon["3-Layer OTel Anomaly<br/>& Online Monitors"]
```

- **Unified Operational Observability:**
  - **Log Analytics SQL (`_AllLogs`):** Detect query-cost spikes, unauthorized `get_entry` attempts, and bucket IAM drift.
  - **Gemini Cloud Assist Investigations & FinOps MCP:** Accelerate incident triage and cost root-cause explanations.
  - **Managed Airflow Agent:** Diagnoses failed Composer 3 tasks via remote MCP.
  - **Agent Anomaly Detection:** 3-layer out-of-band OpenTelemetry plus Vertex AI Online Monitors tracking latency, loops, and guardrail block rates.

<!-- Speaker note: Show how Modules 01 (WAP tags), 04 (Auto-DQ + Data Lineage MCP), and 10 (ADK + Cloud Assist) close into a true self-healing control loop. -->

---

## Slide 11 — Interactive Studio (`:8092`) & 100-Pt Capstone (`10.4`)

- **Lakehouse Architecture Studio (`127.0.0.1:8092`, `http://localhost:8092`):**
  - Strictly loopback-bound, CSP + rate-limited, zero native alerts, zero raw HTML sinks, explicit `LIVE` vs. `OFFLINE PREVIEW` badge, health probes at `/api/health` and `/health`.
  - **5 Tabs:** (1) Medallion Architect · (2) Storage Benchmarker · (3) Borderless Federation · (4) Governance Inspector · (5) AI, Safety & AIOps.
- **Capstone Anti-Cheater Grader (`10.4/grade.py` — `100` Points, `rc=0` iff `100/100`):**

| Gate | Pts | Enforced Contract |
| :---: | :-: | :--- |
| **`R1`** | `20` | Static AST & anti-fake hygiene; ADK `2.15` `Workflow` + `run_capstone` |
| **`R2`** | `20` | Guarded 4-part `P.C.N.T` read-only SQL, `>= 50 MiB` floor, cryptographic BQ nonce |
| **`R3`** | `20` | Knowledge Catalog FQN guard (`INFORMATION_SCHEMA` blocked fail-closed) + catalog nonce |
| **`R4`** | `20` | DLP strictly before Model Armor (monotonic sequence) + `@functools.wraps` schema check |
| **`R5`** | `20` | Real `InMemoryRunner` execution + isolated ledger teardown (`remaining_active == 0`) |

<!-- Speaker note: Run python 10.4/grade.py --offline --target solution (100/100) vs. --target exercise (< 100) live, then demonstrate --live in connected cohorts. -->

---

## Slide 12 — Customer Discovery Canvas & Clean Teardown

1. **Apply the 1-Page Decision Canvas:** Complete [Cheatsheet 09 — Architecture Decision Canvas](../cheatsheets/09_lakehouse_architecture_decision_canvas.md) with your team before provisioning Terraform on real customer engagements.
2. **Run Final Capstone Verification:**
   ```bash
   python workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.4_capstone_governed_borderless_lakehouse_platform/grade.py --offline --target solution
   ```
3. **Zero-Orphan Teardown (Mandatory After Live Sessions):**
   ```bash
   python workshops/gcp-lakehouse-architecture/infra/teardown_lakehouse.py --all
   python workshops/gcp-lakehouse-architecture/infra/teardown_lakehouse.py --dry-run   # expects: remaining_active: 0
   terraform -chdir=workshops/gcp-lakehouse-architecture/infra destroy -auto-approve -input=false
   ```

**Resources:** [Workshop README](../README.md) · [Official Reference Hub](../references/README.md) · [Instructor Guide](../INSTRUCTOR_GUIDE.md) · *Copyright 2026 Eri Santos (`Apache-2.0`)*

<!-- Speaker note: Confirm every live participant sees remaining_active: 0 and clean terraform destroy before closing the room. -->
