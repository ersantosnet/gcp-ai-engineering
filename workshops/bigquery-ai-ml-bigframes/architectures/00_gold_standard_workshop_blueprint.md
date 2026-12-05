# Architecture Blueprint 00: Cloud-Native BigQuery AI, ML, and Unstructured Data Workshop Topology

**Scope:** End-to-End 9-Module, 36-Lesson (`37`-Notebook) Multi-Industry and Multimodal Curriculum, 5-Runtime Portability Contract, Org-Policy Terraform, Deterministic Ledger Teardown, and Showcase Studio (`127.0.0.1:8091`)
**Navigation:** [Workshop README](../README.md) | [Architectures Hub](./README.md) | [Lectures Hub](../lectures/README.md) | [Cheatsheets Hub](../cheatsheets/README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md)

## Architectural Context and Mandate

Enterprise AI teams rarely struggle because a single SQL query fails syntax validation. They struggle when unstructured PDFs and images sit disconnected from relational tables, when RAG pipelines skip cross-encoder reranking or PII screening, when ad-hoc LLM queries scan unpartitioned terabytes without billing caps, or when Python DataFrames trigger driver OOMs by calling `.to_pandas()` on raw warehouse tables.

This blueprint defines the master reference architecture for `workshops/bigquery-ai-ml-bigframes/`, enforcing four structural guarantees:

1. **Cloud-Native Live-First Execution:** Every lesson `demo.py`, `solution.py`, and `demo.ipynb` targets real BigQuery, Vertex AI, Document AI, Cloud DLP v2, Regional Model Armor, and Managed BigQuery MCP endpoints. Scripts support `--print-plan` (zero-credential SQL rendering), `--sql-dry-run` (free live `QueryJobConfig(dry_run=True)` byte estimation), and default live execution guarded by `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor, `100 MiB` default). Lesson scripts contain zero hardcoded fake AI completions and never import `studio/preview_fixtures.py`.
2. **Three-Layer Pedagogical Topology:**
   - **Layer 0 — Entry and Interactive Showcase:** Five-badge [`00_setup_and_bigquery_ai_compass.ipynb`](../00_setup_and_bigquery_ai_compass.ipynb) and the 5-tab [`BigQuery AI Showcase Studio`](../studio/README.md) FastAPI + static SPA bound strictly to loopback `127.0.0.1:8091`.
   - **Layer 1 — Top-Level Reference Hubs:** Ten files in [`lectures/`](../lectures/README.md), eleven files in [`architectures/`](./README.md), eight files in [`cheatsheets/`](../cheatsheets/README.md), four files (an index plus three Marp decks) in [`slides/`](../slides/README.md), the natural-link documentation index in [`references/README.md`](../references/README.md), [`INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md), and the root [`README.md`](../README.md).
   - **Layer 2 — Shared Cloud Runtime, IaC, Fixtures, and Tests:** Installable `bq_ai_lab/` package (13 modules), Org-Policy-compliant Terraform and lifecycle CLIs under [`infra/`](../infra/README.md), pure-Python multi-industry multimodal fixture generator (`data/multimodal_samples/`), idempotent table seeder (`data/seed_bigquery_tables.sql`), and a sub-5-second offline `pytest` suite including an immutable SHA-256-locked E2E suite (`tests/e2e/test_bq_ai_e2e.py`).
   - **Layer 3 — 9 Multi-Industry Modules / 36 Lessons (`37` Notebooks):** Standardized `01_<module>/01.1_<lesson>/` bundles covering Retail, Insurance/Filings/Media, Capital Markets, FinTech/Healthcare/Digital Media, Supply Chain/Energy IoT, Telecom/Urban Mobility, Logistics/Fraud Graphs, Regulated Banking, and a Cross-Industry ADK 2.x Capstone (`09.3` with anti-cheater `grade.py`).
