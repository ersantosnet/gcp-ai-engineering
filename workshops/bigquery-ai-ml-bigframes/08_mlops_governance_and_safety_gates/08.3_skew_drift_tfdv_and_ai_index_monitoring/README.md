# Lesson 08.3 — Skew, Drift, TFDV & Vector/AI Index Health Monitoring

**Module:** [Module 08 — MLOps, Governance, Monitoring & Safety Gates](../README.md)
**Industry Vertical:** Regulated Banking & Production AI Observability (`bq_ai_workshop.fintech_credit_applications`, shifted serving windows, vector/AI index metadata)
**Runtime Contract:** Google Cloud BigQuery (`US`), `ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_DESCRIBE`, `ML.TFDV_VALIDATE`, `INFORMATION_SCHEMA.VECTOR_INDEXES` / `AI_INDEXES`, `BigQueryAuditMetadata.VectorIndex*`, Dataplex Knowledge Catalog retry + fail-closed `INFORMATION_SCHEMA` guard, `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 08](../../lectures/08_mlops_feature_serving_monitoring_and_safety_gates.md) · [ADR 08](../../architectures/08_mlops_dlp_before_model_armor_adr.md) · [Cheatsheet 07](../../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Regulated banking models and enterprise RAG systems rarely fail loudly with HTTP `500` exceptions—they decay silently as upstream schemas shift, macroeconomic conditions change, or bulk document loads outpace background index rebuilds. Three silent degradation vectors put credit and AI assistants at risk:

1. **Training-Serving Skew & Temporal Drift:** A sudden spike in `debt_to_income` or a new `loan_purpose` category alters decision boundaries while `ML.PREDICT` continues returning numbers. In-warehouse `ML.VALIDATE_DATA_SKEW` and `ML.VALIDATE_DATA_DRIFT` detect statistical shifts directly inside BigQuery SQL before miscalibrated approvals accumulate.
2. **Schema & Domain Violations (`ML.TFDV_DESCRIBE` / `ML.TFDV_VALIDATE`):** Upstream ingestion bugs introduce unexpected `NULL` surges or out-of-domain string values that pass SQL type checks yet degrade tree ensembles and embeddings. TensorFlow Data Validation (TFDV) profiles expose structural anomalies in JSON before Continuous Training jobs consume corrupted cohorts.
3. **Stale Vector & AI Indexes (`coverage_percentage`) and Catalog Blind Spots:** Bulk loading new banking policy filings drops `VECTOR INDEX` or `AI INDEX` `coverage_percentage` below `90%`, causing silent brute-force tail scans and recall degradation unless monitored via `INFORMATION_SCHEMA` and `BigQueryAuditMetadata.VectorIndex*` audit logs. Pairing **Dataplex Knowledge Catalog** lookups with bounded retry and a **fail-closed `INFORMATION_SCHEMA` guard** prevents monitoring jobs from silently passing when catalog APIs throttle or return `404`.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Detect training-serving skew with `ML.VALIDATE_DATA_SKEW` and window-to-window drift with `ML.VALIDATE_DATA_DRIFT` using Jensen-Shannon Divergence (JSD) for numerical features and $L_{\infty}$ (Chebyshev) distance for categorical features.
2. Compute and validate TensorFlow Data Validation statistics in SQL using `ML.TFDV_DESCRIBE` and `ML.TFDV_VALIDATE`.
3. Audit `VECTOR INDEX` and `AI INDEX` health via `INFORMATION_SCHEMA.VECTOR_INDEXES`, `INFORMATION_SCHEMA.AI_INDEXES` (`coverage_percentage`), and `BigQueryAuditMetadata.VectorIndexCreation/Change/Deletion.Reason` Cloud Audit Logs.
4. Implement a production **Dataplex Knowledge Catalog retry + `INFORMATION_SCHEMA` fail-closed guard** in Python so transient catalog timeouts never silently bypass governance checks.

## 🧠 Intuition First

### Jensen-Shannon Divergence (JSD) & $L_{\infty}$ (Chebyshev) Distance

- **What it does:** Quantifies distribution shift between baseline $P$ and serving $Q$ using symmetric **Jensen-Shannon Divergence** for continuous numerical features (`debt_to_income`, `annual_income_usd`) and **$L_{\infty}$ maximum category gap** for categorical features (`loan_purpose`, `region`).
- **Why you care:** Asymmetric Kullback-Leibler divergence explodes to $\infty$ whenever a serving bucket had zero training rows, breaking threshold alerts. JSD mixes $P$ and $Q$ into $M = \frac{1}{2}(P + Q)$ so divergence stays strictly finite and symmetric, while $L_{\infty}(P, Q) = \max_c |P(c) - Q(c)|$ catches a sudden surge in any single category immediately.
- **Knob to turn:** Set `STRUCT(0.2 AS categorical_default_threshold, 0.2 AS numerical_default_threshold)` (tightened from BigQuery's `0.3` default for regulated banking underwriting) inside `ML.VALIDATE_DATA_SKEW` and `ML.VALIDATE_DATA_DRIFT`.
- **Formula:**

$$\text{JSD}(P \Vert Q) = \frac{1}{2} D_{\text{KL}}(P \Vert M) + \frac{1}{2} D_{\text{KL}}(Q \Vert M), \qquad L_{\infty}(P, Q) = \max_{c} \lvert P(c) - Q(c) \rvert$$

- **Python intuition:**

```python
import numpy as np

