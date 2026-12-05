# Lesson 06.3 — `bigframes.ml` Pipelines, `to_gbq()` Persistence & Model Lifecycle Governance

> **Module:** [`06_bigquery_dataframes_bigframes`](../README.md) · **Industry Vertical:** Telecom Subscriber Retention (`telecom_churn_events`)
> **Runtime Contract:** Google Cloud BigQuery (`US`), `bigframes==2.54.0`, `bigframes.ml` (`ColumnTransformer`, `Pipeline`, `XGBClassifier`, `LogisticRegression`, `KMeans`), `model.to_gbq()`, `bpd.read_gbq_model()`, SQL `ALTER MODEL` / `DROP MODEL`, BigQuery REST v2 `models`, `maximum_bytes_billed >= 50 MiB`
> **Companion Hubs:** [Lecture 06](../../lectures/06_bigquery_dataframes_bigframes_python.md) · [ADR 06](../../architectures/06_bigframes_partial_ordering_and_multimodal_adr.md) · [Cheatsheet 05](../../cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md)

## 💡 Why This Matters

Data scientists love `scikit-learn` pipelines (`ColumnTransformer` + `StandardScaler` + `OneHotEncoder` + `XGBClassifier`), yet deploying a locally pickled `.pkl` model forces platform teams to containerize inference microservices, replicate feature preprocessing in serving code, and fight training-serving skew.

**`bigframes.ml`** compiles standard `scikit-learn`-style pipelines directly into native BigQuery ML **`CREATE MODEL ... TRANSFORM(...)`** statements executed inside BigQuery slots. Once fitted, a single call to `pipe.to_gbq(...)` persists both the preprocessing statistics and the trained estimator inside BigQuery so any SQL analyst can score new subscribers via `ML.PREDICT`, any Python job can reload it via `bpd.read_gbq_model(...)`, and platform teams can govern metadata, labels, expiration, and retirement via `ALTER MODEL`, `DROP MODEL`, and the BigQuery REST v2 `models` API.

## 🎯 Learning Objectives

1. Build a leakage-free `bigframes.ml.pipeline.Pipeline` combining `ColumnTransformer` (`StandardScaler` + `OneHotEncoder`) with fast `LogisticRegression(max_iterations=5)` (and compare with `XGBClassifier` / unsupervised `KMeans`) over `telecom_churn_events`.
2. Persist fitted BigFrames models into BigQuery via `model.to_gbq(..., replace=True)` and verify cross-session round-trip scoring via `session.read_gbq_model(...)` / `bpd.read_gbq_model(...)` and SQL `ML.PREDICT`.
3. Govern persisted model lifecycle using SQL `ALTER MODEL` (descriptions, labels, expiration timestamps), `ML.TRAINING_INFO`, `DROP MODEL IF EXISTS`, and BigQuery REST v2 `models` (`bq_client.list_models(...)`).
4. Track every created model artifact in `bq_ai_lab.ledger` under distinct `demo_06_3_*` vs. `solution_06_3_*` namespaces for deterministic teardown.

## 🧠 Intuition First

### 1. Why `Pipeline` + `ColumnTransformer` Compiles Away Training-Serving Skew

- **What it does:** Fits numeric standardization statistics ($\mu_{\text{train}}, \sigma_{\text{train}}$) and categorical one-hot vocabularies strictly on the training split and embeds those frozen parameters inside the BigQuery ML `TRANSFORM(...)` graph when you call `pipe.fit(X_train, y_train)`.
- **Why you care:** Scaling a full table before splitting leaks test-set mean and variance into training, and recomputing z-scores separately at inference time shifts predictions whenever batch distributions drift. Because `bigframes.ml.pipeline.Pipeline` compiles directly into BQML `TRANSFORM(...)`, `pipe.predict(X_test)` and SQL `ML.PREDICT(MODEL ...)` replay the *exact* training-fold statistics automatically.
- **Knob to turn:** Always keep `StandardScaler` and `OneHotEncoder` inside a `ColumnTransformer` wrapped in `Pipeline`—never call `.fit_transform()` on the full DataFrame before splitting.

$$z_{\text{serve}} = \frac{x_{\text{serve}} - \mu_{\text{train}}}{\sigma_{\text{train}}}$$

```python
import numpy as np

train_charges = np.array([50.0, 80.0, 110.0, 140.0])
mu_train, sigma_train = train_charges.mean(), train_charges.std()
# Serve-time scaling reuses training statistics (mu=95.0, sigma=33.54)
new_subscriber_z = float((125.0 - mu_train) / sigma_train)  # +0.894
```

### 2. Cross-Engine Model Interoperability (`to_gbq` -> SQL `ML.PREDICT` -> REST v2)