3. **Mandatory Safety and Governance Ordering:** Every RAG, unstructured extraction, and agentic pipeline enforces Cloud DLP v2 inspection and de-identification strictly before Regional Model Armor screening (`modelarmor.{region}.rep.googleapis.com`) using hyphenated AIP-122 template IDs (`bq-ai-workshop-dlp-deid` and `bq-ai-workshop-ma-guard`).
4. **Zero Credential or Project Leakage:** Active canonical models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-3.8-live`, `gemini-embedding-2`, `text-embedding-005`, `multimodalembedding@001`) are enforced by static guards, personal project identifiers are never committed, and all executed notebook outputs pass through `bq_ai_lab.sanitizer` and repository path scrubbing.

## End-to-End System Topology

```mermaid
flowchart TB
    subgraph ClientPlane["1. Five-Runtime Client and Showcase Plane"]
        R1["Local uv Virtualenv - Python 3.12 and bq_ai_lab"]
        R2["Consumer Google Colab - Guarded ADC Auth"]
        R3["Colab Enterprise - Native Attached ADC"]
        R4["Vertex AI Workbench - Managed JupyterLab"]
        R5["BigQuery Studio - SQL and BigFrames Notebooks"]
        ST["Showcase Studio - FastAPI SPA on 127.0.0.1:8091"]
    end

    subgraph ControlPlane["2. bq_ai_lab Runtime, Guardrails, and Ledger"]
        PF["preflight.py - ADC, RAPT Expiry, Masked Project"]
        SG["sql_guard.py and sql_runner.py - ReDoS-Safe Checks and 50 MiB Cap"]
        SF["safety.py - Cloud DLP v2 before Regional Model Armor"]
        PR["pricing.py - 10 MiB Floor, DocAI Pages, Token Budgets"]
        LG["ledger.py and teardown.py - fcntl.flock State and Cleanup"]
    end

    subgraph DataAndAIPlane["3. BigQuery AI, Unstructured, and ML Execution Plane"]
        Q1["Managed GenAI SQL - AI.GENERATE, AI.IF, AI.CLASSIFY, AI.AGG, AI.TRANSLATE"]
        Q2["Unstructured Plane - ObjectRef, AI.PARSE_DOCUMENT, AI.CHUNK_DOCUMENT"]
        Q3["Retrieval Plane - AI INDEX, VECTOR INDEX, SEARCH INDEX, AI.RANK"]
        Q4["ML and Foundation Plane - BQML TRANSFORM, TabFM 1.1, TimesFM 3.0"]
        Q5["Python and Lakehouse - BigFrames 2.54, BigLake, Spark Procs, GQL"]
    end

    subgraph StorageAndSecurity["4. Storage, Safety, MLOps, and Agentic Control Plane"]
        S1["Tier 1 Public Datasets and Tier 2 Public GCS Samples"]
        S2["Tier 3 Workshop GCS Bucket - UBLA and Enforced PAP"]
        S3["Cloud DLP v2 and Regional Model Armor REP Endpoint"]
        S4["Vertex AI Model Registry, FeatureOnlineStore, Knowledge Catalog"]
        S5["Managed BigQuery MCP, ADK 2.x Workflow, Agent Analytics agent_events"]
    end

    ClientPlane --> PF
    PF --> SG
    PF --> SF
    SG --> PR
    SG --> Q1
    SG --> Q2
    SG --> Q3
    SG --> Q4
    SG --> Q5
    Q1 --> S1
    Q2 --> S2
    Q3 --> S2
    Q4 --> S4
    Q5 --> S2
    SF --> S3
    S3 --> Q1
    S3 --> S5
    S5 --> Q1
    S5 --> ST
    LG --> S2
    LG --> S3
