# Module 06 — Multimodal GenAI, Spark 4.x `VariantType` RAG, Cloud DLP + Regional Model Armor & Cross-Engine AI (`06.1`–`06.3`)

> **Module Scope:** **3 Cloud-Native Lessons (`06.1`–`06.3`)** · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.2.0` over gRPC Spark Connect) + BigQuery AI + BigQuery DataFrames (`BigFrames`) · **Safety & AI Fleet:** Cloud Sensitive Data Protection (`dlp_v2`) $\rightarrow$ Regional Google Cloud Model Armor (`modelarmor.us-central1.rep.googleapis.com`) $\rightarrow$ Vertex AI Gemini (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`) · **Zero Local JVM Fallback**

## 💡 Executive Overview

Enterprise multimodal and generative AI pipelines fail in production when teams treat semi-structured event streams as unvalidated UTF-8 strings, invoke cloud LLM endpoints row-by-row inside scalar `@udf` functions, send raw PII or adversarial prompt injections to foundation models, or force every workload into a single execution engine.

Module 06 unites **Apache Spark 4.x semi-structured binary `VariantType`**, **defense-in-depth Google Cloud security gates**, **hybrid tabular + multimodal `SparkXGBClassifier` models**, and **cross-engine lakehouse workload routing**:
1. **Lesson `06.1` — Spark 4.x Binary `VariantType` RAG ETL, Cloud DLP (`dlp_v2`) & Regional Model Armor (`06.1_spark4_variant_rag_dlp_and_model_armor`):** Compiles polymorphic JSON telemetry into self-describing binary `VariantType` via `parse_json` and `try_parse_json`, projects schema-drifting attributes without ANSI cast failures via `try_variant_get`, and enforces the non-negotiable two-gate security pipeline: **Gate 1 Cloud DLP (`dlp_v2` `DlpServiceClient.deidentify_content`) runs FIRST**, followed by **Gate 2 Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com` `sanitize_user_prompt`) SECOND**, before routing tiered requests to `gemini-3.5-flash-lite` and `gemini-3.8-flash` and screening responses via `sanitize_model_response`.
2. **Lesson `06.2` — Multimodal Embeddings (`gemini-embedding-2`), Hybrid `SparkXGBClassifier` & BigQuery `VECTOR_SEARCH` (`06.2_multimodal_embeddings_and_hybrid_ml`):** Generates L2-normalized 768-D multimodal (text + GCS image URI) vectors with `gemini-embedding-2`, converts Spark `ArrayType(FloatType())` columns into MLlib `VectorUDT` via `array_to_vector` + `VectorSizeHint(size=768, handleInvalid="optimistic")`, fuses 768-D semantic vectors with classical tabular features via `VectorAssembler` into a hybrid `SparkXGBClassifier`, and combines lexical BM25 rankings with BigQuery `VECTOR_SEARCH` (`CREATE VECTOR INDEX ... OPTIONS(index_type='IVF', distance_type='COSINE')`) using Reciprocal Rank Fusion (`RRF`).
3. **Lesson `06.3` — Three-Engine Lakehouse AI Benchmark: Managed Spark vs. BigQuery AI vs. BigFrames (`06.3_spark_vs_bigquery_ai_and_bigframes`):** Evaluates the 3-Engine Architecture Matrix across **Engine 1 (Managed Service for Apache Spark `VariantType` + `mapInArrow`)**, **Engine 2 (BigQuery AI `AI.GENERATE`, `AI.GENERATE_TABLE`, `ML.GENERATE_EMBEDDING`, `VECTOR_SEARCH`)**, and **Engine 3 (BigQuery DataFrames `bigframes.ml.llm.GeminiTextGenerator`)** over shared BigLake Iceberg tables (`project_lakehouse`).

## 🏗️ Module 06 Zero-Trust Multimodal & Cross-Engine Lakehouse Topology

```mermaid
flowchart TB
    subgraph IngestPlane["1. Semi-Structured & Multimodal Ingestion (project_lakehouse)"]
        RawJson["Polymorphic JSON Telemetry & GCS Multimodal Assets<br/>(gs://my-project-id-lakehouse/multimodal/)"]
        VarCol["Spark 4.x Binary VariantType Column<br/>(parse_json / try_parse_json + try_variant_get)"]
        RawJson --> VarCol
    end

    subgraph SecurityPlane["2. Mandatory Two-Gate Zero-Trust Safety Chain (Lesson 06.1)"]
        DLP["Gate 1: Cloud Sensitive Data Protection (dlp_v2)<br/>(DlpServiceClient.deidentify_content Micro-Batch Table)"]
        ArmorIn["Gate 2: Regional Google Cloud Model Armor<br/>(modelarmor.us-central1.rep.googleapis.com • sanitize_user_prompt)"]
        Gemini["Tiered Vertex AI Gemini Fleet<br/>(80% gemini-3.5-flash-lite • 20% gemini-3.8-flash)"]
        ArmorOut["Post-Generation Response Gate<br/>(sanitize_model_response & Quarantine Routing)"]
        VarCol --> DLP --> ArmorIn --> Gemini --> ArmorOut
    end

    subgraph HybridPlane["3. Hybrid Multimodal ML & BigQuery VECTOR_SEARCH (Lesson 06.2)"]
        Emb["Vertex AI gemini-embedding-2<br/>(768-D L2-Normalized Multimodal Embeddings)"]
        Fusion["array_to_vector + VectorSizeHint(768) + VectorAssembler<br/>(Fuses Tabular Features + 768-D Embedding -> SparkXGBClassifier)"]
        BQVec["BigQuery CREATE VECTOR INDEX (IVF, COSINE)<br/>(VECTOR_SEARCH + Reciprocal Rank Fusion k=60)"]
        ArmorOut --> Emb
        Emb --> Fusion
        Emb --> BQVec
    end

    subgraph CrossEngine["4. Three-Engine Workload Router (Lesson 06.3)"]
        E1["Engine 1: Managed Spark 3.0<br/>(Custom Binary ETL + Inline DLP/Armor)"]
        E2["Engine 2: BigQuery AI SQL<br/>(AI.GENERATE / AI.GENERATE_TABLE / VECTOR_SEARCH)"]
        E3["Engine 3: BigFrames (bigframes.ml.llm)<br/>(Pandas Syntax Compiled to BigQuery Slots)"]
        Fusion --> E1
        BQVec --> E2
        BQVec --> E3
    end
