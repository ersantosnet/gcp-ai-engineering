# Lesson 08.2 — Vertex AI Model Registry, Promotion Aliases & Portable `EXPORT MODEL`

**Module:** [Module 08 — MLOps, Governance, Monitoring & Safety Gates](../README.md)
**Industry Vertical:** Regulated Banking & Credit Risk Serving (`bq_ai_workshop.fintech_credit_applications`, BigQuery ML + Vertex AI Model Registry)
**Runtime Contract:** Google Cloud BigQuery (`US`), `MODEL_REGISTRY = 'VERTEX_AI'`, `VERTEX_AI_MODEL_VERSION_ALIASES`, `EXPORT MODEL` (`/transform` SavedModel), BigQuery ML REST v2 `models` API, Vertex AI Endpoints (`ScaleToZeroSpec`, `DeploymentResourcePool`), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 08](../../lectures/08_mlops_feature_serving_monitoring_and_safety_gates.md) · [ADR 08](../../architectures/08_mlops_dlp_before_model_armor_adr.md) · [Agent Platform MLOps Workshop](../../../agent-platform-mlops/README.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Training an accurate credit-scoring model inside BigQuery ML is only half the production lifecycle. Regulated banking platforms must govern model versions centrally, promote challengers to champions without changing downstream caller URLs, audit metadata via REST and SQL, and serve predictions across both nightly batch portfolios and millisecond online loan-origination APIs. Three failure modes break naive deployments:

1. **Fragmented Model Inventory:** Leaving models scattered across ad-hoc BigQuery datasets prevents risk committees from tracking lineage, approval labels, and version history alongside custom Vertex AI models. Registering models directly via `MODEL_REGISTRY = 'VERTEX_AI'` unifies BigQuery ML inside **Vertex AI Model Registry**.
2. **Broken Online Preprocessing Parity:** Exporting a BigQuery ML model whose scaling or encoding lived in external SQL views produces a SavedModel without a `/transform` preprocessing graph, causing online Vertex AI Endpoint predictions to diverge silently from batch `ML.PREDICT`.
3. **Idle GPU/CPU Online Endpoint Waste:** Deploying every sporadic credit-underwriting model on a dedicated always-on machine pool drains cloud budgets. Pairing `EXPORT MODEL` with **Vertex AI `ScaleToZeroSpec`** or a shared **`DeploymentResourcePool`** aligns online serving cost to actual banking request volume.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Register BigQuery ML models directly into **Vertex AI Model Registry** (`MODEL_REGISTRY = 'VERTEX_AI'`, `VERTEX_AI_MODEL_ID`, `VERTEX_AI_MODEL_VERSION_ALIASES`) while embedding preprocessing inside `TRANSFORM(...)`.
2. Manage model metadata, labels, expiration policies, and cleanup through `ALTER MODEL`, `DROP MODEL`, `ML.TRAINING_INFO`, and the BigQuery REST v2 `models` API (`bigquery.Client.list_models()`, `get`, `patch`, `delete` — noting BigQuery has no `INFORMATION_SCHEMA.MODELS` view).
3. Export portable SavedModel artifacts—including the `/transform` preprocessing directory—to Cloud Storage via `EXPORT MODEL`.
4. Choose quantitatively between BigQuery batch `ML.PREDICT` and online Vertex AI Endpoints (`ScaleToZeroSpec` vs. shared `DeploymentResourcePool`) based on request QPS and p99 latency SLAs.

## 🧠 Intuition First

### Batch `ML.PREDICT` vs. Online Endpoint Serving Economics

- **What it does:** Compares BigQuery batch scoring (`ML.PREDICT` billed purely on scanned bytes and slot execution) against dedicated Vertex AI online endpoints (billed per replica-hour unless scaled to zero via `ScaleToZeroSpec` or consolidated onto a shared `DeploymentResourcePool`).
- **Why you care:** A nightly portfolio rescore of `500,000` credit accounts runs in seconds inside BigQuery `ML.PREDICT` for pennies, whereas keeping two `n1-standard-4` online replicas warm `24/7` for low-traffic burst APIs costs hundreds of dollars per month even when idle. Conversely, interactive card checkout requires `< 50 ms` latency that batch SQL jobs cannot meet.
- **Knob to turn:** Route asynchronous bulk scoring (`> 1s` SLA) to BigQuery `ML.PREDICT`, route spiky interactive APIs to Vertex AI Endpoints with `ScaleToZeroSpec` (`min_replica_count = 0`), and pack multiple steady low-QPS banking models onto one `DeploymentResourcePool`.
- **Formula:**

$$C_{\text{online}} = R_{\text{min}} \cdot H_{\text{active}} \cdot r_{\text{node}}, \qquad C_{\text{batch}} = \frac{B_{\text{billed}}}{2^{40}} \cdot r_{\text{TiB}}$$

- **Python intuition:**

```python
# Compare 730 hrs/mo always-on replica ($0.20/hr) vs. ScaleToZero (60 active hrs/mo) vs. BQ batch
always_on_usd = 2 * 730 * 0.20            # 292.00 USD/month (2 replicas 24/7)
scale_to_zero_usd = 1 * 60 * 0.20         #  12.00 USD/month (spiky daytime approvals)
batch_scan_usd = (10.0 / 1024.0) * 6.25   #   0.06 USD/run   (10 GiB portfolio rescore)
```

- **Worked example:** A regional credit union scores `50,000` existing accounts every night (`ML.PREDICT`, `< USD 0.01/night`) and serves `200` real-time mobile loan pre-approvals per day (`EXPORT MODEL` -> Vertex AI Endpoint with `ScaleToZeroSpec` or shared `DeploymentResourcePool`, cutting idle replica costs by over `90%`). Because all preprocessing lives inside `TRANSFORM(...)`, both surfaces receive identical feature transformations via `/transform`.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Inference Optimization & Serving](../../../../learning/17-inference-optimization-and-serving/README.md) · [Agent Platform MLOps Workshop](../../../agent-platform-mlops/README.md)