```

## Five-Runtime Portability Contract

Every `.ipynb` notebook carries five launch badges (`Open in Colab`, `Open in Colab Enterprise`, `Open in Vertex AI Workbench`, `Open in BigQuery Studio`, `View on GitHub`) and runs identically across all five environments without code edits. The table summarizes detection signals, repository resolution, and credential handling per runtime.

| Runtime Environment | Detection Signal | Repository Resolution | Authentication Flow | Default Execution Context |
| :--- | :--- | :--- | :--- | :--- |
| **Local `uv` Checkout** | `pyproject.toml` present in parent directory | Direct `sys.path` insertion + local `.env` loader (never reads `.env.example`) | Application Default Credentials (`google.auth.default()`) with RAPT expiry check | `GOOGLE_CLOUD_LOCATION="global"`, `GOOGLE_CLOUD_REGION="us-central1"`, `BQ_LOCATION="US"` |
| **Consumer Google Colab** | `"google.colab" in sys.modules` and `VERTEX_PRODUCT != "COLAB_ENTERPRISE"` | Sparse git checkout of `workshops/bigquery-ai-ml-bigframes` into temp dir | Interactive `google.colab.auth.authenticate_user()` + Colab secrets | Remote BigQuery API (`US`) + Vertex AI global endpoint |
| **Colab Enterprise** | `os.environ.get("VERTEX_PRODUCT") == "COLAB_ENTERPRISE"` | Sparse git checkout when local checkout is absent | Skips `authenticate_user()`; consumes attached runtime ADC directly | Native Colab Enterprise runtime in `us-central1` |
| **Vertex AI Workbench** | `VERTEX_PRODUCT == "WORKBENCH_INSTANCE"` or `DL_ANACONDA_HOME` | Local clone or sparse git checkout | Attached service account ADC | BigQuery client + BigFrames `2.54.0` session |
| **BigQuery Studio** | Colab Enterprise runtime launched inside BigQuery Studio | Sparse git checkout + pinned `BQ_LOCATION="US"` | Attached BigQuery Studio ADC | Unified SQL, `bigquery-magics`, BigFrames, and Spark procedures |

## Three-Tier Multi-Industry Dataset Cascade

To balance zero-copy realism, reproducible multimodal parsing, and strict cost control, the workshop splits datasets into three managed tiers registered in `bq_ai_lab/datasets.py`. Every query targeting Tier 1 public datasets bills the caller's `GOOGLE_CLOUD_PROJECT`, never `bigquery-public-data`.

| Tier | Backing Assets | Industry Verticals Served | Lifecycle and Cost Control |
| :--- | :--- | :--- | :--- |
| **Tier 1 — Zero-Copy Public BigQuery** | `bigquery-public-data.thelook_ecommerce`, `bigquery-public-data.bbc_news`, `bigquery-public-data.iowa_liquor_sales`, `bigquery-public-data.new_york_citibike` | Retail (`01`), Capital Markets (`03`), Supply Chain (`05`), Urban Mobility (`06`, `07`) | Read-only SQL views in `bq_ai_workshop` with explicit `LIMIT` and date filters (`maximum_bytes_billed >= 50 MiB`) |
| **Tier 2 — Public GCS Multimodal Corpora** | `gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/`, `gs://cloud-samples-data/documentai/SampleDocuments/` | Retail/Insurance Object Tables (`02.1`), Document AI reference (`02.2`) | Zero storage cost; read through BigLake Object Tables or `OBJ.MAKE_REF` |
| **Tier 3 — Workshop-Owned GCS and `bq_ai_workshop`** | Pure-Python generated PDFs (`insurance_claim_auto_001.pdf`, `sec_10k_acme_q4.pdf`, `telecom_tower_inspection_042.pdf`), PNGs, 8kHz mono WAV (`claims_call_center_001.wav`), and 8 tabular CSV cohorts (`50`–`250` rows each) | Insurance/Filings (`02`), Capital Markets (`03`), FinTech/Health/Media (`04`), Energy IoT (`05`), Telecom (`06`), Logistics (`07`), Banking PII (`08`), Capstone (`09`) | Generated deterministically via `data/multimodal_samples/generate_samples.py`, seeded by `infra/bootstrap_bigquery_ai.py`, tracked in `.bq_ai_lab_state.json`, and destroyed via `infra/teardown_bigquery_ai.py` |

## Nine-Module Curriculum and ADR Mapping

The table maps each module directory to its vertical, lesson count, primary BigQuery AI engines, and companion ADR.