```

## 📚 Module 06 Lesson Map (`06.1` – `06.3`)

| Lesson | Title | Primary Spark 4.x, Security & GenAI Capabilities | Cloud Run Mode |
| :--- | :--- | :--- | :--- |
| **[`06.1`](./06.1_spark4_variant_rag_dlp_and_model_armor/README.md)** | **Spark 4.x Binary `VariantType` RAG ETL, Cloud DLP (`dlp_v2`) & Regional Model Armor** | `VariantType`, `parse_json`, `try_parse_json`, `variant_get`, `try_variant_get`, batched `dlp_v2` `deidentify_content` **BEFORE** regional `modelarmor.us-central1.rep.googleapis.com` `sanitize_user_prompt`, tiered `gemini-3.5-flash-lite` / `gemini-3.8-flash`, and `model_armor_config` vs. `safety_settings` mutual exclusion guard | Interactive Serverless Session (`runtime_version="3.0"`) |
| **[`06.2`](./06.2_multimodal_embeddings_and_hybrid_ml/README.md)** | **Multimodal Embeddings (`gemini-embedding-2`), Hybrid `SparkXGBClassifier` & BigQuery `VECTOR_SEARCH`** | `gemini-embedding-2` ($768\text{-D}$ L2-normalized text + image vectors), `array_to_vector`, `VectorSizeHint(size=768)`, `VectorAssembler`, hybrid `SparkXGBClassifier`, BigQuery `CREATE VECTOR INDEX` + `VECTOR_SEARCH`, and Reciprocal Rank Fusion (`RRF`) | Serverless Session (`3.0`) + BigQuery `VECTOR_SEARCH` SQL |
| **[`06.3`](./06.3_spark_vs_bigquery_ai_and_bigframes/README.md)** | **Three-Engine Lakehouse AI Benchmark: Managed Spark vs. BigQuery AI vs. BigFrames** | Quantitative latency, FinOps, and governance benchmark across Managed Spark (`mapInArrow` + `VariantType`), BigQuery AI (`AI.GENERATE`, `AI.GENERATE_TABLE`, `VECTOR_SEARCH`), and `BigFrames` (`bigframes.ml.llm.GeminiTextGenerator`) | Serverless Session (`3.0`) + BigQuery AI + BigFrames |

### Direct Artifact Index (`17` Files Total)

| Lesson | Lesson Guide | Interactive Notebook | CLI Demo | Exercise Stub | Verified Solution | Companion SQL Artifact |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`06.1`** | [`README.md`](./06.1_spark4_variant_rag_dlp_and_model_armor/README.md) | [`demo.ipynb`](./06.1_spark4_variant_rag_dlp_and_model_armor/demo.ipynb) | [`demo.py`](./06.1_spark4_variant_rag_dlp_and_model_armor/demo.py) | [`exercise.py`](./06.1_spark4_variant_rag_dlp_and_model_armor/exercise.py) | [`solution.py`](./06.1_spark4_variant_rag_dlp_and_model_armor/solution.py) | — |
| **`06.2`** | [`README.md`](./06.2_multimodal_embeddings_and_hybrid_ml/README.md) | [`demo.ipynb`](./06.2_multimodal_embeddings_and_hybrid_ml/demo.ipynb) | [`demo.py`](./06.2_multimodal_embeddings_and_hybrid_ml/demo.py) | [`exercise.py`](./06.2_multimodal_embeddings_and_hybrid_ml/exercise.py) | [`solution.py`](./06.2_multimodal_embeddings_and_hybrid_ml/solution.py) | [`bigquery_vector_search_hybrid_rag.sql`](./06.2_multimodal_embeddings_and_hybrid_ml/bigquery_vector_search_hybrid_rag.sql) |
| **`06.3`** | [`README.md`](./06.3_spark_vs_bigquery_ai_and_bigframes/README.md) | [`demo.ipynb`](./06.3_spark_vs_bigquery_ai_and_bigframes/demo.ipynb) | [`demo.py`](./06.3_spark_vs_bigquery_ai_and_bigframes/demo.py) | [`exercise.py`](./06.3_spark_vs_bigquery_ai_and_bigframes/exercise.py) | [`solution.py`](./06.3_spark_vs_bigquery_ai_and_bigframes/solution.py) | — |

## 🧠 Key Intuitions & Systems Invariants

1. **Binary `VariantType` & DLP-Before-Armor Micro-Batching (`Lesson 06.1`):**
   Compiling polymorphic JSON into Spark 4.x binary `VariantType` (`try_parse_json` + `try_variant_get`) avoids repeated string parsing, while packing `32`–`250` rows into a single `dlp_v2` `ContentItem.table` call cuts RPC count to $\lceil N / B \rceil$ and strips PII (`EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`, `CREDIT_CARD_NUMBER`) **strictly before** Regional Model Armor (`sanitize_user_prompt`) and Gemini generation. Go deeper: [Vectorized vs. row-based processing (`00/07`)](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Prompt injection lab (`18/02`)](../../../learning/18-guardrails-security-and-llmops/02_prompt_injection_lab.ipynb).
2. **Unit-Sphere L2 Normalization & `VectorSizeHint` (`Lesson 06.2`):**
   Scaling each `768`-D `gemini-embedding-2` vector to unit L2 length ($\Vert \hat{\mathbf{e}} \Vert_2 = 1$) turns cosine similarity into a dot product ($\cos(\hat{\mathbf{q}}, \hat{\mathbf{e}}) = \hat{\mathbf{q}}^\top \hat{\mathbf{e}}$) so long documents cannot dominate retrieval, and `VectorSizeHint(size=768)` stamps static width metadata before `VectorAssembler` concatenates tabular and semantic features. Go deeper: [Vectors, matrices, and shapes (`00/01`)](../../../learning/00-math-for-ai/01_vectors_matrices_and_shapes.ipynb) · [Linear algebra for embeddings (`00/05`)](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb).
3. **Reciprocal Rank Fusion (`RRF`, `k = 60`, `Lesson 06.2`):**
   Because BM25 scores (`0` to `35+`) and cosine similarities (`-1` to `1`) sit on incompatible scales, RRF merges keyword and BigQuery `VECTOR_SEARCH` rankings by position via $\text{RRF}(d) = \sum_m \frac{1}{k + \text{rank}_m(d)}$ (`k = 60` rewards strong rank agreement across both retrievers; smaller `k` favors a `#1` finish in either list). Go deeper: [Semantic search from scratch (`08/04`)](../../../learning/08-embeddings/04_semantic_search_from_scratch.ipynb) · [Advanced retrieval (`13/03`)](../../../learning/13-retrieval-augmented-generation/03_advanced_retrieval.ipynb).
