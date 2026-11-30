# Architecture Blueprint 00: Cloud-Native Apache Spark 4.x & Open Lakehouse Workshop Reference Topology

> **Scope:** End-to-End 7-Module, 25-Lesson (`26`-Notebook) Cloud AI Engineering Curriculum, 5-Runtime Portability Contract, and Deterministic Resource Ledger Architecture
> **Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Cheatsheets Index](../cheatsheets/README.md)

## 1. Architectural Context & Design Mandate

Modern enterprise machine learning and generative AI workloads on petabyte-scale data require a unified architecture that bridges **open table formats** (Apache Iceberg v2/v3 and Delta Lake `UniForm`), **decoupled client-server compute** (Apache Spark 4.x Spark Connect over gRPC), **native vectorized and GPU-accelerated execution** (Managed Spark `2.3` Lightning Engine and NVIDIA L4 GPUs), and **governed multimodal AI & agentic orchestration** (Cloud DLP, Google Cloud Model Armor, Vertex AI Gemini, and Google ADK `2.x` with Managed Spark MCP).

This blueprint defines the master reference topology for `workshops/apache-spark-ml/`:
1. **Zero `local[*]` Policy:** Every lesson and notebook executes against real Google Cloud **Managed Service for Apache Spark** (`ManagedSparkSession` interactive Spark Connect sessions, Serverless Spark Batches, or auto-expiring `3.0-ml-ubuntu24` GCE L4 GPU clusters). Local JVM fallback (`master("local[*]")`, `SPARK_LOCAL_IP`, `local_mode=True`, or `localMode=True`) is strictly prohibited by static AST enforcement.
2. **Three-Layer Pedagogical Topology:**
   - **Layer 1 — Top-Level Reference Hubs:** 7 self-study textbook chapters (`lectures/`), 8 Architecture Decision Records (`architectures/`), 6 decision-matrix cheatsheets (`cheatsheets/`), 3 Marp slide decks (`slides/`), and `INSTRUCTOR_GUIDE.md`.
   - **Layer 2 — Shared Cloud Runtime Foundation (`spark_ml_lab/` & `infra/`):** Fail-fast Step-0 ADC preflight, Terraform IaC (`infra/main.tf`), idempotent Lakehouse bootstrap (`infra/bootstrap_lakehouse.py`), thread/process-safe `.spark_ml_lab_state.json` resource ledger, and deterministic output sanitizer (`spark_ml_lab/sanitizer.py`).
   - **Layer 3 — 7 Modules / 25 Cloud Lessons (`26` 5-Badge Notebooks):** Every lesson directory contains a `>= 150`-line deep-dive `README.md`, an 8-stage 5-badge `.ipynb` notebook with committed sanitized cloud outputs, `demo.py`, `exercise.py`, and `solution.py`.

## 2. End-to-End System Topology (Mermaid Blueprint)

