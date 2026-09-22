# 🌲 Module 05: Ensembles, Modern Gradient Boosting & Decision Thresholds


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Module 05: Ensembles, Modern Gradient Boosting & Decision Thresholds** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

Welcome to **Module 05** of the Scikit-Learn Machine Learning & MLOps Workshop! In Phase 2, we saw that individual Decision Trees suffer from high variance, while Linear Models and SVMs require aggressive preprocessing and struggle with non-monotonic interactions. In this module, we master the **workhorses of modern tabular machine learning**: Variance-reducing Bagging & Random Forests, LightGBM-inspired Histogram Gradient Boosted Decision Trees (`HistGradientBoosting`), Out-of-Fold Stacking Meta-Ensembles, and Post-Processing Calibration & Profit-Optimal Decision Thresholds.

---

## 🗺️ Architectural Progression & Data Flow

```mermaid
flowchart LR
    subgraph PARALLEL["05.1 Variance Reduction (Parallel)"]
        B1["Bootstrap Sample 1"] --> T1["Deep Tree 1"]
        B2["Bootstrap Sample 2"] --> T2["Deep Tree 2"]
        B3["Bootstrap Sample B"] --> T3["Deep Tree B"]
        T1 & T2 & T3 --> RF["Random Forest / ExtraTrees<br/>+ Out-Of-Bag (OOB) Validation"]
    end

    subgraph SEQUENTIAL["05.2 Bias Reduction (Sequential)"]
        H0["Initial Prediction F_0(x)"] --> H1["Tree 1 on Pseudo-Residuals<br/>(256-Bin Histograms)"]
        H1 --> H2["Tree 2 + Native NaN Routing<br/>+ Monotonic Constraints"]
        H2 --> HGB["HistGradientBoosting<br/>Classifier / Regressor"]
    end

    subgraph STACKING["05.3 Meta-Learning"]
        RF & HGB --> OOF["5-Fold Cross-Fitted<br/>Out-Of-Fold Predictions"]
        OOF --> META["Logistic / Ridge Meta-Learner<br/>(StackingClassifier)"]
    end

    subgraph DECISION["05.4 Calibration & Decision Policy"]
        META --> CAL["CalibratedClassifierCV<br/>(Platt Sigmoid / Isotonic)"]
        CAL --> THR["TunedThresholdClassifierCV<br/>(Custom Business Profit Matrix)"]
    end
```

---

## 📚 Module 05 Curriculum Table

| Lesson | Topic | Folder | Key Scikit-Learn Classes & Concepts |
| :---: | :--- | :--- | :--- |
| **05.1** | **Bagging, Random Forests & Out-Of-Bag Validation** | [`01_bagging_and_random_forests`](./01_bagging_and_random_forests/README.md) | Variance reduction formula $\frac{1-\rho}{B}\sigma^2 + \rho\sigma^2$, `BaggingClassifier`, `RandomForestClassifier`, `ExtraTreesClassifier`, and zero-leakage validation with `oob_score=True` ($1 - e^{-1} \approx 63.2\%$). |
| **05.2** | **Modern Gradient Boosting (`HistGradientBoosting`)** | [`02_modern_gradient_boosting_histgbdt`](./02_modern_gradient_boosting_histgbdt/README.md) | Taylor-expanded functional gradient descent, $O(\text{bins})$ 256-bin histograms, `HistGradientBoostingClassifier`, `HistGradientBoostingRegressor`, native `NaN` routing, native categorical splits (`categorical_features="from_dtype"`), and domain safety via `monotonic_cst`. |
| **05.3** | **Voting & Out-of-Fold Stacking Meta-Ensembles** | [`03_voting_and_stacking_meta_ensembles`](./03_voting_and_stacking_meta_ensembles/README.md) | Hard vs Soft probability voting (`VotingClassifier`), preventing target leakage via cross-fitted out-of-fold (`cross_val_predict`) matrices, `StackingClassifier`, and `StackingRegressor`. |
| **05.4** | **Probability Calibration & Profit Threshold Tuning** | [`04_probability_calibration_and_threshold_tuning`](./04_probability_calibration_and_threshold_tuning/README.md) | Proper scoring rules (Brier Score, Log-Loss), reliability diagrams (`CalibrationDisplay`), `CalibratedClassifierCV` (Platt Sigmoid vs Isotonic Regression), and cost-sensitive decision optimization with `TunedThresholdClassifierCV`. |

---

## 🎯 Learning Objectives

By completing Module 05, you will be able to:
1. **Prove and Engineer Variance Reduction**: Decompose ensemble variance into individual estimator variance $\sigma^2$ and pairwise correlation $\rho$, and leverage `max_features` and `ExtraTreesClassifier` to break tree correlation.
2. **Eliminate Heavy Preprocessing for Tabular GBDTs**: Build blazing-fast `HistGradientBoosting` models that natively handle missing values (`np.nan`), high-cardinality `category` columns, and regulatory monotonic constraints (`monotonic_cst`).
3. **Architect Leakage-Free Stacked Ensembles**: Combine linear models, neural networks, random forests, and gradient boosting using cross-fitted out-of-fold predictions in `StackingClassifier` and `StackingRegressor`.
4. **Decouple Probabilistic Estimation from Business Decisions**: Diagnose S-curve and overconfident probability distortions using `CalibrationDisplay`, calibrate outputs with `CalibratedClassifierCV`, and optimize the exact decision threshold $t^*$ maximizing dollar ROI via `TunedThresholdClassifierCV`.
