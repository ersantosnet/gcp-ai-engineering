# Lesson 02.4 — BigQuery Editions, `FOCUS` FinOps, App Hub & Managed DR

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**Execution Tag:** `LIVE-CORE` · **Writable Region:** `us-central1` · **Break-It Lab:** **Break-It `#4b` (Managed DR `conditionalFailoverReplicationTime` Skew & `10 MiB`/Table Join Floor)**
**Navigation:** [Previous: Lesson 02.3](../02.3_vpc_sc_kms_autokey_ekm_secrets_gdpr_and_security_lakehouse/README.md) · [Module 02 Overview](../README.md) · [Lecture 02](../../lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md) · [ADR 02](../../architectures/02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md)

> **Math Intuition & Go Deeper:** Connect BigQuery's `10 MiB`/table billing floor (**Formula #5**) and fixed-vs.-variable slot amortization to the [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Numerics and Precision](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb), and [Distributed Aggregation and Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb).

## 🧠 Intuition First

Two operational surprises hit mature Lakehouses hard: **unpredictable bills** and **broken disaster recovery**. Think of BigQuery On-Demand billing like a taxi with a `\$10` flag-drop fee per passenger: joining eight tiny 4-kilobyte lookup tables does not charge you for 32 kilobytes—it rings up eight separate `10 MiB` flag-drop minimums (`80 MiB` billed!). Multiply that across a BI dashboard refreshing every minute for 500 analysts, and tiny tables silently generate a real bill—or abort immediately if a developer mistakenly sets `maximum_bytes_billed = 10 MiB`.

Now picture **Managed Disaster Recovery (`DR`)** as two moving trucks driving from `us-central1` to a secondary region: Truck A carries the library card catalog (**Iceberg REST catalog metadata**), and Truck B carries the heavy filing cabinets (**Cloud Storage Parquet objects**). Truck A is light and arrives first. If you declare an emergency **Hard Failover** without checking Truck B's arrival timestamp (`conditionalFailoverReplicationTime`), readers look up the newest catalog card and crash with `404 FileNotFoundException` because the Parquet file is still on the highway.

## Learning Objectives

1. Size and compare **BigQuery On-Demand** versus **BigQuery Editions** (Standard, Enterprise, Enterprise Plus), baseline commitments, autoscaling caps (`50`-slot increments), and idle-slot sharing.
2. Apply **Formula #5 (`10 MiB`/table join billing floor)** using `lakehouse_lab.medallion_model.bigquery_join_billing_floor()` and build folder/org chargeback SQL over `JOBS_BY_FOLDER` / `JOBS_BY_ORGANIZATION`.
3. Architect unified multi-service FinOps using **Cloud Billing `FOCUS` Export** (`gcp_billing_export_focus_<BILLING_ACCOUNT_ID>`), `cud_subscriptions_export`, **FinOps Hub**, **CUDs**, **Pub/Sub Budget Circuit Breakers**, Gemini PayGo/Caching/Batch levers, and **App Hub**.
4. Reproduce and fix **Break-It `#4b`**: distinguish **Soft (zero-loss)** vs. **Hard (immediate)** Lakehouse **Managed DR** failover and guard against **metadata-ahead-of-GCS object replication skew** with `conditionalFailoverReplicationTime`.

## 1. BigQuery Editions, Slot Reservations & Formula #5 (`10 MiB`/Table Floor)

| Pricing Model | Illustrative Reference Rate (`pricing.json`) | Capacity & Commitment Options | Ideal Lakehouse Workload |
| :--- | :--- | :--- | :--- |
| **On-Demand** | `\$6.25 / TiB` scanned (`10 MiB` min/table) | Zero commitment; shared slots; `maximum_bytes_billed` per-query safety cap. | Spiky ad-hoc exploration, low-volume dev/sandbox, small single-project workshops. |
| **Standard Edition** | `\$0.04 / slot-hr` | Autoscaling only (max `1,600` slots/reservation, `50`-slot increments); no 1yr/3yr CUDs. | Predictable dev/test, lightweight ELT, departmental reporting without enterprise governance features. |
| **Enterprise Edition** | `\$0.06 / slot-hr` | Baseline + autoscaling; **1-year & 3-year slot CUDs**; idle-slot sharing; RLS/CLS, masking, BI Engine, Managed DR support. | Default production enterprise Lakehouse (ETL, BI, multi-engine analytics). |
| **Enterprise Plus Edition** | `\$0.10 / slot-hr` | Baseline + autoscaling + 1yr/3yr CUDs; **CMEK**, compliance controls, **cross-region Managed DR**, higher reliability tiers. | Regulated banking/healthcare, strict CMEK/EKM, active-passive cross-region DR. |