```mermaid
flowchart TB
    subgraph ClientPlane["1. 5-Runtime Portable Client Plane (Thin gRPC / REST Driver-Less Clients)"]
        R1["Local uv Virtualenv<br/>(Python 3.12 + spark_ml_lab)"]
        R2["Consumer Google Colab<br/>(Sparse Checkout + ADC Auth)"]
        R3["Colab Enterprise<br/>(VERTEX_PRODUCT Guarded Auth)"]
        R4["Vertex AI Workbench<br/>(Managed JupyterLab Instance)"]
        R5["BigQuery Studio<br/>(Unified SQL + PySpark Notebook)"]
    end

    subgraph ControlPlane["2. spark_ml_lab Governance, Preflight & Resource Ledger"]
        PF["preflight.py<br/>verify_gcp_preflight()"]
        SM["sessions.py & batches.py<br/>ManagedSparkSession / Batch Builders"]
        LG["ledger.py & teardown.py<br/>fcntl.flock .spark_ml_lab_state.json"]
        SN["sanitizer.py<br/>Project / Token / PII Output Masking"]
    end

    subgraph ComputePlane["3. Google Cloud Managed Service for Apache Spark Compute Tiers"]
        C1["Runtime 3.0 Serverless Spark<br/>(Apache Spark 4.1.2 + Spark Connect gRPC)"]
        C2["Runtime 2.3 Premium Lightning Engine<br/>(Apache Gluten + Meta Velox C++ SIMD)"]
        C3["Serverless Batch + Ephemeral L4 GPUs<br/>(SparkXGBClassifier / TorchDistributor)"]
        C4["Auto-Expiring 3.0-ml-ubuntu24 GCE L4 GPU<br/>(DeepspeedTorchDistributor + RayDP, max_idle=1800s)"]
    end

    subgraph StoragePlane["4. Borderless Open Lakehouse & Warehouse Storage Plane"]
        S1["Public BigLake Iceberg Catalogs<br/>(gs://lakehouse-public-data & nyc-taxi)"]
        S2["Writable Project BigLake Iceberg Catalog<br/>(project_lakehouse • Vended Credentials • WAP)"]
        S3["Delta Lake 4.x UniForm & CDF<br/>(gs://my-project-id-lakehouse/delta/)"]
        S4["BigQuery Storage Read/Write API<br/>(spark_ml_workshop + Stored Procedures)"]
    end

    subgraph AIAndAgentPlane["5. Multimodal GenAI, Safety Gates, Vertex MLOps & Agentic Control"]
        A1["Cloud DLP + Regional Model Armor<br/>(PII De-identification & Prompt/Response Sanitization)"]
        A2["Vertex AI Gemini & Embeddings<br/>(gemini-3.8-flash • gemini-3.5-flash-lite • gemini-embedding-2)"]
        A3["Vertex AI FeatureOnlineStore & KFP v2<br/>(transformWithState Streaming + DataprocPySparkBatchOp)"]
        A4["Google ADK 2.x Workflow & Managed MCP<br/>(dataproc.googleapis.com/mcp + bigquery.googleapis.com/mcp)"]
    end

    ClientPlane --> PF --> SM
    SM --> LG
    SM --> C1 & C2 & C3 & C4
    C1 & C2 & C3 & C4 --> S1 & S2 & S3 & S4
    C1 & C3 --> A1 --> A2
    C1 --> A3
    A4 --> C1 & S4
    C1 & C2 & C3 & C4 --> SN
```

## 3. Five-Runtime Portability & Single-File Bootstrap Contract

Every notebook in `workshops/apache-spark-ml/` carries **5 Launch Badges** (`Open in Colab`, `Open in Colab Enterprise`, `Open in Vertex AI Workbench`, `Open in BigQuery Studio`, and `View on GitHub`) and executes identically across all five environments without changing a single line of lesson code:

| Runtime Environment | Detection Signal | Repository Resolution Mechanism | Authentication & Credential Flow | Default Compute Binding |
| :--- | :--- | :--- | :--- | :--- |
| **Local `uv` Checkout** | `pyproject.toml` present in parent path | Zero-network `sys.path` insertion (`0.00 ms` overhead) + `.env` loader | Local Application Default Credentials (`google.auth.default()`) | `ManagedSparkSession` (`3.0` / `2.3`) in `us-central1` |
| **Consumer Google Colab** | `"google.colab" in sys.modules` and `VERTEX_PRODUCT != "COLAB_ENTERPRISE"` | Sparse git checkout of `workshops/apache-spark-ml` into `tempfile.gettempdir()/_gcp_ai_eng` | Interactive `google.colab.auth.authenticate_user()` + Colab `userdata` | Remote Spark Connect gRPC to `us-central1` |
| **Colab Enterprise** | `os.environ.get("VERTEX_PRODUCT") == "COLAB_ENTERPRISE"` | Sparse git checkout into `/tmp/_gcp_ai_eng` if `pyproject.toml` is absent | **Skips** `authenticate_user()`; uses attached VM/Runtime ADC directly | Native Colab Enterprise / Managed Spark session |
| **Vertex AI Workbench** | `VERTEX_PRODUCT == "WORKBENCH_INSTANCE"` or `DL_ANACONDA_HOME` set | Local clone or automatic sparse git checkout into `/tmp/_gcp_ai_eng` | Attached service account (`spark-workload-sa@my-project-id.iam.gserviceaccount.com`) | Remote Spark Connect gRPC to `us-central1` |
| **BigQuery Studio** | Colab Enterprise runtime inside BigQuery Studio | Sparse git checkout + exports `GOOGLE_CLOUD_LOCATION="us-central1"` & `BQ_LOCATION="US"` | Attached BigQuery Studio runtime credentials (`google.auth.default()`) | Spark Connect + BigQuery Storage API (`spark_ml_workshop`) |