# Categorical loan_purpose shift: baseline vs. recessionary serving window
p = np.array([0.20, 0.20, 0.20, 0.20, 0.20])
q = np.array([0.60, 0.10, 0.10, 0.10, 0.10])
m = 0.5 * (p + q)
jsd_bits = float(0.5 * np.sum(p * np.log2(p / m)) + 0.5 * np.sum(q * np.log2(q / m)))  # 0.130
l_inf = float(np.max(np.abs(p - q)))  # 0.400 -> breaches 0.20 categorical threshold!
```

- **Worked example:** Suppose `debt_consolidation` normally represents `20%` of credit applications, then spikes to `60%` during a rate hike while `debt_to_income` rises by `+0.22`. Here $L_{\infty} = |0.60 - 0.20| = 0.40 > 0.20$, so both `ML.VALIDATE_DATA_SKEW` and `ML.VALIDATE_DATA_DRIFT` immediately emit `is_anomaly = TRUE`, gating automated promotion and triggering Continuous Training in Lesson `08.4`.
- **Go deeper:** [Probability & Information Theory](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [Statistics for Evaluation](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Guardrails, Security & LLMOps](../../../../learning/18-guardrails-security-and-llmops/README.md)

## Architecture & Observability Control Loop

```mermaid
flowchart TB
    subgraph Data["1. Baseline vs. Shifted Banking Windows"]
        TR["Training Snapshot and BQML Credit Model"]
        SB["Serving Window t-1 - Baseline"]
        SS["Serving Window t - Macro Shifted"]
    end

    subgraph Monitors["2. In-Warehouse Statistical and Index Monitors"]
        SK["ML.VALIDATE_DATA_SKEW - JSD and L-inf vs. Training"]
        DR["ML.VALIDATE_DATA_DRIFT - Window t-1 vs. t"]
        TF["ML.TFDV_DESCRIBE and ML.TFDV_VALIDATE - JSON Anomalies"]
        IX["INFORMATION_SCHEMA VECTOR and AI INDEXES plus Audit Logs"]
    end

    subgraph FailClosed["3. Fail-Closed Governance Gate"]
        KC["Dataplex Knowledge Catalog Lookup with Bounded Retry"]
        IS["INFORMATION_SCHEMA.TABLES Fail-Closed Metadata Fallback"]
        CT["Alert and Continuous Training Trigger - Lesson 08.4"]
    end

    TR --> SK
    SS --> SK
    SB --> DR
    SS --> DR
    SB --> TF
    SS --> TF
    SK --> CT
    DR --> CT
    TF --> CT
    IX --> CT
    KC -->|"Transient Error or 404"| IS
    IS --> CT
