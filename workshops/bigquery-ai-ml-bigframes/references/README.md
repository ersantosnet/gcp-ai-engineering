# Official BigQuery AI, ML, Unstructured Data & BigFrames Reference Documentation Index

Official Google Cloud BigQuery AI, BigQuery ML, Unstructured Data Processing, Vector Search, BigFrames, Lakehouse, MLOps Governance, and Managed MCP documentation supporting the **BigQuery AI, Machine Learning, Unstructured Data & BigFrames Mastery Workshop**. Pages are organized by curriculum module and engineering topic so participants and instructors can jump directly from any lesson or cheatsheet to the authoritative product guide or SQL reference.

- **Workshop home:** [`../README.md`](../README.md)
- **Instructor guide:** [`../INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md)
- **Reference hubs:** [`lectures/`](../lectures/README.md) | [`architectures/`](../architectures/README.md) | [`cheatsheets/`](../cheatsheets/README.md) | [`slides/`](../slides/README.md)
- **Runtime & Showcase:** [`infra/README.md`](../infra/README.md) | [`studio/README.md`](../studio/README.md) | [`00_setup_and_bigquery_ai_compass.ipynb`](../00_setup_and_bigquery_ai_compass.ipynb)

## Module 01: Generative AI & Managed LLM SQL (`01_generative_ai_and_managed_sql`)

### Architecture Guides, Connections & FinOps

| Documentation Page | When to Consult |
| :--- | :--- |
| [BigQuery AI Introduction](https://docs.cloud.google.com/bigquery/docs/ai-introduction) | Start here in `01.1` for the unified architecture of generative AI, foundation models, and warehouse-native ML in BigQuery. |
| [AI Application Overview](https://docs.cloud.google.com/bigquery/docs/ai-application-overview) | Reference in `01.1` when mapping end-to-end enterprise AI applications onto BigQuery SQL, BigFrames, and Vertex AI. |
| [Generative AI Overview](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview) | Core conceptual guide covering managed `AI.*` functions, remote models, and multimodal generative workflows across Module `01`. |
| [Choose a Text Generation Function](https://docs.cloud.google.com/bigquery/docs/choose-text-generation-function) | Consult in `01.2` and Cheatsheet `01` when deciding between `AI.GENERATE`, `AI.GENERATE_TEXT`, `AI.GENERATE_TABLE`, and typed scalars. |
| [Choose an ML Text Function](https://docs.cloud.google.com/bigquery/docs/choose-ml-text-function) | Reference in `01.2` to compare legacy `ML.GENERATE_TEXT` workflows against modern `AI.*` managed operators. |
| [Default Connections in BigQuery](https://docs.cloud.google.com/bigquery/docs/default-connections) | Read in `01.1` to understand end-user credential routing (and why omitting `connection_id` replaces deprecated `'DEFAULT'` strings). |
| [Create a Cloud Resource Connection](https://docs.cloud.google.com/bigquery/docs/create-cloud-resource-connection) | Follow in `01.1` and `infra/` setup when provisioning `bq_ai_conn` and granting least-privilege IAM roles to its connection service account. |
| [BigQuery ML Remote Model Tutorial](https://docs.cloud.google.com/bigquery/docs/bigquery-ml-remote-model-tutorial) | Walkthrough for registering and invoking Vertex AI remote models from GoogleSQL in `01.1`. |
| [Generate Text with Gemini Tutorial](https://docs.cloud.google.com/bigquery/docs/generate-text-tutorial-gemini) | Hands-on Gemini SQL reference supporting `01.1` and `01.2` retail review enrichment. |
| [Generate Structured Tables (`AI.GENERATE_TABLE`) Guide](https://docs.cloud.google.com/bigquery/docs/generate-table) | Consult in `01.2` for schema-enforced structured extraction into typed relational columns. |
| [Control Generative AI Costs](https://docs.cloud.google.com/bigquery/docs/control-genai-costs) | Core FinOps guide for `01.4` and Cheatsheet `06` covering `AI.COUNT_TOKENS`, batch caps, and model tiering. |
| [Optimize AI Functions](https://docs.cloud.google.com/bigquery/docs/optimize-ai-functions) | Read in `01.4` for `optimization_mode => 'MINIMIZE_COST'` distillation over `AI.IF` and `AI.CLASSIFY` with precomputed embeddings. |
| [Pipe Syntax Guide](https://docs.cloud.google.com/bigquery/docs/pipe-syntax-guide) | Follow in `01.3` to refactor nested subqueries into linear `\|>` SQL pipelines. |

### GoogleSQL Generative AI, Remote Model & Pipe Syntax References

| Documentation Page | When to Consult |
| :--- | :--- |
| [`AI.GENERATE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate) | Authoritative syntax for `output_schema`, `endpoint`, `max_error_ratio`, and multimodal prompt tuples in `01.2`. |
| [`AI.GENERATE_BOOL` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-bool) | Scalar boolean extraction syntax used in `01.2` predicate enrichment. |
| [`AI.GENERATE_INT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-int) | Scalar integer extraction syntax for ratings, counts, and severity levels in `01.2`. |
| [`AI.GENERATE_DOUBLE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-double) | Scalar floating-point extraction syntax for confidence scores and financial figures in `01.2`. |
| [`AI.GENERATE_TEXT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-text) | Table-valued generation syntax for explicit Vertex AI remote models in `01.2`. |
| [`AI.IF` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-if) | Single-`STRUCT` semantic filter and join operator (`WHERE AI.IF((...))`) covered in `01.3`. |
| [`AI.CLASSIFY` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-classify) | Zero-shot taxonomy classification and `GROUP BY` operator covered in `01.3` and `01.4`. |
| [`AI.SCORE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-score) | Single-`STRUCT` rubric-based ranking operator (`ORDER BY AI.SCORE((...))`) covered in `01.3`. |
| [`AI.AGG` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-agg) | Cross-row generative aggregation (`<= 1,000` groups / `10,000`-token output guard) covered in `01.3`. |
| [`AI.TRANSLATE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-translate) | GA zero-DDL scalar translation operator using end-user credentials in `01.3` and Tab 1 of Showcase Studio. |
| [`AI.COUNT_TOKENS` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-count-tokens) | Pre-flight prompt token estimation reference for `01.4` FinOps gating. |
| [`CREATE MODEL` for Vertex AI Remote Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model) | Base DDL reference for Gemini and Vertex AI remote models in `01.1`. |
| [`CREATE MODEL` for HTTPS Endpoint Remote Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-https) | Reference for binding custom HTTPS Vertex AI prediction endpoints in `01.1`. |
| [`CREATE MODEL` for Open Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-open) | DDL reference for partner and open-weight models hosted on Vertex AI in `01.1`. |
| [`CREATE MODEL` for Tuned Remote Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-tuned) | Reference for invoking supervised-tuned Gemini model endpoints from BigQuery SQL in `01.1`. |
| [Pipe Syntax Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/pipe-syntax) | Complete operator specification (`\|> EXTEND`, `\|> WHERE`, `\|> AGGREGATE`, `\|> CALL`, `\|> SET/DROP/RENAME`) for `01.3`. |

## Module 02: Unstructured Data & Multimodal Processing (`02_unstructured_and_multimodal_processing`)

### Object Tables, `ObjectRef` & Multimodal Guides

| Documentation Page | When to Consult |
| :--- | :--- |
| [Analyze Multimodal Data in BigQuery](https://docs.cloud.google.com/bigquery/docs/analyze-multimodal-data) | Primary architectural guide for `02.1` and `02.3` combining structured columns with GCS PDFs, images, and audio. |
| [Multimodal Data SQL Tutorial](https://docs.cloud.google.com/bigquery/docs/multimodal-data-sql-tutorial) | Step-by-step SQL tutorial for querying structured tables alongside `ObjectRef` media in `02.1` and `02.3`. |
| [Object Tables Introduction](https://docs.cloud.google.com/bigquery/docs/object-table-introduction) | Conceptual overview of read-only BigLake Object Tables over Cloud Storage buckets in `02.1`. |
| [Create and Query Object Tables](https://docs.cloud.google.com/bigquery/docs/object-tables) | DDL and metadata-caching reference for provisioning Object Tables in `02.1`. |
| [`ObjectRef` Columns Guide](https://docs.cloud.google.com/bigquery/docs/objectref-columns) | Reference for storing `ObjectRef` and `ARRAY<ObjectRef>` values inside standard BigQuery tables in `02.1`. |
| [Work with `ObjectRef` Values](https://docs.cloud.google.com/bigquery/docs/work-with-objectref) | Operational guide for delegated access, authorizer connections, and runtime URLs in `02.1`. |
| [`ObjectRef` Functions Reference (`OBJ.*`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/objectref_functions) | Exact syntax for `OBJ.MAKE_REF`, `OBJ.FETCH_METADATA`, `OBJ.GET_ACCESS_URL`, `OBJ.GET_READ_URL`, and `OBJ.LIST` in `02.1`. |
| [Choose a Document Processing Function](https://docs.cloud.google.com/bigquery/docs/choose-document-processing-function) | Decision matrix comparing `AI.PARSE_DOCUMENT`, `ML.PROCESS_DOCUMENT`, and `AI.GENERATE_TEXT` in `02.2`. |

### Document AI, Cloud AI Services, Image SQL & Python UDFs

| Documentation Page | When to Consult |
| :--- | :--- |
| [`AI.PARSE_DOCUMENT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-parse-document) | GA scalar layout parser (`layout-v1` vs. `raw-docai`, `bq-created-layout-parser`, `130`-page limit, `europe-west2`/`europe-west6` exclusion) in `02.2`. |
| [`AI.CHUNK_DOCUMENT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-chunk-document) | GA semantic chunker chaining directly off `raw-docai` `AS parsed_document` output in `02.2` and `03.5`. |
| [`CREATE MODEL` for Cloud AI Services](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-service) | DDL syntax for `CLOUD_AI_DOCUMENT_V1`, `CLOUD_AI_VISION_V1`, `CLOUD_AI_SPEECH_TO_TEXT_V2`, `CLOUD_AI_TRANSLATE_V3`, and `CLOUD_AI_NATURAL_LANGUAGE_V1` in `02.4`. |
| [`ML.PROCESS_DOCUMENT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-process-document) | Specialized Document AI form parser reference and GA fallback pattern in `02.2` and `02.4`. |
| [`ML.ANNOTATE_IMAGE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-annotate-image) | Cloud Vision API labeling, OCR, and landmark extraction over Object Tables in `02.4`. |
| [`ML.TRANSCRIBE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-transcribe) | Speech-to-Text batch transcription for claims call-center WAV files in `02.4`. |
| [`ML.TRANSLATE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-translate) | Cloud Translation v3 remote-model batch translation reference (`roles/cloudtranslate.user`) in `02.4`. |
| [`ML.UNDERSTAND_TEXT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-understand-text) | Cloud Natural Language entity and sentiment analysis reference in `02.4`. |
| [`ML.DECODE_IMAGE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-decode-image) | Decodes compressed JPEG/PNG Object Table blobs into numeric RGB tensors in `02.3`. |
| [`ML.RESIZE_IMAGE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-resize-image) | Resizes decoded image tensors inside SQL before imported TensorFlow/ONNX inference in `02.3`. |
| [`ML.CONVERT_COLOR_SPACE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-convert-color-space) | Converts image tensors between RGB, HSV, YIQ, and grayscale color spaces in `02.3`. |
| [`ML.CONVERT_IMAGE_TYPE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-convert-image-type) | Normalizes pixel tensor dtypes (`FLOAT32` / `UINT8`) in `02.3`. |
| [Python User-Defined Functions in BigQuery](https://docs.cloud.google.com/bigquery/docs/user-defined-functions-python) | Persistent dataset-scoped `LANGUAGE python` UDF reference (`CREATE TEMP FUNCTION` unsupported) in `02.4`. |
| [Pre-Installed Python Libraries for BigQuery UDFs](https://docs.cloud.google.com/bigquery/docs/python-libraries) | Supported package catalog and GCS wheel packaging for persistent Python UDFs in `02.4`. |
| [BigQuery Remote Functions](https://docs.cloud.google.com/bigquery/docs/remote-functions) | Cloud Run HTTPS Remote Function architecture for external APIs and custom binaries in `02.4`. |
| [Object Table Remote Functions Guide](https://docs.cloud.google.com/bigquery/docs/object-table-remote-function) | Pattern for invoking Cloud Run Remote Functions over Object Table `ObjectRef` rows in `02.4`. |
| [Remote Functions Translation Tutorial](https://docs.cloud.google.com/bigquery/docs/remote-functions-translation-tutorial) | End-to-end Cloud Run Remote Function deployment walkthrough referenced in `02.4`. |

## Module 03: Embeddings, Vector Search & Two-Stage RAG (`03_embeddings_vector_search_and_rag`)

### Embeddings & Autonomous Vector Generation

| Documentation Page | When to Consult |
| :--- | :--- |
| [Generate Text Embeddings Guide](https://docs.cloud.google.com/bigquery/docs/generate-text-embedding) | Core workflow for text vectorization (`text-embedding-005`, `gemini-embedding-2`) in `03.1`. |
| [Generate Multimodal Embeddings Guide](https://docs.cloud.google.com/bigquery/docs/generate-multimodal-embeddings) | Cross-modal vector generation over text, PDFs, charts, and images in `03.1`. |
| [Generate Visual Content Embeddings Guide](https://docs.cloud.google.com/bigquery/docs/generate-visual-content-embedding) | Dedicated visual catalog embedding patterns (`multimodalembedding@001`) in `03.1`. |
| [Generate Text Embeddings with Open Models Tutorial](https://docs.cloud.google.com/bigquery/docs/generate-text-embedding-tutorial-open-models) | Open-weight embedding model deployment and invocation tutorial in `03.1`. |
| [Iterate `GENERATE_EMBEDDING` Calls](https://docs.cloud.google.com/bigquery/docs/iterate-generate-embedding-calls) | Batching and error-recovery pattern for large-scale embedding backfills in `03.1`. |
| [Autonomous Embedding Generation](https://docs.cloud.google.com/bigquery/docs/autonomous-embedding-generation) | `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)` incremental sync guide for `03.2`. |
| [`AI.EMBED` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-embed) | Scalar embedding function syntax used in `03.1`, `03.2`, and `VECTOR_SEARCH` query vectors. |
| [`AI.GENERATE_EMBEDDING` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-embedding) | Table-valued embedding syntax for explicit remote models in `03.1`. |
| [`ML.GENERATE_EMBEDDING` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-embedding) | Legacy and imported-model (ONNX/TF) embedding TVF syntax in `03.1`. |
| [`CREATE MODEL` for Embedding MaaS Endpoints](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-embedding-maas) | DDL reference for Vertex AI embedding Model-as-a-Service endpoints in `03.1`. |

### Vector Indexes, AI Indexes, Lexical Search & Two-Stage RAG

| Documentation Page | When to Consult |
| :--- | :--- |
| [AI Index Overview](https://docs.cloud.google.com/bigquery/docs/ai-index-overview) | Managed semantic indexing concepts and mutual-exclusion rules vs. `VECTOR INDEX` in `03.2`. |
| [Create and Manage AI Indexes](https://docs.cloud.google.com/bigquery/docs/ai-index) | DDL and operational workflow for `CREATE AI INDEX` in `03.2`. |
| [`INFORMATION_SCHEMA.AI_INDEXES`](https://docs.cloud.google.com/bigquery/docs/information-schema-ai-indexes) | Inspects managed AI Index build state, coverage, and refresh status in `03.2` and `08.3`. |
| [`INFORMATION_SCHEMA.AI_INDEX_COLUMNS`](https://docs.cloud.google.com/bigquery/docs/information-schema-ai-index-columns) | Lists indexed columns attached to each AI Index in `03.2`. |
| [Vector Index Introduction](https://docs.cloud.google.com/bigquery/docs/vector-index-intro) | Architecture comparison of `IVF` vs. Google ScaNN `TREE_AH` vector indexes in `03.3`. |
| [Create and Manage Vector Indexes](https://docs.cloud.google.com/bigquery/docs/vector-index) | DDL reference including `STORING(...)` payload columns and `distance_type` options in `03.3`. |
| [Vector Index Text Search Tutorial](https://docs.cloud.google.com/bigquery/docs/vector-index-text-search-tutorial) | End-to-end indexed text similarity search tutorial in `03.3`. |
| [`VECTOR_INDEX` System Functions](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/vectorindex_functions) | Operational inspection functions for vector index statistics in `03.3` and `08.3`. |
| [`INFORMATION_SCHEMA.VECTOR_INDEXES`](https://docs.cloud.google.com/bigquery/docs/information-schema-vector-indexes) | Monitors `index_status` and `coverage_percentage` (`>= 95%` health threshold) in `03.3` and `08.3`. |
| [`INFORMATION_SCHEMA.VECTOR_INDEX_COLUMNS`](https://docs.cloud.google.com/bigquery/docs/information-schema-vector-index-columns) | Audits indexed vector and `STORING()` payload columns in `03.3`. |
| [`INFORMATION_SCHEMA.VECTOR_INDEX_OPTIONS`](https://docs.cloud.google.com/bigquery/docs/information-schema-vector-index-options) | Verifies `index_type`, `distance_type`, and partition counts in `03.3`. |
| [Vector Search Introduction](https://docs.cloud.google.com/bigquery/docs/vector-search-intro) | Core retrieval trade-offs (`top_k`, `fraction_lists_to_search`, `use_brute_force`) in `03.4`. |
| [Perform Vector Search](https://docs.cloud.google.com/bigquery/docs/vector-search) | Detailed `VECTOR_SEARCH` batch, single-query, and hybrid `lexical_search_columns` guide in `03.4`. |
| [Search Introduction](https://docs.cloud.google.com/bigquery/docs/search-intro) | Conceptual foundation for BigQuery inverted lexical search over structured and JSON columns in `03.3`. |
| [Search Indexed Data](https://docs.cloud.google.com/bigquery/docs/search) | Exact keyword and log-lookup query patterns complementing dense embeddings in `03.3`. |
| [Create and Manage Search Indexes](https://docs.cloud.google.com/bigquery/docs/search-index) | DDL for `CREATE SEARCH INDEX` with `LOG_ANALYZER`, `NO_OP_ANALYZER`, and `PATTERN_ANALYZER` in `03.3`. |
| [Search Resources & Sizing](https://docs.cloud.google.com/bigquery/docs/search-resources) | Storage overhead and indexing quota planning for lexical search indexes in `03.3`. |
| [Text Analysis & Search Guide](https://docs.cloud.google.com/bigquery/docs/text-analysis-search) | Practical analyzer tuning for tickers, SKUs, and filing codes in `03.3`. |
| [Text Analysis Concepts Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/text-analysis) | Specification of delimiters, regex patterns, and token filters in `03.3`. |
| [Text Analysis Functions (`TEXT_ANALYZE`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/text-analysis-functions) | Exact `TEXT_ANALYZE` function syntax for debugging tokenization in `03.3`. |
| [Search Functions (`SEARCH`, `VECTOR_SEARCH`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/search_functions) | Standard SQL syntax reference for both lexical `SEARCH` and hybrid `VECTOR_SEARCH` in `03.3` and `03.4`. |
| [Semantic Analysis in BigQuery](https://docs.cloud.google.com/bigquery/docs/semantic-analysis) | Guide connecting embeddings, `AI.SIMILARITY`, and semantic retrieval patterns in `03.4`. |
| [`AI.SEARCH` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-search) | High-level semantic search TVF requiring an autonomous embedding column or `CREATE AI INDEX` in `03.4`. |
| [`AI.SIMILARITY` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-similarity) | Zero-index scalar cosine similarity for small corpora and sanity checks in `03.2` and `03.4`. |
| [`AI.RANK` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-rank) | GA cross-encoder reranker (`AI.RANK(TABLE t, 'col', 'query', top_n => 5)`) for Stage 2 RAG precision in `03.4` and `03.5`. |
| [End-to-End PDF RAG Pipeline Guide](https://docs.cloud.google.com/bigquery/docs/rag-pipeline-pdf) | Complete blueprint tying GCS PDFs, `AI.PARSE_DOCUMENT`, `AI.CHUNK_DOCUMENT`, `VECTOR_SEARCH`, `AI.RANK`, and `AI.GENERATE` together in `03.5`. |

## Module 04: BigQuery ML & Tabular Foundation Models (`04_bigquery_ml_and_foundation_models`)

### Core BQML Guides, `TabFM 1.1`, XAI & Tutorials

| Documentation Page | When to Consult |
| :--- | :--- |
| [BigQuery ML Introduction](https://docs.cloud.google.com/bigquery/docs/bqml-introduction) | Master overview of in-warehouse model training, evaluation, and inference in `04.1`. |
| [BigQuery ML Model Overview](https://docs.cloud.google.com/bigquery/docs/model-overview) | Complete taxonomy of supported supervised, unsupervised, imported, and foundation model types in `04.1`. |
| [Create a Machine Learning Model Guide](https://docs.cloud.google.com/bigquery/docs/create-machine-learning-model) | Workflow reference for SQL model creation, data splits, and option tuning in `04.1`. |
| [Create an ML Model in the Console](https://docs.cloud.google.com/bigquery/docs/create-machine-learning-model-console) | Interactive BigQuery Studio guidance for inspecting training curves and confusion matrices in `04.1`. |
| [End-to-End BQML User Journey](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-e2e-journey) | Step-by-step map from feature engineering through evaluation and serving across Module `04`. |
| [Feature Preprocessing Introduction](https://docs.cloud.google.com/bigquery/docs/transform-intro) | Explains automatic vs. manual preprocessing inside BigQuery ML in `04.1`. |
| [Leakage-Free `TRANSFORM` Clause Guide](https://docs.cloud.google.com/bigquery/docs/bigqueryml-transform) | Critical guide ensuring scalers, imputers, and encoders fit strictly on training rows in `04.1`. |
| [Linear Regression Tutorial](https://docs.cloud.google.com/bigquery/docs/linear-regression-tutorial) | Classical GLM regression baseline walkthrough in `04.1`. |
| [Logistic Regression Prediction Tutorial](https://docs.cloud.google.com/bigquery/docs/logistic-regression-prediction) | Classical calibrated binary classification walkthrough in `04.1`. |
| [Boosted Tree Classifier Tutorial](https://docs.cloud.google.com/bigquery/docs/boosted-tree-classifier-tutorial) | Primary GA gradient-boosted tabular baseline and `TabFM 1.1` benchmark reference in `04.2` and `04.3`. |
| [Hyperparameter Tuning Tutorial](https://docs.cloud.google.com/bigquery/docs/hyperparameter-tuning-tutorial) | Managed `NUM_TRIALS` and Vizier hyperparameter search walkthrough in `04.2`. |
| [Tune and Evaluate Models Guide](https://docs.cloud.google.com/bigquery/docs/tune-evaluate) | Best practices for validation splits, early stopping, and metric selection in `04.2`. |
| [Evaluation Overview](https://docs.cloud.google.com/bigquery/docs/evaluate-overview) | Reference for classification, regression, clustering, and recommender metrics in `04.1`–`04.5`. |
| [Inference Overview](https://docs.cloud.google.com/bigquery/docs/inference-overview) | Comprehensive guide to batch SQL scoring across native, remote, and imported models in `04.1`–`04.5`. |
| [`TabFM` Tabular Foundation Model Overview](https://docs.cloud.google.com/bigquery/docs/tabfm-model) | Zero-shot `TabFM 1.1` capabilities, hard caps (`<= 128` cols, `<= 80,000` rows, `<= 10` classes, `n_ensembles 1..32`), and Preview caveats in `04.3`. |
| [Explainable AI (XAI) Overview](https://docs.cloud.google.com/bigquery/docs/xai-overview) | TreeSHAP, Integrated Gradients, and Sampled Shapley feature attribution methods in `04.4`. |
| [Contribution Analysis Overview](https://docs.cloud.google.com/bigquery/docs/contribution-analysis) | Multi-dimensional metric shift attribution for summable and ratio KPIs in `04.4`. |
| [Get Contribution Analysis Insights](https://docs.cloud.google.com/bigquery/docs/get-contribution-analysis-insights) | Tutorial querying `ML.GET_INSIGHTS` over summable metrics in `04.4`. |
| [Get Contribution Analysis Insights (Sum-Ratio)](https://docs.cloud.google.com/bigquery/docs/get-contribution-analysis-insights-sum-ratio) | Tutorial attributing shifts in ratio metrics (e.g., conversion rate, readmission rate) in `04.4`. |
| [K-Means Clustering Tutorial](https://docs.cloud.google.com/bigquery/docs/kmeans-tutorial) | Unsupervised customer and cohort segmentation tutorial in `04.5`. |
| [Matrix Factorization (Explicit Feedback) Tutorial](https://docs.cloud.google.com/bigquery/docs/bigqueryml-mf-explicit-tutorial) | Collaborative filtering over explicit star ratings (`media_user_ratings`) in `04.5`. |
| [Matrix Factorization (Implicit Feedback) Tutorial](https://docs.cloud.google.com/bigquery/docs/bigqueryml-mf-implicit-tutorial) | Implicit engagement recommender training (`WALS`) in `04.5`. |
| [Object Table Inference Guide](https://docs.cloud.google.com/bigquery/docs/object-table-inference) | Running imported TensorFlow/ONNX vision models directly over GCS Object Tables in `04.5`. |
| [Inference Tutorial: ResNet](https://docs.cloud.google.com/bigquery/docs/inference-tutorial-resnet) | Imported ResNet image classification over Object Tables in `04.5`. |
| [Inference Tutorial: MobileNet](https://docs.cloud.google.com/bigquery/docs/inference-tutorial-mobilenet) | Lightweight MobileNet image inference in BigQuery slots in `04.5`. |
| [Predictions with Imported TensorFlow Models](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-imported-tensorflow-models) | Loading SavedModel artifacts from GCS for in-warehouse scoring in `04.5`. |
| [Predictions with PyTorch Models in ONNX Format](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-pytorch-models-in-onnx-format) | Exporting PyTorch models to ONNX and scoring via `ML.PREDICT` in `04.5`. |
| [Predictions with Scikit-Learn Models in ONNX Format](https://docs.cloud.google.com/bigquery/docs/making-predictions-with-sklearn-models-in-onnx-format) | Importing `skl2onnx` pipelines into BigQuery for petabyte batch scoring in `04.5`. |
| [Generate Embeddings with TensorFlow Models](https://docs.cloud.google.com/bigquery/docs/generate-embedding-with-tensorflow-models) | Computing custom vector embeddings using imported TensorFlow models in `04.5`. |
| [Generate Embeddings with ONNX Models](https://docs.cloud.google.com/bigquery/docs/generate-embeddings-onnx-format) | Computing custom embeddings using imported ONNX encoders in `04.5`. |

### `CREATE MODEL` DDL Syntax Reference

| Documentation Page | When to Consult |
| :--- | :--- |
| [`CREATE MODEL` General Syntax](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create) | Core DDL structure, `TRANSFORM(...)` placement, and shared training options in `04.1`. |
| [`CREATE MODEL` for Generalized Linear Models (`GLM`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-glm) | `LINEAR_REG` and `LOGISTIC_REG` regularization, class weights, and solver options in `04.1`. |
| [`CREATE MODEL` for Boosted Trees](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-boosted-tree) | `BOOSTED_TREE_CLASSIFIER` and `BOOSTED_TREE_REGRESSOR` tree-depth, subsampling, and Dart/GBTree options in `04.2`. |
| [`CREATE MODEL` for Random Forest](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-random-forest) | `RANDOM_FOREST_CLASSIFIER` and `RANDOM_FOREST_REGRESSOR` bagged ensemble DDL in `04.2`. |
| [`CREATE MODEL` for Deep Neural Networks (`DNN`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-dnn-models) | `DNN_CLASSIFIER`, `DNN_REGRESSOR`, and `DNN_LINEAR_COMBINED_*` options in `04.2`. |
| [`CREATE MODEL` for Wide-and-Deep Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-wnd-models) | Joint memorization + generalization DDL for sparse categorical crosses in `04.2`. |
| [`CREATE MODEL` for AutoML Tables](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-automl) | `AUTOML_CLASSIFIER` and `AUTOML_REGRESSOR` budget and optimization objective options in `04.2`. |
| [`CREATE MODEL` for `TRANSFORM_ONLY`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-transform) | Standalone reusable feature-engineering model DDL paired with `ML.TRANSFORM` in `04.1` and `08.1`. |
| [`CREATE MODEL` for Contribution Analysis](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-contribution-analysis) | `CONTRIBUTION_ANALYSIS` model options (`contribution_metric`, `dimension_id_cols`, `is_test_col`) in `04.4`. |
| [`CREATE MODEL` for K-Means](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-kmeans) | `KMEANS` cluster initialization, distance type, and `num_clusters` DDL in `04.5`. |
| [`CREATE MODEL` for PCA](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-pca) | `PCA` principal component dimensionality reduction options in `04.5`. |
| [`CREATE MODEL` for Autoencoder](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-autoencoder) | `AUTOENCODER` hidden layer bottleneck and reconstruction anomaly DDL in `04.5`. |
| [`CREATE MODEL` for Matrix Factorization](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-matrix-factorization) | `MATRIX_FACTORIZATION` explicit and implicit (`WALS`) recommender options in `04.5`. |
| [`CREATE MODEL` for Imported ONNX Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-onnx) | Importing Scikit-Learn and PyTorch `.onnx` graphs from GCS in `04.5`. |
| [`CREATE MODEL` for Imported TensorFlow Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-tensorflow) | Importing SavedModel directories from GCS in `04.5`. |
| [`CREATE MODEL` for Imported TensorFlow Lite Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-tflite) | Importing compact `.tflite` models for low-overhead warehouse scoring in `04.5`. |
| [`CREATE MODEL` for Imported XGBoost Models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-xgboost) | Importing externally trained XGBoost boosters from GCS in `04.5`. |

### Manual Preprocessing Functions (`TRANSFORM` Clause)

| Documentation Page | When to Consult |
| :--- | :--- |
| [`ML.IMPUTER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-imputer) | Leakage-free median, mean, or most-frequent missing-value imputation in `04.1`. |
| [`ML.STANDARD_SCALER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-standard-scaler) | Zero-mean, unit-variance numeric standardization inside `TRANSFORM(...)` in `04.1`. |
| [`ML.MIN_MAX_SCALER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-min-max-scaler) | Rescales numeric features to `[0, 1]` inside `TRANSFORM(...)` in `04.1`. |
| [`ML.MAX_ABS_SCALER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-max-abs-scaler) | Scales sparse numeric features by maximum absolute value without centering in `04.1`. |
| [`ML.ROBUST_SCALER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-robust-scaler) | Median/IQR outlier-resistant numeric scaling for heavy-tailed financial features in `04.1`. |
| [`ML.NORMALIZER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-normalizer) | Row-wise p-norm vector normalization for feature arrays in `04.1`. |
| [`ML.LP_NORM`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-lp-norm) | Computes Lp norms across numeric feature arrays in `04.1`. |
| [`ML.ONE_HOT_ENCODER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-one-hot-encoder) | Categorical one-hot encoding with frequency/top-k bounds inside `TRANSFORM(...)` in `04.1`. |
| [`ML.MULTI_HOT_ENCODER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-multi-hot-encoder) | Encodes `ARRAY<STRING>` multi-label tags inside `TRANSFORM(...)` in `04.1`. |
| [`ML.LABEL_ENCODER`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-label-encoder) | Maps string categories to dense integer indices inside `TRANSFORM(...)` in `04.1`. |
| [`ML.BUCKETIZE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-bucketize) | Explicit split-boundary binning of continuous columns in `04.1`. |
| [`ML.QUANTILE_BUCKETIZE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-quantile-bucketize) | Equal-frequency quantile decile/quartile binning inside `TRANSFORM(...)` in `04.1`. |
| [`ML.HASH_BUCKETIZE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-hash-bucketize) | Hashing trick for high-cardinality IDs and zip codes in `04.1`. |
| [`ML.FEATURE_CROSS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-feature-cross) | Generates interaction crosses between categorical features for linear/Wide-and-Deep models in `04.2`. |
| [`ML.POLYNOMIAL_EXPAND`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-polynomial-expand) | Expands numeric features into higher-order polynomial interactions in `04.2`. |
| [`ML.NGRAMS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ngrams) | Builds token n-gram arrays for text features inside BQML in `04.1`. |
| [`ML.BAG_OF_WORDS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-bag-of-words) | Term-frequency sparse map encoding over token arrays in `04.1`. |
| [`ML.TF_IDF`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-tf-idf) | Inverse document frequency weighting for sparse text classification in `04.1`. |

### Evaluation, Diagnostics, Inference, XAI & Causal SQL Syntax

| Documentation Page | When to Consult |
| :--- | :--- |
| [`ML.DESCRIBE_DATA`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-describe-data) | Pre-training data profiling (nulls, quantiles, top categories) in `04.1`. |
| [`ML.FEATURE_INFO`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-feature) | Inspects feature distributions recorded during `CREATE MODEL` in `04.1`. |
| [`ML.TRAINING_INFO`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-train) | Audits per-iteration training/eval loss curves and learning rates in `04.1` and `04.2`. |
| [`ML.TRIAL_INFO`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-trial-info) | Compares Vizier hyperparameter tuning trials and winning configs in `04.2`. |
| [`ML.WEIGHTS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-weights) | Inspects linear/logistic model coefficients in `04.1`. |
| [`ML.ADVANCED_WEIGHTS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-advanced-weights) | Standard errors and p-values for GLM coefficient inference in `04.1`. |
| [`ML.FEATURE_IMPORTANCE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-importance) | Tree split-gain and cover feature importance rankings in `04.2`. |
| [`ML.EVALUATE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-evaluate) | Held-out model evaluation metrics (`roc_auc`, `log_loss`, `r2_score`, `mean_squared_error`) in `04.1`–`04.5`. |
| [`ML.CONFUSION_MATRIX`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-confusion) | Threshold-aware confusion matrix auditing for classification models in `04.1` and `04.2`. |
| [`ML.ROC_CURVE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-roc) | Threshold sweep (`recall`, `false_positive_rate`) for cost-sensitive decision tuning in `04.2`. |
| [`ML.PREDICT`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-predict) | Batch SQL scoring over native, imported, and unsupervised models in `04.1`–`04.5`. |
| [`ML.TRANSFORM`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-transform) | Applies `TRANSFORM` or `TRANSFORM_ONLY` feature preprocessing graphs in `04.1` and `08.1`. |
| [`AI.PREDICT` (`TabFM 1.1`) Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-predict) | Zero-shot tabular foundation model inference (positional training/prediction inputs, `label_col`, `n_ensembles`) in `04.3`. |
| [`AI.EVALUATE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-evaluate) | Evaluates zero-shot `TabFM 1.1` and `TimesFM` predictions against ground truth in `04.3` and `05.1`. |
| [`ML.EXPLAIN_PREDICT`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-explain-predict) | Local row-level Shapley / IG feature attributions in `04.4`. |
| [`ML.GLOBAL_EXPLAIN`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-global-explain) | Global aggregated feature attributions across model predictions in `04.4`. |
| [`AI.KEY_DRIVERS` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-key-drivers) | Zero-DDL segment driver discovery (`interest_label_col => '...'`) in `04.4`. |
| [`ML.GET_INSIGHTS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-get-insights) | Queries segment attributions produced by `CONTRIBUTION_ANALYSIS` models in `04.4`. |
| [`AI.CAUSAL_EFFECT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-causal-effect) | Counterfactual causal impact estimation (`intervention_timestamp => TIMESTAMP '...'`) in `04.4`. |
| [`ML.CENTROIDS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-centroids) | Inspects learned `KMEANS` cluster centers in `04.5`. |
| [`ML.DISTANCE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-distance) | Computes Euclidean, Cosine, or Manhattan distance between vectors in `04.5`. |
| [`ML.PRINCIPAL_COMPONENTS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-principal-components) | Inspects `PCA` eigenvectors and loading weights in `04.5`. |
| [`ML.PRINCIPAL_COMPONENT_INFO`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-principal-component-info) | Reports explained variance ratio per `PCA` component in `04.5`. |
| [`ML.RECONSTRUCTION_LOSS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-reconstruction-loss) | Computes autoencoder reconstruction error for anomaly scoring in `04.5`. |
| [`ML.RECOMMEND`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-recommend) | Generates user-item recommendations from `MATRIX_FACTORIZATION` models in `04.5`. |
| [ML Evaluation Metrics Reference (`ML.*_METRICS`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-metrics) | Standalone metric functions (`ML.BINARY_CLASSIFICATION_METRICS`, `ML.REGRESSION_METRICS`, etc.) in `04.2` and `04.3`. |
| [`ML.CORRELATION` / Distance Stats Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-correlation) | Feature correlation diagnostics for multicollinearity checks in `04.1`. |
| [`ML.GENERATE_TEXT` Legacy Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-text) | Historical remote-model text generation syntax referenced when migrating legacy BQML scripts. |
| [`ML.GENERATE_TABLE` Legacy Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-table) | Historical remote-model structured generation TVF syntax referenced alongside `AI.GENERATE_TABLE`. |

## Module 05: Time-Series Forecasting & Anomaly Detection (`05_time_series_forecasting_and_anomalies`)

### Zero-Shot `TimesFM` & Parametric `ARIMA_PLUS` Guides

| Documentation Page | When to Consult |
| :--- | :--- |
| [Forecasting Overview](https://docs.cloud.google.com/bigquery/docs/forecasting-overview) | Compares zero-shot `TimesFM` (`AI.FORECAST`) against parametric `ARIMA_PLUS` / `ARIMA_PLUS_XREG` in `05.1` and `05.3`. |
| [End-to-End Forecasting User Journey](https://docs.cloud.google.com/bigquery/docs/e2e-journey-forecast) | Complete production workflow from data preparation through anomaly alerting in Module `05`. |
| [`TimesFM` Foundation Model Overview](https://docs.cloud.google.com/bigquery/docs/timesfm-model) | Capabilities and model selection between `TimesFM 2.5` (univariate) and `TimesFM 3.0` (multivariate covariates) in `05.1`–`05.2`. |
| [`TimesFM` Univariate Forecasting Tutorial](https://docs.cloud.google.com/bigquery/docs/timesfm-time-series-forecasting-tutorial) | Step-by-step zero-shot forecasting walkthrough with `AI.FORECAST` in `05.1`. |
| [`TimesFM` Anomaly Detection Tutorial](https://docs.cloud.google.com/bigquery/docs/timesfm-anomaly-detection-tutorial) | Zero-DDL anomaly alerting over historical and target windows using `AI.DETECT_ANOMALIES` in `05.1`. |
| [`TimesFM` Multivariate Single-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/timesfm-multivariate-single-time-series-forecasting-tutorial) | Single-table covariate structure (`target_cols`, `past_covariate_cols`, `future_covariate_cols`) in `05.2`. |
| [`TimesFM` Multivariate Multi-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/timesfm-multivariate-multi-time-series-forecasting-tutorial) | Parallel multivariate forecasting across `id_cols` energy substations in `05.2`. |
| [Anomaly Detection Overview](https://docs.cloud.google.com/bigquery/docs/anomaly-detection-overview) | Compares time-series anomaly detection against unsupervised tabular clustering/autoencoders in `05.1` and `05.4`. |
| [Time-Series Anomaly Detection Tutorial](https://docs.cloud.google.com/bigquery/docs/time-series-anomaly-detection-tutorial) | Parametric `ML.DETECT_ANOMALIES` workflow over `ARIMA_PLUS` models in `05.4`. |
| [`ARIMA_PLUS` Single Time-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/arima-single-time-series-forecasting-tutorial) | Foundational univariate `ARIMA_PLUS` training and GA fallback walkthrough in `05.3`. |
| [`ARIMA_PLUS` Multiple Time-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/arima-multiple-time-series-forecasting-tutorial) | Parallel forecasting across thousands of entity series via `time_series_id_col` in `05.3`. |
| [`ARIMA_PLUS_XREG` Single-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/arima-plus-xreg-single-time-series-forecasting-tutorial) | Incorporating promotional and weather external regressors into parametric forecasts in `05.3`. |
| [`ARIMA_PLUS_XREG` Multi-Series Tutorial](https://docs.cloud.google.com/bigquery/docs/arima-plus-xreg-multiple-time-series-forecasting-tutorial) | Multi-series exogenous regressor forecasting and GA fallback for `TimesFM 3.0` in `05.3`. |
| [Hierarchical Time-Series Forecasting Tutorial](https://docs.cloud.google.com/bigquery/docs/arima-time-series-forecasting-with-hierarchical-time-series) | Bottom-up coherent reconciliation across SKU / store / region hierarchies in `05.3`. |
| [Time-Series Forecasting with Holidays Tutorial](https://docs.cloud.google.com/bigquery/docs/time-series-forecasting-holidays-tutorial) | Regional holiday calendars (`holiday_region`) and custom holiday effect tables in `05.3`. |
| [Time-Series Forecasting with Limits Tutorial](https://docs.cloud.google.com/bigquery/docs/arima-time-series-forecasting-with-limits-tutorial) | Applying non-negative and physical capacity bounds (`forecast_limit_lower_bound`) in `05.3`. |
| [`ARIMA_PLUS` Speed-Up Tutorial](https://docs.cloud.google.com/bigquery/docs/arima-speed-up-tutorial) | Scaling large multi-series training via `max_time_series_length`, `auto_arima_max_order`, and decomposition flags in `05.3`. |

### Time-Series SQL Syntax References

| Documentation Page | When to Consult |
| :--- | :--- |
| [`AI.FORECAST` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-forecast) | Exact arguments for `TimesFM 2.5` univariate and `TimesFM 3.0` multivariate covariate forecasting in `05.1`–`05.2`. |
| [`AI.DETECT_ANOMALIES` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-detect-anomalies) | Zero-shot time-series anomaly detection TVF syntax in `05.1`. |
| [`CREATE MODEL` for Univariate Time Series (`ARIMA_PLUS`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-time-series) | Full `ARIMA_PLUS` training options (`holiday_region`, `hierarchical_time_series_cols`, `clean_spikes_and_dips`) in `05.3`. |
| [`CREATE MODEL` for Multivariate Time Series (`ARIMA_PLUS_XREG`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-multivariate-time-series) | Exogenous regressor modeling DDL for `ARIMA_PLUS_XREG` in `05.3`. |
| [`ML.FORECAST` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-forecast) | Generating future horizons and confidence intervals from `ARIMA_PLUS` / `ARIMA_PLUS_XREG` models in `05.3`. |
| [`ML.ARIMA_EVALUATE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-arima-evaluate) | Inspecting AIC, variance, and candidate ARIMA orders across series in `05.3`. |
| [`ML.ARIMA_COEFFICIENTS` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-arima-coefficients) | Auditing learned AR, MA, and drift coefficients in `05.3`. |
| [`ML.EXPLAIN_FORECAST` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-explain-forecast) | Decomposing forecasts into trend, seasonality, holiday effects, spikes/dips, and step changes in `05.4`. |
| [`ML.DETECT_ANOMALIES` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-detect-anomalies) | Model-based anomaly scoring (`anomaly_prob_threshold`) for `ARIMA_PLUS`, `KMEANS`, and `AUTOENCODER` in `05.4`. |
| [`ML.DETECT_CHANGE_POINTS` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-detect-change-points) | GA structural regime-shift detector (`data_col => '...'`, `timestamp_col => '...'`) in `05.4`. |
| [`ML.TREND` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-trend) | Extracts underlying trend components from historical time series in `05.4`. |
| [`ML.SEASONALITY` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-seasonality) | Extracts periodic weekly, daily, and yearly seasonal patterns in `05.4`. |
| [`ML.HOLIDAY_INFO` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-holiday-info) | Inspects holiday calendar dates used by `ARIMA_PLUS` models in `05.3` and `05.4`. |

## Module 06: BigQuery DataFrames (`bigframes`) Python Data, ML & Multimodal (`06_bigquery_dataframes_bigframes`)

| Documentation Page | When to Consult |
| :--- | :--- |
| [BigQuery DataFrames Introduction](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction) | Architectural overview of SQL pushdown compilation for Pandas and Scikit-Learn workloads in `06.1`. |
| [Install BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/install-dataframes) | Package installation and `uv` environment setup notes for `bigframes==2.54.0` in `06.1`. |
| [BigQuery DataFrames Quickstart](https://docs.cloud.google.com/bigquery/docs/dataframes-quickstart) | Fast walkthrough of `bigframes.pandas as bpd`, `read_gbq`, and `to_gbq` in `06.1`. |
| [Sessions and I/O](https://docs.cloud.google.com/bigquery/docs/dataframes-sessions-io) | Session lifecycle, `BigQueryOptions` (`from bigframes import BigQueryOptions`), `bpd.close_session()`, and I/O in `06.1`. |
| [Data Types in BigFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-data-types) | Mapping between BigQuery SQL types (`STRUCT`, `ARRAY`, `JSON`, `ObjectRef`) and Arrow-backed Pandas dtypes in `06.1`. |
| [BigFrames Performance & Partial Ordering](https://docs.cloud.google.com/bigquery/docs/dataframes-performance) | Critical guide for `ordering_mode="partial"`, `repr_mode="deferred"`, `.peek()`, and avoiding `.to_pandas()` OOMs in `06.1`. |
| [Data Manipulation & `bbq` Pushdowns](https://docs.cloud.google.com/bigquery/docs/dataframes-data-manipulation) | Vectorized `str`/`dt` accessors, window functions, and `bigframes.bigquery as bbq` pushdowns in `06.2`. |
| [Custom Python Functions (`@udf` & `@remote_function`)](https://docs.cloud.google.com/bigquery/docs/dataframes-custom-python-functions) | Deploying managed BigQuery Python UDFs and Cloud Run Remote Functions from BigFrames in `06.2`. |
| [Visualizations in BigFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-visualizations) | Server-side histogram and aggregation plotting before compact Matplotlib rendering in `06.2`. |
| [BigFrames with dbt Python Models](https://docs.cloud.google.com/bigquery/docs/dataframes-dbt) | Executing Python dbt transformations inside BigQuery via `submission_method='bigframes'` in `06.2`. |
| [BigFrames ML & AI (`bigframes.ml` / `bigframes.ml.llm`)](https://docs.cloud.google.com/bigquery/docs/dataframes-ml-ai) | Scikit-Learn `Pipeline` parity, `to_gbq()`, `bbq.obj`, `bbq.ai`, `GeminiTextGenerator`, and `MultimodalEmbeddingGenerator` in `06.3`–`06.4`. |
| [BigQuery DataFrames API Reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes) | Full Python API reference hub for `bigframes.pandas`, `bigframes.bigquery`, and `bigframes.ml` across Module `06`. |

## Module 07: Notebooks, BigLake Lakehouse, Storage API, Spark & GraphRAG (`07_notebooks_lakehouse_and_graph_bridges`)

### Colab Enterprise Notebooks, Data Apps & Geospatial Visualization

| Documentation Page | When to Consult |
| :--- | :--- |
| [Create Notebooks in BigQuery Studio](https://docs.cloud.google.com/bigquery/docs/create-notebooks) | Provisioning managed Colab Enterprise runtimes inside BigQuery Studio in `07.1`. |
| [Manage Notebooks](https://docs.cloud.google.com/bigquery/docs/manage-notebooks) | Sharing, versioning, and governing BigQuery Studio notebooks across teams in `07.1`. |
| [Orchestrate Notebooks](https://docs.cloud.google.com/bigquery/docs/orchestrate-notebooks) | Scheduling parameterized production notebook runs directly in BigQuery in `07.1`. |
| [Notebook Gallery Quickstart](https://docs.cloud.google.com/bigquery/docs/quickstarts/notebook-gallery-quickstart) | Discovering official curated templates in the BigQuery Studio gallery in `07.1`. |
| [Explore Data in Colab Enterprise](https://docs.cloud.google.com/bigquery/docs/explore-data-colab) | Interactive `%%bigquery` SQL magics and DataFrame exploration in `07.1`. |
| [Visualize Data in Colab Enterprise](https://docs.cloud.google.com/bigquery/docs/visualize-data-colab) | Charting query outputs directly in BigQuery Studio notebooks in `07.1`. |
| [Geospatial Visualization in Colab](https://docs.cloud.google.com/bigquery/docs/geospatial-visualize-colab) | Mapping logistics routes and BigQuery `GEOGRAPHY` columns (`ST_*`) in `07.1`. |
| [Colab Data Science Agent Overview](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent) | Autonomous exploratory analysis, feature engineering, and modeling assistance in `07.1`. |
| [Colab Data Science Agent Tutorial](https://docs.cloud.google.com/bigquery/docs/colab-agent-tutorial) | Hands-on Data Science Agent workflow over warehouse tables in `07.1`. |
| [Colab Data Apps](https://docs.cloud.google.com/bigquery/docs/colab-data-apps) | Publishing interactive notebook-backed applications for business stakeholders in `07.1`. |

### BigLake Tables, Storage Optimization, Cloud Storage Loading & Transfers

| Documentation Page | When to Consult |
| :--- | :--- |
| [BigQuery Storage Overview](https://docs.cloud.google.com/bigquery/docs/storage_overview) | Capacitor columnar storage internals, active vs. long-term billing, and physical vs. logical storage models in `07.2`. |
| [Storage Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-storage) | Partitioning, clustering, time-travel sizing, and physical storage billing optimization in `07.2`. |
| [External Data in Cloud Storage](https://docs.cloud.google.com/bigquery/docs/external-data-cloud-storage) | Architecture trade-offs between standard external tables, BigLake tables, and native loads in `07.2`. |
| [Query Cloud Storage Data](https://docs.cloud.google.com/bigquery/docs/query-cloud-storage-data) | Direct SQL querying over GCS files in `07.2`. |
| [Query Cloud Storage Using BigLake](https://docs.cloud.google.com/bigquery/docs/query-cloud-storage-using-biglake) | Fine-grained access control, column security, and metadata caching over BigLake GCS tables in `07.2`. |
| [Create BigLake Cloud Storage Tables](https://docs.cloud.google.com/bigquery/docs/create-cloud-storage-table-biglake) | DDL for creating governed BigLake external tables with a Cloud resource connection in `07.2`. |
| [Load, Transform & Export Introduction](https://docs.cloud.google.com/bigquery/docs/load-transform-export-intro) | Data movement architecture overview across batch loads, streaming, and exports in `07.2`. |
| [Load Parquet from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-parquet) | Preferred columnar ingestion format for lakehouse ML tables in `07.2`. |
| [Load Avro from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-avro) | Self-describing schema ingestion from streaming/Spark pipelines in `07.2`. |
| [Load ORC from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-orc) | Columnar Hive/Spark ORC ingestion reference in `07.2`. |
| [Load JSON from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-json) | Newline-delimited JSON ingestion and native `JSON` column mapping in `07.2`. |
| [Load CSV from Cloud Storage](https://docs.cloud.google.com/bigquery/docs/loading-data-cloud-storage-csv) | Delimited fixture ingestion (`data/multimodal_samples/tabular/*.csv`) in `07.2`. |
| [Cloud Storage Data Transfer Overview](https://docs.cloud.google.com/bigquery/docs/cloud-storage-transfer-overview) | Automated recurring GCS-to-BigQuery transfer service concepts in `07.2`. |
| [Set Up Cloud Storage Transfers](https://docs.cloud.google.com/bigquery/docs/cloud-storage-transfer) | Configuring scheduled GCS transfer jobs in `07.2`. |
| [Azure Blob Storage Transfer Introduction](https://docs.cloud.google.com/bigquery/docs/blob-storage-transfer-intro) | Cross-cloud ingestion from Azure Blob Storage into BigQuery in `07.2`. |
| [Set Up Azure Blob Storage Transfers](https://docs.cloud.google.com/bigquery/docs/blob-storage-transfer) | Step-by-step Azure Blob Storage transfer configuration in `07.2`. |
| [Azure Blob Storage Transfer Parameters](https://docs.cloud.google.com/bigquery/docs/blob-storage-transfer-parameters) | Parameter reference for automated multi-cloud blob ingestion in `07.2`. |
| [BigQuery Omni: Export to Azure Storage](https://docs.cloud.google.com/bigquery/docs/omni-azure-export-results-to-azure-storage) | Cross-cloud query result export reference for multi-cloud lakehouse architectures in `07.2`. |
| [DML Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/dml-syntax) | `INSERT`, `UPDATE`, `DELETE`, and `MERGE` semantics for idempotent seeding and incremental updates in `07.2`. |
| [Using DML with Partitioned Tables](https://docs.cloud.google.com/bigquery/docs/using-dml-with-partitioned-tables) | Partition-pruned `MERGE` and backfill patterns to minimize scanned bytes in `07.2`. |
| [`INFORMATION_SCHEMA.TABLE_STORAGE`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage) | Project-level active, long-term, and time-travel storage audit view in `07.2`. |
| [`INFORMATION_SCHEMA.TABLE_STORAGE_BY_FOLDER`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-by-folder) | Folder-scoped storage FinOps aggregation view in `07.2`. |
| [`INFORMATION_SCHEMA.TABLE_STORAGE_BY_ORGANIZATION`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-by-organization) | Organization-wide physical vs. logical storage audit view in `07.2`. |
| [`INFORMATION_SCHEMA.TABLE_STORAGE_USAGE_TIMELINE`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-usage) | Historical storage growth and compression-ratio tracking view in `07.2`. |
| [`INFORMATION_SCHEMA.TABLE_STORAGE_USAGE_TIMELINE_BY_FOLDER`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-usage-by-folder) | Folder-scoped storage usage timeline view in `07.2`. |
| [`INFORMATION_SCHEMA.TABLE_STORAGE_USAGE_TIMELINE_BY_ORGANIZATION`](https://docs.cloud.google.com/bigquery/docs/information-schema-table-storage-usage-by-organization) | Organization-wide storage trend telemetry view in `07.2`. |

### BigQuery Storage API, Apache Spark Procedures & GraphRAG Bridge

| Documentation Page | When to Consult |
| :--- | :--- |
| [BigQuery Storage API Reference Overview](https://docs.cloud.google.com/bigquery/docs/reference/storage) | High-throughput gRPC Read and Write APIs powering BigFrames, Spark connectors, and `BigQueryAgentAnalyticsPlugin` in `07.2`. |
| [Storage API Client Libraries](https://docs.cloud.google.com/bigquery/docs/reference/storage/libraries) | Python (`google-cloud-bigquery-storage`), Java, and Go client library setup in `07.2`. |
| [Storage API Code Samples](https://docs.cloud.google.com/bigquery/docs/reference/storage/samples) | Arrow stream reads and Storage Write API ingestion patterns in `07.2`. |
| [Troubleshoot Storage API](https://docs.cloud.google.com/bigquery/docs/troubleshoot-storage-api) | Diagnosing gRPC stream timeouts, session limits, and IAM permissions in `07.2`. |
| [Storage API RPC Reference Overview](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc) | Protocol buffer service entrypoints for Storage Read/Write APIs in `07.2`. |
| [Storage API RPC `v1`](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.cloud.bigquery.storage.v1) | Stable `v1` `BigQueryRead` and `BigQueryWrite` gRPC definitions in `07.2`. |
| [Storage API RPC `v1beta1`](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.cloud.bigquery.storage.v1beta1) | Legacy `v1beta1` Storage RPC reference retained for connector compatibility audits. |
| [Storage API RPC `v1beta2`](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.cloud.bigquery.storage.v1beta2) | Legacy `v1beta2` Storage RPC reference retained for migration context. |
| [Storage API RPC `google.rpc`](https://docs.cloud.google.com/bigquery/docs/reference/storage/rpc/google.rpc) | Canonical gRPC status codes and error detail protos returned by Storage streams. |
| [Use Apache Spark with BigQuery](https://docs.cloud.google.com/bigquery/docs/use-spark) | Cross-engine BigQuery-Spark integration and connector architecture in `07.2` and `07.3`. |
| [Connect BigQuery to Spark](https://docs.cloud.google.com/bigquery/docs/connect-to-spark) | Configuring Spark BigQuery connector authentication, temporary buckets, and read streams in `07.2`. |
| [Apache Spark Stored Procedures in BigQuery](https://docs.cloud.google.com/bigquery/docs/spark-procedures) | Authoring and invoking Serverless PySpark routines (`CREATE PROCEDURE ... OPTIONS(engine='SPARK')`) from SQL in `07.2`. |
| [BigQuery Graph Search & GraphRAG Bridge](https://docs.cloud.google.com/bigquery/docs/graph-search) | Combining vector similarity search with property-graph multi-hop traversals in `07.3`. |

### Managed SaaS, Marketing & Migration Configuration Transformations

| Documentation Page | When to Consult |
| :--- | :--- |
| [YAML Translation Configuration Reference](https://docs.cloud.google.com/bigquery/docs/config-yaml-translation) | Declarative schema/object-name mapping for warehouse SQL migration pipelines in `07.2` and `09.2`. |
| [Google Analytics 4 Transformation](https://docs.cloud.google.com/bigquery/docs/google-analytics-4-transformation) | Warehouse ELT schema mapping for GA4 digital behavioral event streams. |
| [Google Ads Transformation](https://docs.cloud.google.com/bigquery/docs/google-ads-transformation) | Marketing attribution transfer transformation reference for downstream ML features. |
| [Search Ads 360 Transformation](https://docs.cloud.google.com/bigquery/docs/search-ads-transformation) | Search campaign data-transfer schema transformation reference. |
| [Display & Video 360 Transformation](https://docs.cloud.google.com/bigquery/docs/display-video-transformation) | Programmatic media impression transfer transformation reference. |
| [Campaign Manager 360 (`DoubleClick Campaign`) Transformation](https://docs.cloud.google.com/bigquery/docs/doubleclick-campaign-transformation) | Ad-serving event transfer transformation reference. |
| [Google Ad Manager (`DoubleClick Publisher`) Transformation](https://docs.cloud.google.com/bigquery/docs/doubleclick-publisher-transformation) | Publisher inventory transfer transformation reference. |
| [Facebook Ads Transformation](https://docs.cloud.google.com/bigquery/docs/facebook-ads-transformation) | Third-party paid social transfer transformation reference. |
| [Google Play Transformation](https://docs.cloud.google.com/bigquery/docs/play-transformation) | Mobile app analytics and subscription transfer transformation reference. |
| [YouTube Channel Transformation](https://docs.cloud.google.com/bigquery/docs/youtube-channel-transformation) | Creator channel engagement transfer transformation reference. |
| [YouTube Content Owner Transformation](https://docs.cloud.google.com/bigquery/docs/youtube-content-owner-transformation) | Enterprise media rights and monetization transfer transformation reference. |

## Module 08: MLOps, Governance, Monitoring & Safety Gates (`08_mlops_governance_and_safety_gates`)

### Feature Serving, Model Registry & Lifecycle APIs

| Documentation Page | When to Consult |
| :--- | :--- |
| [Feature Serving in BigQuery & Vertex AI Feature Store](https://docs.cloud.google.com/bigquery/docs/feature-serving) | Point-in-time correctness and dual-tier batch/online (`FeatureOnlineStore`) serving in `08.1`. |
| [`ML.FEATURES_AT_TIME` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-feature-time) | Retrieves point-in-time feature snapshots as of a cutoff timestamp in `08.1`. |
| [`ML.ENTITY_FEATURES_AT_TIME` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-entity-feature-time) | Per-entity point-in-time feature joins preventing temporal leakage in `08.1`. |
| [Row-Level Security with Features](https://docs.cloud.google.com/bigquery/docs/using-row-level-security-with-features) | Applying BigQuery RLS policies safely across regulated banking feature tables in `08.1`. |
| [Manage Models in Vertex AI Model Registry](https://docs.cloud.google.com/bigquery/docs/managing-models-vertex) | Registering BQML models via `MODEL_REGISTRY='VERTEX_AI'` and managing version aliases in `08.2`. |
| [Managing Models Overview](https://docs.cloud.google.com/bigquery/docs/managing-models) | Lifecycle operations for cataloging, updating, and retiring BigQuery ML models in `08.2`. |
| [Listing Models](https://docs.cloud.google.com/bigquery/docs/listing-models) | Discovering dataset models via SQL, `bq ls`, and Python clients in `08.2`. |
| [Getting Model Metadata](https://docs.cloud.google.com/bigquery/docs/getting-model-metadata) | Auditing training options, schemas, and timestamps before promotion in `08.2`. |
| [Updating Model Metadata](https://docs.cloud.google.com/bigquery/docs/updating-model-metadata) | Patching labels, expiration times, and descriptions for governance lineage in `08.2`. |
| [Deleting Models](https://docs.cloud.google.com/bigquery/docs/deleting-models) | Clean model decommission and teardown procedures in `08.2`. |
| [`ALTER MODEL` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-alter-model) | SQL DDL for updating model descriptions, labels, and expiration timestamps in `08.2`. |
| [`DROP MODEL` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-drop-model) | SQL DDL for deterministic cleanup in `08.2` and `teardown_bigquery_ai.py`. |
| [Exporting Models Guide](https://docs.cloud.google.com/bigquery/docs/exporting-models) | Exporting BQML SavedModels, XGBoost boosters, and `/transform` artifacts to GCS in `08.2`. |
| [Export Model Tutorial](https://docs.cloud.google.com/bigquery/docs/export-model-tutorial) | Step-by-step export to Cloud Run / Vertex AI Endpoints in `08.2`. |
| [`EXPORT MODEL` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-export-model) | Exact `EXPORT MODEL` SQL syntax for portable artifact deployment in `08.2`. |
| [REST API `v2/models` Resource Overview](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models) | Programmatic model resource schema for CI/CD automation in `08.2`. |
| [REST API `models.get`](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/get) | Programmatic model metadata retrieval endpoint in `08.2`. |
| [REST API `models.list`](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/list) | Programmatic dataset model enumeration endpoint in `08.2`. |
| [REST API `models.patch`](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/patch) | Programmatic governance label and expiration updates in `08.2`. |
| [REST API `models.delete`](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/models/delete) | Programmatic model deletion endpoint used in automated teardown workflows in `08.2`. |

### Skew/Drift Monitoring, Audit Logs, DLP, Governance & Pipelines

| Documentation Page | When to Consult |
| :--- | :--- |
| [Model Monitoring Overview](https://docs.cloud.google.com/bigquery/docs/model-monitoring-overview) | Warehouse-native skew, drift, and schema validation architecture in `08.3`. |
| [`ML.VALIDATE_DATA_SKEW` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-skew) | Compares serving inputs against training statistics (`jensen_shannon_divergence`, `l_infinity`) in `08.3`. |
| [`ML.VALIDATE_DATA_DRIFT` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-validate-data-drift) | Detects temporal feature shifts between serving windows in `08.3`. |
| [`ML.TFDV_DESCRIBE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-tfdv-describe) | Computes TensorFlow Data Validation (TFDV) statistical summaries in SQL in `08.3`. |
| [`ML.TFDV_VALIDATE` Syntax Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-tfdv-validate) | Flags schema and distribution anomalies between baseline and serving tables in `08.3`. |
| [Audit Log: `VectorIndexCreation.Reason`](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexCreation.Reason) | Audits vector index creation events for security and compliance trails in `08.3`. |
| [Audit Log: `VectorIndexChange.Reason`](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexChange.Reason) | Audits vector index refresh and configuration modifications in `08.3`. |
| [Audit Log: `VectorIndexDeletion.Reason`](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexDeletion.Reason) | Audits vector index deletion events in `08.3`. |
| [Scan BigQuery Data with Sensitive Data Protection (DLP)](https://docs.cloud.google.com/bigquery/docs/scan-with-dlp) | PII discovery and de-identification workflow preceding Regional Model Armor in `08.4`. |
| [SQL DLP Encryption Functions (`dlp_functions`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/dlp_functions) | `DLP_DETERMINISTIC_ENCRYPT`, `DLP_DETERMINISTIC_DECRYPT`, and `DLP_KEY_CHAIN` in `08.4`. |
| [Permissions for AI Functions](https://docs.cloud.google.com/bigquery/docs/permissions-for-ai-functions) | Complete least-privilege IAM reference for BigQuery AI functions and connections in `08.4`. |
| [Gemini Security, Privacy & Compliance](https://docs.cloud.google.com/bigquery/docs/gemini-security-privacy-compliance) | Data residency, zero-training guarantees, and enterprise compliance posture in `08.4`. |
| [Use Knowledge Catalog (Dataplex) with BigQuery](https://docs.cloud.google.com/bigquery/docs/use-knowledge-catalog) | Business glossaries, data lineage, and fail-closed metadata governance in `08.4` and `09.1`. |
| [ML Pipelines Overview](https://docs.cloud.google.com/bigquery/docs/ml-pipelines-overview) | Orchestrating Continuous Training (`CT`) with Scheduled Queries, Dataform, Spark Procedures, and Vertex AI KFP v2 in `08.4`. |

## Module 09: Agentic BigQuery, Managed MCP, Agent Skills & Capstone (`09_agentic_bigquery_mcp_and_capstone`)

### Conversational Analytics, Data Agents, Data Prep, Canvas, Insights & Gemini Studio

| Documentation Page | When to Consult |
| :--- | :--- |
| [Conversational Analytics Overview](https://docs.cloud.google.com/bigquery/docs/conversational-analytics) | Natural-language analytics architecture, IAM (`roles/cloudaicompanion.user`), and bytes-billed guardrails in `09.1`. |
| [Create Data Agents](https://docs.cloud.google.com/bigquery/docs/create-data-agents) | Building persistent grounded Data Agents with verified queries, glossaries, instructions, and A2A export in `09.1`. |
| [Data Engineering Agent Pipelines](https://docs.cloud.google.com/bigquery/docs/data-engineering-agent-pipelines) | Authoring and reviewing Dataform `.sqlx` pipelines via natural language in `09.1`. |
| [BigQuery Pipelines Introduction](https://docs.cloud.google.com/bigquery/docs/pipelines-introduction) | Unified SQL, notebook, and data-prep pipeline orchestration inside BigQuery Studio in `09.1`. |
| [Create Pipelines](https://docs.cloud.google.com/bigquery/docs/create-pipelines) | Constructing multi-step DAG pipelines in BigQuery Studio in `09.1`. |
| [Manage Pipelines](https://docs.cloud.google.com/bigquery/docs/manage-pipelines) | Scheduling, monitoring, and troubleshooting production BigQuery pipelines in `09.1`. |
| [BigQuery Data Preparation Overview](https://docs.cloud.google.com/bigquery/docs/data-prep-introduction) | AI-assisted cleaning with synchronized Data, Graph, and Schema views compiling to Dataform in `09.1`. |
| [Manage Data Preparations](https://docs.cloud.google.com/bigquery/docs/manage-data-preparations) | Incremental runs and Git repository versioning for visual data preparations in `09.1`. |
| [Analyze with BigQuery Data Canvas](https://docs.cloud.google.com/bigquery/docs/data-canvas) | DAG-based natural-language SQL exploration, Knowledge Catalog search, and visualization nodes in `09.1`. |
| [Data Insights Overview](https://docs.cloud.google.com/bigquery/docs/data-insights) | Automated structural discovery and exploratory query generation in `09.1`. |
| [Generate Table Insights](https://docs.cloud.google.com/bigquery/docs/generate-table-insights) | Automatic table schema summaries and starter analytical SQL in `09.1`. |
| [Generate Dataset Insights](https://docs.cloud.google.com/bigquery/docs/generate-dataset-insights) | Interactive cross-table join relationship graphs across unfamiliar datasets in `09.1`. |
| [Gemini in BigQuery Overview](https://docs.cloud.google.com/bigquery/docs/gemini-overview) | Summary of AI-assisted SQL, Python, data prep, and conversational capabilities in `09.1`. |
| [Set Up Gemini in BigQuery](https://docs.cloud.google.com/bigquery/docs/gemini-set-up) | API enablement and IAM setup for BigQuery Studio AI tooling in `09.1`. |
| [Gemini in BigQuery Locations](https://docs.cloud.google.com/bigquery/docs/gemini-locations) | Supported regional availability for Gemini features inside BigQuery Studio in `09.1`. |
| [Write SQL with Gemini](https://docs.cloud.google.com/bigquery/docs/write-sql-gemini) | Inline SQL generation, explanation, and completion inside BigQuery Studio in `09.1`. |
| [Analyze Data with Gemini](https://docs.cloud.google.com/bigquery/docs/gemini-analyze-data) | Interactive analytical workflows powered by Gemini in BigQuery Studio in `09.1`. |
| [Develop with Gemini CLI](https://docs.cloud.google.com/bigquery/docs/develop-with-gemini-cli) | Terminal-driven BigQuery development integrating Agent Skills and Managed MCP in `09.2`. |

### Agent Skills, Agent Analytics & MCP Toolbox

| Documentation Page | When to Consult |
| :--- | :--- |
| [BigQuery Agent Skills Overview](https://docs.cloud.google.com/bigquery/docs/agent-skills-overview) | Installing and using `bigquery-basics` and `bigquery-ai-ml` open Agent Skills (`agentskills.io`) in `09.2`. |
| [BigQuery Agent Analytics](https://docs.cloud.google.com/bigquery/docs/bigquery-agent-analytics) | Streaming ADK 2.x telemetry via `BigQueryAgentAnalyticsPlugin` into `agent_events` over Storage Write API in `09.2`–`09.3`. |
| [Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/bigquery/docs/pre-built-tools-with-mcp-toolbox) | Connecting custom databases and BigQuery through MCP Toolbox for Databases alongside Google-hosted MCP servers in `09.2`. |

### BigQuery Core MCP Server Reference (`https://bigquery.googleapis.com/mcp`)

| Documentation Page | When to Consult |
| :--- | :--- |
| [Use the BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp) | Setup, OAuth scope, `roles/mcp.toolUser`, `3`-minute timeout, `3,000`-row limit, and read-only deny policies in `09.2`–`09.3`. |
| [BigQuery MCP Server Reference Overview](https://docs.cloud.google.com/bigquery/docs/reference/mcp) | Master index of all BigQuery Core MCP Streamable HTTP tools in `09.2`. |
| [MCP Tool: `list_dataset_ids`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/list_dataset_ids) | Read-only dataset discovery allowed in the capstone `tool_filter`. |
| [MCP Tool: `get_dataset_info`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/get_dataset_info) | Inspects dataset location, labels, and access metadata. |
| [MCP Tool: `list_table_ids`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/list_table_ids) | Enumerates tables and views inside a target dataset. |
| [MCP Tool: `get_table_info`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/get_table_info) | Retrieves column schemas, partitioning, and clustering metadata before drafting SQL. |
| [MCP Tool: `execute_sql_readonly`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/execute_sql_readonly) | **Primary safe agent execution tool** — blocks DDL, DML, Python UDFs, and GQL mutations. |
| [MCP Tool: `execute_sql`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/execute_sql) | Mutating read-write SQL execution tool — restrict via IAM deny policies and exclude from autonomous read-only `tool_filter`s. |
| [MCP Tool: `get_query_results`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/get_query_results) | Paginates results from previously submitted BigQuery query jobs. |
| [MCP Tool: `get_job`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/get_job) | Inspects job state, bytes billed, slot time, and diagnostic error messages. |
| [MCP Tool: `cancel_job`](https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/cancel_job) | Cancels runaway or long-running BigQuery jobs safely. |

### BigQuery Migration MCP Server Reference

| Documentation Page | When to Consult |
| :--- | :--- |
| [Use the BigQuery Migration MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-migration-mcp) | Setup and IAM guide for AI-assisted SQL dialect translation and warehouse lineage migration in `09.2`. |
| [BigQuery Migration MCP Reference Overview](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp) | Complete endpoint and tool catalog for BigQuery Migration MCP in `09.2`. |
| [Migration MCP Tool: `translate_query`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/translate_query) | Translates an interactive legacy SQL query (Snowflake, Teradata, Redshift, Oracle, Spark) into GoogleSQL. |
| [Migration MCP Tool: `get_translation`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/get_translation) | Retrieves the output and status of a single SQL translation operation. |
| [Migration MCP Tool: `explain_translation`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/explain_translation) | Explains semantic adjustments and dialect conversion choices produced during translation. |
| [Migration MCP Tool: `generate_ddl_suggestion`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/generate_ddl_suggestion) | Generates recommended BigQuery DDL schemas from legacy source definitions. |
| [Migration MCP Tool: `fetch_ddl_suggestion`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/fetch_ddl_suggestion) | Fetches completed single-table DDL recommendations. |
| [Migration MCP Tool: `translate_batch_queries`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/translate_batch_queries) | Submits bulk SQL translation workflows across repository directories or GCS buckets. |
| [Migration MCP Tool: `fetch_batch_translation`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/fetch_batch_translation) | Retrieves batch translation results and diagnostics. |
| [Migration MCP Tool: `generate_batch_ddl_suggestion`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/generate_batch_ddl_suggestion) | Generates BigQuery DDL suggestions across multi-table legacy catalogs. |
| [Migration MCP Tool: `fetch_batch_ddl_suggestion`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/fetch_batch_ddl_suggestion) | Retrieves completed bulk DDL suggestions. |
| [Migration MCP Tool: `translate_metadata`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/translate_metadata) | Translates warehouse catalog metadata and object definitions into BigQuery equivalents. |
| [Migration MCP Tool: `trace_lineage`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/trace_lineage) | Initiates dependency and table-lineage tracing across legacy SQL scripts. |
| [Migration MCP Tool: `get_lineage`](https://docs.cloud.google.com/bigquery/docs/reference/migration/mcp/tools_list/get_lineage) | Retrieves computed upstream/downstream SQL migration lineage graphs. |

### BigQuery Data Transfer Service MCP Server Reference

| Documentation Page | When to Consult |
| :--- | :--- |
| [Use the Data Transfer Service MCP Server](https://docs.cloud.google.com/bigquery/docs/use-transfer-service-mcp) | Setup and least-privilege IAM guide for agent-managed ingestion pipelines in `09.2`. |
| [Data Transfer Service MCP Reference Overview](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp) | Complete endpoint and tool catalog for BigQuery Data Transfer MCP in `09.2`. |
| [Data Transfer MCP Tool: `list_data_sources`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/list_data_sources) | Lists available managed connectors (GCS, S3, Azure Blob, Ads, SaaS). |
| [Data Transfer MCP Tool: `get_data_source`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/get_data_source) | Retrieves connector parameter schemas and OAuth requirements. |
| [Data Transfer MCP Tool: `check_valid_creds`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/check_valid_creds) | Validates whether caller credentials are authorized for a target data source before scheduling. |
| [Data Transfer MCP Tool: `list_transfer_configs`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/list_transfer_configs) | Enumerates existing transfer configurations in a project/location. |
| [Data Transfer MCP Tool: `get_transfer_config`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/get_transfer_config) | Inspects schedule, destination dataset, and parameters of a transfer config. |
| [Data Transfer MCP Tool: `create_transfer_config`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/create_transfer_config) | Provisions a new recurring BigQuery Data Transfer configuration. |
| [Data Transfer MCP Tool: `update_transfer_config`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/update_transfer_config) | Updates schedule, notifications, or source parameters on an existing transfer config. |
| [Data Transfer MCP Tool: `delete_transfer_config`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/delete_transfer_config) | Deletes a transfer configuration cleanly during teardown or decommissioning. |
| [Data Transfer MCP Tool: `start_manual_transfer_runs`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/start_manual_transfer_runs) | Triggers an on-demand backfill or manual ingestion run. |
| [Data Transfer MCP Tool: `list_transfer_runs`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/list_transfer_runs) | Lists historical and active run statuses for a transfer config. |
| [Data Transfer MCP Tool: `get_transfer_run`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/get_transfer_run) | Inspects detailed timing and error status for a specific transfer run. |
| [Data Transfer MCP Tool: `delete_transfer_run`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/delete_transfer_run) | Removes a specific transfer run record cleanly. |
| [Data Transfer MCP Tool: `list_transfer_logs`](https://docs.cloud.google.com/bigquery/docs/reference/datatransfer/mcp/tools_list/list_transfer_logs) | Retrieves granular execution logs to troubleshoot ingestion or schema failures. |

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
