# Lesson 10.3 — Lakehouse AIOps: Gemini Cloud Assist, `FOCUS` FinOps, SecOps Log Analytics & Closed-Loop Self-Healing

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE`
**Module:** [Module 10 — Lakehouse MLOps, AgentOps, AIOps & Capstone](../README.md)
**Companions:** [Lecture 10](../../lectures/10_lakehouse_mlops_agentops_aiops_and_capstone.md) · [ADR 10](../../architectures/10_lakehouse_mlops_agentops_aiops_and_studio_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

Running an enterprise lakehouse manually works right up until three signals fire at 02:15 UTC: a streaming ingestion job emits 10,000 tiny Parquet files that stall Gold BI dashboards, a Silver Auto-DQ uniqueness rule breaks because an upstream partner replayed duplicate orders, and an unfamiliar principal queries a high-sensitivity customer table right as LLM token spend doubles.

If engineers investigate each alert by clicking through five separate consoles, mean time to recovery (`MTTR`) stretches into hours. **Lakehouse AIOps** unifies FinOps, Security Operations (`SecOps`), orchestration diagnostics, and out-of-band agent observability into a single SQL-queryable telemetry plane driving **bounded, deterministic self-healing**:

1. **FinOps & Cloud Assist:** Normalize billing via the zero-storage-cost immutable **FOCUS** export (`gcp_billing_export_focus_<ID>`), review **FinOps Hub** and **Gemini Cloud Assist** insights, apply CUDs, Pub/Sub budget circuit breakers, and Gemini token-cost levers (Flex PayGo, Context Caching, Batch Inference).
2. **Orchestration & Security Observability:** Triage DAG failures with the **Managed Service for Apache Airflow / Composer Agent**, correlate **Log Analytics (`_AllLogs`)** with **Google SecOps** BigQuery exports (`BYOBQ` or `secops_linked_datalake.events`), and monitor deployed agents asynchronously via **Online Monitors** and three-layer **Agent Anomaly Detection**.
3. **Closed-Loop Self-Healing:** Wire `Auto-DQ Failure -> FQN-Guarded OpenLineage Blast-Radius RCA -> Iceberg Compaction (256 MB / v3 DV) or WAP Branch Rollback -> Re-Verify` with automatic escalation to a **Gemini Cloud Assist Investigation** if recovery stalls.

> **Math Intuition & Go Deeper:** Connect anomaly z-scores, statistical alert calibration, telemetry aggregation, and compact storage sizing to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Statistics for Evaluation](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb), [Distributed Aggregation & Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb), and [Observability with OpenTelemetry](../../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb).

## Learning Objectives

By the end of this lesson, you will be able to:

1. Query normalized Cloud Billing **FOCUS** exports through insulating BigQuery views, interpret **FinOps Hub** and **Gemini Cloud Assist** findings, configure **Pub/Sub programmatic budgets** and spend caps, and apply Gemini cost levers (`Flex PayGo`, `Context Caching`, `Batch Inference`, `Provisioned Throughput`).
2. Compare the three **Google SecOps** BigQuery export models (`BYOBQ`, Advanced Linked Dataset `secops_linked_datalake`, and Legacy), optimize `hour_time_bucket`-partitioned anomaly SQL over `_AllLogs` and `UDM`, and integrate **YARA-L 2.0** and **Agentic SOC** workflows.
3. Combine the **Composer / Managed Airflow Agent**, **Online Monitors**, and three-layer out-of-band **Agent Anomaly Detection** over OpenTelemetry traces without adding user-facing latency.
4. Implement a deterministic **Auto-DQ failure -> OpenLineage blast-radius RCA -> Iceberg compaction / WAP branch rollback** self-healing runbook in Python using `lakehouse_lab.catalog_ops` and `lakehouse_lab.medallion_model`.

## Closed-Loop Lakehouse AIOps Architecture

```mermaid
flowchart TB
    subgraph Signals["Unified Operational Signals"]
        FIN["Cloud Billing FOCUS Export<br/>+ FinOps Hub + Cloud Assist / MCP"]
        LOG["Log Analytics (_AllLogs) + SecOps<br/>(udm_events / secops_linked_datalake)"]
        OTEL["OpenTelemetry Traces<br/>(Online Monitors + 3-Layer Anomaly Det.)"]
        DQ["Auto-DQ (DataScan) Failures<br/>& Composer Agent Alerts"]
    end

    subgraph RCA["Root-Cause & Blast-Radius Plane"]
        FQN["validate_dataplex_fqn()<br/>(Fail-Closed on INFORMATION_SCHEMA)"]
        BFS["OpenLineage :searchLinks<br/>(Cycle-Safe Downstream BFS)"]
        ASSIST["Gemini Cloud Assist Investigation<br/>& FinOps Cost Attribution"]
    end

    subgraph Actions["Bounded Self-Healing Runbook"]
        WAP["WAP Branch Rollback<br/>(Revert Tag to Verified snapshot_id)"]
        COMP["Iceberg Bin-Pack Compaction<br/>(256 MB Target, v3 Deletion Vectors)"]
        CAP["Pub/Sub Budget Breaker<br/>(Slack Alert / Quota Throttle)"]
        ESC["Human Incident Escalation<br/>(After Max 2 Auto-Retries)"]
    end

    FIN --> ASSIST --> CAP
    LOG --> ASSIST
    OTEL --> ASSIST
    DQ --> FQN --> BFS
    BFS -->|"Data Corruption"| WAP
    BFS -->|"Small-File Latency Spike"| COMP
    WAP -->|"Retry > 2"| ESC
    COMP -->|"Retry > 2"| ESC