### Operational Formula #5: BigQuery `10 MiB`/Table Join Billing Floor

Under On-Demand pricing, every referenced table $i \in \lbrace 1, \dots, N \rbrace$ with actual scanned column bytes $b_i$ incurs a minimum charge of `10 MiB` (`10,485,760` bytes, `BIGQUERY_PER_TABLE_MIN_BYTES`):

$$B_{\text{billed}} = \sum_{i=1}^{N} \max\left(b_i, \text{10 MiB}\right), \qquad C_{\text{USD}} = \frac{B_{\text{billed}}}{2^{40}} \times r_{\text{TiB}}$$

```python
import numpy as np

from lakehouse_lab.medallion_model import bigquery_join_billing_floor

table_sizes = [4_096, 8_192, 16_384, 32_768, 1_048_576]  # 5 small lookup/fact tables (~1.06 MiB)
res = bigquery_join_billing_floor(table_actual_bytes=table_sizes)
amp = float(np.round(res["billed_bytes"] / res["actual_bytes"], 1))
# actual=1,110,016 B (~1.06 MiB) -> billed=52,428,800 B (50.0 MiB, 47.2x floor amplification!)
```

> [!IMPORTANT]
> Because a 5-table join of tiny tables immediately bills `50 MiB`, `lakehouse_lab` enforces `MIN_BYTES_BILLED = 52_428_800` (`50 MiB`) and defaults to `DEFAULT_MAX_BYTES_BILLED = 104_857_600` (`100 MiB`). Setting a lower cap breaks multi-table star-schema joins before they even execute.

## 2. Cloud Billing `FOCUS` Export, FinOps Hub, CUDs, Breakers & App Hub

```mermaid
flowchart LR
    subgraph Telemetry["Billing & Usage Sources"]
        JOBS["INFORMATION_SCHEMA<br/>JOBS_BY_FOLDER & JOBS_BY_ORGANIZATION"]
        FOCUS["Immutable FOCUS Linked Dataset<br/>gcp_billing_immutable_ACCT_LOC<br/>(Zero BQ Storage Cost!)"]
        CUD["cud_subscriptions_export<br/>& cloud_pricing_export"]
    end

    subgraph Control["FinOps Control & Ownership Plane"]
        VIEWS["BigQuery Reporting Views<br/>(Insulate FOCUS Schema Evolution)"]
        HUB["FinOps Hub<br/>(FinOps Score · Top 1,000 Utilization · CUDs)"]
        APP["App Hub<br/>(Application Criticality, Env & Owners)"]
    end

    subgraph Guard["Automated Spend Protection"]
        BUD["Cloud Billing Budgets<br/>(Alerts-Only vs. Spend Cap 50/80/100%)"]
        PS["Pub/Sub Topic<br/>(alertThresholdExceeded JSON)"]
        ACT["Cloud Run Circuit Breaker<br/>(Cap autoscale.max_slots · Quota · Slack)"]
    end

    JOBS --> VIEWS
    FOCUS --> VIEWS
    CUD --> VIEWS
    VIEWS --> HUB
    APP --> HUB
    BUD --> PS --> ACT
    APP -. "Owner routing" .-> ACT
```

### Key Production FinOps Primitives

