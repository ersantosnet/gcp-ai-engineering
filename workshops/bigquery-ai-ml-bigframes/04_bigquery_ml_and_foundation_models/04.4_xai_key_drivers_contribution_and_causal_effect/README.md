# Lesson 04.4: Explainable AI (XAI), `AI.KEY_DRIVERS`, Contribution Analysis & `AI.CAUSAL_EFFECT`

> **Module:** [`04_bigquery_ml_and_foundation_models`](../README.md) | **Vertical:** FinTech Credit Risk Governance & Fee-Waiver Campaign Attribution (`fintech_credit_applications` + Daily Campaign Series) | **Launch Stage:** XAI & `CONTRIBUTION_ANALYSIS` (`GA`), `AI.KEY_DRIVERS` & `AI.CAUSAL_EFFECT` (`Preview`) | **Billing Guardrail:** `maximum_bytes_billed >= 50 MiB` (`52,428,800` B)

**Navigation:** [← Lesson 04.3](../04.3_zero_shot_tabfm_and_supervised_benchmarks/README.md) · [Module 04 Overview](../README.md) · [Next: Lesson 04.5 →](../04.5_unsupervised_recsys_and_model_import/README.md) · [Lecture 04](../../lectures/04_bigquery_ml_and_tabfm_foundation_models.md) · [ADR 04](../../architectures/04_bqml_transform_and_tabfm_adr.md)

## 💡 Why This Matters

A high ROC-AUC classifier is never enough to ship a regulated FinTech or clinical model. Risk committees, fair-lending auditors, and product executives ask **three fundamentally different diagnostic questions** that require **three separate analytical engines**:

1. **Individual & Portfolio Prediction Attribution (XAI):** *"Why did our model score applicant `APP-00105` as high default risk, and which features drive risk across the portfolio?"* -> **`ML.EXPLAIN_PREDICT`**, **`ML.GLOBAL_EXPLAIN`**, and **`ML.FEATURE_IMPORTANCE`**.
2. **Multi-Dimensional Segment Metric Attribution:** *"Which combinations of region, loan purpose, and credit tier explain why funded volume or default-loss ratio shifted in Q2 vs. Q1?"* -> Zero-DDL **`AI.KEY_DRIVERS`** (Preview) for fast summable exploration and persisted **`CONTRIBUTION_ANALYSIS`** (`ML.GET_INSIGHTS`, supporting both summable and `sum_ratio` metrics, GA).
3. **Counterfactual Causal Impact:** *"Did launching our March 1 origination fee waiver causally increase daily funded loan volume, or was that lift merely pre-existing weekly seasonality?"* -> **`AI.CAUSAL_EFFECT`** (Preview, backed by an internal `ARIMA_PLUS` synthetic counterfactual).

Using predictive Shapley values to answer a causal lift question—or passing stale parameter names to `AI.KEY_DRIVERS` and `AI.CAUSAL_EFFECT`—causes silent analytical errors or immediate SQL signature rejections.

## 🎯 Learning Objectives

By completing Lesson `04.4`, you will be able to:

1. Compute per-applicant TreeSHAP attributions (`ML.EXPLAIN_PREDICT`) and portfolio-level mean absolute attributions (`ML.GLOBAL_EXPLAIN`) alongside tree split gains (`ML.FEATURE_IMPORTANCE`).
2. Discover multi-dimensional segment drivers using **`AI.KEY_DRIVERS`** with its empirically verified `interest_label_col => '...'` signature (`<= 12` dimensions, automatic Apriori pruning) and persisted **`CONTRIBUTION_ANALYSIS`** (`ML.GET_INSIGHTS`) for both summable and `sum_ratio` (`SUM(num)/SUM(den)`) KPIs.
3. Estimate incremental causal treatment lift with 95% confidence bounds using **`AI.CAUSAL_EFFECT`** and its empirically verified `intervention_timestamp => TIMESTAMP '...'` signature.
4. Distinguish predictive attribution from descriptive segment shifts and time-series counterfactual inference when presenting findings to executive stakeholders.

## 🧠 Intuition First

### Shapley Additivity in `ML.EXPLAIN_PREDICT`

