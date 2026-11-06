# 💰 FinOps & 2026 GCP Pricing Reference (`agent-platform-mlops`)

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference

This reference summarizes the **2026 Google Cloud (`us-central1`) on-demand pricing** used by `mlops_lab.pricing` across all 24 lessons in `workshops/agent-platform-mlops/`.

---

## 1. Compute, Training, Feature Serving & Vector Retrieval SKUs (`us-central1`)

| SKU Category | Resource / Machine Type | Unit | 2026 On-Demand Unit Price (USD) | Typical Monthly Baseline (USD) | Cost Optimization Pattern |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **Control Plane APIs** | `google.cloud.aiplatform`, GAPIC gRPC, Terraform, REST | API Call | **\$0.00** | **\$18.50** (Logging/Artifact Registry) | Control plane calls are free; you pay only for underlying provisioned compute & storage. |
| **Colab Enterprise Runtime** | `e2-standard-4` (4 vCPU, 16 GB RAM, 40 active hrs/mo) | Instance-hour | **\$0.154 / hr** | **\$6.16 / mo** | Enable idle auto-shutdown (`--idle-timeout=3600s`) so notebooks bill only during interactive coding. |
| **Vertex AI Workbench Instance** | `n1-standard-4` + 150 GB PD-SSD (160 hrs/mo) | Instance-hour | **\$0.228 / hr** | **\$61.98 / mo** | Stop instances outside work hours or use ephemeral scheduled notebook execution jobs. |
| **CustomTrainingJob (CPU)** | `n1-standard-4` worker (`us-central1`) | Node-hour | **\$0.228 / hr** | **\$45.60 / mo** (200 node-hrs) | Use Spot/Preemptible VMs (`scheduling.strategy = SPOT`) for up to **60–80% discount** with checkpointing. |
| **CustomTrainingJob (L4 GPU)** | `g2-standard-4` + 1x NVIDIA L4 (24 GB VRAM) | Node-hour | **\$0.847 / hr** | **\$169.40 / mo** (200 node-hrs) | Prefer ephemeral `CustomTrainingJob` over idle `PersistentResource` pools when GPU utilization is `< 40%`. |
| **Ray on Agent Platform (`PersistentResource`)** | 2x `n2-standard-8` (Head + Worker, 24x7) | Cluster-hour | **\$0.912 / hr** | **\$656.64 / mo** | Share a single `PersistentResource` across iterative HPO & Ray jobs to eliminate 4-minute cold starts, and tear down when idle. |
| **Vertex AI Vizier HPO** | Black-Box / Bayesian Optimization Trial | Trial | **\$1.00 / trial** (after free tier) | **\$40.00 / mo** | Enable `AutomatedStoppingConfig` (`DecayCurveAutomatedStoppingSpec`) to terminate underperforming trials early. |
| **FeatureOnlineStore (Optimized)** | Optimized Embedding & Low-Latency Serving | Node-hour | **\$0.340 / hr** | **\$244.80 / mo** (1 node, 720 hrs) | Zero-copy BigQuery `FeatureGroup` + `FeatureView` eliminates offline storage duplication; scale nodes down in non-prod. |
| **FeatureOnlineStore (Bigtable)** | Bigtable-backed Online Serving (1 node min) | Node-hour | **\$0.650 / hr** | **\$468.00 / mo** (1 node, 720 hrs) | Choose only when high-frequency streaming row writes are required; otherwise prefer Optimized serving. |
| **Vector Search (`ScaNN`)** | `IndexEndpoint` (`e2-standard-16` shard replica) | Node-hour | **\$0.642 / hr** | **\$462.24 / mo** (1 replica, 720 hrs) | For `< 5M` vectors or bursty traffic, compare against **Vector Search 2.0** serverless auto-indexing or BigQuery `VECTOR_SEARCH`. |
| **Vertex AI Pipelines (KFP v2)** | Managed Argo/KFP DAG Orchestration Fee | Pipeline run | **\$0.03 / run** | **\$9.00 / mo** (300 runs) | Enable `enable_caching=True` on deterministic KFP components so unchanged steps cost \$0 compute. |
| **Online Prediction `Endpoint`** | `n1-standard-2` (`min_replica_count=1`) | Node-hour | **\$0.114 / hr** | **\$82.08 / mo** | Co-host multiple lightweight models on a shared `DeploymentResourcePool` or use `min_replica_count=0` scale-to-zero where supported. |
| **Model Monitoring v2** | Skew & Drift Job over BigQuery / Vertex request logs | GB analyzed | **\$3.50 / GB** | **\$35.00 / mo** | Sample prediction request logs (`sampling_rate=0.1`) and run scheduled daily checks instead of 100% continuous scanning. |
| **BigQuery On-Demand SQL** | `FeatureGroup` views, batch inference & drift SQL | TiB scanned | **\$6.25 / TiB** | **\$12.50 / mo** | Partition tables by `DATE(feature_timestamp)` and cluster by `entity_id` to prune scanned bytes by 90%+. |

---

## 2. Workshop Cost Guardrails (`mlops_lab`)

1. **`--plan` (Default Offline Mode — $0.00):**
   - Running `python3 demo.py` or `python3 demo.py --plan` executes the deterministic `mlops_lab` resource planner, computes 2026 SKU cost estimates, and saves headless Matplotlib trade-off charts under `outputs/lesson_<id>_tradeoff.png` with zero cloud billing.
2. **`--live --yes-i-accept-costs` (Guarded Live SDK Mode):**
   - Invoking `--live` without `--yes-i-accept-costs` exits immediately with code `2` and displays the estimated single-run cost (`~$0.04 USD`) and hourly ceiling (`$0.23/hr`).
   - Provisioned resources are automatically tagged with `workshop=agent-platform-mlops`, `managed_by=mlops-lab`, and `ttl_hours=4`, and recorded in `.mlops_lab_state.json`.
3. **`--teardown` (Deterministic Cleanup):**
   - Running `python3 demo.py --teardown` reads `.mlops_lab_state.json` and removes all resources registered by that lesson.