1. **Five Cloud Billing BigQuery Export Tables:** Standard (`gcp_billing_export_v1_<BILLING_ACCOUNT_ID>`), Detailed resource-level (`gcp_billing_export_resource_v1_<BILLING_ACCOUNT_ID>`), **`FOCUS` Usage Cost (Preview)** (`gcp_billing_export_focus_<BILLING_ACCOUNT_ID>`), Pricing (`cloud_pricing_export`), and **CUD Metadata (Preview)** (`cud_subscriptions_export` — daily snapshots of `cud_product`, `consumption_model`, `commitment_amount`, `term`, `state`).
2. **`FOCUS` Immutable Dataset & Backfill Rules:** Google exposes `FOCUS` inside a Google-managed, immutable linked dataset `gcp_billing_immutable_<BILLING_ACCOUNT_ID>_<Location>` with **zero BigQuery storage cost** (you pay query compute only). Always query `FOCUS` through **BigQuery views** to insulate dashboards from future schema evolution. Enabling billing exports in a multi-region (`US` or `EU`) backfills retroactively from the start of the previous month (taking up to `5` days), whereas regional datasets record only from the enablement date forward.
3. **FinOps Hub & CUDs:** Aggregates four practices—idle cleanup, right-sizing, configuration changes, and **CUDs**—computing a **FinOps score**, peer benchmark, **CUD Coverage** vs. **CUD Utilization** (direct-discount `Savings programs` column), and daily **Utilization insights** across the top `1,000` costliest underutilized resources (including **App Hub** apps), plus up to `3` Gemini Cloud Assist insights per load. Resource-based Compute CUDs save up to `37%` (`1`-yr) / `55%` (`3`-yr; `70%` memory-optimized); Compute Flexible CUDs (GCE, GKE, Cloud Run) save roughly `28%` (`1`-yr) / `46%` (`3`-yr).
4. **AI / Gemini Lakehouse Cost Levers:** Pair BigQuery FinOps with Gemini Enterprise Agent Platform pricing tiers: **Standard PayGo** (`global` default), **Flex PayGo** (Preview: `50%` discount, `global` only, `3,000 QPM`, header `X-Vertex-AI-LLM-Shared-Request-Type: flex`, eligible on `gemini-3.8-flash`, not `gemini-4-argon`), **Priority PayGo** (`X-Vertex-AI-LLM-Shared-Request-Type: priority`), **Context Caching** (implicit free storage up to `90%` discount; explicit `90%` discount on current Gemini 3+/4 models), **Batch Inference** (`50%` discount, `24`-hour target; stacks with implicit caching on Gemini 3+ for a **`95%`** total cached-input discount), and **Provisioned Throughput** (`GSU`).
5. **Pub/Sub Budget Circuit Breakers:** Distinguish **Alerts-only budgets** from **Spend cap budgets** (gross estimated list price at `50%`/`80%`/`100%`, pausing new usage at `100%` for eligible services). **Critical Pub/Sub gotcha:** `alertThresholdExceeded` and `forecastThresholdExceeded` are populated in the Pub/Sub JSON payload **only when at least one threshold rule AND one email notification option are enabled** (and exempt the topic project from `iam.allowedPolicyMemberDomains` if enforced). For production Lakehouses, have your Cloud Run subscriber cap reservation `autoscale.max_slots` or apply custom query quotas instead of calling `CloudBillingClient.updateProjectBillingInfo` to unlink billing (which kills production storage and logging, cannot run on locked projects, and lags actual usage).
6. **App Hub:** Groups Lakehouse services and workloads (GCS buckets, Cloud Run jobs, load balancers, datasets/pipelines) under logical **Applications** tagged with `criticality`, `environment`, `developerOwners`, and `operatorOwners`—connecting FinOps Utilization Insights directly to SRE incident ownership.

## 3. Lakehouse Managed DR & Break-It `#4b` (`conditionalFailoverReplicationTime`)

Lakehouse **Managed Disaster Recovery (`DR`)** pairs cross-region Iceberg REST catalog metadata replication with Cloud Storage dual-region/multi-region object replication (pair with **Turbo Replication** for a `15`-minute object RPO target).