## 4. Seven-Module Curriculum to Infrastructure Mapping

The table below maps all 7 curriculum modules (`01_spark_connect_and_pipelines` through `07_enterprise_mlops_and_agentic_spark`) to their target runtime tier, storage format, and corresponding Architecture Decision Record:

| Module Directory | Lessons | Primary Compute Tier | Primary Storage / Catalog Layer | Architecture Blueprint |
| :--- | :---: | :--- | :--- | :--- |
| `` `01_spark_connect_and_pipelines` `` | `01.1`–`01.4` (4) | Managed Spark Runtime `3.0` (Spark `4.1.2` Connect) | `public_lakehouse`, `nyc_taxi_iceberg`, `project_lakehouse` | `01_spark_connect_ml_and_catalyst_execution_topology.md` |
| `` `02_open_lakehouse_feature_engineering` `` | `02.1`–`02.4` (4) | Managed Spark Runtime `3.0` + BigQuery Spark Proc | BigLake Iceberg v2/v3 WAP, Delta `UniForm` + CDF, BQ Storage API | `02_borderless_lakehouse_iceberg_wap_and_delta_uniform_topology.md` |
| `` `03_lightning_engine_and_acceleration` `` | `03.1`–`03.3` (3) | Managed Spark Runtime `2.3` Premium Lightning Engine + C4A Axion | Partitioned Iceberg v2/v3 tables (`SPJ` + AQE skew handling) | `03_lightning_engine_gluten_velox_and_axion_arm_topology.md` |
| `` `04_distributed_ml_xgboost_and_als` `` | `04.1`–`04.4` (4) | Runtime `3.0` Connect + Serverless L4 GPU Batch + RDD Batch | `project_lakehouse` feature views & `gs://my-project-id-spark-staging` | `04_distributed_ml_rabit_gpu_xgboost_and_als_blocking_topology.md` |
| `` `05_distributed_deep_learning_and_inference` `` | `05.1`–`05.3` (3) | Serverless L4 GPU + `3.0-ml-ubuntu24` GCE L4 GPU (`max_idle=1800s`) | Arrow zero-copy streams + GCS model registry artifacts | `05_gang_scheduled_ddp_deepspeed_zero_raydp_and_modelcache_topology.md` |
| `` `06_multimodal_genai_and_embeddings` `` | `06.1`–`06.3` (3) | Runtime `3.0` + Cloud DLP + Model Armor + Vertex Gemini + BQ AI | Spark 4 `VariantType` Iceberg tables + BigQuery `VECTOR_SEARCH` | `06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md` |
| `` `07_enterprise_mlops_and_agentic_spark` `` | `07.1`–`07.4` (4) | Structured Streaming `transformWithState` + KFP v2 + ADK `2.x` | RocksDB checkpointing + BigQuery + Vertex `FeatureOnlineStore` | `07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md` |

## 5. Network, Security & Org-Policy Compliance (`infra/main.tf`)

Enterprise Google Cloud organizations enforce strict Organization Policies (`constraints/compute.vmExternalIpAccess`, `constraints/storage.uniformBucketLevelAccess`, and `constraints/iam.disableServiceAccountKeyCreation`). The workshop Terraform stack (`workshops/apache-spark-ml/infra/main.tf`) satisfies these constraints out of the box:

1. **Private Google Access (PGA) Custom Subnet & Cloud NAT:**
   - Creates a dedicated VPC (`spark-ml-vpc`) and regional subnet (`spark-ml-us-central1-subnet`, `10.128.0.0/20`) with `private_ip_google_access = true`.
   - Attaches a Cloud Router and Cloud NAT so internal-only Dataproc Serverless workers and `3.0-ml-ubuntu24` GCE L4 GPU nodes (`--no-address`) can reach Google APIs and package mirrors without external IP addresses.
   - Provisions an internal shuffle firewall rule (`allow-spark-internal`) opening TCP/UDP/ICMP across `10.128.0.0/20` for Spark shuffle, Rabit/NCCL GPU rings, and Ray head/worker heartbeats.
2. **Uniform Bucket-Level Access & Vended Credentials:**
   - Configures `gs://my-project-id-lakehouse` and `gs://my-project-id-spark-staging` with `uniform_bucket_level_access = true`.
   - Configures the `google_biglake_iceberg_catalog` resource (`project_lakehouse`) with `credential_mode = "CREDENTIAL_MODE_VENDED_CREDENTIALS"`, issuing scoped downscoped tokens per table scan via `header.X-Iceberg-Access-Delegation=vended-credentials` and `header.x-goog-user-project=my-project-id`.
3. **Zero Service Account Keys:**
   - Relies exclusively on Application Default Credentials (ADC) and IAM impersonation (`spark-workload-sa@my-project-id.iam.gserviceaccount.com`) rather than downloadable JSON private keys.

## 6. Dual-Mode Verification (`--dry-run` vs. `--live-gcp`) & Deterministic Ledger Teardown

```mermaid
sequenceDiagram
    autonumber
    participant CLI as "Developer / CI Runner"
    participant Lab as "spark_ml_lab.sessions / batches"
    participant Ledger as ".spark_ml_lab_state.json (fcntl.flock)"
    participant GCP as "Google Cloud Dataproc / Vertex API"
    participant TD as "spark_ml_lab.teardown"

    CLI->>Lab: "get_spark_session(app_name, owner_tag='m4_01_1')"
    Lab->>GCP: "Create / reuse ManagedSparkSession (ttl='3600s')"
    GCP-->>Lab: "session_id + Spark Connect gRPC channel"
    Lab->>Ledger: "record_resource(kind='session', id=session_id, owner_tag='m4_01_1')"
    CLI->>Lab: "Run distributed Pipeline.fit() & evaluate()"
    CLI->>TD: "teardown_owner('m4_01_1') or teardown_lakehouse.py"
    TD->>Ledger: "Acquire EXCLUSIVE flock & filter active resources by owner_tag"
    TD->>GCP: "Terminate session / delete batch / delete GCE GPU cluster"
    GCP-->>TD: "STATE = TERMINATED / DELETED"
    TD->>Ledger: "Mark resource status='TERMINATED' via atomic os.replace()"
```

- **Concurrent Milestone Safety:** Because `.spark_ml_lab_state.json` uses POSIX `fcntl.flock` advisory locking and atomic `os.replace()` writes, parallel milestone workers can record and tear down their own `owner_tag`-scoped sessions (`teardown_owner("m4")`) without terminating a peer worker's active GPU batch or dropping shared `bootstrap` Iceberg tables.
- **Defense-in-Depth TTLs:** Even if a client process is killed via `SIGKILL`, every `ManagedSparkSession` carries `ttl="3600s"`, every Serverless Batch enforces DWS `allocationTimeout="1800s"`, and the `3.0-ml-ubuntu24` GCE L4 GPU cluster enforces `max_idle="1800s"` (`--max-idle=30m`), guaranteeing zero runaway cloud spend (`<\$0.10` per standard Serverless lesson session).

## 7. Reference Hub Inventory & Automated Quality Gate Topology

