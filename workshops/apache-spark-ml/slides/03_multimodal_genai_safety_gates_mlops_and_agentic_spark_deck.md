---
marp: true
theme: default
paginate: true
---

# Deck 03 — Multimodal GenAI, Safety Gates, MLOps & Agentic Spark

**Cloud-Native Apache Spark 4.x & Open Lakehouse AI Engineering (`Modules 06–07`)**

- **Semi-Structured & Multimodal Lakehouse:** Spark 4.0 `VARIANT` (`parse_json`, `variant_get`), NLP Tokenization, and `gemini-embedding-2`
- **Mandatory Enterprise Dual Safety Gate:** Cloud Sensitive Data Protection (DLP) De-Identification **BEFORE** Regional Model Armor
- **Cross-Engine AI & MLOps:** Vertex AI `gemini-3.8-flash`, BigQuery `AI.GENERATE_TABLE`, Vertex AI Feature Store & KFP v2 Pipelines
- **Agentic Lakehouse Control Plane:** Public Managed Spark MCP (`https://dataproc.googleapis.com/mcp`) + Google ADK 2.x Multi-Agent
- **Companion References:** [Instructor Guide](../INSTRUCTOR_GUIDE.md) • [Architecture 06](../architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md) • [Architecture 07](../architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md)

---

## Slide 2 — Spark 4.0 Binary `VARIANT` & Distributed NLP Prep (`06.1`)

```python
from pyspark.sql import functions as F

variant_df = raw_events_df.withColumn("payload_var", F.parse_json(F.col("raw_json_str"))).select(
    F.col("trip_id"),
    F.variant_get(F.col("payload_var"), "$.driver_note", "string").alias("driver_note"),
    F.variant_get(F.col("payload_var"), "$.surge_multiplier", "double").alias("surge_multiplier"),
)
```

- **Why Binary `VARIANT`?**
  - Replaces fragile regex/string JSON parsing with a self-describing binary tree inside Tungsten `UnsafeRow`, enabling sub-column extraction without schema failure on drifting fields.
- **Distributed NLP Pipeline (`pyspark.ml.feature`):**
  - `RegexTokenizer` $\rightarrow$ `StopWordsRemover` $\rightarrow$ `NGram(n=2)` $\rightarrow$ `CountVectorizer` / `HashingTF` $\rightarrow$ `IDF` / `Word2Vec`.

---

## Slide 3 — Multimodal Embeddings (`gemini-embedding-2`) & Hybrid RAG (`06.2`)

$$\text{sim}_{\cos}(\mathbf{u}, \mathbf{v}) = \frac{\mathbf{u} \cdot \mathbf{v}}{\Vert\mathbf{u}\Vert_2 \Vert\mathbf{v}\Vert_2}, \qquad \text{RRF}(d) = \sum_{m \in \lbrace\text{dense}, \text{lexical}\rbrace} \frac{1}{k_0 + \text{rank}_m(d)}$$

```python
rrf_score = sum(1 / (60 + r) for r in ranks)  # merges dense + lexical ranks without score drift
```

- **Unified Multimodal Vector Space (`gemini-embedding-2`):**
  - Maps text notes (`driver_note`) and GCS object URIs (dashboard camera / receipt images) into a shared 768-dimensional L2-normalized embedding space via micro-batched `mapInArrow`.
- **Hybrid Retrieval inside Spark & Iceberg:**
  - Combines `BucketedRandomProjectionLSH` approximate nearest neighbors over dense `gemini-embedding-2` vectors with `CountVectorizer` + `IDF` lexical BM25/TF-IDF scores via Reciprocal Rank Fusion ($k_0 = 60$).
- **Go deeper:** [Linear algebra for embeddings (`00/05`)](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) • [Semantic search (`08/04`)](../../../learning/08-embeddings/04_semantic_search_from_scratch.ipynb) • [Advanced retrieval (`13/03`)](../../../learning/13-retrieval-augmented-generation/03_advanced_retrieval.ipynb)

---

## Slide 4 — Mandatory Dual Safety Gate: Cloud DLP BEFORE Model Armor (`06.1`)