| Dimension | Soft Failover (Planned / Graceful) | Hard Failover (Unplanned / Emergency) |
| :--- | :--- | :--- |
| **Trigger Condition** | Primary region healthy (DR drill, planned maintenance, regional evacuation). | Primary region unavailable or degraded during an outage. |
| **Metadata Consistency (`RPO`)** | **Zero metadata loss (`RPO = 0`)** — quiesces primary writes and drains final metadata delta. | Reverts to last replicated secondary metadata state (`RPO > 0`). |
| **Recovery Speed (`RTO`)** | Waits for replication queue flush. | Immediate secondary promotion. |
| **Object-Skew Failure (`Break-It #4b`)** | Low when storage flush completes before cutover. | **High!** Secondary metadata at `T_meta` may reference Parquet objects newer than GCS object replication watermark `T_gcs` (`T_meta > T_gcs`) -> `404 FileNotFoundException`! |

### How to Prevent Break-It `#4b`

Always check the **metadata-vs.-object skew** $\Delta_{\text{skew}} = T_{\text{meta}} - T_{\text{gcs}}$ and pass **`conditionalFailoverReplicationTime`** during failover orchestration:

- If `T_meta <= T_gcs`, every data file referenced by the secondary's latest Iceberg snapshot is durably replicated in the secondary region (**safe to promote**).
- If `T_meta > T_gcs`, **block unguarded Hard Failover** until GCS replication catches up (or pin readers explicitly to the latest snapshot committed `<= T_gcs` while waiting for recovery) so downstream BI dashboards and Spark jobs never hit dangling Parquet pointers.

### Cloud Billing BigQuery Export Table Reference

| Export Table | Naming Pattern | Storage Cost | Primary FinOps Use Case |
| :--- | :--- | :--- | :--- |
| **Standard Usage Cost** | `gcp_billing_export_v1_<BILLING_ACCOUNT_ID>` | Customer dataset | Account/project/SKU/label monthly spend trends, credits, and adjustments. |
| **Detailed Usage Cost** | `gcp_billing_export_resource_v1_<BILLING_ACCOUNT_ID>` | Customer dataset | Resource-level attribution across `20+` services (BigQuery, GCS, Cloud Run, GCE, GKE with cost allocation enabled). |
| **`FOCUS` Usage Cost (`Preview`)** | `gcp_billing_immutable_<BILLING_ACCOUNT_ID>_<Location>.gcp_billing_export_focus_<BILLING_ACCOUNT_ID>` | **`\$0` (Google-managed linked dataset)** | Vendor-neutral cross-cloud FinOps; **always wrap in BigQuery views** to absorb evolving FOCUS schema versions. |
| **Pricing Data** | `cloud_pricing_export` | Customer dataset | Account-specific contract SKU list prices, units, and pricing tiers. |
| **CUD Metadata (`Preview`)** | `cud_subscriptions_export` | Customer dataset | Daily snapshot of spend-based commitments (`cud_product`, `consumption_model`, `commitment_amount`, `term`, `state`). |

### Gemini & Agent Platform Cost Optimization Matrix

| Serving Tier / Lever | Discount / Billing Model | Endpoint & Key Operational Rule |
| :--- | :--- | :--- |
| **Standard PayGo** | List per-token rate, zero commitment | Default on `global`; org-level Tiers `1–4` scale automatically from rolling `30`-day spend. |
| **Flex PayGo (`Preview`)** | **`50%` discount** vs. Standard PayGo | **`global` endpoint only**; header `X-Vertex-AI-LLM-Shared-Request-Type: flex`; `3,000 QPM`/base model; `20 MB` inline limit; eligible on `gemini-3.8-flash` (not `gemini-4-argon`). |
| **Priority PayGo** | Premium per-token rate, zero commitment | Immediate org baselines (`10M TPM` Argon, `50M TPM` Flash/Flash-Lite); header `X-Vertex-AI-LLM-Shared-Request-Type: priority`. |
| **Context Caching** | Up to **`90%` discount** on repeated prefixes | Implicit caching carries `\$0` storage fee; explicit caching adds hourly storage and works across PayGo and Provisioned Throughput. |
| **Batch Inference** | **`50%` discount** (`24`-hour async target) | Stacks with implicit caching on Gemini 3+ models for a **`95%` total discount** on cached input tokens. |
| **Provisioned Throughput** | Fixed commitment per **GSU** | Dedicated assured capacity with sliding quota enforcement windows; excludes batch prediction jobs. |