| Module Directory | Vertical | Lessons | Primary Engines and APIs | Companion ADR |
| :--- | :--- | :---: | :--- | :--- |
| [`01_generative_ai_and_managed_sql`](../01_generative_ai_and_managed_sql/) | Retail and Global E-Commerce | `01.1`–`01.4` (`4`) | `AI.GENERATE*`, `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG`, `AI.TRANSLATE`, `\|>`, `AI.COUNT_TOKENS`, `MINIMIZE_COST` | [ADR 01](./01_genai_sql_and_model_routing_adr.md) |
| [`02_unstructured_and_multimodal_processing`](../02_unstructured_and_multimodal_processing/) | Insurance, Filings, and Media | `02.1`–`02.4` (`4`) | Object Tables (`CMETA`), `ObjectRef`, `AI.PARSE_DOCUMENT`, `AI.CHUNK_DOCUMENT`, `ML.*_IMAGE`, Cloud AI services, persistent `LANGUAGE python` UDFs | [ADR 02](./02_unstructured_objectref_and_docai_adr.md) |
| [`03_embeddings_vector_search_and_rag`](../03_embeddings_vector_search_and_rag/) | Capital Markets and Equity Research | `03.1`–`03.5` (`5`) | `AI.EMBED`, Autonomous Embeddings, `CREATE AI INDEX`, `CREATE VECTOR INDEX`, `CREATE SEARCH INDEX`, `VECTOR_SEARCH`, `AI.SEARCH`, `AI.RANK` | [ADR 03](./03_embeddings_ai_index_and_twostage_rag_adr.md) |
| [`04_bigquery_ml_and_foundation_models`](../04_bigquery_ml_and_foundation_models/) | FinTech, Healthcare, and Media | `04.1`–`04.5` (`5`) | Classical BQML + `TRANSFORM(...)`, HPT, `TabFM 1.1` (`AI.PREDICT`), XAI, `AI.KEY_DRIVERS`, `CONTRIBUTION_ANALYSIS`, `AI.CAUSAL_EFFECT`, RecSys, ONNX/TF import | [ADR 04](./04_bqml_transform_and_tabfm_adr.md) |
| [`05_time_series_forecasting_and_anomalies`](../05_time_series_forecasting_and_anomalies/) | Supply Chain and Energy IoT | `05.1`–`05.4` (`4`) | `TimesFM 2.5` and `TimesFM 3.0` (`AI.FORECAST`, `AI.DETECT_ANOMALIES`), `ARIMA_PLUS_XREG`, hierarchical forecasting, `ML.DETECT_CHANGE_POINTS` | [ADR 05](./05_timesfm3_multivariate_and_arima_adr.md) |
| [`06_bigquery_dataframes_bigframes`](../06_bigquery_dataframes_bigframes/) | Telecom and Urban Mobility | `06.1`–`06.4` (`4`) | `bigframes==2.54.0`, `BigQueryOptions`, `ordering_mode="partial"`, `bbq.obj`, `bbq.ai`, `@bpd.remote_function`, `bigframes.ml`, `MultimodalEmbeddingGenerator` | [ADR 06](./06_bigframes_partial_ordering_and_multimodal_adr.md) |
| [`07_notebooks_lakehouse_and_graph_bridges`](../07_notebooks_lakehouse_and_graph_bridges/) | Logistics, Geospatial, and Fraud Graphs | `07.1`–`07.3` (`3`) | Colab Enterprise, Data Science Agent, BigLake GCS tables, Storage Read/Write API, Spark Stored Procedures, ISO GQL `GRAPH_TABLE` GraphRAG | [ADR 07](./07_biglake_spark_procedures_and_graphrag_adr.md) |
| [`08_mlops_governance_and_safety_gates`](../08_mlops_governance_and_safety_gates/) | Regulated Banking and Platform Eng | `08.1`–`08.4` (`4`) | `ML.FEATURES_AT_TIME`, Vertex `FeatureOnlineStore`, Vertex Model Registry aliases, `ML.VALIDATE_DATA_SKEW`/`DRIFT`, Cloud DLP v2 -> Regional Model Armor | [ADR 08](./08_mlops_dlp_before_model_armor_adr.md) |
| [`09_agentic_bigquery_mcp_and_capstone`](../09_agentic_bigquery_mcp_and_capstone/) | Cross-Industry Capstone | `09.1`–`09.3` (`3`) | Conversational Analytics, Data Agents, Managed BigQuery MCP (`9` tools), Agent Skills, `BigQueryAgentAnalyticsPlugin`, ADK 2.x `Workflow`, `09.3/grade.py` | [ADR 09](./09_agentic_mcp_adk2_workflow_and_studio_adr.md) |

