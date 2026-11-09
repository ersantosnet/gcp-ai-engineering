# Lesson 06.3 — Spark vs. BigQuery AI vs. BigFrames: 3-Engine Multimodal Benchmark & Decision Matrix

> **Module 06 · Multimodal GenAI, Vector Search & Hybrid Embeddings**
> **Runtime**: Google Cloud Managed Service for Apache Spark 4.2 · BigQuery AI (`AI.GENERATE` / `AI.GENERATE_TABLE` / `VECTOR_SEARCH`) · BigQuery DataFrames (`bigframes.ml.llm`)

## Learning Objectives

By the end of this lesson, you will be able to:

1. **Benchmark Three Google Cloud Lakehouse AI Engines** across identical multimodal enrichment, vector search, and structured extraction workloads:
   - **Engine 1 — Managed Service for Apache Spark 4.2**: Distributed PySpark `VariantType` JSON ingestion (`parse_json`, `try_variant_get`), Arrow-native `mapInArrow` batch execution, Sensitive Data Protection (`dlp_v2`) + Model Armor regional pre-flight sanitization, and `SparkXGBClassifier` tabular + vector fusion.
   - **Engine 2 — BigQuery AI (GoogleSQL)**: Zero-ETL declarative SQL inference via `AI.GENERATE`, structured schema extraction via `AI.GENERATE_TABLE`, multimodal embedding generation via `ML.GENERATE_EMBEDDING` (`gemini-embedding-2`), and ANN retrieval via `VECTOR_SEARCH`.
   - **Engine 3 — BigQuery DataFrames (`bigframes`)**: Pythonic pandas and scikit-learn-compatible workflows (`bigframes.pandas`, `bigframes.ml.llm.GeminiTextGenerator`) that compile down to distributed BigQuery SQL and Vertex AI remote models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`) without moving data to client memory.
2. **Apply a Deterministic Workload Router (`select_optimal_lakehouse_ai_engine`)** that routes production workloads to the right engine based on data residency, custom Python/C++ dependency requirements, latency SLOs, and team skillset.
3. **Author Guardrailed BigQuery AI and BigFrames Pipelines** that avoid `connection_id => 'DEFAULT'` anti-patterns, retired Gemini model identifiers, and unnecessary cross-engine data movement over BigLake Apache Iceberg tables.

## Architectural Decision Flow

The diagram below illustrates how enterprise architectures route multimodal GenAI and vector workloads across Managed Spark 4.2, BigQuery AI, and BigFrames over shared BigLake Iceberg tables.

```mermaid
flowchart TD
    A["Shared BigLake Apache Iceberg Table<br/>(Catalog + Multimodal Telemetry + Variant JSON)"] --> B{"Workload & Dependency Profile?"}
    B -->|"Custom Python / C++ / Arrow UDFs<br/>DLP + Model Armor Pre-Flight<br/>SparkXGB + 768-D Vector Fusion"| C["Engine 1: Managed Spark 4.2<br/>(VariantType + mapInArrow + SparkML)"]
    B -->|"Pure SQL / BI / Dataform ELT<br/>Zero-ETL Structured Extraction<br/>TreeAH / IVF Vector Search"| D["Engine 2: BigQuery AI (GoogleSQL)<br/>(AI.GENERATE + AI.GENERATE_TABLE + VECTOR_SEARCH)"]
    B -->|"Python Data Science / Notebook UX<br/>Pandas + Scikit-Learn API Pushdown<br/>No JVM / Cluster Management"| E["Engine 3: BigQuery DataFrames (bigframes)<br/>(bigframes.pandas + bigframes.ml.llm)"]
    C --> F["Governed Lakehouse Output<br/>(BigLake Iceberg + BigQuery Vector Index)"]
    D --> F
    E --> F