- **What it does:** Turns an ephemeral session-scoped BigFrames model into a durable, IAM-governed BigQuery dataset resource addressable from Python (`bpd.read_gbq_model`), GoogleSQL (`ML.PREDICT` / `ALTER MODEL`), and REST v2 (`projects/{project}/datasets/{dataset}/models/{model}`).
- **Why you care:** Python ML teams can iterate in notebooks while downstream SQL ETL jobs, Looker dashboards, and Vertex AI Registry pipelines consume the exact same model artifact without copying weights or maintaining custom Flask containers.
- **Knob to turn:** Always attach owner/stage labels and an expiration policy via `ALTER MODEL ... SET OPTIONS(labels = [...], expiration_timestamp = ...)` immediately after `to_gbq()`.

```python
model_fqn = "my-project-id.bq_ai_workshop.demo_06_3_telecom_churn_xgb"
rest_v2_path = (
    "https://bigquery.googleapis.com/bigquery/v2/projects/my-project-id/"
    "datasets/bq_ai_workshop/models/demo_06_3_telecom_churn_xgb"
)
```

### Worked Example: Deterministic 80/20 Split on `telecom_churn_events`

`telecom_churn_events` stores `100` subscribers (`SUB-00001` through `SUB-00100`) balanced evenly across all four `plan_tier` and `primary_tower_id` values:

| Split | Filter Predicate | Row Count | Purpose |
| :--- | :--- | :---: | :--- |
| **Train** | `subscriber_id <= 'SUB-00080'` | `80` | Fit `ColumnTransformer` + `LogisticRegression(max_iterations=5)` (`pipe.fit`) |
| **Test** | `subscriber_id > 'SUB-00080'` | `20` | Evaluate (`pipe.score(...).to_pandas()`) and verify round-trip `read_gbq_model().predict()` |

- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Supervised Learning Overview](../../../../learning/02-supervised-learning/README.md) · [Unsupervised Learning Overview](../../../../learning/03-unsupervised-learning/README.md)

## 🏗️ Architecture & Execution Flow

```mermaid
flowchart LR
    subgraph PyML["1. bigframes.ml Python Pipeline"]
        CT["ColumnTransformer - StandardScaler + OneHotEncoder"]
        EST["XGBClassifier or LogisticRegression + KMeans"]
        PIPE["Pipeline.fit on Train Split"]
    end

    subgraph BQML["2. Compiled BigQuery ML Artifact"]
        TR["CREATE MODEL ... TRANSFORM(...) in BigQuery Slots"]
        SAVE["pipe.to_gbq - Persisted Model in bq_ai_workshop"]
    end

    subgraph Gov["3. Lifecycle and Cross-Engine Consumption"]
        RL["bpd.read_gbq_model and SQL ML.PREDICT"]
        ALT["ALTER MODEL - Labels, Description, Expiration"]
        REST["ML.TRAINING_INFO and REST v2 list_models API"]
        DROP["DROP MODEL IF EXISTS - Clean Retirement"]
    end

    CT --> PIPE
    EST --> PIPE
    PIPE --> TR
    TR --> SAVE
    SAVE --> RL
    SAVE --> ALT
    ALT --> REST
    REST --> DROP
```

### Model Governance Checklist (`ALTER MODEL`, `DROP MODEL`, REST v2 `models`) & Annotated Code

1. **Tagging & Ownership (`ALTER MODEL`):** Attach `labels = [('vertical', 'telecom'), ('stage', 'workshop')]` and a human-readable `description` right after `to_gbq()` so FinOps and compliance scanners identify model owners automatically.
2. **Audit Metadata (`bq_client.list_models(...)` / REST v2 `models` & `ML.TRAINING_INFO`):** Call `bq_client.list_models(f"{project}.{dataset}")` (BigQuery REST v2 `models.list`) for dataset-wide model inventory and `ML.TRAINING_INFO(MODEL ...)` for per-iteration training loss and duration.
3. **Clean Retirement (`DROP MODEL IF EXISTS` & `bq_ai_lab.ledger`):** Record every persisted `demo_06_3_*` and `solution_06_3_*` model in `.bq_ai_lab_state.json` and retire superseded artifacts cleanly via `DROP MODEL IF EXISTS` or `infra/teardown_bigquery_ai.py`.

