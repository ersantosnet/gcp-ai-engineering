# 📡 Lesson 08.3: Production Data Drift Monitoring (PSI / KS-Test), Calibration Decay & Automated Retraining

> **Theme:** Scikit-Learn — P1


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 08.3: Production Data Drift Monitoring (PSI / KS-Test), Calibration Decay & Automated Retraining** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 08.3: Production Data Drift Monitoring (PSI / KS-Test), Calibration Decay & Automated Retraining**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 08.3: Production Data Drift Monitoring (PSI / KS-Test), Calibration Decay & Automated Retraining**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Executive Summary & Architectural Motivation

Every machine learning model begins degrading the moment it is deployed into a dynamic world. Inflation alters dollar transaction distributions, competitor pricing shifts customer elasticity, and upstream engineering teams silently change telemetry schemas. An industrial MLOps platform must distinguish and monitor three distinct degradation regimes:

1. **Covariate Shift ($P_{\text{prod}}(X) \ne P_{\text{ref}}(X)$ while $P(Y \mid X)$ is stable)**: Input feature distributions drift (e.g., macro interest rates rise), pushing queries into sparse regions of the feature space where tree ensembles extrapolate poorly. Detected **without ground-truth labels** via **Population Stability Index (PSI)** and the **Two-Sample Kolmogorov-Smirnov (KS) Test**.
2. **Prediction Shift ($P_{\text{prod}}(\hat{Y}) \ne P_{\text{ref}}(\hat{Y})$)**: Even if individual features show moderate drift, the distribution of predicted probabilities $\hat{p}(y=1 \mid x)$ may shift dramatically—signaling that high-importance features moved in tandem.
3. **Concept Drift & Calibration Decay ($P_{\text{prod}}(Y \mid X) \ne P_{\text{ref}}(Y \mid X)$)**: The structural relationship between features and the target shifts. Detected when delayed ground-truth labels arrive via spikes in **Brier Calibration Loss** and **Expected Calibration Error (ECE)**.

---

## 2. Mathematical Foundations

### 2.1 Population Stability Index (PSI)

Given a reference distribution $X_{\text{ref}}$ partitioned into $B=10$ decile bins $\lbrace I_1, \dots, I_B\rbrace$, let $p_b$ be the fraction of $X_{\text{ref}}$ falling into bin $I_b$ and $q_b$ be the fraction of production traffic $X_{\text{prod}}$ falling into the same fixed bin boundaries $I_b$ (smoothed by $\epsilon = 10^{-4}$ to prevent division by zero):

$$\text{PSI}(P, Q) = \sum_{b=1}^{B} (q_b - p_b) \ln\left(\frac{q_b + \epsilon}{p_b + \epsilon}\right)$$

Notice that $\text{PSI}(P, Q) = D_{\text{KL}}(Q \parallel P) + D_{\text{KL}}(P \parallel Q)$ is the **Jeffreys Symmetric Divergence** over the discretized histogram!

| PSI Value Range | Operational Interpretation | Automated MLOps Action |
| :---: | :--- | :--- |
| $\text{PSI} < 0.10$ | **Green (Stable)** | Normal operation; no action required. |
| $0.10 \le \text{PSI} < 0.25$ | **Amber (Moderate Shift)** | Log telemetry warning; increase label sampling rate. |
| $\text{PSI} \ge 0.25$ | **Red (Critical Drift)** | Fire PagerDuty alert; trigger **Challenger Retraining Pipeline**. |

---

### 2.2 Two-Sample Kolmogorov-Smirnov ($D_{\text{KS}}$) Statistic

For continuous features or predicted probability distributions, the non-parametric two-sample KS statistic measures the maximum vertical distance between the empirical cumulative distribution functions (ECDFs) $F_{\text{ref}}(x)$ and $F_{\text{prod}}(x)$:

$$D_{\text{KS}} = \sup_{x \in \mathbb{R}} \left| F_{\text{ref}}(x) - F_{\text{prod}}(x) \right|$$

