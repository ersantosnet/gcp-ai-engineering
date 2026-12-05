# Lesson 08.1 — Point-in-Time Features, Row-Level Security & Vertex Online Serving

**Module:** [Module 08 — MLOps, Governance, Monitoring & Safety Gates](../README.md)
**Industry Vertical:** Regulated Banking & Credit Underwriting (`bq_ai_workshop.fintech_credit_applications`, timestamped banking feature history)
**Runtime Contract:** Google Cloud BigQuery (`US`), `ML.FEATURES_AT_TIME`, `ML.ENTITY_FEATURES_AT_TIME`, `TRANSFORM_ONLY` models, Row-Level Security (`CREATE ROW ACCESS POLICY`), Vertex AI `FeatureOnlineStore`, `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 08](../../lectures/08_mlops_feature_serving_monitoring_and_safety_gates.md) · [ADR 08](../../architectures/08_mlops_dlp_before_model_armor_adr.md) · [Agent Platform MLOps Workshop](../../../agent-platform-mlops/README.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Credit underwriting and fraud-detection models inside a regulated bank live or die by temporal correctness and training-serving parity. Three failure modes routinely invalidate production feature pipelines:

1. **Temporal Lookahead Leakage:** Joining historical loan applications to a customer's *latest* balance or delinquency table leaks post-default behavior backward into training features—producing inflated offline AUC that collapses immediately when deployed live.
2. **Jurisdictional Feature Overexposure:** Regional banking teams often share one central customer feature store. Without BigQuery **Row-Level Security (RLS)** integrated directly into feature lookups (`using-row-level-security-with-features`), analysts in one jurisdiction can inadvertently query or train models on restricted customer cohorts.
3. **Training-Serving Preprocessing Drift:** Re-implementing z-score scaling or quantile bucketing separately in batch SQL and online Python microservices introduces silent numerical skew. Packaging shared transforms inside BigQuery `TRANSFORM_ONLY` models and syncing BigQuery feature views into **Vertex AI `FeatureOnlineStore`** preserves exact feature parity across batch training and millisecond online scoring.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Extract leakage-free historical snapshots using `ML.FEATURES_AT_TIME` (global cutoff timestamp) and `ML.ENTITY_FEATURES_AT_TIME` (per-application entity cutoff timestamps with `num_rows => 1` and `ignore_feature_nulls => TRUE`).
2. Quantify lookahead leakage by contrasting a naive latest-snapshot join against an exact `ML.ENTITY_FEATURES_AT_TIME` as-of join over synthetic banking transaction histories.
3. Package reusable SQL feature preprocessing inside a `CREATE MODEL ... OPTIONS (model_type = 'TRANSFORM_ONLY')` artifact and apply it consistently via `ML.TRANSFORM`.
4. Enforce BigQuery Row-Level Security on feature tables and architect low-latency sync pipelines to Vertex AI `FeatureOnlineStore` (bridging to the [Agent Platform MLOps Workshop](../../../agent-platform-mlops/README.md)).

## 🧠 Intuition First

### Point-in-Time As-Of Join Invariant

- **What it does:** For every training event $(e, t_{\text{label}})$ (such as applicant `APP-00001` applying on `2026-08-01`), `ML.ENTITY_FEATURES_AT_TIME` selects the most recent feature record $(e, t_{\text{feat}})$ satisfying $t_{\text{feat}} \le t_{\text{label}}$, strictly discarding every feature update written after $t_{\text{label}}$.
- **Why you care:** If a borrower defaults in September and their `delinquencies_2y` counter increments from `0` to `2` on `2026-09-15`, a naive join on `entity_id` attaches `delinquencies_2y = 2` to the August loan application—teaching the model to cheat using future outcomes that do not exist at underwriting time.
- **Knob to turn:** Set `num_rows => 1` to take strictly the latest pre-cutoff record per entity, enable `ignore_feature_nulls => TRUE` to backfill individual NULL columns from earlier valid timestamps, and align `feature_timestamp` precision (`TIMESTAMP`) across both tables.
- **Formula:**

$$t^{*}(e, t_{\text{label}}) = \max \lbrace t_{\text{feat}} \in \mathcal{T}_{e} : t_{\text{feat}} \le t_{\text{label}} \rbrace$$

- **Python intuition:**

```python
# Compare naive latest-state join vs. point-in-time cutoff t_label = 2026-08-01
history = [("2026-07-01", 0), ("2026-09-15", 2)]  # (feature_timestamp, delinquencies_2y)
t_label = "2026-08-01"
naive_latest = history[-1][1]  # 2 (FUTURE LEAKAGE!)
pit_valid = max((ts, val) for ts, val in history if ts <= t_label)[1]  # 0 (exact as-of state)
```

- **Worked example:** Across `120` synthetic credit applications in `fintech_credit_applications`, we construct two feature snapshots per applicant: a pre-application July snapshot (`2026-07-15`, true underwriting state) and a post-application September snapshot (`2026-09-15`, where defaulted applicants show inflated delinquencies and dropped credit scores). Naive joining on `entity_id` pulls September values for `100%` of defaulted rows, whereas `ML.ENTITY_FEATURES_AT_TIME` returns `0%` post-application leakage.
- **Go deeper:** [Probability & Information Theory](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [Statistics for Evaluation](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md)

## Architecture & Point-in-Time Feature Serving Topology

```mermaid
flowchart TB
    subgraph Warehouse["BigQuery Feature Warehouse - US"]
        HIST["Timestamped Banking Feature History - entity_id and feature_timestamp"]
        RLS["Row-Level Security Policy - Regional Access Filter"]
        APPS["Loan Applications Cutoff Table - entity_id and feature_timestamp"]
    end

    subgraph Offline["Offline Training Plane"]
        PIT["ML.ENTITY_FEATURES_AT_TIME - Zero Lookahead Leakage"]
        TFORM["TRANSFORM_ONLY Model - ML.STANDARD_SCALER and QUANTILE_BUCKETIZE"]
        TRAIN["Leakage-Free Credit Model Training"]
    end

    subgraph Online["Online Serving Plane"]
        FV["BigQuery Feature View - Latest Pre-Scored State"]
        FOS["Vertex AI FeatureOnlineStore - Sub-10ms Online Lookup"]
        BRIDGE["Agent Platform MLOps Workshop - Production Serving"]
    end

    HIST --> RLS
    RLS --> PIT
    APPS --> PIT
    PIT --> TFORM
    TFORM --> TRAIN
    RLS --> FV
    FV --> FOS
    FOS -.-> BRIDGE