- **What it does:** Decomposes a single applicant's model score $f(\mathbf{x})$ into the training-set baseline prediction $\phi_0$ plus one additive attribution $\phi_j$ per input feature $j$, summing back to the exact prediction (TreeSHAP for boosted trees).
- **Why you care:** Adverse-action credit notices require concrete, applicant-specific reason codes (`debt_to_income`, `credit_score`, `delinquencies_2y`) rather than vague global averages.
- **Knob to turn:** Set `enable_global_explain = TRUE` during `CREATE MODEL` to unlock `ML.GLOBAL_EXPLAIN`, and pass `STRUCT(3 AS top_k_features)` to `ML.EXPLAIN_PREDICT` for concise top-3 reason codes.
- **Operational Formula:**
  $$f(\mathbf{x}) = \phi_0 + \sum_{j=1}^{p} \phi_j(\mathbf{x})$$
- **Python Intuition:**
  ```python
  baseline_logit = -1.95
  shap_values = {"debt_to_income": 1.12, "credit_score": 0.68, "annual_income_usd": -0.22}
  predicted_logit = baseline_logit + sum(shap_values.values())  # Exact additive recovery
  ```

### Counterfactual Causal Lift in `AI.CAUSAL_EFFECT`

- **What it does:** Fits an internal `ARIMA_PLUS` time-series model strictly on pre-intervention observations ($t < t_0$), projects the unobserved counterfactual baseline $\hat{y}_t^{(0)}$ forward into the post-intervention window ($t \ge t_0$), and sums the pointwise gap against observed values $y_t$.
- **Why you care:** A naive before-vs-after average mistakes seasonal spring borrowing surges for marketing lift. Subtracting the synthetic counterfactual isolates true incremental volume with a `95%` confidence interval and p-value.
- **Knob to turn:** Pass `intervention_timestamp => TIMESTAMP '...'`, set `confidence_level => 0.95`, and enable `output_time_series => TRUE` to inspect both daily residuals and cumulative lift.
- **Operational Formula:**
  $$\widehat{\Delta}_{\text{cum}} = \sum_{t \ge t_0} \left(y_t - \hat{y}_t^{(0)}\right)$$
- **Python Intuition:**
  ```python
  import numpy as np

  observed_post = np.array([152_000, 158_000, 161_000, 155_000])
  counterfactual_post = np.array([128_000, 131_000, 133_000, 129_000])
  cumulative_lift_usd = float((observed_post - counterfactual_post).sum())
  ```
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Statistics for Evaluation (`00/04`)](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Relationships, Correlation & Leakage (`01/04`)](../../../../learning/01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb) · [Supervised Learning Overview (`02`)](../../../../learning/02-supervised-learning/README.md)

### Worked Example: Three-Tier Attribution Comparison

| Business Question | Correct BigQuery Primitive | Key Verified Signature / Option | Launch Stage |
| :--- | :--- | :--- | :---: |
| Why was applicant `APP-00105` declined? | `ML.EXPLAIN_PREDICT` | `STRUCT(3 AS top_k_features)` | GA |
| Which features matter most across all loans? | `ML.GLOBAL_EXPLAIN` / `ML.FEATURE_IMPORTANCE` | Requires `enable_global_explain = TRUE` | GA |
| Which segments drove Q2 funded volume change? | `AI.KEY_DRIVERS` (zero-DDL, `<= 12` dims) | **`interest_label_col => '...'`** | Preview |
| Which segments drove default-loss **ratio** change? | `CONTRIBUTION_ANALYSIS` + `ML.GET_INSIGHTS` | `contribution_metric = 'SUM(loss)/SUM(vol)'`, `is_test_col` | GA |
| Did the March 1 fee waiver causally raise volume? | `AI.CAUSAL_EFFECT` (`ARIMA_PLUS` counterfactual) | **`intervention_timestamp => TIMESTAMP '...'`** | Preview |

## 🏗️ Architecture & Three-Tier Attribution Flow

```mermaid
flowchart TB
    Data["FinTech Credit Cohort and Daily Funded Campaign Series"]
    T1["Tier 1 - Predictive XAI: ML.EXPLAIN_PREDICT, ML.GLOBAL_EXPLAIN, ML.FEATURE_IMPORTANCE"]
    T2A["Tier 2A - Zero-DDL Segment Drivers: AI.KEY_DRIVERS using interest_label_col"]
    T2B["Tier 2B - Persisted Ratio Attribution: CONTRIBUTION_ANALYSIS sum_ratio and ML.GET_INSIGHTS"]
    T3["Tier 3 - Counterfactual Lift: AI.CAUSAL_EFFECT using intervention_timestamp"]
    Gov["Risk Governance Report: Reason Codes, Segment Drivers, Causal ROI"]

    Data --> T1 --> Gov
    Data --> T2A --> Gov
    Data --> T2B --> Gov
    Data --> T3 --> Gov
```