```

### Vector & AI Index Lifecycle Monitoring

| Telemetry Source | Key Fields / Audit Reasons | Alert Condition & Action |
| :--- | :--- | :--- |
| **`INFORMATION_SCHEMA.VECTOR_INDEXES`** | `index_status`, `coverage_percentage`, `last_refresh_time`, `unindexed_row_count` | Alert when `coverage_percentage < 90` or `index_status != 'ACTIVE'` after bulk inserts. |
| **`INFORMATION_SCHEMA.AI_INDEXES`** | `index_name`, `index_status`, `coverage_percentage`, `total_storage_bytes` | Track background autonomous embedding assimilation and garbage collection health. |
| **`BigQueryAuditMetadata.VectorIndexCreation.Reason`** | Creation trigger (`USER_REQUEST`, `AUTOMATIC`) | Audit who initiated index builds and validate slot budget compliance. |
| **`BigQueryAuditMetadata.VectorIndexChange.Reason`** | Index rebuild or configuration change reasons | Detect unexpected schema or base-table DDL events invalidating existing vector indexes. |
| **`BigQueryAuditMetadata.VectorIndexDeletion.Reason`** | Deletion reason (user drop, base table truncation, expiration) | Page on-call immediately if a production RAG index drops silently after table replacement. |

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Fail-Open Catalog Checks** | Wrapping `CatalogServiceClient.lookup_entry()` in `except Exception: return True` | Silences governance violations whenever Dataplex throttles or an entry is uncataloged. Retry transient `ServiceUnavailable`/`DeadlineExceeded`, then verify existence and required governance labels fail-closed via `INFORMATION_SCHEMA.TABLES`. |
| **Missing Baseline Column Alignment** | Passing a serving snapshot with renamed columns into `ML.VALIDATE_DATA_SKEW` | BigQuery rejects missing training feature columns or skips silent drift detection. Enforce identical feature schemas through `ML.TFDV_VALIDATE` before running `ML.VALIDATE_DATA_SKEW`. |
| **Ignoring `coverage_percentage < 90`** | Monitoring only `index_status = 'ACTIVE'` without checking `coverage_percentage` | Newly inserted documents fall back to unindexed brute-force scans until background refreshes catch up. Alert on `coverage_percentage < 90` in scheduled queries. |
| **Too-Loose Default Thresholds (`0.3`)** | Leaving default `0.3` thresholds on high-leverage credit features like `debt_to_income` | Tighten `STRUCT(0.2 AS categorical_default_threshold, 0.2 AS numerical_default_threshold)` (or per-feature `categorical_thresh_bound` / `numerical_thresh_bound`). |
| **Unbounded Drift Tables** | Comparing multi-year full histories on every hourly check | Partition serving snapshots by date and slice `7`-day rolling windows with `maximum_bytes_billed >= 50 MiB`. |

### Alert Routing, Retraining Triggers & Verification Checklist

Effective production monitoring separates structural data breakage from gradual statistical drift so on-call engineers act on high-signal alerts rather than noisy pages:

1. **Two-Tier Escalation (Schema Breakage vs. Distribution Drift):** Route `ML.TFDV_VALIDATE` anomalies (new unexpected categorical values, dropped columns, type mismatches) to **data-engineering owners** immediately because broken upstream ETL corrupts predictions on the very next batch. Route sustained `ML.VALIDATE_DATA_SKEW` / `ML.VALIDATE_DATA_DRIFT` breaches (`Jensen-Shannon divergence` or `L-infinity distance` above threshold over two consecutive windows) to **MLOps retraining pipelines** (Lesson `08.4`).
2. **Audit Log Sinks for Vector & AI Indexes:** Configure a Cloud Logging sink filtering `protoPayload.metadata.vectorIndexCreation`, `vectorIndexChange`, and `vectorIndexDeletion` alongside a scheduled `INFORMATION_SCHEMA.VECTOR_INDEXES` query that pages whenever `coverage_percentage < 90` or `index_status != 'ACTIVE'`.
3. **Fail-Closed Catalog Verification Under Transient API Faults:** Never swallow Dataplex Knowledge Catalog exceptions as healthy passes. Retry transient `ServiceUnavailable` / `DeadlineExceeded` RPCs with bounded exponential backoff, and require an authoritative `INFORMATION_SCHEMA.TABLES` verification before allowing downstream training or serving jobs to proceed.

Before advancing to Lesson `08.4`, verify these five checkpoints:

- [ ] `demo.py --print-plan` prints `ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_DESCRIBE`/`ML.TFDV_VALIDATE`, and `INFORMATION_SCHEMA.VECTOR_INDEXES` SQL offline.
- [ ] `demo.py --sql-dry-run` validates baseline/shifted query syntax for `USD 0.00`.
- [ ] Live `demo.py` detects drift anomalies (`is_anomaly = TRUE`) on the shifted `debt_to_income` and `loan_purpose` distributions.
- [ ] Live `demo.py` returns non-empty TFDV JSON statistics and validation output from `ML.TFDV_DESCRIBE` and `ML.TFDV_VALIDATE`.
- [ ] `verify_table_governance_fail_closed()` succeeds on existing tables and fails closed (`RuntimeError`) when pointed at a non-existent table.

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook creating baseline vs. shifted banking snapshots, running `ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_DESCRIBE`/`ML.TFDV_VALIDATE`, querying `INFORMATION_SCHEMA.VECTOR_INDEXES`, executing the Dataplex retry + fail-closed guard, and plotting a `dpi=100` feature-drift bar chart |
| [`demo.sql`](./demo.sql) | End-to-end GoogleSQL script (`demo_` prefixed baseline/shifted tables, monitor model, `ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_DESCRIBE`/`VALIDATE`, and `INFORMATION_SCHEMA.VECTOR_INDEXES`) |
| [`demo.py`](./demo.py) | Live-first Python runner combining SQL monitors with `verify_table_governance_fail_closed()` (Dataplex Knowledge Catalog bounded retry + `INFORMATION_SCHEMA.TABLES` fail-closed check) |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge to create `solution_banking_drift_window`, tighten skew/drift thresholds to `0.15`, and detect shifted `loan_purpose` and `debt_to_income` anomalies |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the drift monitoring SQL and fail-closed Knowledge Catalog retry helper TODOs are implemented |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_` prefixed tables and models so concurrent runs never collide with `demo_`) |
| [`solution.py`](./solution.py) | Complete Python reference solution with live assertions verifying detected anomalies (`is_anomaly == True`) and fail-closed catalog verification |