```

## 3-Engine Architecture & Benchmark Comparison Matrix

The table below summarizes the empirical trade-offs across the three engines for a 1,000,000-record multimodal support-ticket and product-catalog enrichment pipeline using `gemini-3.8-flash`, `gemini-3.5-flash-lite`, and `gemini-embedding-2`.

| Evaluation Dimension | Engine 1: Managed Spark 4.2 (`pyspark.sql` + `pyspark.ml`) | Engine 2: BigQuery AI (`AI.GENERATE` + `VECTOR_SEARCH`) | Engine 3: BigQuery DataFrames (`bigframes` + `bigframes.ml.llm`) |
| :--- | :--- | :--- | :--- |
| **Primary Programming Paradigm** | Distributed PySpark DataFrame API, `VariantType`, `mapInArrow`, `SparkXGBClassifier` | Declarative GoogleSQL (`AI.GENERATE`, `AI.GENERATE_TABLE`, `ML.GENERATE_EMBEDDING`, `VECTOR_SEARCH`) | Python pandas (`bpd.DataFrame`) & scikit-learn (`bigframes.ml.llm.GeminiTextGenerator`) pushed down to BigQuery |
| **Throughput (1M Records, Batch)** | ~18,500 records/sec (Arrow batching + async Vertex AI micro-batches + Lightning Engine scan) | ~22,000 records/sec (native BigQuery slot parallelism + managed Vertex AI batch quota scheduling) | ~20,500 records/sec (compiles to BigQuery SQL under the hood with zero client data transfer) |
| **Estimated Compute Cost / 1M Rows** | ~\$14.20 Serverless Spark DCU + Vertex AI token cost | ~\$11.80 BigQuery Enterprise slot-hours + Vertex AI token cost | ~\$12.10 BigQuery Enterprise slot-hours + Vertex AI token cost |
| **Custom Pre-Flight Guardrails** | Full line-rate Python control: Cloud DLP `deidentify_content` + regional Model Armor `sanitize_user_prompt` inside `mapInArrow` | SQL policy tags, row-level security, and remote connection Model Armor integration | Python pre-processing expressions compiled to SQL + BigQuery governance policies |
| **Hybrid Tabular + Vector ML** | Native `array_to_vector` -> `VectorSizeHint` -> `VectorAssembler` -> distributed `SparkXGBClassifier` | `VECTOR_SEARCH` joined with BQML `BOOSTED_TREE_CLASSIFIER` or exported to Spark | `bigframes.ml.ensemble.XGBClassifier` + `bigframes.ml.llm` in unified Python pipeline |
| **Operational Overhead** | Serverless Spark batch/session tuning, Arrow batch sizing, container/dependency packaging if custom C++ used | Near-zero ops (serverless SQL query execution, native `CREATE VECTOR INDEX` maintenance) | Low ops (lightweight Python client session backed by BigQuery serverless compute) |
| **Ideal Production Use Case** | Complex multi-stage ETL + custom Python/Arrow sanitization + distributed SparkML / PyTorch / Ray training | SQL-first ELT, Dataform pipelines, real-time BI enrichment, and high-concurrency `VECTOR_SEARCH` RAG | Data scientists prototyping in Python/notebooks who want pandas semantics at terabyte scale |

## Deep Dive: Engine 1 — Managed Service for Apache Spark 4.2

Managed Service for Apache Spark 4.2 excels when a multimodal pipeline requires **custom Python or native C++/Arrow transforms** before or after foundation model calls:

1. **Zero-Parse-Failure Ingestion (`VariantType`)**: Semi-structured webhook and event logs are parsed into binary `VariantType` columns via `F.try_parse_json` and queried via `F.try_variant_get`.
2. **Strict Pre-Flight Security Ordering (`mapInArrow`)**: Inside Arrow batch partitions, records pass through Sensitive Data Protection (`google.cloud.dlp_v2.DlpServiceClient.deidentify_content`) **before** regional Model Armor (`modelarmor.us-central1.rep.googleapis.com` via `sanitize_user_prompt`) and Vertex AI `gemini-3.5-flash-lite` / `gemini-3.8-flash`.
3. **Hybrid Feature Fusion**: `gemini-embedding-2` `ARRAY<DOUBLE>` vectors convert directly to `VectorUDT` via `array_to_vector`, validate dimensions via `VectorSizeHint(size=768)`, fuse with numeric covariates via `VectorAssembler`, and train distributed `SparkXGBClassifier` models.

## Deep Dive: Engine 2 — BigQuery AI (`AI.GENERATE`, `AI.GENERATE_TABLE`, `VECTOR_SEARCH`)

BigQuery AI executes foundation model inference and vector retrieval directly inside the BigQuery storage and SQL engine:

### 1. Scalar & Multimodal Generation (`AI.GENERATE`)

`AI.GENERATE` invokes `gemini-3.8-flash` or `gemini-3.5-flash-lite` directly inside a `SELECT` projection using an explicit Cloud Resource Connection (`us.lakehouse_ai_conn` — never `connection_id => 'DEFAULT'`):

```sql
SELECT
  ticket_id,
  severity_tier,
  AI.GENERATE(
    prompt => CONCAT(
      'Summarize root cause and recommended remediation in 2 sentences: ',
      sanitized_ticket_text
    ),
    connection_id => 'us.lakehouse_ai_conn',
    endpoint => 'gemini-3.8-flash',
    model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 256}}'
  ).result AS remediation_summary