## Architecture & Model Promotion Lifecycle

```mermaid
flowchart LR
    subgraph Train["1. BigQuery ML Training"]
        T1["CREATE MODEL with TRANSFORM - Embedded Scalers"]
        REG["MODEL_REGISTRY=VERTEX_AI and challenger Alias"]
    end

    subgraph Govern["2. Registry and Metadata Governance"]
        VMR["Vertex AI Model Registry - Version Lineage"]
        ALT["ALTER MODEL Metadata and REST v2 models API"]
        PROMO["Alias Swap - challenger to champion"]
    end

    subgraph Serve["3. Dual Serving Surfaces"]
        BATCH["Nightly Batch - BigQuery ML.PREDICT"]
        EXP["EXPORT MODEL to GCS - Weights plus /transform"]
        EP["Vertex AI Endpoint - ScaleToZeroSpec or DeploymentResourcePool"]
    end

    T1 --> REG
    REG --> VMR
    T1 --> ALT
    VMR --> PROMO
    PROMO --> BATCH
    PROMO --> EXP
    EXP --> EP
```

### Registry Alias Promotion & BigQuery REST v2 Governance

| Lifecycle Action | BigQuery SQL / SDK Surface | Operational Guarantee |
| :--- | :--- | :--- |
| **Register Challenger** | `CREATE OR REPLACE MODEL ... OPTIONS (model_registry = 'VERTEX_AI', vertex_ai_model_id = '...', vertex_ai_model_version_aliases = ['challenger'])` | Automatically publishes versioned metadata into Vertex AI Model Registry (`us-central1` for `US` datasets). |
| **Promote to Champion** | `aiplatform.ModelRegistry(model=...).add_version_aliases(['champion'], version=...)` | Moves `'champion'` atomically to the validated version without changing downstream serving endpoints. |
| **Update & Audit Metadata** | `ALTER MODEL ... SET OPTIONS (description = '...', labels = [...])` + REST v2 `models.get` / `models.list` / `models.patch` | Enforces governance labels (`vertical`, `stage`, `owner`) and expiration policies across datasets. |
| **Portable Artifact Export** | `EXPORT MODEL \`...\` OPTIONS (uri = 'gs://${GCS_BUCKET}/exported_models/...')` | Exports TensorFlow SavedModel / XGBoost booster plus `/transform` preprocessing graph for Vertex AI Endpoints or Cloud Run. |
| **Safe Retirement** | `DROP MODEL IF EXISTS ...` + REST v2 `models.delete` | Removes retired challengers cleanly while preserving active ledger hygiene (`bq_ai_lab.teardown`). |

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Missing `/transform` on Export** | Computing scalers outside `CREATE MODEL ... TRANSFORM(...)` before running `EXPORT MODEL` | Online Vertex AI Endpoints receive raw inputs instead of scaled features. Always place all preprocessing inside `TRANSFORM(...)` so `EXPORT MODEL` ships the `/transform` SavedModel alongside weights. |
| **Passing Vertex Aliases to `ALTER MODEL`** | Writing `ALTER MODEL m SET OPTIONS (vertex_ai_model_version_aliases = ['champion'])` | BigQuery `ALTER MODEL` updates descriptions, labels, and expirations—not Vertex aliases. Promote aliases via `aiplatform.ModelRegistry.add_version_aliases()` or a new versioned `CREATE MODEL`. |
| **Unscoped `EXPORT MODEL` Overwrite** | Exporting challenger weights over the same GCS URI used by a live Vertex endpoint | Version every export prefix (`.../v1/`, `.../v2/`) and track ephemeral workshop prefixes in `bq_ai_lab.ledger` (`gcs_prefix`) for automatic teardown. |
| **Always-On Idle Online Endpoints** | Deploying every low-QPS model on dedicated `min_replica_count = 2` VMs | Use `ScaleToZeroSpec` for bursty workloads or consolidate multiple models onto a shared `DeploymentResourcePool`. |
| **Deleting Champion Without Rollback Alias** | Calling `DROP MODEL` before moving `'champion'` to a verified fallback version | Maintain both `'champion'` and `'rollback'` aliases in Vertex AI Model Registry prior to deprecating old versions. |