```bash
# 1. Inspect rendered skew, drift, TFDV, and index-health SQL offline
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.3_skew_drift_tfdv_and_ai_index_monitoring/demo.py \
  --print-plan

# 2. Estimate bytes scanned for USD 0.00 via live BigQuery dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.3_skew_drift_tfdv_and_ai_index_monitoring/demo.py \
  --sql-dry-run

# 3. Execute live skew/drift/TFDV checks, index health query, and fail-closed catalog guard
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.3_skew_drift_tfdv_and_ai_index_monitoring/demo.py
```

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Model Monitoring Overview | [BigQuery ML Model Monitoring Overview](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview) |
| `ML.VALIDATE_DATA_SKEW` | [`ML.VALIDATE_DATA_SKEW` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-skew) |
| `ML.VALIDATE_DATA_DRIFT` | [`ML.VALIDATE_DATA_DRIFT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-drift) |
| `ML.TFDV_DESCRIBE` | [`ML.TFDV_DESCRIBE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-tfdv-describe) |
| `ML.TFDV_VALIDATE` | [`ML.TFDV_VALIDATE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-tfdv-validate) |
| Vector Index Creation Audit | [`BigQueryAuditMetadata.VectorIndexCreation.Reason`](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexCreation.Reason) |
| Vector Index Change Audit | [`BigQueryAuditMetadata.VectorIndexChange.Reason`](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexChange.Reason) |
| Vector Index Deletion Audit | [`BigQueryAuditMetadata.VectorIndexDeletion.Reason`](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexDeletion.Reason) |