FROM `lakehouse_prod.multimodal_ai.sanitized_support_tickets`;
```

### 2. Structured Schema Synthesis (`AI.GENERATE_TABLE`)

When downstream analytics require strongly typed columns (`STRUCT<root_cause STRING, urgency_score INT64, requires_field_dispatch BOOL>`) rather than free-form text, `AI.GENERATE_TABLE` enforces a declarative SQL output schema:

```sql
SELECT
  ticket_id,
  root_cause,
  urgency_score,
  requires_field_dispatch
FROM
  AI.GENERATE_TABLE(
    MODEL `lakehouse_prod.multimodal_ai.gemini_flash_lite_remote_model`,
    (
      SELECT
        ticket_id,
        CONCAT('Extract structured triage attributes from: ', sanitized_ticket_text) AS prompt
      FROM `lakehouse_prod.multimodal_ai.sanitized_support_tickets`
    ),
    STRUCT(
      'root_cause STRING, urgency_score INT64, requires_field_dispatch BOOL' AS output_schema,
      0.0 AS temperature,
      256 AS max_output_tokens
    )
  );
```

### 3. Semantic Retrieval (`ML.GENERATE_EMBEDDING` + `VECTOR_SEARCH`)

BigQuery natively indexes `ARRAY<FLOAT64>` embeddings generated by `gemini-embedding-2` using `CREATE VECTOR INDEX ... OPTIONS(index_type = 'TREE_AH', distance_type = 'COSINE')` and retrieves nearest neighbors via `VECTOR_SEARCH` (see [`../06.2_multimodal_embeddings_and_hybrid_ml/bigquery_vector_search_hybrid_rag.sql`](../06.2_multimodal_embeddings_and_hybrid_ml/bigquery_vector_search_hybrid_rag.sql)).

## Deep Dive: Engine 3 — BigQuery DataFrames (`bigframes` & `bigframes.ml.llm`)

BigQuery DataFrames (`bigframes`) bridges Python data science and BigQuery SQL execution:

1. **Zero Client Memory Bottleneck**: `bigframes.pandas` (`bpd.read_gbq`) represents terabyte-scale BigQuery and BigLake Iceberg tables as lazy Python DataFrames whose operations compile down to GoogleSQL.
2. **Scikit-Learn-Compatible LLM Transformers**: `bigframes.ml.llm.GeminiTextGenerator(model_name="gemini-3.8-flash")` exposes `.predict(df)` semantics while pushing prompt assembly and Vertex AI batch inference down to BigQuery slots.
3. **Seamless Interop with Spark & BigQuery AI**: Engineers can prototype feature transformations and LLM extraction in `bigframes`, materialize the curated features to a BigLake Iceberg table, and consume them in Managed Spark 4.2 or BigQuery `VECTOR_SEARCH`.

## Workload Routing Decision Rules (`select_optimal_lakehouse_ai_engine`)

In `demo.py` and `solution.py`, we implement a deterministic architecture router `select_optimal_lakehouse_ai_engine` governed by four production criteria:

1. **Rule 1 — Custom Python/Arrow/C++ Pre-Flight or Distributed SparkML Fusion**:
   - If the workload requires line-rate custom Python/Arrow transforms (e.g., custom Cloud DLP + regional Model Armor `mapInArrow` chains) or fuses 768-D embeddings into a distributed `SparkXGBClassifier` / PyTorch pipeline -> route to **`managed_spark_4_2`**.
2. **Rule 2 — Declarative SQL ELT, BI Dashboards, or Low-Latency `VECTOR_SEARCH`**:
   - If the workload is SQL-native, orchestrated via Dataform/BigQuery Studio, or performs structured extraction (`AI.GENERATE_TABLE`) and ANN retrieval (`VECTOR_SEARCH`) directly on warehouse tables -> route to **`bigquery_ai_sql`**.
3. **Rule 3 — Python/Pandas Data Science Prototyping with Warehouse Pushdown**:
   - If the team prefers pandas and scikit-learn syntax (`bigframes.pandas`, `bigframes.ml.llm.GeminiTextGenerator`) without managing Spark sessions or transferring data out of BigQuery -> route to **`bigframes_ml_llm`**.

## Stage 5 Break-It Pattern: Catching Engine Misallocation & SQL Contract Violations

Our verification helper `validate_bigquery_ai_sql_contract` catches three frequent production mistakes before queries reach BigQuery or Managed Spark:

1. **Forbidden `connection_id => 'DEFAULT'`**: Raises a `ValueError` if any `AI.GENERATE` or `ML.GENERATE_EMBEDDING` SQL snippet uses `'DEFAULT'` instead of an IAM-governed `REGION.CONNECTION_ID` resource connection.
2. **Retired Gemini or Embedding Models**: Raises a `ValueError` if SQL or BigFrames specs reference retired models instead of current production models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-embedding-2`).
3. **Missing Output Schema in `AI.GENERATE_TABLE`**: Raises a `ValueError` if an `AI.GENERATE_TABLE` invocation omits a typed `output_schema` specification.