## Org-Policy Terraform and IAM Invariants

Enterprise Google Cloud projects enforce Organization Policies restricting public buckets, external VM IPs, and static service account keys. The workshop IaC stack under [`infra/`](../infra/README.md) meets those controls by construction:

1. **User-Project Quota Override:** Both `google` and `google-beta` providers (`>= 6.0`) set `user_project_override = true` and `billing_project = var.project_id` so Cloud DLP v2, Regional Model Armor, and Dataplex Knowledge Catalog calls succeed under user ADC.
2. **Non-Destructive API Enablement:** Every `google_project_service` resource sets `disable_on_destroy = false` and `disable_dependent_services = false`, preventing teardown from breaking sibling services in shared projects.
3. **Bucket Hardening and Zero Static Keys:** `google_storage_bucket.workshop_assets` enforces `uniform_bucket_level_access = true` and `public_access_prevention = "enforced"`, and Terraform never provisions `google_service_account_key` resources.
4. **Least-Privilege Cloud Resource Connection IAM:** `google_bigquery_connection.bq_ai_conn` grants its managed service account `roles/aiplatform.user`, `roles/documentai.editor` (required strictly on first run to auto-provision `bq-created-layout-parser`; downgrade to `roles/documentai.viewer` in steady-state production), `roles/cloudtranslate.user` (for Lesson `02.4` remote-model `ML.TRANSLATE`), `roles/storage.objectViewer`, and `roles/storage.objectUser`.
5. **Hyphenated AIP-122 Regional Safety Templates:** Terraform creates the regional Cloud DLP v2 de-identify template (`bq-ai-workshop-dlp-deid`), and `infra/bootstrap_bigquery_ai.py` ensures the Regional Model Armor template (`bq-ai-workshop-ma-guard`) via `modelarmor.{region}.rep.googleapis.com` without mutating project-wide floor settings.
6. **Gated Optional Networking:** Spark PGA VPC, subnet, Cloud Router, and Cloud NAT stay behind `var.enable_spark_network = false` so default workshop smoke runs incur zero idle NAT charges.

## Deterministic Ledger and Owner-Scoped Teardown

Concurrent milestone execution and iterative student labs require deterministic cleanup without colliding across owners. `bq_ai_lab/ledger.py` wraps `.bq_ai_lab_state.json` in `threading.RLock()` plus POSIX `fcntl.flock(LOCK_EX)` and persists mutations through atomic `tempfile.mkstemp` + `os.replace`.

```mermaid
sequenceDiagram
    autonumber
    participant CLI as "Student or Runner CLI"
    participant Boot as "infra/bootstrap_bigquery_ai.py"
    participant Ledger as ".bq_ai_lab_state.json - fcntl.flock"
    participant GCP as "BigQuery, GCS, DLP, Model Armor"
    participant TD as "infra/teardown_bigquery_ai.py"

    CLI->>Boot: "Bootstrap dataset, GCS samples, and Model Armor template"
    Boot->>GCP: "Seed bq_ai_workshop tables and ensure bq-ai-workshop-ma-guard"
    GCP-->>Boot: "Resource IDs created or verified"
    Boot->>Ledger: "record_resource(kind, resource_id, owner_tag)"
    CLI->>GCP: "Run live guarded lesson SQL and notebooks"
    CLI->>TD: "teardown_owner(owner_tag) or --all"
    TD->>Ledger: "Lock ledger and list active resources for owner_tag"
    TD->>GCP: "Delete tracked BQ objects, GCS prefixes, and MA template"
    GCP-->>TD: "Resources deleted"
    TD->>Ledger: "mark_resource_status(DELETED) atomically"
    TD-->>CLI: "Print JSON report and remaining_active: 0"
```