4. **Tiered Gemini Routing & Cross-Engine Selection (`Lesson 06.3`):**
   Routing routine fraction $\alpha \in [0, 1]$ to `gemini-3.5-flash-lite` and complex fraction $(1 - \alpha)$ to `gemini-3.8-flash` cuts expected per-record token spend by over 65% while keeping Managed Spark (`mapInArrow`), BigQuery AI (`AI.GENERATE_TABLE`), and `BigFrames` aligned over shared BigLake Iceberg tables. Go deeper: [Serving economics simulator (`17/06`)](../../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb).

```python
e_unit = e / max(float(np.linalg.norm(e)), 1e-12)  # unit L2 norm -> cosine == dot product
rrf_score = sum(1.0 / (60 + rank) for rank in (rank_lexical, rank_vector))
blended_cost_per_row = alpha * cost_flash_lite + (1.0 - alpha) * cost_flash
```

## 🛡️ Module 06 Security, API & Governance Guardrails

| Guardrail ID | Component | Enforced Invariant | Failure Prevented |
| :--- | :--- | :--- | :--- |
| **`G-06.1a` Schema-on-Read Safety** | Spark 4.x `VariantType` | Use `try_parse_json` + `try_variant_get(col, path, type)` | ANSI cast aborts on malformed JSON or upstream field type drift |
| **`G-06.1b` DLP-First Ordering** | `google.cloud.dlp_v2` $\rightarrow$ Model Armor | Execute `deidentify_content` **BEFORE** `sanitize_user_prompt` | Leaking unredacted customer PII into safety audit logs or LLM prompts |
| **`G-06.1c` Regional Armor Endpoint** | Google Cloud Model Armor | Always configure `modelarmor.{location}.rep.googleapis.com` | `INVALID_ARGUMENT` regional template mismatch on non-regional endpoints |
| **`G-06.1d` Config Mutual Exclusion** | Vertex AI `GenerateContentConfig` | Never pass `model_armor_config` and `safety_settings` together | `HTTP 400 INVALID_ARGUMENT` from conflicting safety filter specifications |
| **`G-06.2a` `VectorSizeHint` Contract** | `array_to_vector` $\rightarrow$ `VectorAssembler` | Register `VectorSizeHint(inputCol="emb_vec", size=768)` | `VectorAssembler` metadata error when inferring unknown vector dimension |
| **`G-06.3a` Active Gemini Fleet** | Vertex AI & BigQuery AI | Strictly use `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2` | Deprecated model errors and suboptimal embedding quality |

