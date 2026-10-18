# 03.5 — Importing ONNX (Scikit-Learn / PyTorch) & TensorFlow Models + Vertex AI MLOps

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Importing ONNX (Scikit-Learn / PyTorch) & TensorFlow Models + Vertex AI MLOps** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Importing ONNX (Scikit-Learn / PyTorch) & TensorFlow Models + Vertex AI MLOps**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Importing ONNX (Scikit-Learn / PyTorch) & TensorFlow Models + Vertex AI MLOps**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

> **Module**: [`03-bigquery-ml-tabular-and-explainability`](../README.md)
> **Grounded Theme Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`

## 1. Executive Summary
Running custom Scikit-Learn pipelines, PyTorch neural networks (via ONNX), and TensorFlow vision models (ResNet/MobileNet) inside BigQuery slots, exporting BQML models to Cloud Storage, registering models in Vertex AI Model Registry (VERTEX_AI_MODEL_ID), and configuring continuous drift/skew monitoring.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    EXT["Scikit-Learn / PyTorch (ONNX)<br/>or TensorFlow SavedModel on GCS"] --> IMP["CREATE MODEL ... OPTIONS(<br/>model_type='ONNX' | 'TENSORFLOW',<br/>model_path='gs://bucket/model.onnx')"]
    IMP --> BQ["In-Warehouse Batch Inference<br/>ML.PREDICT(MODEL)"]
    BQ --> VTX["Vertex AI Model Registry<br/>OPTIONS(vertex_ai_model_id='...')<br/>+ Model Monitoring & Export"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Bringing Custom Python Models into BigQuery Slots (`ONNX` & `TENSORFLOW`)
When your team trains a custom Scikit-Learn `Pipeline` (via `skl2onnx`), a PyTorch model (`torch.onnx.export`), or a TensorFlow SavedModel (`ResNet` / `MobileNet`), you can execute it at petabyte scale inside BigQuery slots without managing prediction servers:
```sql
CREATE OR REPLACE MODEL `bq_ai_workshop.sklearn_churn_onnx`
OPTIONS (
  model_type = 'ONNX',
  model_path = 'gs://my-ml-bucket/models/sklearn_churn_pipeline.onnx'
);
```

### 2. Full Model Lifecycle & Vertex AI Model Registry Integration
- **Register in Vertex AI (`vertex_ai_model_id`)**: Adding `vertex_ai_model_id = 'bqml_high_margin_clf'` in `CREATE MODEL` or `ALTER MODEL` automatically syncs the BigQuery ML model into **Vertex AI Model Registry** for online real-time endpoint deployment (`Vertex AI Endpoints`) alongside batch SQL inference.
- **Export Models (`EXPORT MODEL`)**: Export any BQML model to Cloud Storage (`gs://...`) for edge deployment or containerization.
- **Model Governance REST APIs & Metadata**: Inspect, patch, list, and delete models via SQL DDL or the BigQuery Models REST API (`projects.datasets.models`).

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Importing ONNX (Scikit-Learn / PyTorch) & TensorFlow Models + Vertex AI MLOps`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Make predictions with Scikit-Learn models in ONNX format](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-sklearn-models-in-onnx-format) | `making-predictions-with-sklearn-models-in-onnx-format` |
| [Make predictions with PyTorch models in ONNX format](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-pytorch-models-in-onnx-format) | `making-predictions-with-pytorch-models-in-onnx-format` |
| [Make predictions with imported TensorFlow models](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-imported-tensorflow-models) | `making-predictions-with-imported-tensorflow-models` |
| [Image classification tutorial with ResNet](https://docs.cloud.google.com/bigquery/docs/inference-tutorial-resnet) | `inference-tutorial-resnet` |
| [Image classification tutorial with MobileNet](https://docs.cloud.google.com/bigquery/docs/inference-tutorial-mobilenet) | `inference-tutorial-mobilenet` |
| [Export BigQuery ML models to Cloud Storage](https://docs.cloud.google.com/bigquery/docs/exporting-models) | `exporting-models` |
| [Export model tutorial](https://docs.cloud.google.com/bigquery/docs/export-model-tutorial) | `export-model-tutorial` |
| [Manage BigQuery ML models in Vertex AI](https://docs.cloud.google.com/bigquery/docs/managing-models-vertex) | `managing-models-vertex` |
| [Manage models in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/managing-models) | `managing-models` |
| [Listing models in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/listing-models) | `listing-models` |
| [Getting model metadata](https://docs.cloud.google.com/bigquery/docs/getting-model-metadata) | `getting-model-metadata` |
| [Updating model metadata](https://docs.cloud.google.com/bigquery/docs/updating-model-metadata) | `updating-model-metadata` |
| [Deleting models in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/deleting-models) | `deleting-models` |
| [Model monitoring overview in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview) | `model-monitoring-overview` |
| [REST API Reference: models resource](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models) | `reference/rest/v2/models` |
| [REST API Reference: models.get](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/get) | `reference/rest/v2/models/get` |
| [REST API Reference: models.list](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/list) | `reference/rest/v2/models/list` |
| [REST API Reference: models.patch](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/patch) | `reference/rest/v2/models/patch` |
| [REST API Reference: models.delete](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/delete) | `reference/rest/v2/models/delete` |
| [BigQuery Docs — Load Transform Export Intro](https://docs.cloud.google.com/bigquery/docs/load-transform-export-intro) | Official BigQuery Documentation (`P1` Theme Grounded) |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
