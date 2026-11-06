# 🤝 Lesson 05.3: Voting & Out-Of-Fold Stacking Meta-Ensembles

> **Theme:** Scikit-Learn — P2: Supervised Learning


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 05.3: Voting & Out-Of-Fold Stacking Meta-Ensembles** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 05.3: Voting & Out-Of-Fold Stacking Meta-Ensembles**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 05.3: Voting & Out-Of-Fold Stacking Meta-Ensembles**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Structural Diversity & Meta-Learning

In Lessons 05.1 and 05.2, we saw homogeneous ensembles (`RandomForest`, `HistGradientBoosting`) that combine many instances of the *same* base learner (Decision Trees). However, different algorithm families possess fundamentally orthogonal inductive biases:
* **Linear Models (`LogisticRegression`, `Ridge`)**: Capture global hyperplane trends and extrapolate smoothly, but miss axis-aligned step interactions.
* **Kernel & Neural Estimators (`SVC`, `MLPClassifier`)**: Capture smooth radial or dense latent representations.
* **Tree Ensembles (`RandomForest`, `HistGradientBoosting`)**: Capture non-monotonic, axis-aligned localized sub-regions, but produce step-function boundaries.

When we combine **structurally diverse model families**, their errors occur in different regions of the feature space ($\text{Corr}(e_i, e_j) \ll 1$), allowing a meta-ensemble to outperform the single best model in the pool.

---

## 2. Voting vs. Out-Of-Fold Stacking (`StackingClassifier` / `StackingRegressor`)

### A. `VotingClassifier` (`voting="hard"` vs. `voting="soft"`)
* **Hard Voting**: Predicts the majority class label $\hat{y} = \text{mode}\lbrace\hat{y}_1(x), \dots, \hat{y}_M(x)\rbrace$. Ignores model confidence.
* **Soft Voting**: Averages calibrated class probabilities across estimators with optional weights $w_m$:

$$\hat{P}(y=1 \mid x) = \sum_{m=1}^M w_m P_m(y=1 \mid x), \qquad \sum_{m=1}^M w_m = 1$$

### B. `StackingClassifier` & `StackingRegressor` (Wolpert's Stacked Generalization)
Instead of fixing static weights $w_m$, **Stacking** trains a **Level-1 Final Estimator (Meta-Learner)** (typically `LogisticRegression` or `RidgeCV`) to learn optimal combinations of the Level-0 base models.

> ⚠️ **Critical Anti-Pattern: In-Sample Meta-Feature Leakage**
> If you train Level-0 models on `X_train` and then feed their in-sample predictions `model.predict_proba(X_train)` into the Level-1 meta-learner, an overfitted base model (like an unpruned `RandomForest` with 99.9% training accuracy) will appear near-perfect to the meta-learner! The meta-learner will assign almost 100% weight to the most overfitted model and collapse on unseen test data.

**How `StackingClassifier` Prevents Leakage (`cross_val_predict`)**:
1. Level-0 base estimators are cross-fitted via $K$-Fold Cross-Validation (`cv=5`), generating **100% Out-Of-Fold (OOF) predictions** $Z_{\text{OOF}} \in \mathbb{R}^{N \times M}$ where row $i$'s prediction comes strictly from a fold that never saw row $i$.
2. The Level-1 `final_estimator` is trained **exclusively on $Z_{\text{OOF}}$**.
3. Finally, all Level-0 base estimators are refitted on the full `X_train` for inference.

```mermaid
flowchart TD
    subgraph LEVEL0["Level-0 Diverse Base Pipelines"]
        PIPE_LR["StandardScaler + LogisticRegression<br/>(Global Linear Hyperplane)"]
        PIPE_MLP["StandardScaler + MLPClassifier<br/>(Smooth Neural Representation)"]
        PIPE_RF["RandomForestClassifier<br/>(Variance-Reduced Step Boundaries)"]
        PIPE_HGB["HistGradientBoostingClassifier<br/>(Bias-Reduced Residual Boosting)"]
    end

    subgraph OOF_ENGINE["5-Fold Cross-Fitting Engine (cross_val_predict)"]
        PIPE_LR & PIPE_MLP & PIPE_RF & PIPE_HGB -->|"Out-Of-Fold Predictions Z_oof"| Z_MAT["Meta-Feature Matrix Z_oof<br/>Shape: (N_train, 4) — Zero Leakage"]
    end

    subgraph LEVEL1["Level-1 Regularized Meta-Learner"]
        Z_MAT --> META["final_estimator = LogisticRegression() / RidgeCV()<br/>Learns Optimal Non-Negative Blending Weights"]
    end
```

---

## 3. Scikit-Learn Implementation Patterns

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression, RidgeCV
from sklearn.neural_network import MLPClassifier
from sklearn.ensemble import (
    RandomForestClassifier,
    HistGradientBoostingClassifier,
    VotingClassifier,
    StackingClassifier,
)

base_estimators = [
    ("lr", make_pipeline(StandardScaler(), LogisticRegression(C=1.0))),
    ("mlp", make_pipeline(StandardScaler(), MLPClassifier(max_iter=300, random_state=42))),
    ("rf", RandomForestClassifier(n_estimators=150, random_state=42)),
    ("hgb", HistGradientBoostingClassifier(max_iter=150, random_state=42)),
]

# 1. Soft Voting Ensemble
soft_voter = VotingClassifier(estimators=base_estimators, voting="soft", n_jobs=-1)

# 2. Out-Of-Fold Stacking Ensemble with LogisticRegression Meta-Learner
stacker = StackingClassifier(
    estimators=base_estimators,
    final_estimator=LogisticRegression(C=1.0),
    cv=5,
    stack_method="predict_proba",
    passthrough=False,  # Set True to also pass raw features to final_estimator
    n_jobs=-1,
)
```

---

## 4. Production Pitfalls & Engineering Best Practices

1. **Pitfall: Complex Non-Linear Level-1 Meta-Learners**:
   * Never use a deep `RandomForest` or `MLP` as the `final_estimator` in `StackingClassifier`—it will overfit the collinear probability columns of $Z_{\text{OOF}}$. Always use a regularized linear model (`LogisticRegression()` for classification, `RidgeCV()` for regression).
2. **Pitfall: Stacking Homogeneous Copies of the Same Model**:
   * Stacking five slightly different `RandomForestClassifier` instances yields negligible gain over a single larger forest. Stacking shines when combining **linear + kernel/neural + bagging + boosting** architectures.
3. **Latency vs. Lift Trade-Off in Online Serving**:
   * A 4-model `StackingClassifier` increases CPU inference latency by ~3–4x. In ultra-low-latency microservices (`<5ms` SLA), check whether distilling the stacked ensemble into a single `HistGradientBoostingClassifier` retains 95% of the ROC-AUC gain.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P2: Supervised Learning
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Out-of-Fold Stacking Meta-Features (`StackingClassifier`)**: `StackingClassifier` MUST train its `final_estimator` (`LogisticRegression` / `RidgeCV`) on `cross_val_predict` out-of-fold predictions of the base estimators (`cv=5`). Training the meta-learner on in-sample base predictions assigns 100% weight to whichever base estimator overfit the training data most severely.

### Official User Guide Links
- [Voting Classifier and Stacked Generalization (StackingClassifier)](https://scikit-learn.org/stable/modules/ensemble.html#stacked-generalization)

### Primary API Reference Links
- [`sklearn.ensemble.StackingClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.StackingClassifier.html)
- [`sklearn.ensemble.VotingClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.VotingClassifier.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Combine predictors using stacking](https://scikit-learn.org/stable/auto_examples/ensemble/plot_stack_predictors.html)
