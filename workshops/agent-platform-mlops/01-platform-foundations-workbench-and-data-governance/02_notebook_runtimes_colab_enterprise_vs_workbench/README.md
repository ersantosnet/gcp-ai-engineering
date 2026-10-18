# 🏛️ Lesson 01.2: Interactive Notebook Runtimes Compared — Colab Enterprise vs. Workbench Instances vs. BigQuery Studio

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Data science teams frequently overspend on idle notebook VMs or get blocked by Docker/VPC restrictions. Agent Platform offers three distinct managed notebook environments—knowing when to use serverless Colab Enterprise Runtime Templates versus customizable Workbench Instances saves up to 65% in development compute cost.

---

## 🎯 Learning Objectives

By completing **Lesson 01.2: Interactive Notebook Runtimes Compared — Colab Enterprise vs. Workbench Instances vs. BigQuery Studio**, you will be able to:
1. **Compare All Platform Options ("More Than One Way To Do It"):** Analyze the architectural trade-offs, p99 latency SLAs, throughput ceilings, and monthly cost models across all 4 options on **Gemini Enterprise Agent Platform**.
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
    DEC["Architectural Decision:<br/>01.2"] --> OPT1["Option 1:<br/>Colab Enterprise (`NotebookRuntimeTemplate`)"]
    DEC["Architectural Decision:<br/>01.2"] --> OPT2["Option 2:<br/>Agent Platform Workbench Instances (`Instance`)"]
    DEC["Architectural Decision:<br/>01.2"] --> OPT3["Option 3:<br/>BigQuery Studio Embedded Notebooks"]
    DEC["Architectural Decision:<br/>01.2"] --> OPT4["Option 4:<br/>Local VS Code / Cloudtop + Remote Agent Platform Execution"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Colab Enterprise (`NotebookRuntimeTemplate`)** | Serverless Managed Runtime + Idle Auto-Shutdown | 5–15s warm attachment | Pay-per-active-second (auto-stops when idle) | Zero VM patching, central IAM/VPC-SC governance via `NotebookRuntimeTemplate`, instant GPU attach | No root Docker daemon or custom boot disk OS modifications | Rapid prototyping, governed enterprise DS teams, and shared runtime templates |
| **Agent Platform Workbench Instances (`Instance`)** | Dedicated Single-Tenant GCE VM + JupyterLab | 0s (if running) / 90s boot | Hourly GCE VM + Persistent Disk cost | Full root/sudo access, custom Docker containers, persistent local `/home/jupyter` disk, Git integration | Incurs compute cost unless stopped or idle-shutdown script triggers | Heavy custom C++/CUDA libraries, multi-container local testing & custom kernels |
| **BigQuery Studio Embedded Notebooks** | Colab Enterprise Runtime inside BigQuery Console | 5–15s warm attachment | Pay-per-active-second + BigQuery SQL bytes | Seamless `%%bigquery` & `bigframes` zero-copy exploration alongside SQL saved queries | Focused on data/SQL workflows rather than multi-file repository packaging | SQL-first EDA, BigFrames feature prototyping, and BQML integration |
| **Local VS Code / Cloudtop + Remote Agent Platform Execution** | Local IDE + `CustomJob` / `RayCluster` submission | 0s local edit | $0 extra notebook VM cost | Full IDE refactoring, Ruff linting, Git branches, AI coding assistants (`agents-cli`) | Requires local ADC/VPC tunnel to reach private cloud endpoints | Production MLOps software engineering & modular package authoring |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

runtime_template = aiplatform.NotebookRuntimeTemplate.create(
    display_name="mlops-gpu-runtime-template",
    machine_type="g2-standard-8",
    accelerator_type="NVIDIA_L4",
    accelerator_count=1,
    idle_shutdown_timeout="120m",
    euc_disabled=False,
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
| **Notebooks Overview on Agent Platform** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/notebooks/overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/notebooks/overview) |
| **Workbench Reference & Architecture** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/notebooks/workbench/reference](https://docs.cloud.google.com/gemini-enterprise-agent-platform/notebooks/workbench/reference) |
| **Workbench Authentication & IAM** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/notebooks/workbench/reference/authentication](https://docs.cloud.google.com/gemini-enterprise-agent-platform/notebooks/workbench/reference/authentication) |
| **Workbench Pre-Installed Libraries** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/notebooks/workbench/reference/libraries](https://docs.cloud.google.com/gemini-enterprise-agent-platform/notebooks/workbench/reference/libraries) |