### DR Failover Verification Checklist

1. **Before planned maintenance (`Soft Failover`):** Quiesce Spark/Flink/BigQuery streaming writers, verify zero active `WAP` uncommitted branches, initiate Soft Failover, confirm `RPO = 0` metadata parity, and verify regional Secret Manager + IAM bindings exist in the secondary region.
2. **During an unplanned regional outage (`Hard Failover`):** Capture the secondary GCS object replication timestamp (`T_gcs`) and compare against secondary catalog replication time (`T_meta`). Pass **`conditionalFailoverReplicationTime`** to prevent promoting dangling metadata (`Break-It #4b`).
3. **Post-failover verification:** Run a read-only smoke query across 4-part `P.C.N.T` Gold tables, validate `x-goog-user-project` routing to the secondary compute reservation, and update App Hub incident status.

## 4. Run the Lesson Artifacts

| File | Purpose | Command |
| :--- | :--- | :--- |
| [`demo.ipynb`](demo.ipynb) | Five-badge notebook: Formula #5 `10 MiB` floor plot, Edition CUD break-even, Pub/Sub budget payload check & Break-It `#4b` DR gate | Open in Colab / BigQuery Studio / Jupyter |
| [`demo.py`](demo.py) | `LIVE-CORE` executes Formula #5, checks `pricing.json` staleness, evaluates Pub/Sub breaker & DR `conditionalFailoverReplicationTime`, and runs guarded BQ probe | `.venv/bin/python -B demo.py --print-plan` |
| [`demo.sql`](demo.sql) | `JOBS_BY_FOLDER`/`JOBS_BY_ORGANIZATION` chargeback + `FOCUS` view + `cud_subscriptions_export` utilization SQL | `tools/.venv/bin/python -B tools/bq_dry_run.py demo.sql` |
| [`exercise.py`](exercise.py) / [`exercise.sql`](exercise.sql) | Implement `evaluate_managed_dr_failover()` (`Break-It #4b`) + `evaluate_budget_circuit_breaker()` and finish the `FOCUS` chargeback view | `.venv/bin/python -B exercise.py` (raises `NotImplementedError`) |
| [`solution.py`](solution.py) / [`solution.sql`](solution.sql) | Complete verified reference implementation and SQL solution | `.venv/bin/python -B solution.py --print-plan` |

## Official Documentation

| Capability | Reference Link |
| :--- | :--- |
| Managed Disaster Recovery Overview | [About managed disaster recovery](https://docs.cloud.google.com/lakehouse/docs/about-managed-disaster-recovery) |
| Use Managed Disaster Recovery | [Use managed disaster recovery](https://docs.cloud.google.com/lakehouse/docs/use-managed-disaster-recovery) |
| BigQuery Editions | [Introduction to BigQuery editions](https://docs.cloud.google.com/bigquery/docs/editions-intro) |
| BigQuery Reservations | [Introduction to reservations](https://docs.cloud.google.com/bigquery/docs/reservations-intro) |
| Organization Job Chargeback | [`INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION`](https://docs.cloud.google.com/bigquery/docs/information-schema-jobs-by-organization) |
| Cloud Billing `FOCUS` Setup | [Set up Cloud Billing `FOCUS` export to BigQuery](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-focus-setup) |
| Cloud Billing `FOCUS` Schema | [`FOCUS` usage cost data export schema](https://docs.cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/focus-export) |
| FinOps Hub | [Optimize costs with FinOps hub](https://docs.cloud.google.com/billing/docs/how-to/finops-hub) |
| Programmatic Budget Notifications | [Manage programmatic budget notifications](https://docs.cloud.google.com/billing/docs/how-to/budgets-programmatic-notifications) |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