```

## Deep-Dive Technical Mechanics

### 1. Cloud Billing `FOCUS` Export, FinOps Hub, CUDs & Gemini Cost Levers

Google Cloud Billing exports five BigQuery tables: Standard (`gcp_billing_export_v1_<ID>`), Detailed Resource (`gcp_billing_export_resource_v1_<ID>`), **FOCUS Usage Cost (Preview)** (`gcp_billing_export_focus_<ID>` inside a Google-managed, zero-storage-cost immutable linked dataset `gcp_billing_immutable_<ID>_<Location>`), Pricing (`cloud_pricing_export`), and CUD Metadata (`cud_subscriptions_export`, Preview).

- **View Insulation & Backfill:** Always query `gcp_billing_export_focus_<ID>` via a **BigQuery view** because the FOCUS schema can evolve. Multi-region (`US`/`EU`) exports backfill from the start of the previous month (up to `5` days), whereas regional exports capture data from enablement onward.
- **FinOps Hub & Gemini Cloud Assist:** FinOps Hub aggregates realized savings, de-duplicated potential savings, CUD optimization rate, FinOps score, and daily **Utilization insights** (up to `1,000` costliest resources). **Gemini Cloud Assist** surfaces up to three key insights per load and integrates with FinOps MCP tooling for cost-anomaly triage.
- **CUDs & Programmatic Budgets:** Layer **Resource-Based CUDs** (up to `37%` 1-yr; `55%–70%` 3-yr) with **Compute Flexible CUDs** (GCE, GKE, Cloud Run: `28%` 1-yr, `46%` 3-yr). Distinguish **alerts-only budgets** from **spend-cap budgets** (alerting at `50%`, `80%`, `100%` using gross estimated list prices and automatically pausing eligible new project usage at `100%`). When routing budget JSON to **Pub/Sub** (for Cloud Run Slack alerts, quota throttling, or `CloudBillingClient.updateProjectBillingInfo`), enable at least one threshold rule and one email option so `alertThresholdExceeded` and `forecastThresholdExceeded` populate.

| Gemini & Agent Platform Cost Lever | Discount / Billing Model | Operational Guardrails |
| :--- | :--- | :--- |
| **Standard PayGo** | Per-token; rolling 30-day org Tiers 1–4 | Default on `global` endpoint; no commitment. |
| **Flex PayGo** *(Preview)* | **`50%` off** Standard PayGo | `global` only; `3,000 QPM`/base model; `20 MB` inline; `30`-min timeout; `gemini-3.8-flash` (`X-Vertex-AI-LLM-Shared-Request-Type: flex`; excludes `gemini-4-argon`). |
| **Priority PayGo** | Premium per-token; no commitment | Immediate baseline TPM (`X-Vertex-AI-LLM-Shared-Request-Type: priority`). |
| **Context Caching** | Implicit: `\$0` storage, up to **`90%` off**; Explicit: **`90%` off** + hourly fee | Reuses repeated system prompts, schemas, and semantic context sets across PayGo and PT. |
| **Batch Inference** | **`50%` off** (`24`-hr async target) | On **Gemini 3+**, stacks with implicit caching for up to **`95%` total discount** on cached input tokens. |
| **Provisioned Throughput (PT)** | Fixed commitment per **GSU** | Dedicated capacity with sliding quota enforcement windows (`40–120s` `<= 3` GSUs; `5–30s` `> 3` to `< 50`; `1–5s` `>= 50`). |

### 2. Log Analytics (`_AllLogs`), Google SecOps & Agentic SOC

Combine BigQuery **Log Analytics** (`_AllLogs` views over `GCP_CLOUDAUDIT`, BigQuery Data Access, and Iceberg REST audit trails) with **Google SecOps** BigQuery exports:

| Export Model | Tier | Dataset & Table | Freshness & Cost Owner |
| :--- | :--- | :--- | :--- |
| **BYOBQ** | Standard & Enterprise | `datalake.udm_events` (+ `entity_graph`, `rule_detections`, `ioc_matches`, `ingestion_metrics`) | Self-managed project; customer pays storage + query compute; CMEK GA. |
| **Advanced BigQuery Export** *(Linked Dataset, Preview)* | Enterprise Plus | `secops_linked_datalake.events` (Storage Write API gRPC + Fine-Grained DML) | `< 5 min` target (`5–10 min` typical; `entity_graph` `~4 hr` batch); SecOps absorbs storage/streaming/FGDML; customer pays query compute only. |
| **Legacy Google-Managed** | Enterprise Plus | `datalake.events` | `~2 hr` freshness; dual-export transition during preview. |

Partition-filter `secops_linked_datalake.events` on **`hour_time_bucket`** (clustered by `hour_time_bucket, log_type, event_type, id`), avoid `SELECT *`, and correlate **`GCP_CLOUDAUDIT`** with **`GCP_BIGQUERY_CONTEXT`**, **`GCP_IAM_CONTEXT`**, and **`GCP_DLP_CONTEXT`** so detections pinpoint principals touching tables tagged with sensitive infoTypes. **YARA-L 2.0** runs stateful five-stage pipelines (**Ingest -> Filter -> Window [up to 14 days] -> Condition -> Trigger**) enriched by the Entity Context Graph (`GLOBAL_CONTEXT`, `ENTITY_CONTEXT`, `DERIVED_CONTEXT`), while **Agentic SOC** accelerates triage via the **Triage and Investigation Agent (`TIN`)**, **Threat Hunt Agent** (30-day autonomous YARA-L hunts), **Detection Engineering Agent (`DEA`)** via MCP, and **SecOps Chat**.

### 3. Composer Agent, Out-of-Band Agent Anomaly Detection & Anomaly Math

- **Managed Service for Apache Airflow / Composer Agent:** Pairs with `https://composer.{region}.rep.googleapis.com/mcp` to inspect failed task logs, distinguish transient quota errors from broken SQLX/Spark transformations, and recommend targeted task retries rather than full-DAG backfills.
- **Online Monitors & Agent Anomaly Detection:** **Online Monitors** asynchronously score live production traces for quality drift. **Agent Anomaly Detection** consumes OpenTelemetry logs and traces *out-of-band* (zero live-request latency impact) through a three-layer ML and invocation-level analyzer to flag agents deviating from approved tool patterns.
- **Operational Z-Score & Burn-Rate Math:** Flag hourly bytes scanned or audit-query volume $x_t$ against its trailing baseline mean $\mu$ and standard deviation $\sigma > 0$:

$$z_t = \frac{x_t - \mu}{\sigma}$$

Trigger an **audit/cost anomaly alert** when $z_t \ge 3.0$ (with a minimum absolute byte delta to suppress alerts on tiny tables hit by the `10 MiB`/table billing floor).

```python
baseline = [12.0, 11.5, 13.1, 12.4, 11.8, 12.6]
mu = sum(baseline) / len(baseline)
sigma = (sum((x - mu) ** 2 for x in baseline) / len(baseline)) ** 0.5
z_score = (31.5 - mu) / max(sigma, 1e-6)  # ~35.9 -> ANOMALY_CRITICAL
```

### 4. Closed-Loop Self-Healing Decision Matrix

| Trigger Event | Blast-Radius Check | Automated Remediation | Escalation Gate |
| :--- | :--- | :--- | :--- |
| **Auto-DQ Failure** (nulls, duplicates, referential break) | `validate_dataplex_fqn()` + OpenLineage downstream BFS | Halt WAP publish; roll back branch tag to last verified `snapshot_id`. | Escalate to Cloud Assist Investigation if `retry_count >= 2` or PII exposure crosses regions. |
| **Small-File Latency Spike** (`avg_file_mb < 32` or `file_count > 1,000`) | Lineage check confirming Gold/ML readers | Estimate rewrite via `iceberg_compaction_cost(..., mode="v3_dv")`; schedule `256 MB` bin-pack compaction. | Escalate if estimated compaction cost exceeds policy threshold (`\$25.00`/run). |
| **FinOps / Audit Spike** ($z_t \ge 3.0$ or budget `>= 80%`) | Attribute via `FOCUS` view + `_AllLogs` / `secops_linked_datalake` | Publish Pub/Sub alert; switch latency-tolerant Gemini jobs to Flex PayGo / Batch. | Trigger spend-cap pause or human approval at `100%` budget threshold. |

