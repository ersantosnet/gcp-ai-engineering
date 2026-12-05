# Lesson 04.3: Zero-Shot `TabFM 1.1` & Classical Supervised Benchmarks

> **Module:** [`04_bigquery_ml_and_foundation_models`](../README.md) | **Vertical:** FinTech Credit Underwriting & Healthcare Readmissions (`fintech_credit_applications`, `healthcare_readmissions`) | **Launch Stage:** `TabFM 1.1` (`AI.PREDICT` / `AI.EVALUATE`, Preview) benchmarked against GA `BOOSTED_TREE_CLASSIFIER` | **Billing Guardrail:** `maximum_bytes_billed >= 50 MiB` (`52,428,800` B)

**Navigation:** [← Lesson 04.2](../04.2_tree_ensembles_dnn_automl_and_hpt/README.md) · [Module 04 Overview](../README.md) · [Next: Lesson 04.4 →](../04.4_xai_key_drivers_contribution_and_causal_effect/README.md) · [Lecture 04](../../lectures/04_bigquery_ml_and_tabfm_foundation_models.md) · [ADR 04](../../architectures/04_bqml_transform_and_tabfm_adr.md)

## 💡 Why This Matters

In Lessons `04.1` and `04.2`, you built classical supervised baselines (`LOGISTIC_REG`, `BOOSTED_TREE_CLASSIFIER`, `RANDOM_FOREST_CLASSIFIER`, `DNN_CLASSIFIER`) using leakage-free `TRANSFORM(...)` pipelines and Vizier hyperparameter tuning. That discipline comes first because classical BQML models scale to billions of rows, carry GA SLAs, and export cleanly to Vertex AI online endpoints.

Yet during **cold-start feasibility studies** on compact tabular tables (`500` to `80,000` rows)—a new FinTech lending product, a regional hospital readmission pilot, or a newly acquired business unit—engineers often want an immediate predictive benchmark in **one SQL query** without running a `CREATE MODEL` job, tuning hyperparameters, or serializing prompts through legacy `ML.GENERATE_TEXT` / `ML.GENERATE_TABLE` row hacks. **`TabFM 1.1`** brings Google's tabular foundation model natively into BigQuery via `AI.PREDICT` and `AI.EVALUATE`, performing in-context tabular learning in a single forward pass—provided you respect its hard platform limits, pricing model, Preview Terms of Service, and GA fallback contract.

## 🎯 Learning Objectives

By completing Lesson `04.3`, you will be able to:

1. Invoke zero-shot **`TabFM 1.1`** directly in GoogleSQL using `AI.PREDICT` and `AI.EVALUATE` with exact schema parity between training context and prediction queries.
2. Control **`TabFM 1.1` task inference** via `label_col` data type (`STRING` or `BOOL` for classification vs. `INT64` / `FLOAT64` / `NUMERIC` for regression) and tune prediction stability versus token/compute cost using `n_ensembles` (`1` to `32`, default `4`).
3. Enforce every hard `TabFM 1.1` platform guardrail (`<= 128` feature columns, `<= 80,000` sampled training rows, `<= 10` target classes, `1..32` ensemble members) via `bq_ai_lab.sql_guard` and model token + compute spend via `bq_ai_lab.pricing.estimate_workload_cost`.
4. Run a head-to-head holdout benchmark comparing `TabFM 1.1` against GA `BOOSTED_TREE_CLASSIFIER` on identical splits, with an automatic GA fallback path if Preview allowlists or quotas trigger in regulated environments.

## 🧠 Intuition First

### In-Context Tabular Learning (`TabFM 1.1`) vs. Parametric / Tree Training

- **What it does:** Instead of optimizing model weights via gradient descent or tree-splitting (`CREATE MODEL`), `TabFM 1.1` attends across both columns and rows of the labeled training context $\mathcal{D}_{\text{train}} = \lbrace(\mathbf{x}_i, y_i)\rbrace_{i=1}^{N}$ and emits calibrated predictions for query rows $\mathbf{x}_{\text{test}}$ in one forward pass, averaged across $K$ permuted context passes (`n_ensembles`).
- **Why you care:** Zero training DDL, zero feature scaling boilerplate, and strong out-of-the-box accuracy on clean compact tables—making it ideal for day-one baselines before investing hours in feature engineering and HPT.
- **Knob to turn:** Set `n_ensembles` (`1..32`, default `4`) to trade variance reduction against linear token + compute cost, and cast binary integer flags (`0/1`) to `STRING` or `BOOL` whenever you want **classification** instead of continuous regression!
- **Operational Formula:**
  $$\hat{p}_{\text{TabFM}}(y \mid \mathbf{x}_{\text{test}}, \mathcal{D}_{\text{train}}) = \frac{1}{K} \sum_{k=1}^{K} p_{\theta}\left(y \mid \mathbf{x}_{\text{test}}, \pi_k(\mathcal{D}_{\text{train}})\right), \quad K \in [1, 32]$$