```python
from bigframes.ml.compose import ColumnTransformer
from bigframes.ml.linear_model import LogisticRegression
from bigframes.ml.pipeline import Pipeline
from bigframes.ml.preprocessing import OneHotEncoder, StandardScaler

num_cols = ["tenure_months", "dropped_call_rate", "support_tickets_90d", "monthly_charges_usd"]
cat_cols = ["plan_tier", "primary_tower_id"]

pipe = Pipeline(
    [
        (
            "prep",
            ColumnTransformer([("num", StandardScaler(), num_cols), ("cat", OneHotEncoder(), cat_cols)]),
        ),
        ("clf", LogisticRegression(class_weight="balanced", max_iterations=5)),
    ]
)
pipe.fit(train_df[num_cols + cat_cols], train_df[["churned"]])
metrics_pdf = pipe.score(test_df[num_cols + cat_cols], test_df[["churned"]]).to_pandas()
pipe.to_gbq("my-project-id.bq_ai_workshop.demo_06_3_telecom_churn_bf", replace=True)
reloaded = session.read_gbq_model("my-project-id.bq_ai_workshop.demo_06_3_telecom_churn_bf")
```

## ✅ Self-Check Review & Worked Answers

1. **Why can a pure SQL analyst score a `bigframes.ml.pipeline.Pipeline` saved with `to_gbq()`?** Because BigFrames compiles `ColumnTransformer` + estimator into a native BigQuery ML model with embedded `TRANSFORM(...)` preprocessing, so SQL `ML.PREDICT` applies identical scaling and encoding automatically.
2. **What happens if you omit `to_gbq()` before calling `session.close()`?** The session-scoped temporary BigQuery ML model is deleted when the session closes; calling `to_gbq()` persists it durably inside your dataset.
3. **Which SQL statements govern model labels and clean retirement?** Use `ALTER MODEL ... SET OPTIONS(description=..., labels=...)` for governance metadata and `DROP MODEL IF EXISTS` for idempotent cleanup.

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Failure Mechanism | Production Remediation |
| :--- | :--- | :--- |
| **Fitting `StandardScaler` Outside `Pipeline`** | Leaks test-set distribution into training and breaks SQL `ML.PREDICT` parity because preprocessing is not baked into `TRANSFORM(...)`. | Always wrap preprocessors inside `ColumnTransformer` + `bigframes.ml.pipeline.Pipeline`. |
| **Forgetting `to_gbq()` Before Closing Session** | Temporary anonymous BQML model disappears when `session.close()` terminates the BigFrames session. | Persist production candidates with `pipe.to_gbq(model_id, replace=True)` and record them in `bq_ai_lab.ledger`. |
| **Unlabeled Models Accumulating Across Datasets** | Orphaned models complicate governance audits and storage hygiene. | Apply `ALTER MODEL ... SET OPTIONS(description=..., labels=...)` immediately and drop retired versions via `DROP MODEL IF EXISTS`. |
| **Target Column Leakage Inside `X` Feature Matrix** | Including `churned` or `subscriber_id` inside `feature_cols` causes `1.00` training accuracy and broken serving. | Keep `feature_cols` strictly limited to predictive inputs (`tenure_months`, `dropped_call_rate`, `support_tickets_90d`, `monthly_charges_usd`, `plan_tier`, `primary_tower_id`). |

## 📂 Lesson Files & Execution Runbook

| File | Purpose | Command |
| :--- | :--- | :--- |
| `demo.sql` | Native BQML `TRANSFORM(...)` equivalent, `ML.PREDICT`, `ALTER MODEL`, `ML.TRAINING_INFO`, `INFORMATION_SCHEMA.TABLES`, and `DROP MODEL` lifecycle SQL | Dry-run via `tools/bq_dry_run.py` |
| `demo.py` | Live-first `bigframes.ml` CLI (`--print-plan`, `--sql-dry-run`, live `Pipeline` + `LogisticRegression` + `to_gbq()` + `read_gbq_model()` + `ALTER MODEL` + REST v2 `list_models`) | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../demo.py --print-plan` |
| `demo.ipynb` | 5-badge interactive notebook with end-to-end `Pipeline` training, round-trip persistence check, `ALTER MODEL` audit, and `dpi=100` probability chart | Open in Jupyter / Colab / BigQuery Studio |
| `exercise.sql` & `exercise.py` | Guided challenge: build a `LogisticRegression` `bigframes.ml` pipeline, persist `solution_06_3_telecom_churn_logreg`, reload, and label with `ALTER MODEL` | Implement TODOs, test `--print-plan` |
| `solution.sql` & `solution.py` | Complete reference solution with `to_gbq()` -> `read_gbq_model()` parity assertions and ledger registration | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../solution.py --print-plan` |

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| BigFrames ML & AI Guide | [Machine Learning and AI with BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai) |
| BigFrames Python API Reference | [BigQuery DataFrames API Reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes) |
| `ALTER MODEL` DDL Reference | [The `ALTER MODEL` Statement](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-alter-model) |
| `DROP MODEL` DDL Reference | [The `DROP MODEL` Statement](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-drop-model) |
| BigQuery REST v2 `models` API | [REST Resource: `models`](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models) |
