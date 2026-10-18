# 🏛️ Lesson 06.3: Closed-Loop Automated Retraining (`Zero-Touch` vs. `Human-in-the-Loop`) & FinOps Cost Governance

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Detecting drift is useless if nobody acts on the alert—yet blindly auto-promoting a retrained model during a broken upstream data outage can push a corrupt model into production! Designing the **Closed-Loop Retraining Architecture** requires balancing **Zero-Touch Automation** against **Human-in-the-Loop Approval Gates**, while applying **FinOps cost controls** across training and serving.

---

## 🎯 Learning Objectives

By completing **Lesson 06.3: Closed-Loop Automated Retraining (`Zero-Touch` vs. `Human-in-the-Loop`) & FinOps Cost Governance**, you will be able to:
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
    DEC["Architectural Decision:<br/>06.3"] --> OPT1["Option 1:<br/>Gated Automatic Retraining + Canary Promotion (Recommended Enterprise Pattern)"]
    DEC["Architectural Decision:<br/>06.3"] --> OPT2["Option 2:<br/>Human-in-the-Loop (`HITL`) Registry Approval Gate"]
    DEC["Architectural Decision:<br/>06.3"] --> OPT3["Option 3:<br/>FinOps Compute Optimization (`Spot` vs. `DWS` vs. `DeploymentResourcePool` vs. `ScaleToZeroSpec`)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Gated Automatic Retraining + Canary Promotion (Recommended Enterprise Pattern)** | Drift Alert $\rightarrow$ Pub/Sub $\rightarrow$ KFP `PipelineJob` $\rightarrow$ `ModelEvaluation` Gate $\rightarrow$ `10%` Canary | Fully automated up to `10%` canary; auto-promotes to `100%` after 24h zero-anomaly check | $0.03 per retraining pipeline + training compute | Combines immediate automated retraining on fresh BigQuery data with strict offline `ModelEvaluation` slice gates (`challenger_auc >= champion_auc + 0.005`) and safe canary rollout | Requires maintaining an automated golden holdout evaluation dataset in BigQuery | **Tier-1 production fraud, churn, pricing, and recommendation systems** |
| **Human-in-the-Loop (`HITL`) Registry Approval Gate** | Drift Alert $\rightarrow$ KFP Trains `challenger` Version $\rightarrow$ Pauses for Lead DS Approval (`champion` alias swap) | Automated training; manual sign-off for production promotion | $0.03 per pipeline + training compute | Guarantees regulatory sign-off (SR 11-7 / EU AI Act high-risk models) before any weight change affects live customer decisions | Human review latency (hours to days) | **Regulated credit underwriting, clinical decision support, and compliance-mandated models** |
| **FinOps Compute Optimization (`Spot` vs. `DWS` vs. `DeploymentResourcePool` vs. `ScaleToZeroSpec`)** | Cross-stack cost governance | 0% accuracy loss; 60–90% TCO reduction | Saves 60–70% on Training (`Spot`) & 70–90% on Serving (`Co-Hosting` / `ScaleToZero`) | Matches every workload to its lowest-cost execution tier without sacrificing production SLAs | Requires checkpointing (`AIP_CHECKPOINT_DIR`) on Spot training jobs | **Mandatory FinOps hygiene for every enterprise AI/ML platform team** |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Closed-Loop Retraining Policy Evaluation Gate
def evaluate_retraining_promotion_gate(
    champion_auc: float,
    challenger_auc: float,
    max_slice_skew_jsd: float,
    min_improvement: float = 0.005,
) -> dict:
    passed = (challenger_auc >= champion_auc + min_improvement) and (max_slice_skew_jsd < 0.15)
    return {"promote_to_canary": passed, "target_traffic_split": {"challenger": 20, "champion": 80} if passed else {"champion": 100}}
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
| **Schedule & Automate Pipeline Runs** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/schedule-pipeline-run](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/schedule-pipeline-run) |
| **Machine Learning Pricing & FinOps Optimization** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/pricing](https://docs.cloud.google.com/gemini-enterprise-agent-platform/pricing) |
| **Machine Learning Quotas & Capacity Planning** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/quotas](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/quotas) |