```mermaid
flowchart LR
    Raw["Raw Spark DataFrame<br/>(Unstructured Text)"] -->|"Gate 1: Inspect & Redact"| DLP["Cloud DLP API<br/>(EMAIL, PHONE, SSN, CC)"]
    DLP -->|"Gate 2: Screen Prompt"| MA["Regional Model Armor<br/>(modelarmor.us-central1.rep.googleapis.com)"]
    MA -->|"CLEAN Prompt"| Gem["Vertex AI Gemini<br/>(gemini-3.8-flash)"]
    Gem -->|"Gate 3: Screen Output"| Out["BigLake Iceberg<br/>Enriched Gold Table"]
```

- **Architectural Invariant (Never Violate):**
  1. **Cloud DLP runs FIRST:** Strips `EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`, and `CREDIT_CARD_NUMBER` before text leaves the Spark boundary.
  2. **Regional Model Armor runs SECOND:** Calls `modelarmor.us-central1.rep.googleapis.com` to block prompt injection, jailbreaks, and toxic payloads.

---

## Slide 5 — Regional Model Armor & Structured Gemini Batch Inference (`06.1`)

```python
from google import genai
from google.genai import types

client = genai.Client(vertexai=True, project="my-project-id", location="us-central1")
response = client.models.generate_content(
    model="gemini-3.8-flash",
    contents=redacted_and_screened_prompt,
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=TripIncidentEnrichmentSchema,
        temperature=0.0,
    ),
)
```

- **CRITICAL SDK Rule:** When attaching `model_armor_config` in `GenerateContentConfig`, **never** specify `safety_settings` in the same request (the Vertex AI API rejects mixed safety configurations).

---

## Slide 6 — Cross-Engine Lakehouse GenAI: Spark vs. BigQuery (`06.3`)

| Architectural Dimension | Distributed Spark (`mapInArrow` + `google-genai`) | BigQuery ML (`AI.GENERATE_TABLE` / `VECTOR_SEARCH`) |
| :--- | :--- | :--- |
| **Control Flow & Custom Gates** | Full Python control over Cloud DLP + Regional Model Armor + retries | Declarative SQL over BigLake Iceberg tables (`REMOTE WITH CONNECTION`) |
| **Multimodal & Custom State** | Arbitrary PyTorch/ONNX preprocessing + `gemini-embedding-2` | Native SQL `ML.GENERATE_EMBEDDING` + Tree-AH `VECTOR INDEX` |
| **Ideal Workload** | Complex multi-stage ETL + DLP redaction + hybrid LSH fusion | SQL-centric analysts & rapid warehouse-native batch enrichment |

- Both engines read and write the **exact same BigLake Iceberg tables** (`project_lakehouse.*`) with zero storage duplication!

---

## Slide 7 — Structured Streaming + Dual-Tier Vertex AI Feature Store (`07.1`)

```mermaid
flowchart LR
    Stream["Spark Structured Streaming<br/>(10m Watermark + Sliding Window)"] -->|"append / merge"| Ice["BigLake Iceberg Feature Table"]
    Ice -->|"Zero-Copy View"| BQ["BigQuery Offline Store View"]
    BQ -->|"FeatureView Sync"| Online["Vertex AI FeatureOnlineStore<br/>(Bigtable < 10ms Lookup)"]
```

- **Stateful Streaming Aggregations:**
  - `withWatermark("event_timestamp", "10 minutes")` bounds state store memory while tolerating late-arriving telemetry up to 10 minutes.
- **Online-Offline Skew Prevention:**
  - Training pipelines read historical point-in-time joins from the BigLake/BigQuery offline store; low-latency microservices query the synced `FeatureOnlineStore` (`FetchFeatureValues`).

---

## Slide 8 — Drift Detection (PSI) & Vertex AI Pipelines (`KFP v2`) (`07.2`)

$$\text{PSI} = \sum_{b=1}^{B} \left( P_b - Q_b \right) \ln\left( \frac{P_b + \varepsilon}{Q_b + \varepsilon} \right)$$

```python
psi = float(np.sum((p - q) * np.log((p + eps) / (q + eps))))  # >= 0.25 triggers KFP retraining
```

- **Automated Drift Thresholds:**
  - $\text{PSI} < 0.10$: Stable distribution (`NO_ACTION`).
  - $0.10 \le \text{PSI} < 0.25$: Moderate shift (`WARN_AND_MONITOR`).
  - $\text{PSI} \ge 0.25$: Critical drift (`TRIGGER_RETRAINING` via Vertex AI Pipelines).
