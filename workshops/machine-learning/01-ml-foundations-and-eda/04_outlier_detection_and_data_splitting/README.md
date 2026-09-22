# 🛡️ Lesson 01.4: Multivariate Outlier Detection & Leakage-Free Data Splitting

> **Theme:** Scikit-Learn — P1: Core & User Guides


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 01.4: Multivariate Outlier Detection & Leakage-Free Data Splitting** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 01.4: Multivariate Outlier Detection & Leakage-Free Data Splitting**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 01.4: Multivariate Outlier Detection & Leakage-Free Data Splitting**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Joint Anomalies & Group Leakage

### Why Univariate Thresholds Fail ($Z$-Score / IQR)
A multivariate observation $\mathbf{x} = (x_1, x_2)$ can fall well within normal marginal bounds ($|z_1| < 2, |z_2| < 2$) while violating the joint correlation structure (e.g., a patient with low resting heart rate *and* dangerously low systolic pulse pressure simultaneously).

```mermaid
flowchart TD
    RAW["Raw Multi-Entity Dataset<br/>(X, y, group_id)"] --> SPLIT["1. Outer Split: StratifiedGroupKFold<br/>(Zero Entity Overlap Across Folds)"]
    SPLIT --> TRAIN["Training Fold (X_train, y_train)"]
    SPLIT --> VAL["Validation Fold (X_val, y_val)"]
    TRAIN --> FIT_OD["2. Fit Outlier Detector on Train ONLY<br/>LocalOutlierFactor(novelty=True) / IsolationForest"]
    FIT_OD --> FILTER["Filter Corrupted Train Rows<br/>(inlier_mask = pred == 1)"]
    FILTER --> FIT_ML["3. Fit Downstream Pipeline on Clean Train"]
    FIT_ML --> EVAL["4. Evaluate on Untouched Validation Fold"]
    VAL --> EVAL
```

### Scikit-Learn Multivariate Anomaly Detectors
1. **`IsolationForest(contamination=..., random_state=42)`**:
   Recursively partitions space using random axis-aligned cuts. Anomalies require significantly fewer splits to isolate, yielding a shorter expected path length $E(h(\mathbf{x}))$ from the root node.
2. **`LocalOutlierFactor(n_neighbors=20, novelty=True)`**:
   Compares the **local reachability density** $\text{lrd}_k(\mathbf{x})$ of a point to the average local reachability density of its $k$ nearest neighbors.
   > **CRITICAL**: By default, `LocalOutlierFactor` operates in transductive mode (`novelty=False`) and has no `.predict()` method for new data. To fit on `X_train` and evaluate on `X_val` without data leakage, you **must** set `novelty=True`.

---

## 2. Leakage-Free Cross-Validation Splitters

| Splitter | Preserves Class Ratio $P(y)$? | Prevents Group/Entity Leakage? | Primary Production Use Case |
| :--- | :---: | :---: | :--- |
| `KFold` | ❌ | ❌ | Balanced continuous regression with independent rows |
| `StratifiedKFold` | ✅ | ❌ | Imbalanced classification with strictly i.i.d. rows |
| `GroupKFold` | ❌ | ✅ | Repeated measurements per patient, merchant, or device |
| **`StratifiedGroupKFold`** | **✅** | **✅** | **Imbalanced classification with multiple rows per entity** |

---

## 3. Production Pitfalls & Engineering Checklist

1. **Ignoring Entity Grouping (`patient_id`, `customer_id`, `session_id`)**: If the same patient appears 8 times in the dataset and `StratifiedKFold` places 6 visits in `train` and 2 visits in `test`, a high-capacity tree model memorizes the patient's baseline vitals and reports an illusory $0.92$ ROC-AUC that collapses to $0.74$ on new patients. Always use `GroupKFold` or `StratifiedGroupKFold`.
2. **Filtering Outliers from the Validation/Test Set**: Unless an anomaly is a proven sensor hardware corruption rejected by an upstream API schema gate, test folds must remain unfiltered so evaluation reflects real production traffic.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P1: Core & User Guides & P3 (`2f1e3943-...`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **`sklearn.base.clone()` & `random_state` Semantics**: Passing an integer seed (`random_state=42`) to a stochastic estimator inside `cross_validate` causes `clone()` to reset the RNG to the **exact same seed** at the start of every fold. Passing `random_state=np.random.RandomState(42)` shares a mutable RNG instance whose state advances across fold clones. Conversely, CV splitters (`StratifiedGroupKFold`) *should* receive integer seeds so candidate models are evaluated on identical splits.
- **Detection Error Tradeoff (`DetCurveDisplay` / `det_curve`)**: Plots False Negative Rate (Miss Rate) vs. False Positive Rate (False Alarm Rate) on normal deviate axes, providing linear separation for comparing anomaly detectors at strict false-alarm budgets.

### Official User Guide Links
- [Novelty and Outlier Detection](https://scikit-learn.org/stable/modules/outlier_detection.html)
- [Cross-validation: evaluating estimator performance](https://scikit-learn.org/stable/modules/cross_validation.html)
- [Common pitfalls and recommended practices (Randomness & Leakage)](https://scikit-learn.org/stable/common_pitfalls.html)

### Primary API Reference Links
- [`sklearn.ensemble.IsolationForest`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html)
- [`sklearn.neighbors.LocalOutlierFactor`](https://scikit-learn.org/stable/modules/generated/sklearn.neighbors.LocalOutlierFactor.html)
- [`sklearn.model_selection.StratifiedGroupKFold`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html)
- [`sklearn.metrics.DetCurveDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.DetCurveDisplay.html)
- [`sklearn.base.clone`](https://scikit-learn.org/stable/modules/generated/sklearn.base.clone.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Comparing anomaly detection algorithms for outlier detection on toy datasets](https://scikit-learn.org/stable/auto_examples/miscellaneous/plot_anomaly_comparison.html)
- [Visualizing cross-validation behavior in scikit-learn](https://scikit-learn.org/stable/auto_examples/model_selection/plot_cv_indices.html)