### Champion-Challenger Rollout, Serving FinOps & Verification Checklist

Operating a governed credit-scoring lifecycle across BigQuery ML and Vertex AI Model Registry hinges on three disciplined release controls:

1. **Zero-Downtime Alias Promotion (`challenger` to `champion`):** Register every freshly trained BigQuery ML candidate with `vertex_ai_model_version_aliases = ['challenger']`, validate ROC-AUC and calibration metrics via `ML.EVALUATE`, and promote `'champion'` atomically through `aiplatform.ModelRegistry.add_version_aliases()` while keeping a `'rollback'` alias pinned to the previous stable version.
2. **Batch vs. Online Serving Cost Crossover:** Keep nightly portfolio re-scoring, regulatory stress testing, and marketing eligibility runs inside BigQuery using `ML.PREDICT` (pay-per-byte slots, zero idle VM cost). Export with `EXPORT MODEL` to Cloud Storage and deploy to Vertex AI Endpoints (`ScaleToZeroSpec` or a shared `DeploymentResourcePool`) only when interactive applications require synchronous sub-100 ms responses.
3. **Artifact & `/transform` Integrity Verification:** After `EXPORT MODEL`, verify that both the SavedModel weights (`saved_model.pb`, `variables/`) and the embedded `/transform` preprocessing directory exist under the versioned GCS URI before binding a Vertex AI Endpoint—guaranteeing identical feature scaling between warehouse training and online serving.

Before moving to Lesson `08.3`, verify these five checkpoints:

- [ ] `demo.py --print-plan` prints the `MODEL_REGISTRY = 'VERTEX_AI'`, `TRANSFORM(...)`, `ALTER MODEL`, and `EXPORT MODEL` SQL offline.
- [ ] `demo.py --sql-dry-run` validates the model training and evaluation queries for `USD 0.00`.
- [ ] Live `demo.py` trains and registers the credit model, updates governance labels via `ALTER MODEL` and REST v2 `client.update_model()`, and exports artifacts to GCS.
- [ ] The Break-It check confirms that `ALTER MODEL` rejects `vertex_ai_model_version_aliases` (`BadRequest`), proving alias promotion belongs in Vertex AI Model Registry or versioned `CREATE MODEL`.
- [ ] `solution.py` verifies `ML.EVALUATE` metrics, REST v2 metadata persistence, and exported GCS SavedModel objects cleanly.

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook training a credit-scoring model with `TRANSFORM(...)` + `MODEL_REGISTRY = 'VERTEX_AI'`, auditing REST v2 metadata (`client.get_model`, `client.update_model`), running `ML.EVALUATE` + `ML.PREDICT`, executing `EXPORT MODEL` to GCS, and rendering a `dpi=100` serving-cost chart |
| [`demo.sql`](./demo.sql) | End-to-end GoogleSQL script (`demo_` prefixed credit model with `TRANSFORM`, `MODEL_REGISTRY = 'VERTEX_AI'`, `ALTER MODEL`, `ML.TRAINING_INFO`, `ML.EVALUATE`, `ML.PREDICT`, and `EXPORT MODEL`) |
| [`demo.py`](./demo.py) | Live-first Python runner supporting `--print-plan`, `--sql-dry-run`, live model registration/export, REST v2 metadata inspection, and `bq_ai_lab.ledger` tracking |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge to train `solution_banking_credit_v1` with `TRANSFORM(...)`, register in Vertex AI with alias `'challenger'`, label via `ALTER MODEL`, and export to GCS |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the registry model DDL, export, and REST v2 metadata patch TODOs are implemented |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_` prefixed models and GCS export prefixes so concurrent runs never collide with `demo_`) |
| [`solution.py`](./solution.py) | Complete Python reference solution verifying `ML.EVALUATE` metrics, REST v2 metadata update (`models/patch`), and exported GCS SavedModel artifacts |

```bash
# 1. Inspect rendered registry, ALTER MODEL, and EXPORT MODEL SQL offline
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.2_vertex_model_registry_aliases_and_export/demo.py \
  --print-plan

# 2. Estimate training bytes scanned for USD 0.00 via live BigQuery dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.2_vertex_model_registry_aliases_and_export/demo.py \
  --sql-dry-run

# 3. Train, register, update metadata, evaluate, and export live to GCS
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.2_vertex_model_registry_aliases_and_export/demo.py
```

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Managing BQML Models | [Managing Models in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/managing-models) |
| Vertex AI Model Registry Integration | [Manage BigQuery ML Models in Vertex AI Model Registry](https://docs.cloud.google.com/bigquery/docs/managing-models-vertex) |
| Listing Models | [Listing BigQuery ML Models](https://docs.cloud.google.com/bigquery/docs/listing-models) |
| Getting Model Metadata | [Getting BigQuery ML Model Metadata](https://docs.cloud.google.com/bigquery/docs/getting-model-metadata) |
| Updating Model Metadata | [Updating BigQuery ML Model Metadata](https://docs.cloud.google.com/bigquery/docs/updating-model-metadata) |
| Deleting Models | [Deleting BigQuery ML Models](https://docs.cloud.google.com/bigquery/docs/deleting-models) |
| Exporting Models Overview | [Exporting BigQuery ML Models for Online Serving](https://docs.cloud.google.com/bigquery/docs/exporting-models) |
| Export Model Tutorial | [Export a BigQuery ML Model to Vertex AI Tutorial](https://docs.cloud.google.com/bigquery/docs/export-model-tutorial) |
| `ALTER MODEL` Syntax | [`ALTER MODEL` Statement Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-alter-model) |
| `DROP MODEL` Syntax | [`DROP MODEL` Statement Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-drop-model) |
| `EXPORT MODEL` Syntax | [`EXPORT MODEL` Statement Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-export-model) |
| REST API v2 `models` | [BigQuery REST API v2 `models` Resource](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models) |
| REST API v2 `models.get` | [BigQuery REST API v2 `models.get`](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/get) |
| REST API v2 `models.list` | [BigQuery REST API v2 `models.list`](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/list) |
| REST API v2 `models.patch` | [BigQuery REST API v2 `models.patch`](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/patch) |
| REST API v2 `models.delete` | [BigQuery REST API v2 `models.delete`](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/delete) |