To serve as a self-contained textbook, architecture reference, and live instructor-led course, the workshop ships with **24 Reference Hub files** plus `INSTRUCTOR_GUIDE.md` and `00_setup_and_cloud_lakehouse_compass.ipynb`:

| Reference Hub Category | Directory / File Pattern | Count | Enforced Structural & Static Quality Gates |
| :--- | :--- | :---: | :--- |
| **Textbook Chapters** | `` `lectures/01_*.md` `` .. `` `lectures/07_*.md` `` | **7** | `>= 450` lines each, 9-section textbook rubric (`## 3. Intuition & One Worked Example` with operational rules, concise Python/NumPy expressions, one verified Spark worked example, and relative [`learning/`](../../../learning/00-math-for-ai/concept_index.md) deep-dive links), CommonMark-safe LaTeX, Mermaid diagrams, and embedded `assets/01..07_*.png` charts |
| **Architecture Blueprints** | `architectures/00_*.md` .. `architectures/07_*.md` | **8** | `>= 140` lines each (`>= 150` on `00`), Mermaid execution/sequence diagrams, GFM architectural trade-off tables, and official documentation links |
| **Production Cheatsheets** | `cheatsheets/README.md` + `cheatsheets/01_*.md` .. `06_*.md` | **6 (+1)** | `>= 120` lines each (`>= 220` on `06_mllib_to_spark4_migration.md` embedding the complete legacy `pyspark.mllib` & migration reference catalog) |
| **Marp Slide Decks** | `slides/01_*.md` .. `slides/03_*.md` | **3** | `>= 140` lines each, exact Marp YAML frontmatter (`marp: true`, `theme: default`, `paginate: true`), `>= 10` slides per deck, balanced code fences per slide |
| **Instructor Runbook** | [`INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md) | **1** | `>= 220` lines, 3-day flagship & 1-day express schedules, 6-Beat Teaching Rhythm, `bootstrap_lakehouse.py` / `teardown_lakehouse.py` runbooks, and troubleshooting matrix |
| **5-Badge Cloud Notebooks** | `00_setup_*.ipynb` + 25 lesson `*.ipynb` | **26** | 5 Launch Badges (`Colab`, `Colab Enterprise`, `Vertex AI Workbench`, `BigQuery Studio`, `GitHub`), sanitized live GCP outputs, zero `local[*]` / `local_mode=True` AST violations |

## 8. Production Checklist & Official Documentation References

- [ ] Verify Step-0 ADC preflight via `spark_ml_lab.preflight.verify_gcp_preflight()` before creating any Spark session.
- [ ] Run `infra/bootstrap_lakehouse.py --dry-run` offline or live against your target project to seed the `project_lakehouse` Iceberg v2/v3 tables and `spark_ml_workshop` BigQuery dataset.
- [ ] Sanitize all executed `.ipynb` files with `spark_ml_lab.sanitizer.sanitize_notebook_file()` and validate with `python3 tools/check_notebooks.py workshops/apache-spark-ml/`.
- [ ] Verify that all official Apache Spark ML documentation references (`data/spark_ml_docs_urls.json`) are reconciled across the workshop via `python3 tools/verify_workshop.py apache-spark-ml --strict-docs`.
- [ ] Execute `infra/teardown_lakehouse.py` at the end of every lab session and confirm zero active entries remain in `.spark_ml_lab_state.json`.

### Official Documentation Links
- [Google Cloud Managed Service for Apache Spark Overview](https://docs.cloud.google.com/dataproc-serverless/docs/overview)
- [BigLake Iceberg REST Catalog & Open Lakehouse Guide](https://docs.cloud.google.com/lakehouse/docs/iceberg-rest-catalog)
- [Google Cloud Public Lakehouse Datasets](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Apache Spark 4.x Machine Learning Library (MLlib) Guide](https://spark.apache.org/docs/latest/ml-guide.html)
- [Apache Spark 4.x Spark Connect Overview](https://spark.apache.org/docs/latest/spark-connect-overview.html)
