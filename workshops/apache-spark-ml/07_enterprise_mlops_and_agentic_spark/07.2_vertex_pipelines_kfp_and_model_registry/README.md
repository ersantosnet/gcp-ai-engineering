# Lesson 07.2 — Vertex AI Pipelines (`kfp`), `DataprocPySparkBatchOp` & Model Registry

[![Open in BigQuery Studio](https://img.shields.io/badge/Open_in-BigQuery_Studio-4285F4?logo=googlebigquery&logoColor=white)](https://console.cloud.google.com/bigquery)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/erisantos/gcp-ai-engineering/blob/main/workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.2_vertex_pipelines_kfp_and_model_registry/07.2_vertex_pipelines_kfp_and_model_registry.ipynb)
[![Open in Colab Enterprise](https://img.shields.io/badge/Open_in-Colab_Enterprise-4285F4?logo=googlecloud&logoColor=white)](https://console.cloud.google.com/vertex-ai/colab/notebooks)
[![Open in Vertex AI Workbench](https://img.shields.io/badge/Open_in-Vertex_AI_Workbench-4285F4?logo=googlecloud&logoColor=white)](https://console.cloud.google.com/vertex-ai/workbench/instances)
[![View on GitHub](https://img.shields.io/badge/View_on-GitHub-181717?logo=github&logoColor=white)](https://github.com/erisantos/gcp-ai-engineering/blob/main/workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.2_vertex_pipelines_kfp_and_model_registry/07.2_vertex_pipelines_kfp_and_model_registry.ipynb)

> **Module 07 References**: [Lecture Notes (`lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md`)](../../lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md) | [Reference Architecture (`architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md`)](../../architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md) | [Module 07 Index (`../README.md`)](../README.md)

## Learning Objectives

1. **Quantify Distribution Shift with Population Stability Index (PSI)**: Compute 10-bin feature and prediction PSI across training baselines and recent BigQuery/Iceberg serving windows to detect concept drift and covariate shift automatically.
2. **Author Kubeflow Pipelines (`kfp.dsl`) Retraining DAGs**: Construct a 4-stage Vertex AI Pipeline (`@dsl.pipeline`) that branches via `dsl.If` when $\text{PSI} \ge 0.25$ and submits an ephemeral Serverless for Apache Spark training batch via `DataprocPySparkBatchOp`.
3. **Enforce the Serverless Spark `batch_id` Contract**: Validate and sanitize every `DataprocPySparkBatchOp` `batch_id` against the Google Cloud Dataproc v1 naming regex (`^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$`) using `validate_batch_id` and `sanitize_batch_id`.
4. **Gate Challenger Promotion into Vertex AI Model Registry**: Evaluate the retrained Spark MLlib / TorchDistributor challenger against the production champion across Pareto criteria (ROC-AUC and RMSE) before calling `google.cloud.aiplatform.Model.upload`.

## Lesson Files

| File | Role | Execution Mode |
| :--- | :--- | :--- |
| [`07.2_vertex_pipelines_kfp_and_model_registry.ipynb`](07.2_vertex_pipelines_kfp_and_model_registry.ipynb) | Interactive 8-stage workshop notebook with pre-executed outputs | 5 runtimes (Colab, Colab Enterprise, Workbench, BigQuery Studio, Local) |
| [`demo.py`](demo.py) | Standalone end-to-end demonstration of PSI drift, `kfp` + `DataprocPySparkBatchOp`, and `aiplatform.Model.upload` | `python3 demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Starter stub for building the KFP retraining DAG and Pareto promotion gate (`NotImplementedError`) | `python3 exercise.py` (exits non-zero until completed) |
| [`solution.py`](solution.py) | Complete reference solution passing all PSI, `batch_id`, KFP DAG, and Model Registry assertions | `python3 solution.py --dry-run` |

## Architecture: Automated Drift-Triggered Spark Retraining & Model Registry Promotion

```mermaid
flowchart LR
    subgraph Drift["1. PSI Drift Gate"]
        Base["Training Baseline Histogram<br/>(BigLake Iceberg Gold)"]
        Live["Serving Window Histogram<br/>(BigQuery Feature Log)"]
        PSI["10-Bin PSI Calculator<br/>PSI = sum((P_i - Q_i) * ln(P_i / Q_i))"]
        Base --> PSI
        Live --> PSI
    end

    subgraph KFP["2. Vertex AI Pipeline (kfp v2)"]
        Cond{"dsl.If<br/>PSI >= 0.25"}
        Batch["DataprocPySparkBatchOp<br/>runtime_version = '3.0'<br/>batch_id = 'spark-ml-07-2-retrain-batch'"]
        Eval["Champion vs Challenger<br/>Pareto Gate (AUC & RMSE)"]
        PSI --> Cond
        Cond -->|"Drift Detected"| Batch
        Batch --> Eval
    end

    subgraph Registry["3. Vertex AI Model Registry"]
        Upload["aiplatform.Model.upload<br/>parent_model = champion_id<br/>is_default_version = True"]
        Eval -->|"AUC +0.005 & RMSE <= Champion"| Upload
    end
```

## Population Stability Index (PSI) Mathematics & Threshold Policy

Let $P = (P_1, \dots, P_B)$ represent the empirical decile probability mass function of a feature or predicted probability on the training baseline, and let $Q = (Q_1, \dots, Q_B)$ represent the probability mass function on the live production window across $B = 10$ fixed quantile bins (with Laplace smoothing $\epsilon = 10^{-6}$ to prevent division by zero):

$$\text{PSI}(P, Q) = \sum_{i=1}^{B} \left(P_i - Q_i\right) \cdot \ln\left(\frac{\max(P_i, \epsilon)}{\max(Q_i, \epsilon)}\right)$$

Because $(P_i - Q_i)$ and $\ln(P_i / Q_i)$ always share the same sign, every bin term is strictly non-negative ($\text{PSI} \ge 0$), and $\text{PSI}(P, Q) = \text{PSI}(Q, P)$ is a symmetric Jeffreys divergence:

| PSI Range | Drift Severity | Operational Pipeline Action |
| :--- | :--- | :--- |
| $\text{PSI} < 0.10$ | **Stable** | Keep existing Champion model active; log telemetry to BigQuery. |
| $0.10 \le \text{PSI} < 0.25$ | **Moderate Shift** | Emit warning alert; increase online monitoring sampling rate. |
| $\text{PSI} \ge 0.25$ | **Critical Drift** | Enter `dsl.If` retraining branch and submit `DataprocPySparkBatchOp`. |

## Serverless for Apache Spark `batch_id` Validation Contract

Google Cloud Managed Service for Apache Spark (`dataproc.googleapis.com/v1`) enforces a strict naming schema on every serverless batch identifier (`batch_id`):

- **Length**: 4 to 63 characters inclusive.
- **Character Set**: Lowercase ASCII letters (`a-z`), digits (`0-9`), and hyphens (`-`) only.
- **Boundary Characters**: Must start and end with a lowercase letter or digit (`^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$`).
- **No Underscores**: Passing an underscore in a candidate identifier raises an immediate `400 INVALID_ARGUMENT` from the Dataproc Batches REST API. Always validate via `spark_ml_lab.batches.validate_batch_id` or normalize arbitrary strings via `sanitize_batch_id`:

```python
from spark_ml_lab import sanitize_batch_id, validate_batch_id

# Valid hyphenated batch_id for DataprocPySparkBatchOp
batch_id = validate_batch_id("spark-ml-07-2-retrain-batch")

# Normalizing an arbitrary user string containing underscores or uppercase characters
bad_candidate_id = "bad_underscore_id"
repaired_id = sanitize_batch_id(bad_candidate_id)  # -> "bad-underscore-id"
```

## Champion-Challenger Pareto Promotion into Vertex AI Model Registry

A newly trained challenger model is never promoted solely because its training job succeeded. The KFP evaluation component enforces a multi-metric Pareto gate on the held-out temporal test split:

1. **Primary Discrimination Gain**: $\text{ROC-AUC}_{\text{challenger}} \ge \text{ROC-AUC}_{\text{champion}} + \Delta_{\min}$ (where $\Delta_{\min} = 0.005$).
2. **Calibration / Regression Non-Degradation**: $\text{RMSE}_{\text{challenger}} \le \text{RMSE}_{\text{champion}}$.
3. **Latency & Skew Invariant**: Online-offline feature parity skew $\le 10^{-6}$.

When all three gates pass, the pipeline registers the challenger as the new default version in **Vertex AI Model Registry** via `google.cloud.aiplatform.Model.upload`:

```python
from google.cloud import aiplatform

registered_model = aiplatform.Model.upload(
    display_name="nyc-taxi-high-tip-spark-classifier",
    artifact_uri="gs://my-project-id-spark-ml-bucket/models/spark-ml-07-2-retrain-batch/",
    serving_container_image_uri="us-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-5:latest",
    is_default_version=True,
    version_aliases=["champion", "spark-4-2-ml"],
    labels={"managed_by": "spark_ml_workshop", "lesson": "07-2"},
)
```

## Stage 5 Break-It Scenario: Invalid `batch_id` Rejection & Sanitization

In Stage 5 of `demo.py` and the interactive notebook, we intentionally pass `bad_candidate_id = "bad_underscore_id"` into `validate_batch_id(bad_candidate_id)`:

- **Observed Failure**: `validate_batch_id` raises a deterministic `ValueError` before the KFP pipeline is submitted, preventing a wasted pipeline run that would fail mid-DAG on the Dataproc API call.
- **Deterministic Remediation**: Passing `bad_candidate_id` through `sanitize_batch_id(bad_candidate_id)` converts underscores to hyphens (`"bad-underscore-id-<suffix>"`), which passes `validate_batch_id`.

## 8-Stage Interactive Notebook & CLI Walkthrough

| Stage | Notebook / Script Section | Core APIs Exercised | Verification Assertion |
| :---: | :--- | :--- | :--- |
| **1** | Step-0 Environment & KFP Preflight | `verify_gcp_preflight`, `kfp`, `DataprocPySparkBatchOp`, `aiplatform` | `SPARK_CONNECT_MODE_ENABLED=1` and KFP v2 DSL initialized |
| **2** | 10-Bin PSI Drift Gate | `compute_psi_score(BASELINE_DECILE_DIST, DRIFTED_SERVING_DIST)` | $\text{PSI} = 0.3727 \ge 0.25$ triggers automated retraining branch |
| **3** | KFP v2 `@dsl.pipeline` Compilation | `build_kfp_retraining_dag_spec`, `build_serverless_batch_spec`, `DataprocPySparkBatchOp` | Hyphenated `batch_id = "spark-ml-07-2-retrain-batch"` on runtime `"3.0"` |
| **4** | Champion-Challenger Pareto Gate & Registry Upload | `evaluate_champion_challenger_pareto`, `aiplatform.Model.upload` | $\Delta\text{AUC} = +0.0275 \ge +0.005$ and $\text{RMSE} = 0.3180 \le 0.3410 \implies$ `promote_challenger=True` |
| **5** | Break-It at Scale: Invalid `batch_id` Guard | `validate_batch_id(bad_candidate_id)`, `sanitize_batch_id(bad_candidate_id)` | Underscored candidate rejected with `ValueError` and repaired |
| **6** | Headless Diagnostic Visualization | `plot_metric_comparison` (`Agg` backend) | Champion vs. Challenger Pareto chart saved to `nb_07_2_champion_challenger.png` |
| **7** | Reference Solution Verification | `solution.main()` | All KFP v2, `batch_id`, and Model Registry assertions pass |
| **8** | Scoped Resource Ledger Teardown | `teardown_owner(OWNER_TAG)`, `list_resources` | `0` active orphan resources remaining in `.spark_ml_lab_state.json` |

## Enterprise KFP v2 & Serverless Spark Operational Governance

When deploying drift-triggered KFP v2 pipelines in production on Vertex AI Pipelines:

1. **Pre-Submission `batch_id` Validation**:
   - Because Vertex AI Pipelines executes preliminary feature extraction steps before reaching `DataprocPySparkBatchOp`, an invalid `batch_id` discovered mid-pipeline wastes both time and compute credits.
   - Always validate or sanitize the `batch_id` at pipeline compilation time using `validate_batch_id` and `sanitize_batch_id` so every identifier strictly satisfies `^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$`.
2. **Pinned Serverless Runtime & Private Google Access**:
   - Explicitly set `runtime_config_version="3.0"` on `DataprocPySparkBatchOp` so the ephemeral retraining batch executes on Apache Spark 4.2 with native BigLake Iceberg REST catalog properties.
   - Pass the regional Private Google Access subnetwork URI (`projects/{project}/regions/{region}/subnetworks/{subnet}`) and bounded TTL (`ttl="3600s"`) via `build_serverless_batch_spec`.
3. **Immutable Model Lineage & Aliasing in Vertex AI Model Registry**:
   - Attach deterministic `version_aliases` (`["champion", "spark-4-2-ml"]`) and governance `labels` (`{"managed_by": "spark_ml_workshop", "lesson": "07-2"}`) during `aiplatform.Model.upload`.
   - Preserve the previous champion version under the `"previous-champion"` alias so instant rollback is a single alias reassignment without re-uploading artifacts.

## Running the Lesson Locally

```bash
# 1. Run the complete demonstration in dry-run mode
workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.2_vertex_pipelines_kfp_and_model_registry/demo.py --dry-run

# 2. Run the reference solution
workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.2_vertex_pipelines_kfp_and_model_registry/solution.py --dry-run
```

## Official Documentation References

- [Google Cloud Vertex AI Pipelines — Kubeflow Pipelines (`kfp`) v2 Overview](https://cloud.google.com/vertex-ai/docs/pipelines/introduction)
- [Google Cloud Pipeline Components — `DataprocPySparkBatchOp` Reference](https://cloud.google.com/vertex-ai/docs/pipelines/dataproc-component)
- [Google Cloud Vertex AI Model Registry — `aiplatform.Model.upload` Guide](https://cloud.google.com/vertex-ai/docs/model-registry/import-model)
- [Managed Service for Apache Spark — Serverless Batches REST API (`batches.create`)](https://cloud.google.com/dataproc-serverless/docs/reference/rest/v1/projects.locations.batches/create)