```

### Batch Point-in-Time vs. Vertex AI `FeatureOnlineStore` Serving

| Serving Mode | Primary Primitive | Typical Latency | Best Banking Use Case |
| :--- | :--- | :---: | :--- |
| **Global Point-in-Time Snapshot** | `ML.FEATURES_AT_TIME(TABLE feat, time => TIMESTAMP '...')` | Seconds (SQL) | Monthly regulatory capital backtesting at a fixed reporting date (`2026-08-15`) |
| **Per-Entity Event As-Of Join** | `ML.ENTITY_FEATURES_AT_TIME(TABLE feat, TABLE labels, num_rows => 1)` | Seconds (SQL) | Credit underwriting training cohorts where every applicant applied on a different timestamp |
| **Reusable Feature Transform** | `CREATE MODEL ... OPTIONS (model_type = 'TRANSFORM_ONLY')` + `ML.TRANSFORM` | Seconds (SQL) | Sharing standardized income scalers and DTI buckets across multiple risk models |
| **Low-Latency Online Lookup** | Vertex AI `FeatureOnlineStore` synced from BigQuery Feature View | `< 10 ms` | Real-time card authorization and instant loan pre-qualification APIs (see [Agent Platform MLOps](../../../agent-platform-mlops/README.md)) |

### Row-Level Security (RLS) Integration with Features

When a BigQuery feature table carries a `CREATE ROW ACCESS POLICY` filter (for example restricting `region = 'west'` to West Coast underwriting service accounts), both `ML.FEATURES_AT_TIME` and `ML.ENTITY_FEATURES_AT_TIME` enforce the caller's row-level policy automatically before computing as-of joins—preventing unauthorized rows from influencing feature aggregations or model weights.

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Lookahead Leakage Join** | Joining `loan_applications` to `customer_features` on `entity_id` without a timestamp cutoff | Always assemble training sets via `ML.ENTITY_FEATURES_AT_TIME(..., num_rows => 1)` and assert `feature_timestamp <= application_ts`. |
| **Missing Required Column Names (`feature_timestamp` vs. `time`)** | Naming feature columns `cust_id`/`event_ts`, or naming the `entity_time_table` cutoff column `feature_timestamp` instead of `time` | `feature_table` requires `entity_id` and `feature_timestamp`, whereas `entity_time_table` in `ML.ENTITY_FEATURES_AT_TIME` **must** supply `entity_id` and `time` (`TIMESTAMP`) — and non-feature label columns (`default_flag`) must be joined back on `pit.entity_id = apps.entity_id AND pit.feature_timestamp = apps.time`. |
| **Silent Null Overwrite** | Leaving `ignore_feature_nulls => FALSE` when sparse daily telemetry writes partial updates | Enable `ignore_feature_nulls => TRUE` so sparse updates inherit the latest non-null historical value per feature column. |
| **Unprotected Multi-Region Feature Table** | Exposing regulated banking features without RLS policies | Attach BigQuery `CREATE ROW ACCESS POLICY` rules (`using-row-level-security-with-features`) and verify with least-privilege principals. |
| **Duplicate Transform Logic** | Writing custom NumPy scalers in serving code that drift from SQL training percentiles | Materialize scalers inside `CREATE MODEL ... TRANSFORM(...)` or `TRANSFORM_ONLY` models so training and serving share identical parameters. |

### Vertex AI Feature Store Sync, FinOps & Verification Checklist

Scaling point-in-time feature pipelines across regulated credit portfolios requires matching storage layout and sync cadence to downstream latency SLAs:

1. **Partition & Cluster Feature Histories for As-Of Pruning:** Partition historical feature tables by `DATE(feature_timestamp)` and cluster by `entity_id`. Because `ML.ENTITY_FEATURES_AT_TIME` scans backward from each application timestamp, clustering by `entity_id` dramatically lowers bytes scanned during both backtesting and scheduled retraining.
2. **Decouple Offline As-Of Joins from Online Serving Syncs:** Use `ML.FEATURES_AT_TIME` and `ML.ENTITY_FEATURES_AT_TIME` strictly inside BigQuery for reproducible training sets and regulatory audits. Register the same BigQuery table (or view) as a **Vertex AI Feature View** synced to a **`FeatureOnlineStore`** only for entities that require sub-10 ms card-authorization or real-time loan underwriting lookups.
3. **Pin `TRANSFORM_ONLY` Feature Models Across Teams:** Version shared preprocessing models (`demo_banking_transform_v1`, `demo_banking_transform_v2`) so multiple credit, fraud, and collections models consume identical quantile buckets and z-score scalers without silent feature skew.

Before proceeding to Lesson `08.2`, verify these five checkpoints:

- [ ] `demo.py --print-plan` exits `0` offline and displays `ML.FEATURES_AT_TIME`, `ML.ENTITY_FEATURES_AT_TIME`, and `TRANSFORM_ONLY` DDL.
- [ ] `demo.py --sql-dry-run` estimates query scan bytes for `USD 0.00` without mutating BigQuery tables.
- [ ] Live `demo.py` demonstrates lookahead contamination in the naive join versus exact `feature_timestamp <= application_ts` parity in `ML.ENTITY_FEATURES_AT_TIME`.
- [ ] Live `demo.py` trains `demo_banking_transform_only` and returns transformed z-scores and quantile buckets via `ML.TRANSFORM`.
- [ ] `solution.py` asserts zero future-timestamp leakage (`max_gap_seconds >= 0` with `feature_timestamp <= application_ts`) and verifies `ignore_feature_nulls => TRUE` behavior.

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook constructing timestamped banking features, demonstrating lookahead leakage vs. `ML.ENTITY_FEATURES_AT_TIME`, running `ML.FEATURES_AT_TIME`, building a `TRANSFORM_ONLY` model + `ML.TRANSFORM`, and plotting a `dpi=100` leakage comparison chart |
| [`demo.sql`](./demo.sql) | End-to-end GoogleSQL script (`demo_` prefixed feature history, applications, `ML.FEATURES_AT_TIME`, `ML.ENTITY_FEATURES_AT_TIME`, and `TRANSFORM_ONLY` model) |
| [`demo.py`](./demo.py) | Live-first Python runner supporting `--print-plan`, `--sql-dry-run`, and guarded live execution with `bq_ai_lab.ledger` resource tracking |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge to assemble `solution_banking_pit_features` with `ignore_feature_nulls => TRUE` and build a `solution_banking_transform_only` model |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the point-in-time feature join and `TRANSFORM_ONLY` model TODOs are completed |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_` prefixed tables and models so concurrent runs never collide with `demo_`) |
| [`solution.py`](./solution.py) | Complete Python reference solution with live BigQuery assertions proving zero post-application leakage |

```bash
# 1. Inspect rendered point-in-time SQL and guardrails offline (zero credentials)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.1_point_in_time_features_and_online_serving/demo.py \
  --print-plan

# 2. Estimate bytes scanned for USD 0.00 via live BigQuery dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.1_point_in_time_features_and_online_serving/demo.py \
  --sql-dry-run

# 3. Execute live point-in-time feature joins and TRANSFORM_ONLY pipeline
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.1_point_in_time_features_and_online_serving/demo.py
```

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Feature Serving Overview | [Feature Serving with BigQuery and Vertex AI](https://docs.cloud.google.com/bigquery/docs/feature-serving) |
| `ML.FEATURES_AT_TIME` Syntax | [`ML.FEATURES_AT_TIME` Point-in-Time Snapshot Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-feature-time) |
| `ML.ENTITY_FEATURES_AT_TIME` Syntax | [`ML.ENTITY_FEATURES_AT_TIME` Per-Entity Cutoff Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-entity-feature-time) |
| Row-Level Security with Features | [Using Row-Level Security with Feature Tables](https://docs.cloud.google.com/bigquery/docs/using-row-level-security-with-features) |
