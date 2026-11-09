# Architecture Blueprint 06: Spark 4.x `VariantType` RAG ETL, Cloud DLP + Model Armor Safety Gates & Three-Engine GenAI Topology

> **Scope:** Module 06 (`` `06_multimodal_genai_and_embeddings` ``) — Spark 4.x Binary `VariantType` Semi-Structured Ingestion, Defense-in-Depth Security Gates (Cloud DLP `deidentifyContent` + Regional Google Cloud Model Armor `sanitizeUserPrompt` / `sanitizeModelResponse`), Vertex AI Gemini (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-embedding-2`), BigQuery `VECTOR_SEARCH`, and the Three-Engine Architecture Comparison (Managed Spark vs. BigQuery AI vs. BigFrames)
> **Navigation:** [Workshop README](../README.md) | [Architecture 00](./00_gold_standard_workshop_blueprint.md) | Companion Lecture: `` `lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md` `` | [Cheatsheet 05](../cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md)

## 1. Architectural Context: Why Unstructured & Semi-Structured GenAI Pipelines Fail at Scale

Enterprise Retrieval-Augmented Generation (RAG) and multimodal AI pipelines ingest millions of polymorphic JSON webhook events, support tickets, PDF extraction payloads, and trip inspection images. Traditional data pipelines hit three critical walls:
1. **Schema Drift vs. Raw String Parsing Overhead:** Storing nested JSON as `StringType` forces Spark to re-parse the entire UTF-8 string on every `get_json_object` query, whereas enforcing a rigid `StructType` breaks the pipeline whenever an upstream microservice adds or alters a field.
2. **PII Leakage & Prompt Injection Vulnerabilities:** Feeding unsanitized user text directly into an LLM risks leaking Social Security Numbers, credit cards, or email addresses into vector indexes, and exposes downstream applications to jailbreaks and indirect prompt injection attacks.
3. **One-Size-Fits-All Engine Misallocation:** Running every workload in a single engine wastes engineering effort and budget when workloads span heavy custom Python/multimodal preprocessing (best for **Managed Spark**), pure SQL warehouse enrichment (best for **BigQuery AI**), and interactive pandas/scikit-learn exploration (best for **BigFrames**).

## 2. Spark 4.x `VariantType` -> Cloud DLP -> Regional Model Armor -> Vertex AI Gemini Topology

```mermaid
sequenceDiagram
    autonumber
    participant Lake as "BigLake Iceberg v3 Table<br/>(Spark 4.x Binary VariantType Column)"
    participant Spark as "Managed Spark 3.0 Executors<br/>(parse_json & try_variant_get)"
    participant DLP as "Cloud Sensitive Data Protection (DLP)<br/>(dlp.googleapis.com • deidentifyContent)"
    participant Armor as "Regional Google Cloud Model Armor<br/>(modelarmor.us-central1.rep.googleapis.com)"
    participant Gemini as "Vertex AI Gemini & Multimodal Embeddings<br/>(gemini-3.8-flash & gemini-embedding-2)"
    participant BQ as "BigQuery VECTOR_SEARCH & Hybrid ML<br/>(spark_ml_workshop.multimodal_rag_index)"

    Lake->>Spark: "1. Read binary VariantType column (8x faster than JSON string re-parsing)"
    Spark->>Spark: "Extract semi-structured fields via try_variant_get(payload, '$.note', 'STRING')"
    Spark->>DLP: "2. Micro-batch RPC: projects.content.deidentify (EMAIL_ADDRESS, PHONE_NUMBER, US_SSN)"
    DLP-->>Spark: "Redacted text ('Customer [EMAIL_ADDRESS] reported...')"
    Spark->>Armor: "3. Regional RPC: sanitizeUserPrompt(template_id, redacted_text)"
    Armor-->>Spark: "FilterMatchState: NO_MATCH_FOUND (Prompt Injection / Jailbreak / CSAM clean)"
    Spark->>Gemini: "4a. Generate structured JSON synthesis via gemini-3.8-flash / gemini-3.5-flash-lite"
    Spark->>Gemini: "4b. Generate 768-d unified text+image vector via gemini-embedding-2"
    Gemini-->>Spark: "Structured response + L2-normalized Float32 embedding array"
    Spark->>Armor: "5. Regional RPC: sanitizeModelResponse(template_id, llm_response)"
    Armor-->>Spark: "Verified safe model output"
    Spark->>BQ: "6. Write embeddings & metadata via BigQuery Storage Write API for VECTOR_SEARCH"
```

### Critical Security & API Guardrails (`Lesson 06.1` & `06.2`)
1. **Spark 4.x `VariantType` Native Functions:**
   - Ingest polymorphic JSON strings into self-describing binary `VariantType` via `F.parse_json(F.col("raw_json"))`.
   - Extract typed subfields safely without schema-drift crashes using `F.try_variant_get(F.col("variant_col"), "$.metadata.driver_note", "STRING")` (which returns `NULL` on type mismatch rather than throwing a runtime exception).
2. **Regional Model Armor Endpoint Contract:**
   - Google Cloud Model Armor requires a **regional endpoint** matching the template's location: `https://modelarmor.us-central1.rep.googleapis.com` (configured via `ClientOptions(api_endpoint=f"modelarmor.{location}.rep.googleapis.com")`). Calling the global endpoint for a regional template fails with `INVALID_ARGUMENT`.
   - **Never Combine `model_armor_config` with Legacy `safety_settings`:** When attaching a Model Armor floor/template directly to a Vertex AI `GenerateContentConfig`, never pass `safety_settings` in the same request (the Vertex API rejects concurrent `model_armor_config` and `safety_settings` with `HTTP 400`).
3. **Active Gemini Model Fleet Only:**
   - High-throughput structured extraction & multimodal reasoning: **`gemini-3.8-flash`**
   - Ultra-low-latency bulk classification & triage: **`gemini-3.5-flash-lite`**
   - Complex multi-step architectural reasoning: **`gemini-4-argon`**
   - Unified multimodal (text + image) embeddings: **`gemini-embedding-2`**

## 3. Hybrid Classical + Multimodal Embedding Fusion & BigQuery `VECTOR_SEARCH`

```mermaid
flowchart LR
    subgraph MultimodalFeatures["1. Managed Spark Multimodal Feature Extraction"]
        T1["Sanitized Inspection Text & Image URI<br/>(gs://my-project-id-lakehouse/multimodal/)"]
        E1["Vertex AI gemini-embedding-2<br/>(768-d L2-Normalized Vector e_mm)"]
        C1["Tabular Lakehouse Features<br/>(trip_distance, fare_amount, hour_sin, zone_te)"]
        T1 --> E1
    end

    subgraph HybridFusion["2. Spark ML Feature Concatenation & Supervised Head"]
        A1["array_to_vector(e_mm)<br/>(Converts Array&lt;Float&gt; -> DenseVector)"]
        VA["VectorAssembler<br/>(Fuses Tabular Features + 768-d Embedding)"]
        XGB["SparkXGBClassifier / LogisticRegression<br/>(Trains Hybrid Risk Classifier)"]
        E1 --> A1 --> VA
        C1 --> VA --> XGB
    end

    subgraph VectorSearch["3. BigQuery IVF / TreeAH VECTOR_SEARCH & RRF"]
        BQV["BigQuery Vector Index<br/>(CREATE VECTOR INDEX ... OPTIONS(index_type='IVF', distance_type='COSINE'))"]
        RRF["Reciprocal Rank Fusion (RRF, k=60)<br/>(Combines Lexical BM25 + Dense Cosine Rank)"]
        E1 --> BQV --> RRF
    end
```

## 4. Three-Engine Architecture Comparison Matrix (`Lesson 06.3`)

A core architectural competency in Google Cloud AI Engineering is choosing the right engine—or composing them over shared BigLake Iceberg tables—rather than forcing every workload through one tool:

| Architectural Dimension | Engine 1: Managed Service for Apache Spark (`pyspark.ml` + `dataproc-ml`) | Engine 2: BigQuery AI (`AI.GENERATE`, `ML.GENERATE_EMBEDDING`, `VECTOR_SEARCH`) | Engine 3: BigQuery DataFrames (`BigFrames` `bigframes.ml` / `bigframes.bigquery`) |
| :--- | :--- | :--- | :--- |
| **Execution Runtime** | Distributed JVM + Python/Arrow + Velox C++ / NVIDIA L4 GPU executors | Serverless BigQuery Dremel SQL slots + native Vertex AI remote connections | Python pandas/scikit-learn API compiled down to BigQuery SQL under the hood |
| **Semi-Structured & Multimodal ETL** | **Best-in-Class:** Spark 4 `VariantType`, custom PyArrow/PIL/OpenCV image/audio parsing, arbitrary Python libraries | Good for structured rows and `ObjectRef` GCS URIs via SQL functions | Good for DataFrame projections; delegates custom Python via Cloud Run remote functions |
| **Security & PII Pipeline** | **Full Programmatic Control:** Batched `dlp_v2` + regional Model Armor REST/gRPC interceptors with custom circuit-breakers | Declarative SQL column-level Data Policies & BigQuery remote connection IAM | Inherits BigQuery column-level security and IAM row access policies |
| **Distributed GPU & Custom DL** | **Native Support:** Serverless L4 GPUs (`SparkXGBClassifier`, `TorchDistributor`) & GCE `3.0-ml-ubuntu24` (`DeepSpeed`, `RayDP`) | Not designed for custom PyTorch DDP or DeepSpeed GPU training loops | Compiles to BQML estimators (`XGBoost`, `LinearRegression`, `LLM`) |
| **Vector Indexing & Retrieval** | Exact / Approximate LSH (`BucketedRandomProjectionLSH`, `MinHashLSH`) & batch cosine scans | **Best-in-Class Managed ANN:** Serverless `CREATE VECTOR INDEX` (`IVF`, `TreeAH`) + SQL `VECTOR_SEARCH` | Wraps BigQuery `VECTOR_SEARCH` via `bigframes.ml.llm` / DataFrame methods |
| **Ideal Workload Assignment** | Complex multi-stage feature pipelines, custom Python/C++ libraries, GPU XGBoost/PyTorch, stateful streaming (`transformWithState`) | Low-ops SQL enrichment (`AI.GENERATE`), warehouse-native ANN retrieval (`VECTOR_SEARCH`), BI dashboards | Data scientists prototyping in pandas syntax over multi-TB BigQuery tables without managing clusters |

## 5. Production Throughput & Micro-Batching Economics

When calling external cloud APIs (Cloud DLP, Model Armor, and Vertex AI Gemini) from Spark executors:
- **Never Invoke External RPCs Row-by-Row in a Scalar `@udf`:** A 100,000-row partition making 100,000 sequential HTTPS requests at `25 ms` per call takes `2,500 seconds` (`41.6 minutes`) per task and triggers `HTTP 429 RESOURCE_EXHAUSTED` quota errors.
- **Always Use `mapInPandas` / `mapInArrow` with Deterministic Micro-Batching:** Group rows into batches of $B \in [32, 128]$ rows per RPC call, reuse a single persistent TLS session (`google.auth.transport.requests.AuthorizedSession` or `genai.Client(vertexai=True)` initialized once per partition iterator), and apply exponential backoff with jitter. This reduces RPC count by **64x–128x** and cuts stage wall-clock time from 40 minutes to under 35 seconds.

## 6. Reference Code Blueprint & Module 06 Lesson Alignment

```python
from google.api_core.client_options import ClientOptions
from google.cloud import dlp_v2, modelarmor_v1
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.functions import array_to_vector
from pyspark.sql import functions as F

# 1. Spark 4.x VariantType semi-structured JSON ingestion & schema-drift-safe extraction
variant_df = raw_events_df.withColumn("payload_var", F.parse_json(F.col("raw_json"))).select(
    F.col("trip_id"),
    F.try_variant_get(F.col("payload_var"), "$.driver_note", "STRING").alias("driver_note"),
    F.try_variant_get(F.col("payload_var"), "$.surge_multiplier", "DOUBLE").alias("surge_multiplier"),
)

# 2. Regional Model Armor Client (CRITICAL: regional rep.googleapis.com endpoint)
armor_client = modelarmor_v1.ModelArmorClient(
    client_options=ClientOptions(api_endpoint="modelarmor.us-central1.rep.googleapis.com")
)

# 3. Fuse 768-d gemini-embedding-2 vector with classical tabular features
hybrid_df = embedded_df.withColumn("emb_vec", array_to_vector(F.col("gemini_embedding_2_arr")))
assembler = VectorAssembler(
    inputCols=["trip_distance", "fare_amount", "surge_multiplier", "emb_vec"],
    outputCol="hybrid_features",
)
```

| Lesson Directory | Architectural Focus | Key GenAI, Security & Lakehouse Primitives |
| :--- | :--- | :--- |
| `` `06.1_variant_rag_etl_cloud_dlp_model_armor_and_gemini` `` | Binary `VariantType` ETL, Cloud DLP de-identification, Regional Model Armor & Gemini | `parse_json`, `try_variant_get`, `dlp_v2`, `modelarmor.us-central1.rep.googleapis.com`, `gemini-3.8-flash`, `gemini-3.5-flash-lite` |
| `` `06.2_multimodal_embeddings_hybrid_ml_and_bigquery_vector_search` `` | Multimodal embeddings fused with tabular Spark ML + BigQuery ANN search | `gemini-embedding-2`, `array_to_vector`, `VectorAssembler`, BigQuery `VECTOR_SEARCH`, RRF |
| `` `06.3_three_engine_architecture_spark_vs_bigquery_ai_vs_bigframes` `` | Quantitative benchmark & workload routing across Spark, BigQuery AI & BigFrames | `ManagedSparkSession` vs. `AI.GENERATE` / `VECTOR_SEARCH` vs. `bigframes.ml` |

## 7. Production Checklist & Official Documentation References

- [ ] Use Spark 4.x `VariantType` (`parse_json` + `try_variant_get`) for schema-evolving JSON event streams before writing to BigLake Iceberg.
- [ ] Enforce the 2-gate safety chain (**Cloud DLP `deidentifyContent` -> Regional Model Armor `sanitizeUserPrompt`**) before sending any user-supplied text to Vertex AI Gemini or storing vectors in BigQuery.
- [ ] Route regional Model Armor requests to `modelarmor.<location>.rep.googleapis.com` and verify `FilterMatchState` on both prompts and responses.
- [ ] Persist generated `gemini-embedding-2` vectors into BigQuery/BigLake so downstream applications can serve sub-50ms ANN queries via BigQuery `VECTOR_SEARCH`.

### Official Documentation Links
- [Google Cloud Sensitive Data Protection (Cloud DLP) De-identification Guide](https://docs.cloud.google.com/sensitive-data-protection/docs/deidentify-sensitive-data)
- [Google Cloud Model Armor Prompt & Response Sanitization Overview](https://docs.cloud.google.com/model-armor/overview)
- [Vertex AI Gemini & Multimodal Embeddings Documentation](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/embeddings/get-multimodal-embeddings)
- [BigQuery Vector Search & `CREATE VECTOR INDEX` Guide](https://docs.cloud.google.com/bigquery/docs/vector-search-intro)