- **Python Intuition:**
  ```python
  import numpy as np

  # Variance of an average over K independent ensemble permutations drops as 1 / K
  ensemble_probs = np.array([0.74, 0.79, 0.71, 0.76])  # K = 4 default passes
  mean_prob, se_prob = ensemble_probs.mean(), ensemble_probs.std(ddof=1) / np.sqrt(len(ensemble_probs))
  ```

### Token + Compute Cost & Capacity Envelope Check

- **What it does:** Pre-validates table width $C$, sampled training rows $N_{\text{train}}$, target class cardinality $M$, and ensemble count $K$ before dispatching `AI.PREDICT` or `AI.EVALUATE`, because `TabFM 1.1` bills combined BigQuery compute plus tabular token processing scaled by $K$.
- **Why you care:** Passing `150` wide columns or `12` target classes fails at runtime, while passing `n_ensembles => 32` multiplies inference spend by `8x` over the default `4` for diminishing AUC gains.
- **Knob to turn:** Enforce `C <= 128`, `N_train <= 80_000`, `M <= 10`, and `1 <= K <= 32` upfront in `bq_ai_lab.sql_guard`, and route anything outside this envelope straight to GA `BOOSTED_TREE_CLASSIFIER`.
- **Operational Formula:**
  $$\text{Cost}_{\text{TabFM}} \propto K \cdot (N_{\text{train}} + N_{\text{pred}}) \cdot C$$