## 🚀 Quickstart & Verification Commands

```bash
# 1. Run all Module 06 lesson demos in offline dry-run mode
uv run --directory workshops/apache-spark-ml python \
  06_multimodal_genai_and_embeddings/06.1_spark4_variant_rag_dlp_and_model_armor/demo.py --dry-run
uv run --directory workshops/apache-spark-ml python \
  06_multimodal_genai_and_embeddings/06.2_multimodal_embeddings_and_hybrid_ml/demo.py --dry-run
uv run --directory workshops/apache-spark-ml python \
  06_multimodal_genai_and_embeddings/06.3_spark_vs_bigquery_ai_and_bigframes/demo.py --dry-run

# 2. Validate BigQuery VECTOR_SEARCH & AI.GENERATE SQL offline
python3 tools/bq_dry_run.py --workshop apache-spark-ml

# 3. Validate executed notebooks, Markdown, links, and active models across Module 06
python3 tools/check_notebooks.py --require-executed \
  workshops/apache-spark-ml/06_multimodal_genai_and_embeddings
python3 tools/check_markdown.py workshops/apache-spark-ml/06_multimodal_genai_and_embeddings
python3 tools/check_links.py workshops/apache-spark-ml/06_multimodal_genai_and_embeddings
python3 tools/check_retired_models.py workshops/apache-spark-ml/06_multimodal_genai_and_embeddings
```

### Companion Reference Hub Files

- **Textbook Chapter:** [`lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md`](../lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md)
- **Architecture Blueprint:** [`architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md`](../architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md)
- **Marp Presentation Deck:** [`slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md`](../slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md)
- **FinOps & Teardown Cheatsheet:** [`cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md`](../cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md)