## Showcase Studio Architecture and Security Boundary

`studio/` runs an interactive 5-tab FastAPI + vanilla static SPA bound strictly to `127.0.0.1:8091` (overridable via `BQ_AI_STUDIO_PORT`, avoiding `:8086`–`:8090` used by peer workshops). When ADC and `GOOGLE_CLOUD_PROJECT` are active, all five tabs execute read-only parameterized BigQuery queries with `maximum_bytes_billed >= 50 MiB` and display a masked project badge (`LIVE BIGQUERY`). When launched unauthenticated or under `tests/test_studio_app.py`, the app switches to a visibly badged `OFFLINE PREVIEW` backed strictly by `studio/preview_fixtures.py`.

Every HTTP response carries `Content-Security-Policy` (`default-src 'self'; script-src 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store`. Health endpoints are exposed on `/api/health` and `/health`. The frontend renders all text through `textContent`, `document.createElement`, and `replaceChildren()`, contains zero `innerHTML` assignments, and replaces native browser dialogs with inline status banners, auto-dismissing toasts, and accessible `<dialog>` modals.

## Reference Hub and Verification Topology

The workshop pairs Layer 1 documentation hubs with six automated quality gates enforced by `tools/verify_workshop.py`.

| Hub or Artifact | Location | Enforced Quality Gate |
| :--- | :--- | :--- |
| **Textbook Lectures** | `lectures/` (`README.md` + `01`–`09`) | Strict Markdown, Mermaid, LaTeX, relative links, zero retired models or URL tallies |
| **Architecture Blueprints** | `architectures/` (`README.md` + `00`–`09`) | Clean Mermaid topologies, empirical platform limits, natural official links |
| **Quick-Reference Cheatsheets** | `cheatsheets/` (`README.md` + `01`–`07`) | Decision matrices, SQL guardrails, FinOps and VPC-SC checklists |
| **Presentation Decks** | `slides/` (`README.md` + `01`–`03`) | Marp decks spanning Modules `01`–`03`, `04`–`06`, and `07`–`09` |
| **Master Reference Index** | `references/README.md` | Complete natural-link reconciliation against `data/bq_ai_docs_urls.json` |
| **Lesson Bundles and Notebooks** | `01_...`–`09_...` + `00_setup_*.ipynb` | `README.md >= 150` lines, math-intuition budget, live SQL dry-run, anti-fake AST rule, scrubbed outputs |
| **Offline and Immutable Tests** | `tests/` + `tests/e2e/MANIFEST.sha256` | Sub-5-second offline pytest suite, Studio security tests, anti-cheater capstone grader, SHA-256 lock |

## Production Readiness Checklist

- [ ] Run `bq_ai_lab.preflight.verify_gcp_preflight(check_live_apis=True)` before executing live notebooks so expired credentials fail fast.
- [ ] Apply [`infra/main.tf`](../infra/README.md) with `enable_spark_network = false` and run `infra/bootstrap_bigquery_ai.py` to seed multi-industry tables, multimodal GCS objects, and safety templates.
- [ ] Validate SQL scripts with `tools/bq_dry_run.py --workshop bigquery-ai-ml-bigframes` before running live queries.
- [ ] Launch [Showcase Studio](../studio/README.md) strictly on `127.0.0.1:8091` and verify `/api/health` returns HTTP `200`.
- [ ] Run `infra/teardown_bigquery_ai.py --all` and confirm `remaining_active: 0` at the end of every lab session.

## Official Documentation References

- [BigQuery AI Overview](https://docs.cloud.google.com/bigquery/docs/ai-introduction)
- [BigQuery Generative AI Overview](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview)
- [BigQuery ML Introduction](https://docs.cloud.google.com/bigquery/docs/bqml-introduction)
- [Analyze Multimodal Data in BigQuery](https://docs.cloud.google.com/bigquery/docs/analyze-multimodal-data)
- [BigQuery DataFrames (BigFrames) Introduction](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction)
- [BigQuery Hosted MCP Server Guide](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp)