- **Python Intuition:**
  ```python
  cols, train_rows, classes, k = 8, 96, 2, 4
  in_envelope = (cols <= 128) and (train_rows <= 80_000) and (classes <= 10) and (1 <= k <= 32)
  assert in_envelope
  ```
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Probability & Information (`00/03`)](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [Generalization, CV & Model Selection (`02/05`)](../../../../learning/02-supervised-learning/05_generalization_cv_and_model_selection.ipynb) · [Supervised Learning for AI Engineers (`02/06`)](../../../../learning/02-supervised-learning/06_supervised_learning_for_ai_engineers.ipynb)

### Worked Example: Classical BQML vs. `TabFM 1.1` Decision Matrix

| Dimension | Zero-Shot `TabFM 1.1` (`AI.PREDICT` / `AI.EVALUATE`) | Classical GA `BOOSTED_TREE_CLASSIFIER` |
| :--- | :--- | :--- |
| **Launch Stage & Governance** | Preview (subject to Pre-GA Offerings Terms) | GA SLA, VPC-SC, CMEK, Vertex AI Registry |
| **Capacity Caps** | `<= 128` cols, `<= 80,000` training rows, `<= 10` classes, `n_ensembles 1..32` | Millions to billions of rows; arbitrary classes |
| **Task Inference Rule** | `STRING`/`BOOL` -> classification; `INT64`/`FLOAT64` -> regression | Explicit `BOOSTED_TREE_CLASSIFIER` vs. `_REGRESSOR` |
| **Pricing Model** | Combined tabular token + BigQuery compute pricing (scales with `n_ensembles`) | Standard BigQuery ML bytes scanned + slot compute |
| **Online Serving & Export** | Batch SQL inference only (no stored model artifact) | `EXPORT MODEL` (`/transform`) + Vertex AI online endpoints |
| **When to Promote** | Rapid cold-start baselines & compact tables (`<= 80k` rows) | Production credit underwriting, high-row scale, strict SLA |

## 🏗️ Architecture & Benchmark Routing Flow

```mermaid
flowchart TB
    Cohort["Split Cohort: TRAIN seq <= 96 and TEST seq > 96"]
    Gate{"Within TabFM 1.1 Envelope: <=128 cols, <=80k rows, <=10 classes?"}
    TabFM["Preview Path: AI.EVALUATE and AI.PREDICT with label_col STRING and n_ensembles 4"]
    Fallback{"Preview Quota or Allowlist Available?"}
    XGB["GA Benchmark and Fallback: BOOSTED_TREE_CLASSIFIER with TRANSFORM plus ML.EVALUATE"]
    Board["Head-to-Head Scorecard: ROC-AUC, F1, Precision, Recall, Cost Estimate"]

    Cohort --> Gate
    Gate -->|"Yes"| TabFM
    Gate -->|"No"| XGB
    TabFM --> Fallback
    Fallback -->|"Yes"| Board
    Fallback -->|"Preview Blocked"| XGB
    Cohort --> XGB --> Board
```

### Annotated Reference SQL: Zero-Shot `TabFM 1.1` Classification & Evaluation

```sql
WITH train_cohort AS (
  SELECT
    annual_income_usd, debt_to_income, credit_score, loan_amount_usd,
    delinquencies_2y, employment_years, loan_purpose, region,
    IF(default_flag = 1, 'default', 'repaid') AS default_label  -- STRING -> classification!
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  WHERE CAST(SUBSTR(application_id, 5) AS INT64) <= 96
),
eval_cohort AS (
  SELECT
    annual_income_usd, debt_to_income, credit_score, loan_amount_usd,
    delinquencies_2y, employment_years, loan_purpose, region,
    IF(default_flag = 1, 'default', 'repaid') AS default_label
  FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
  WHERE CAST(SUBSTR(application_id, 5) AS INT64) > 96
)
SELECT *
FROM AI.EVALUATE(
  (SELECT * FROM train_cohort),
  (SELECT * FROM eval_cohort),
  label_col => 'default_label',
  n_ensembles => 4
);
```

### Ensembling (`n_ensembles`) Variance vs. Cost Trade-Off

| `n_ensembles` Setting | Relative Token + Compute Cost | Latency Profile | Recommended Use Case |
| :---: | :---: | :--- | :--- |
| **`1`** | `0.25x` of default | Lowest latency | Rapid schema smoke tests and exploratory sanity checks |
| **`4` (Default)** | `1.0x` baseline | Balanced | Standard cold-start holdout benchmarks in FinTech and Healthcare |
| **`8`–`16`** | `2.0x`–`4.0x` | Moderate | Noisy compact clinical tables (`< 5,000` rows) where calibration variance matters |
| **`32` (Max)** | `8.0x` | Highest latency | Final offline zero-shot ceiling benchmark before deciding whether to train HPT XGBoost |

### Preview Pricing, Terms of Service & Promotion Criteria

1. **Combined Billing:** `TabFM 1.1` bills both BigQuery query compute and tabular foundation token processing proportional to rows, columns, and `n_ensembles`. Always preview spend with `bq_ai_lab.pricing.estimate_workload_cost(tabfm_rows=...)` before scaling beyond pilot cohorts.
2. **Pre-GA Governance:** `TabFM 1.1` is governed by Google Cloud Pre-GA Offerings Terms; regulated credit production workloads should pair `TabFM 1.1` discovery with a promoted GA `BOOSTED_TREE_CLASSIFIER` registered in Vertex AI Model Registry (Module `08.2`).
3. **Zero-DDL vs. Reusable Artifact:** Because `AI.PREDICT` does not persist a trained model object, repeat inference re-reads the training context each run. Once weekly scoring volume stabilizes, graduating to a persisted `BOOSTED_TREE_CLASSIFIER` cuts recurring compute cost and unlocks `ML.EXPLAIN_PREDICT` and `EXPORT MODEL`.

## 💥 Break-It & Production Guardrails

1. **Silent Regression Trap on `INT64` `0/1` Labels:** Passing `default_flag` (`INT64`) directly as `label_col` tells `TabFM 1.1` to run **regression**, not classification! Cast binary flags to `IF(default_flag = 1, 'default', 'repaid') AS default_label` (`STRING`) or `default_flag = 1 AS is_default` (`BOOL`) so `AI.PREDICT` outputs `predicted_default_label_probs` and `AI.EVALUATE` reports ROC-AUC and F1.
2. **Exceeding Hard Capacity Caps:** Passing `> 128` columns, `LIMIT > 80,000` training rows, `> 10` target classes, or `ensembling > 32` is blocked locally by `bq_ai_lab.sql_guard.validate_sql_guardrails()` before incurring query failures.
3. **Unmatched Prediction Schema:** Keep `pred_cohort` columns aligned with `train_cohort` feature columns (excluding `label_col`) in `AI.PREDICT`; include `label_col` in both queries for `AI.EVALUATE`.
4. **Preview Governance & GA Fallback:** Because `TabFM 1.1` is in Preview (covered by Google Cloud Pre-GA Terms and Preview allowlist/quota limits), production pipelines and our lesson runner always keep a verified GA `BOOSTED_TREE_CLASSIFIER` fallback ready so regulated batch workflows never stall.
5. **Legacy Prompt-Over-Rows Anti-Pattern:** Never format tabular rows into JSON strings and send them to legacy `ML.GENERATE_TEXT` or `ML.GENERATE_TABLE` for tabular prediction—use `TabFM 1.1` (`AI.PREDICT`) for compact zero-shot tables or `BOOSTED_TREE_CLASSIFIER` for large-scale production scoring.

## 📂 Lesson Files & Execution Runbook

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook benchmarking `TabFM 1.1` (`AI.EVALUATE`/`AI.PREDICT`) head-to-head against GA `BOOSTED_TREE_CLASSIFIER` on FinTech credit risk with automatic GA fallback and `dpi=100` AUC bar chart | Colab / Colab Enterprise / Workbench / BigQuery Studio / Local `uv` |
| [`demo.sql`](./demo.sql) | Complete SQL benchmarking `TabFM 1.1` (`STRING` label classification, `n_ensembles => 4`) alongside `demo_tabfm_bench_xgb` (`BOOSTED_TREE_CLASSIFIER`) | Validated by `tools/bq_dry_run.py` (`demo_` prefix) |
| [`demo.py`](./demo.py) | Live-first Python runner (`--print-plan`, `--sql-dry-run`, guarded live execution with automatic GA fallback if Preview quota/allowlist triggers) | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python demo.py` |
| [`exercise.sql`](./exercise.sql) & [`exercise.py`](./exercise.py) | Guided challenge: benchmark `TabFM 1.1` (`AI.EVALUATE` with `BOOL` label `is_readmitted`) vs. `BOOSTED_TREE_CLASSIFIER` on `healthcare_readmissions` and compare `n_ensembles` (`1` vs. `4`) | `--print-plan` offline; live raises `NotImplementedError` |
| [`solution.sql`](./solution.sql) & [`solution.py`](./solution.py) | Reference solution (`solution_` prefix) with Preview-safe GA fallback and deterministic metric comparison assertions | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python solution.py` |

```bash
# Offline rendered SQL, TabFM cap check & cost model ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.3_zero_shot_tabfm_and_supervised_benchmarks/demo.py --print-plan

# Free live BigQuery dry-run ($0)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.3_zero_shot_tabfm_and_supervised_benchmarks/demo.py --sql-dry-run

# Live head-to-head benchmark (with automatic GA BOOSTED_TREE fallback)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.3_zero_shot_tabfm_and_supervised_benchmarks/demo.py
```

## 📚 Official BigQuery Documentation References

| Documentation Guide / Reference | Focus Area |
| :--- | :--- |
| [`TabFM` Tabular Foundation Model Overview](https://docs.cloud.google.com/bigquery/docs/tabfm-model) | `TabFM 1.1` capabilities, hard capacity caps (`128`/`80k`/`10`/`1..32`), pricing, and Preview terms |
| [`AI.PREDICT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-predict) | Zero-shot tabular inference (`label_col`, `n_ensembles`, classification vs. regression typing) |
| [`AI.EVALUATE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-evaluate) | Zero-shot holdout evaluation metrics for `TabFM 1.1` |
| [Boosted Tree Classifier Tutorial](https://docs.cloud.google.com/bigquery/docs/boosted-tree-classifier-tutorial) | GA gradient-boosted tabular benchmark and fallback baseline |
| [`ML.EVALUATE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-evaluate) | Apples-to-apples evaluation metrics for classical supervised models |
| [ML Evaluation Metrics (`ML.*_METRICS`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-metrics) | Model-free scoring of `AI.PREDICT` outputs against ground truth |
| [`ML.GENERATE_TEXT` Legacy Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-text) | Historical remote-model text generation syntax replaced by `TabFM 1.1` for structured tabular prediction |
| [`ML.GENERATE_TABLE` Legacy Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-table) | Historical structured-table remote generation syntax compared against native tabular inference |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