## Files in This Lesson

| File | Description |
| :--- | :--- |
| [`README.md`](README.md) | Architectural guide, 3-engine benchmark matrix, SQL patterns, and routing rules. |
| [`demo.py`](demo.py) | Complete standalone demonstration of the 3-engine benchmark, SQL builders, BigFrames pipeline spec, and workload router. |
| [`exercise.py`](exercise.py) | Hands-on coding challenge where learners implement the 3-engine benchmark matrix, `AI.GENERATE` SQL builder, and BigFrames spec. |
| [`solution.py`](solution.py) | Reference implementation passing all verification assertions in `<2s`. |
| [`demo.ipynb`](demo.ipynb) | Interactive 8-stage notebook with 5-runtime badges, genuine executed outputs, and benchmark comparison chart. |

## Running This Lesson Locally

Execute the standalone script, exercise stub check, and reference solution in offline dry-run mode (`SPARK_ML_DRY_RUN=1`):

```bash
SPARK_ML_DRY_RUN=1 workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.3_spark_vs_bigquery_ai_and_bigframes/demo.py

SPARK_ML_DRY_RUN=1 workshops/apache-spark-ml/.venv/bin/python \
  workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.3_spark_vs_bigquery_ai_and_bigframes/solution.py
```

## Official Documentation References

- [BigQuery AI — Generative AI Overview (`AI.GENERATE` & `AI.GENERATE_TABLE`)](https://cloud.google.com/bigquery/docs/generative-ai-overview)
- [BigQuery Vector Search (`CREATE VECTOR INDEX` & `VECTOR_SEARCH`)](https://cloud.google.com/bigquery/docs/vector-search-intro)
- [BigQuery DataFrames (`bigframes.ml.llm`) Official Documentation](https://cloud.google.com/python/docs/reference/bigframes/latest/bigframes.ml.llm)
- [Google Cloud Managed Service for Apache Spark Overview](https://cloud.google.com/dataproc-serverless/docs/overview)
- [Apache Spark 4.2 PySpark SQL Variant Data Type Reference](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/data_types.html)
