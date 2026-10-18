# 🏛️ Lesson 06.2: Explainable AI (`XAI`) & Feature Attribution Drift — `Sampled Shapley` vs. `Integrated Gradients` vs. `XRAI`

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Even when individual feature histograms look stable, the **interaction** between features can shift—causing a model to suddenly rely on a noisy proxy feature instead of the primary signal. **Agent Platform Explainable AI (`XAI`)** computes local feature attributions on `Endpoint.explain()` and feeds **Feature Attribution Drift Monitoring**—but choosing the wrong XAI algorithm (`Sampled Shapley` vs. `Integrated Gradients` vs. `XRAI`) can either fail mathematically or inflate latency 10x.

---

## 🎯 Learning Objectives

By completing **Lesson 06.2: Explainable AI (`XAI`) & Feature Attribution Drift — `Sampled Shapley` vs. `Integrated Gradients` vs. `XRAI`**, you will be able to:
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
    DEC["Architectural Decision:<br/>06.2"] --> OPT1["Option 1:<br/>Sampled Shapley (`SampledShapleyAttribution`)"]
    DEC["Architectural Decision:<br/>06.2"] --> OPT2["Option 2:<br/>Integrated Gradients (`IntegratedGradientsAttribution`)"]
    DEC["Architectural Decision:<br/>06.2"] --> OPT3["Option 3:<br/>XRAI (`XraiAttribution` — Region-Based Vision XAI)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Sampled Shapley (`SampledShapleyAttribution`)** | `ExplanationParameters({'sampled_shapley_attribution': {'path_count': 15}})` | `path_count` $\times$ forward passes (`~20–120ms`) | Proportional to `path_count` replica CPU usage | **100% model-agnostic**—works on non-differentiable Decision Trees, Random Forests, XGBoost, LightGBM, Scikit-Learn `HistGradientBoosting`, and black-box `CPR` containers; satisfies game-theoretic efficiency | Requires $M \times K$ forward evaluations (`path_count` $\times$ features), making it too slow for 10,000-dimensional raw pixel inputs | **All Tabular Models (XGBoost, Scikit-Learn, CatBoost, LightGBM) & Low-Dimensional Feature Vectors** |
| **Integrated Gradients (`IntegratedGradientsAttribution`)** | `ExplanationParameters({'integrated_gradients_attribution': {'step_count': 50}})` | `step_count` gradient backward passes on GPU (`~15–50ms`) | Low GPU overhead on differentiable tensors | Computes exact path integral $\int_0^1 \frac{\partial F(x' + \alpha(x - x'))}{\partial x_i} d\alpha$ along a straight line from baseline $x'$ to input $x$; scales cleanly to thousands of embedding/pixel dimensions | **Requires a differentiable model (`tf.GradientTape` / PyTorch autograd)**—cannot run on non-differentiable decision trees! | **Differentiable Deep Neural Networks (PyTorch / TensorFlow Text Embeddings, Multimodal & Dense Tabular DNNs)** |
| **XRAI (`XraiAttribution` — Region-Based Vision XAI)** | `ExplanationParameters({'xrai_attribution': {'step_count': 50}})` | `~80–250ms` (Felzenszwalb over-segmentation + IG) | GPU vision inference cost | Groups noisy pixel-level Integrated Gradients into **coherent, human-interpretable superpixel image regions** ranked by positive attribution toward the predicted class | Applicable strictly to 2D/3D image tensor inputs | **Computer Vision, Medical Imaging, Defect Inspection & Satellite Classification** |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Choose XAI method by model differentiability & modality, plus enable Attribution Drift Monitoring
tabular_shapley_spec = {"sampled_shapley_attribution": {"path_count": 20}}
dnn_ig_spec = {"integrated_gradients_attribution": {"step_count": 50}}
vision_xrai_spec = {"xrai_attribution": {"step_count": 50}}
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
| **REST API: ExplanationSpec & ExplanationParameters (Shapley, IG, XRAI)** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/ExplanationSpec](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/ExplanationSpec) |
| **REST API: endpoints.explain Online Explainability** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints/explain](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.endpoints/explain) |