- **4-Stage KFP v2 DAG (`@dsl.pipeline`):**
  1. `spark_feature_prep_and_psi_op` $\rightarrow$ 2. `spark_distributed_train_op` $\rightarrow$ 3. `champion_challenger_eval_op` ($\text{AUC}_{\text{new}} \ge \text{AUC}_{\text{prod}} + 0.005$) $\rightarrow$ 4. `register_vertex_model_op`.
- **Go deeper:** [Probability & information (`00/03`)](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) • [From EDA to data contracts (`01/06`)](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) • [LLMOps lifecycle (`18/05`)](../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb)

---

## Slide 9 — Public Managed Spark MCP & BigQuery MCP (`07.3`)

| Google-Hosted Public MCP Server | HTTPS JSON-RPC Endpoint | Required IAM Role & Auth Header |
| :--- | :--- | :--- |
| **Managed Service for Apache Spark MCP** | `https://dataproc.googleapis.com/mcp` | `roles/mcp.toolUser` + `Authorization: Bearer <ADC_TOKEN>` + `x-goog-user-project` |
| **BigQuery MCP Server** | `https://bigquery.googleapis.com/mcp` | `roles/mcp.toolUser` + `roles/bigquery.dataViewer` + `roles/bigquery.jobUser` |

- **Zero Custom Sidecars:** Google Cloud hosts both MCP servers natively at `*.googleapis.com/mcp`.
- **Available Managed Spark MCP Capabilities:** List and inspect Dataproc Serverless `batches`, `sessions`, `sessionTemplates`, and GCE `clusters`, diagnose failed batch logs, and submit parameterized remediation jobs.

---

## Slide 10 — Google ADK 2.x Multi-Agent Lakehouse Architecture (`07.4`)

```mermaid
flowchart TB
    Root["LlmAgent Coordinator<br/>(gemini-3.8-flash)"]
    Root -->|"Tool 1: McpToolset"| SparkMCP["Managed Spark MCP<br/>(https://dataproc.googleapis.com/mcp)"]
    Root -->|"Tool 2: McpToolset"| BQMCP["BigQuery MCP<br/>(https://bigquery.googleapis.com/mcp)"]
    Root -->|"Tool 3: FunctionTool"| Rem["Deterministic Remediation &<br/>FinOps Cost Estimator"]
```

- **Scoped ADK 2.x Session State:**
  - `temp:active_incident_batch_id` (turn-scoped diagnostic context)
  - `user:preferred_compute_tier` (operator preference across turns)
  - `app:finops_budget_usd` (application-wide cost guardrail before re-submitting a failed Spark batch)

---

## Slide 11 — Capstone End-to-End Autonomous SRE & ML Loop (`07.4`)

1. **Detect Drift or Failure:** Agent queries BigQuery MCP (`project_lakehouse.drift_metrics`) and detects $\text{PSI} = 0.29 \ge 0.25$ or a failed Serverless Spark batch (`OOM` / shuffle skew).
2. **Diagnose Root Cause via Managed Spark MCP:** Agent calls `get_batch` / `list_batches` on `https://dataproc.googleapis.com/mcp` and identifies missing AQE skew-join properties or dynamic allocation conflict with barrier mode.
3. **Verify FinOps Guardrail:** Agent estimates cost of remediation run against `app:finops_budget_usd`.
4. **Execute & Audit:** Agent submits the patched Serverless Spark batch, logs the lineage event to `project_lakehouse`, and triggers `teardown_owner(...)` upon completion.

---

## Slide 12 — Workshop Wrap-Up & Zero-Orphan Teardown Protocol

```bash
# 1. Inspect active workshop resources without mutating cloud state
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/infra/teardown_lakehouse.py --dry-run

# 2. Deterministically tear down all Serverless Sessions, Batches, GCE GPU Clusters & Online Stores
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/infra/teardown_lakehouse.py
```

- **Key Takeaways:**
  1. **Spark 4.x Connect + BigLake Iceberg v2/v3 + Delta UniForm** unify interactive and batch lakehouse ML.
  2. **Lightning Engine (Velox C++) + L4 GPUs (`SparkXGBClassifier`, `TorchDistributor`, DeepSpeed ZeRO-2)** accelerate compute while **DWS Flex Start + C4A Axion** optimize cloud unit economics.
  3. **Cloud DLP $\rightarrow$ Regional Model Armor** and **Managed Spark MCP + Google ADK 2.x** bring enterprise governance and autonomous operations to production AI.
