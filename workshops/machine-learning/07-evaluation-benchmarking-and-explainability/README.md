# 📊 Module 07: Model Evaluation, Statistical Benchmarking & Explainability


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Module 07: Model Evaluation, Statistical Benchmarking & Explainability** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

Welcome to **Module 07** of the Scikit-Learn Machine Learning & MLOps Workshop. Once you know how to construct feature pipelines and train modern ensemble estimators, the single biggest differentiator between an amateur experiment and an industrial ML system is **statistical rigor in evaluation, benchmarking, and explainability**.

In this module, we eliminate optimistic tuning leakage through **Nested Cross-Validation** and **Successive Halving**, establish statistically defensible **multi-model tournaments with 95% Bootstrap Confidence Intervals and Subgroup Slice Auditing**, and open the black box using **Held-Out Permutation Importance, Partial Dependence Plots (PDP), and Individual Conditional Expectation (ICE)**.

---

## 🗺️ Module Architecture & Workflow

```mermaid
flowchart LR
    subgraph L1["07.1 Hyperparameter Search & Nested CV"]
        A1["Outer K-Fold Split<br/>(Unbiased Generalization)"] --> A2["Inner HalvingRandomSearchCV<br/>(Successive Halving Tournament)"]
        A2 --> A3["Optimism Bias Audit<br/>(Non-Nested vs Nested Gap)"]
    end

    subgraph L2["07.2 Multi-Model Benchmarking & Slices"]
        B1["6 Algorithm Families<br/>(KNN, LogReg, Tree, SVM, RF, HistGBDT)"] --> B2["Non-Parametric Bootstrap<br/>(95% Confidence Intervals)"]
        B2 --> B3["Latency vs ROC-AUC<br/>Pareto Frontier"]
        B3 --> B4["Subgroup Slice Audit<br/>(Disparity & Error Analysis)"]
    end

    subgraph L3["07.3 Post-Hoc Explainability"]
        C1["Impurity (MDI) Trap<br/>(High-Cardinality Noise Inflation)"] --> C2["Held-Out Permutation Importance<br/>(Out-of-Sample Delta Score)"]
        C2 --> C3["Global PDP vs Local ICE<br/>(Heterogeneous Interactions)"]
    end

    L1 --> L2 --> L3
```

---

## 📚 Lesson Curriculum

| Lesson | Title | Directory | Key Scikit-Learn APIs & Statistical Concepts |
| :---: | :--- | :--- | :--- |
| **07.1** | **Hyperparameter Optimization & Nested Cross-Validation** | [`01_hyperparameter_optimization_and_nested_cv`](./01_hyperparameter_optimization_and_nested_cv/README.md) | `RandomizedSearchCV`, `HalvingRandomSearchCV`, `HalvingGridSearchCV`, inner vs. outer CV loops, and quantifying selection optimism bias. |
| **07.2** | **Multi-Model Benchmarking, Bootstrapping & Slice Auditing** | [`02_multi_model_benchmarking_and_bootstrapping`](./02_multi_model_benchmarking_and_bootstrapping/README.md) | 6-family algorithm tournament (`KNN`, `LogisticRegression`, `DecisionTree`, `SVC`, `RandomForest`, `HistGradientBoosting`), 95% bootstrap CIs, latency Pareto frontier, and demographic/segment slice auditing. |
| **07.3** | **Model Explainability: Permutation Importance, PDP & ICE** | [`03_explainability_permutation_pdp_and_ice`](./03_explainability_permutation_pdp_and_ice/README.md) | Exposing Mean Decrease in Impurity (`feature_importances_`) bias on high-cardinality features, held-out `permutation_importance`, and `PartialDependenceDisplay` (`kind='both'` for PDP + ICE). |

---

## 🎯 Learning Objectives

By completing Module 07, you will be able to:
1. **Accelerate Hyperparameter Tuning by 5x–10x**: Replace brute-force grid searches with continuous statistical distributions in `RandomizedSearchCV` and multi-fidelity tournament elimination in `HalvingRandomSearchCV`.
2. **Eliminate Selection Bias**: Implement **Nested Cross-Validation** to separate model selection from generalization error estimation, proving how single-loop tuning inflates validation metrics.
3. **Make Statistically Defensible Model Decisions**: Compute 95% non-parametric bootstrap confidence intervals across accuracy, ROC-AUC, PR-AUC, and Brier loss while mapping the **Inference Latency vs. Predictive Power Pareto Frontier**.
4. **Audit Fairness & Subgroup Reliability**: Evaluate model calibration and false-negative rates across granular data slices to prevent silent failures on vulnerable or high-value customer cohorts.
5. **Explain Complex Ensembles Faithfully**: Prove why tree impurity importance fails on noisy high-cardinality features, compute test-set `permutation_importance`, and uncover hidden feature interactions where opposite Individual Conditional Expectation (ICE) trajectories cancel out in flat Partial Dependence Plots (PDP).

---

## 🚀 Running the Lessons

```bash
# Lesson 07.1: Hyperparameter Optimization & Nested CV
python3 07-evaluation-benchmarking-and-explainability/01_hyperparameter_optimization_and_nested_cv/demo.py
python3 07-evaluation-benchmarking-and-explainability/01_hyperparameter_optimization_and_nested_cv/solution.py

# Lesson 07.2: Multi-Model Benchmarking & Bootstrapping
python3 07-evaluation-benchmarking-and-explainability/02_multi_model_benchmarking_and_bootstrapping/demo.py
python3 07-evaluation-benchmarking-and-explainability/02_multi_model_benchmarking_and_bootstrapping/solution.py

# Lesson 07.3: Explainability (Permutation Importance, PDP & ICE)
python3 07-evaluation-benchmarking-and-explainability/03_explainability_permutation_pdp_and_ice/demo.py
python3 07-evaluation-benchmarking-and-explainability/03_explainability_permutation_pdp_and_ice/solution.py
```