---

### 2.3 Automated Champion–Challenger Retraining Loop

```mermaid
flowchart TD
    STREAM["Production Window W_t<br/>(Features X_prod + Delayed Labels y_prod)"] --> MONITOR["Drift & Calibration Monitor<br/>Compute Feature PSI, Prediction KS & Brier Loss"]
    MONITOR --> GATE1{"PSI >= 0.25 OR<br/>Brier Decay > 0.04?"}
    GATE1 -->|"No (Healthy)"| KEEP["Keep Champion Model Active"]
    GATE1 -->|"Yes (Drift Alert!)"| RETRAIN["Trigger Challenger Pipeline<br/>Fit on Recency-Weighted Window"]
    RETRAIN --> GATE2{"Challenger Beats Champion<br/>on Holdout Slice (dAUC >= +0.02)?"}
    GATE2 -->|"Yes"| PROMOTE["Promote Challenger -> New Champion<br/>Export Signed .skops Artifact"]
    GATE2 -->|"No"| ROLLBACK["Abort Promotion & Alert ML On-Call"]
```

---

## 3. Production Scikit-Learn Implementation Pattern

```python
import numpy as np
from scipy.stats import ks_2samp

def calculate_psi(ref: np.ndarray, prod: np.ndarray, n_bins: int = 10, eps: float = 1e-4) -> float:
    quantiles = np.linspace(0, 100, n_bins + 1)
    bin_edges = np.percentile(ref, quantiles)
    bin_edges[0] = -np.inf
    bin_edges[-1] = np.inf

    p = np.histogram(ref, bins=bin_edges)[0] / len(ref)
    q = np.histogram(prod, bins=bin_edges)[0] / len(prod)
    p = np.clip(p, eps, 1.0)
    q = np.clip(q, eps, 1.0)
    return float(np.sum((q - p) * np.log(q / p)))
```

---

## 4. Production Pitfalls & Engineering Checklist

> [!WARNING]
> **Never Recompute PSI Bin Edges on Production Data**: Always compute decile bin boundaries `bin_edges` **strictly on the reference baseline distribution** (`X_ref`), setting `bin_edges[0] = -np.inf` and `bin_edges[-1] = +np.inf`. Re-computing percentiles on `X_prod` forces $q_b = 0.10$ in every bin, resulting in $\text{PSI} = 0.000$ regardless of how severely the data shifted!

* **Avoid Blind Retraining on Corrupted Upstream Data**: If $\text{PSI} > 1.0$ because an upstream ETL pipeline started sending `0.0` or `NULL` for a critical feature, retraining on the corrupted window will poison the Challenger model. Always pair drift triggers with schema/range sanity checks and a Champion vs. Challenger promotion gate.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P1 (`ab0f0742-...`) & P4 (`cfcd4add-...`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Covariate Shift (PSI / KS) vs. Concept Drift (ECE & Rolling Log-Loss)**: When $P(X)$ shifts (PSI $\ge 0.25$) while $P(Y|X)$ remains stable, importance-weighted retraining restores performance; when $P(Y|X)$ drifts (Calibration ECE & Brier degradation), fresh ground-truth labels and champion-challenger retraining are required.

### Official User Guide Links
- [Common pitfalls and recommended practices (Distribution Shift & Leakage)](https://scikit-learn.org/stable/common_pitfalls.html)
- [Probability calibration](https://scikit-learn.org/stable/modules/calibration.html)

### Primary API Reference Links
- [`sklearn.calibration.calibration_curve`](https://scikit-learn.org/stable/modules/generated/sklearn.calibration.calibration_curve.html)
- [`sklearn.metrics.brier_score_loss`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.brier_score_loss.html)
- [`sklearn.metrics.log_loss`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.log_loss.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Probability Calibration curves](https://scikit-learn.org/stable/auto_examples/calibration/plot_calibration_curve.html)
