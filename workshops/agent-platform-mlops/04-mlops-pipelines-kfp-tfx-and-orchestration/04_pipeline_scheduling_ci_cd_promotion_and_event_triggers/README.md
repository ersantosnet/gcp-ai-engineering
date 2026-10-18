# 🏛️ Lesson 04.4: Pipeline Scheduling (`PipelineJobSchedule`), CI/CD Promotion & Event-Driven Retraining Triggers

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Manual notebook or CLI pipeline submissions do not scale across `dev`, `staging`, and `prod` environments. Production MLOps requires two automated trigger mechanisms: **time-based recurring schedules (`PipelineJobSchedule`)** and **event-driven triggers** (new training data landing in BigQuery/GCS or a Model Monitoring drift alert firing in Pub/Sub).

---

## 🎯 Learning Objectives

By completing **Lesson 04.4: Pipeline Scheduling (`PipelineJobSchedule`), CI/CD Promotion & Event-Driven Retraining Triggers**, you will be able to:
1. **Compare All Platform Options ("More Than One Way To Do It"):** Analyze the architectural trade-offs, p99 latency SLAs, throughput ceilings, and monthly cost models across all 3 options on **Gemini Enterprise Agent Platform**.
2. **Write Production SDK Configurations:** Implement clean `google.cloud.aiplatform` and `kfp` configurations via [`demo.py`](./demo.py) and [`demo.ipynb`](./demo.ipynb).
3. **Verify Architectural Decisions Quantitatively:** Complete the hands-on engineering challenge in [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py).

---

## 🛠️ Required Resources & Prerequisites

- **Local Simulation Mode (`--dry-run` Default — 100% Free):**
  - Python `3.11+` (`pandas`, `numpy`, `matplotlib`). Runs in `<2 seconds` locally without incurring cloud billing.
- **Live Google Cloud Mode (`--live` Optional):**
  - GCP Project with `aiplatform.googleapis.com` enabled and Application Default Credentials (`gcloud auth application-default login`).

---

## 🏛️ Architectural Topology & Decision Flow

```mermaid
flowchart TD
    DEC["Architectural Decision:<br/>04.4"] --> OPT1["Option 1:<br/>Native `PipelineJobSchedule` (`create_schedule`)"]
    DEC["Architectural Decision:<br/>04.4"] --> OPT2["Option 2:<br/>Eventarc + Cloud Run / Cloud Functions Trigger"]
    DEC["Architectural Decision:<br/>04.4"] --> OPT3["Option 3:<br/>GitOps CI/CD Promotion (Cloud Build / GitHub Actions)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Native `PipelineJobSchedule` (`create_schedule`)** | `pipeline_job.create_schedule(cron='0 2 * * 0')` | Managed cron dispatcher inside Agent Platform | No extra scheduler fee ($0.03 per triggered `PipelineJob`) | Zero external infrastructure (no Cloud Scheduler or Composer needed), manages `max_concurrent_run_count`, pause/resume via SDK or Console | Time-based cron only (`TZ=America/New_York 0 2 * * *`); cannot react directly to a Pub/Sub message payload | Weekly/nightly scheduled model retraining and scheduled feature/evaluation audits |
| **Eventarc + Cloud Run / Cloud Functions Trigger** | Pub/Sub or Cloud Audit Log $\rightarrow$ `PipelineJob.submit()` | 1–3 seconds from event to pipeline start | Serverless pennies per million events | Reacts immediately to **Model Monitoring Drift Alerts**, **BigQuery table load completion**, or **GCS object finalize** events with dynamic parameters | Requires a 30-line Cloud Run / Function handler and service account IAM binding | Drift-triggered closed-loop retraining and data-arrival-driven pipelines |
| **GitOps CI/CD Promotion (Cloud Build / GitHub Actions)** | Git Tag / PR Merge $\rightarrow$ Compile KFP YAML $\rightarrow$ Artifact Registry | Triggered on code/config commit | Standard CI runner minutes | Compiles `@dsl.pipeline` into versioned KFP YAML/OCI templates in **Artifact Registry**, runs unit tests, and promotes immutable templates from `staging` to `prod` | Triggered by code changes rather than data drift | Continuous Delivery of ML pipelines (`CT` + `CI/CD`) |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

schedule = pipeline_job.create_schedule(
    display_name="weekly-sunday-2am-retraining",
    cron="TZ=UTC 0 2 * * 0",
    max_concurrent_run_count=1,
    max_run_count=52,
)
```

---

## 🧪 Hands-On Files in This Sub-Module

| File | Purpose | How to Run |
| :--- | :--- | :--- |
| **[`demo.py`](./demo.py)** | Quantitative Multi-Option Trade-Off Simulator, Headless Matplotlib Chart Generator & SDK Blueprint | `python3 demo.py --dry-run` |
| **[`demo.ipynb`](./demo.ipynb)** | Interactive Jupyter Notebook with Trade-Off DataFrames, Visualizations, `df_exercise` & `df_solution` | Open in Jupyter / Colab Enterprise / VS Code |
| **[`exercise.py`](./exercise.py) & [`solution.py`](./solution.py)** | Enterprise SLA & TCO Architecture Selection Challenge + Verified Reference Solution | `python3 solution.py` |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

| Documentation Guide / API Reference | Official URL |
| :--- | :--- |
| **Schedule a Recurring Pipeline Run (`PipelineJobSchedule`)** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/schedule-pipeline-run](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/schedule-pipeline-run) |
| **REST API: schedules Resource Reference** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.schedules](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.schedules) |
| **Run & Govern Pipeline Jobs** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/run-pipeline](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/run-pipeline) |