### Annotated Reference SQL: Empirically Verified Signatures Side-by-Side

```sql
-- Tier 2A: Zero-DDL Segment Drivers (verified `interest_label_col`, <= 12 dims)
SELECT *
FROM AI.KEY_DRIVERS(
  (
    SELECT region, loan_purpose, loan_amount_usd,
           (CAST(SUBSTR(application_id, 5) AS INT64) > 60) AS is_interest_period
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  ),
  metric_col => 'loan_amount_usd',
  dimension_cols => ['region', 'loan_purpose'],
  interest_label_col => 'is_interest_period',
  top_k => 10
);

-- Tier 2B: Persisted GA Sum-Ratio Contribution Analysis (`SUM(num)/SUM(den)`)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_loss_ratio_contrib`
OPTIONS (
  model_type = 'CONTRIBUTION_ANALYSIS',
  contribution_metric = 'SUM(default_loss_usd)/SUM(loan_amount_usd)',
  dimension_id_cols = ['region', 'loan_purpose', 'credit_tier'],
  is_test_col = 'is_test_period',
  min_apriori_support = 0.05
) AS
SELECT region, loan_purpose,
       IF(credit_score >= 720, 'prime', IF(credit_score >= 660, 'near_prime', 'subprime')) AS credit_tier,
       loan_amount_usd,
       CAST(default_flag AS FLOAT64) * loan_amount_usd AS default_loss_usd,
       (CAST(SUBSTR(application_id, 5) AS INT64) > 60) AS is_test_period
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- Tier 3: Counterfactual Causal Impact (verified `intervention_timestamp`)
SELECT *
FROM AI.CAUSAL_EFFECT(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_fintech_campaign_daily`,
  data_col => 'daily_funded_usd',
  timestamp_col => 'event_ts',
  intervention_timestamp => TIMESTAMP '2026-03-01 00:00:00+00',
  confidence_level => 0.95,
  output_time_series => TRUE
);
```

### Interpreting `unexpected_difference` vs. `causal_effect`

- **Contribution Analysis `unexpected_difference`:** Measures how much a segment's actual test-period metric diverged from what would be expected if that segment had grown at the exact same rate as the rest of the population. It isolates **concentration shifts** across dimensions without modeling time-series autocorrelation.
- **`AI.CAUSAL_EFFECT` Counterfactual Gap:** Models trend, weekly seasonality, and autocorrelation from pre-intervention timestamps (`event_ts < intervention_timestamp`) via an internal `ARIMA_PLUS` model and tests whether post-intervention observations exceed the `95%` prediction interval with a statistically significant p-value.
- **Fair-Lending & Clinical Audit Pairing:** Combine `ML.EXPLAIN_PREDICT` (row-level adverse action reasons) with `ML.GLOBAL_EXPLAIN` (portfolio drift check) and `CONTRIBUTION_ANALYSIS` `sum_ratio` (segment-level loss-rate shift) in every quarterly governance packet.

## 💥 Break-It & Production Guardrails

1. **`AI.KEY_DRIVERS` Parameter Name Trap (`interest_label_col` vs. `is_test_col`):** `CONTRIBUTION_ANALYSIS` DDL uses `is_test_col`, whereas the standalone SQL function `AI.KEY_DRIVERS` strictly requires **`interest_label_col => '...'`**! Passing `is_test_col` to `AI.KEY_DRIVERS` fails live dry-run with `Named argument is_test_col not found`.
2. **`AI.KEY_DRIVERS` Mutual Exclusion (`top_k` vs. `min_apriori_support`):** Never pass both `top_k` and `min_apriori_support` in the same `AI.KEY_DRIVERS` call; choose one pruning control (or omit both for the default `0.1` support threshold) and keep `dimension_cols` at `<= 12` columns.
3. **`AI.CAUSAL_EFFECT` Timestamp Argument Lock:** Always pass **`intervention_timestamp => TIMESTAMP '...'`** matching the `TIMESTAMP` type of `timestamp_col`—never `intervention_start_time`, which fails live dry-run with `Named argument intervention_start_time not found`.
4. **Forgetting `enable_global_explain = TRUE`:** Calling `ML.GLOBAL_EXPLAIN` on a model trained without `enable_global_explain = TRUE` raises an immediate error and forces a full retrain.
5. **Sum-Ratio Formula Discipline:** For `CONTRIBUTION_ANALYSIS` ratio KPIs (such as default loss rate), write `contribution_metric = 'SUM(default_loss_usd)/SUM(loan_amount_usd)'` over two additive numeric columns rather than `AVG(...)`.

## 📂 Lesson Files & Execution Runbook

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook running `ML.EXPLAIN_PREDICT`, `ML.GLOBAL_EXPLAIN`, `AI.KEY_DRIVERS`, `CONTRIBUTION_ANALYSIS` (`sum_ratio`), and `AI.CAUSAL_EFFECT` with compact `dpi=100` attribution & counterfactual charts | Colab / Colab Enterprise / Workbench / BigQuery Studio / Local `uv` |
| [`demo.sql`](./demo.sql) | Standalone SQL covering all three attribution tiers with verified `interest_label_col` and `intervention_timestamp` signatures | Validated by `tools/bq_dry_run.py` (`demo_` prefix) |
| [`demo.py`](./demo.py) | Live-first Python runner (`--print-plan`, `--sql-dry-run`, guarded live execution with graceful GA fallback if Preview `AI.KEY_DRIVERS` / `AI.CAUSAL_EFFECT` triggers allowlist limits) | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python demo.py` |
| [`exercise.sql`](./exercise.sql) & [`exercise.py`](./exercise.py) | Guided challenge: build a `CONTRIBUTION_ANALYSIS` `sum_ratio` readmission-rate driver model on `healthcare_readmissions` and query `AI.KEY_DRIVERS` + `AI.CAUSAL_EFFECT` | `--print-plan` offline; live raises `NotImplementedError` |
| [`solution.sql`](./solution.sql) & [`solution.py`](./solution.py) | Reference solution (`solution_` prefix) verifying `ML.GET_INSIGHTS`, `AI.KEY_DRIVERS`, and `AI.CAUSAL_EFFECT` | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python solution.py` |

```bash
# Offline rendered SQL & signature verification ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.4_xai_key_drivers_contribution_and_causal_effect/demo.py --print-plan

# Free live BigQuery dry-run ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.4_xai_key_drivers_contribution_and_causal_effect/demo.py --sql-dry-run

# Live BigQuery execution (XAI + Contribution Analysis + Key Drivers + Causal Effect)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.4_xai_key_drivers_contribution_and_causal_effect/demo.py
```

## 📚 Official BigQuery Documentation References

| Documentation Guide / Reference | Focus Area |
| :--- | :--- |
| [Explainable AI (XAI) Overview](https://docs.cloud.google.com/bigquery/docs/xai-overview) | TreeSHAP, Integrated Gradients, and Sampled Shapley attributions |
| [`ML.EXPLAIN_PREDICT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-explain-predict) | Row-level feature attributions and `top_k_features` reason codes |
| [`ML.GLOBAL_EXPLAIN` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-global-explain) | Portfolio-level global feature attributions (`enable_global_explain = TRUE`) |
| [`AI.KEY_DRIVERS` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-key-drivers) | Zero-DDL segment driver discovery (`metric_col`, `dimension_cols`, `interest_label_col`) |
| [Contribution Analysis Overview](https://docs.cloud.google.com/bigquery/docs/contribution-analysis) | Multi-dimensional metric shift attribution across test vs. control sets |
| [Get Contribution Analysis Insights](https://docs.cloud.google.com/bigquery/docs/get-contribution-analysis-insights) | Querying `ML.GET_INSIGHTS` over summable metrics |
| [Get Contribution Analysis Insights (Sum-Ratio)](https://docs.cloud.google.com/bigquery/docs/get-contribution-analysis-insights-sum-ratio) | Attributing changes in ratio KPIs (`SUM(num)/SUM(den)`) |
| [`CREATE MODEL` for Contribution Analysis](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-contribution-analysis) | `CONTRIBUTION_ANALYSIS` DDL options (`contribution_metric`, `is_test_col`, Apriori support) |
| [`ML.GET_INSIGHTS` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-get-insights) | Retrieving ranked unexpected differences and contributor segments |
| [`AI.CAUSAL_EFFECT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-causal-effect) | `ARIMA_PLUS` counterfactual causal impact (`data_col`, `timestamp_col`, `intervention_timestamp`) |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