## Hands-On Execution Guide

```bash
# 1. Inspect offline AIOps self-healing loop, FOCUS FinOps, & SecOps specs ($0)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.3_lakehouse_aiops_cloud_assist_log_analytics_and_self_healing/demo.py --print-plan

# 2. Free live BigQuery SQL dry-run in us-central1 ($0)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.3_lakehouse_aiops_cloud_assist_log_analytics_and_self_healing/demo.py --sql-dry-run

# 3. Guarded LIVE-CORE execution (runs audit anomaly & FinOps SQL in us-central1)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.3_lakehouse_aiops_cloud_assist_log_analytics_and_self_healing/demo.py

# 4. Inspect exercise stub & solution plan offline
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.3_lakehouse_aiops_cloud_assist_log_analytics_and_self_healing/exercise.py --print-plan
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.3_lakehouse_aiops_cloud_assist_log_analytics_and_self_healing/solution.py --print-plan
```

## File Inventory

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge notebook executing FOCUS FinOps view patterns, SecOps `hour_time_bucket` anomaly SQL specs, z-score detectors, and the closed-loop Auto-DQ -> Lineage RCA -> Compaction / WAP rollback controller. |
| [`demo.py`](./demo.py) | `LIVE-CORE` CLI evaluating self-healing actions (`medallion_model.iceberg_compaction_cost` + `validate_dataplex_fqn`), FOCUS/Gemini cost lever savings, and guarded audit anomaly SQL. |
| [`exercise.py`](./exercise.py) | Hands-on stub (`--print-plan` exits `0`; default raises `NotImplementedError`) to implement `decide_self_healing_action()` and `estimate_gemini_finops_savings()`. |
| [`solution.py`](./solution.py) | Reference implementation classifying WAP rollback vs. Iceberg v3 DV compaction vs. Cloud Assist escalation, plus stacked Gemini 3+ Batch + Implicit Cache savings. |
| [`demo.sql`](./demo.sql) | GoogleSQL modeling Log Analytics (`_AllLogs`) / SecOps `hour_time_bucket` z-score audit anomaly detection and a schema-insulated FOCUS FinOps cost view. |
| [`exercise.sql`](./exercise.sql) | Syntactically valid starter SQL with `-- TODO:` guidance to detect high-risk principal access to DLP-sensitive tables. |
| [`solution.sql`](./solution.sql) | Complete correlation SQL joining audit volume spikes with table sensitivity tiers and flagging `CRITICAL_SOC_TRIAGE`. |

## Production Verification Checklist

- [ ] `gcp_billing_export_focus_<ID>` is queried exclusively through insulating BigQuery views; Pub/Sub budget hooks enable at least one threshold rule and email alert.
- [ ] SecOps `secops_linked_datalake.events` queries always filter on `hour_time_bucket` and project explicit columns (never `SELECT *`).
- [ ] Online Monitors and Agent Anomaly Detection run out-of-band over OpenTelemetry without blocking user requests.
- [ ] Automated self-healing validates every lineage target via `validate_dataplex_fqn()` and caps auto-retries at `2` before escalating to a Gemini Cloud Assist Investigation.

## Official Documentation Links

- [Cloud Billing FOCUS Export Setup](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-focus-setup)
- [Cloud Billing FOCUS Export Schema](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/focus-export)
- [FinOps Hub Overview](https://docs.cloud.google.com/billing/docs/how-to/finops-hub)
- [Programmatic Budget Notifications via Pub/Sub](https://docs.cloud.google.com/billing/docs/how-to/budgets-programmatic-notifications)
- [Google SecOps BigQuery Export (`BYOBQ` & Linked Datasets)](https://docs.cloud.google.com/chronicle/docs/reports/bigquery-export)
- [Google SecOps UDM Overview](https://docs.cloud.google.com/chronicle/docs/event-processing/udm-overview)
- [Cloud Composer Remote MCP Reference](https://docs.cloud.google.com/composer/docs/reference/mcp)
- [BigQuery `INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION`](https://docs.cloud.google.com/bigquery/docs/information-schema-jobs-by-organization)
- [Lakehouse Audit Logs](https://docs.cloud.google.com/lakehouse/docs/view-audit-logs)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
