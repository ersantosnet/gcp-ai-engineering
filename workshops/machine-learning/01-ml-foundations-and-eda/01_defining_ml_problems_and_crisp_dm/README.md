# 🎯 Lesson 01.1: Defining ML Problems, Cost Matrices & Naive Baselines

> **Theme:** Scikit-Learn — P4: Preprocessing, Pipelines & Metrics


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 01.1: Defining ML Problems, Cost Matrices & Naive Baselines** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 01.1: Defining ML Problems, Cost Matrices & Naive Baselines**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 01.1: Defining ML Problems, Cost Matrices & Naive Baselines**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical & Architectural Foundations: CRISP-DM & Economic Alignment

Most machine learning failures in enterprise environments are **framing failures**, not algorithmic failures. The **CRISP-DM** (*Cross-Industry Standard Process for Data Mining*) framework mandates that **Business Understanding** and **Data Understanding** precede any model optimization.

```mermaid
flowchart LR
    B["1. Business Understanding<br/>(KPIs, Asymmetric Cost Matrix)"] <--> D["2. Data Understanding<br/>(Class Imbalance, Skewness)"]
    D --> P["3. Data Preparation<br/>(Leakage-Free Splits)"]
    P --> M["4. Modeling<br/>(Dummy Baselines ➔ ML)"]
    M --> E["5. Evaluation<br/>(make_scorer Dollar EV)"]
    E -->|"Fails Business Threshold"| B
    E -->|"Exceeds Baseline EV"| DEP["6. Production Deployment"]
```

### The Fallacy of Symmetric Accuracy
In a dataset with a $5\%$ positive event rate (e.g., enterprise customer churn, credit card fraud, or hardware failure), a trivial model that predicts $0$ for every instance achieves **$95\%$ accuracy** while generating **$0\%$ business value**.

Instead, production systems define a **Cost-Benefit Matrix** $C$:

$$
\text{Expected Profit}(y, \hat{y}) = \frac{1}{N} \sum_{i=1}^{N} \Big[ \mathbb{I}(y_i=1, \hat{y}_i=1) \cdot V_{TP} + \mathbb{I}(y_i=0, \hat{y}_i=1) \cdot C_{FP} + \mathbb{I}(y_i=1, \hat{y}_i=0) \cdot C_{FN} + \mathbb{I}(y_i=0, \hat{y}_i=0) \cdot V_{TN} \Big]
$$

Where:
- $V_{TP} > 0$: Net value of successfully intervening on a true positive (e.g., retained ARR minus discount cost).
- $C_{FP} < 0$: Cost of a false alarm (e.g., wasted retention discount or customer friction).
- $C_{FN} < 0$: Severe loss from missing a positive case (e.g., lost annual contract value).

---

## 2. Scikit-Learn Mechanisms: `DummyClassifier`, `DummyRegressor` & `make_scorer`

### Mandatory Naive Baselines
Before celebrating an $R^2$ or ROC-AUC score, you must benchmark against Scikit-Learn's zero-feature estimators:
- **`DummyClassifier(strategy=...)`**:
  - `"most_frequent"`: Always predicts the majority class (sets the floor for accuracy).
  - `"prior"` / `"stratified"`: Predicts class probabilities matching the empirical training distribution.
- **`DummyRegressor(strategy=...)`**:
  - `"mean"`: Predicts $\bar{y}_{\text{train}}$ (minimizes $L_2$ Mean Squared Error, achieves $R^2 = 0.0$ on training data).
  - `"median"`: Predicts $\text{median}(y_{\text{train}})$ (minimizes $L_1$ Mean Absolute Error, essential for skewed targets).

### Custom Business Metrics with `make_scorer`
Scikit-Learn allows any business cost function `func(y_true, y_pred)` to drive cross-validation (`cross_validate`) and hyperparameter tuning (`GridSearchCV`):

```python
from sklearn.metrics import make_scorer, confusion_matrix

def net_retention_profit_per_account(y_true, y_pred):
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    total_profit = (tp * 1800.0) + (fp * -250.0) + (fn * -2500.0) + (tn * 0.0)
    return total_profit / len(y_true)

profit_scorer = make_scorer(net_retention_profit_per_account, greater_is_better=True)
```

---

## 3. Production Pitfalls & Engineering Checklist

1. **Forgetting `greater_is_better=False` for Cost/Loss Functions**: In Scikit-Learn, scorers always follow the convention that *higher values are better*. When wrapping a loss or cost metric (where lower is better), setting `greater_is_better=False` automatically negates the score (e.g., returning `-cost`) so model selection chooses the minimum-cost estimator.
2. **Evaluating `DummyRegressor(strategy='mean')` on Heavy-Tailed Targets**: When contract values or house prices are log-normally distributed, the sample mean is pulled upward by extreme outliers. Always compare against `DummyRegressor(strategy='median')` using MAE.
3. **Hard-Coding Default $0.50$ Classification Thresholds**: With asymmetric costs ($|C_{FN}| \gg |C_{FP}|$), the Bayes-optimal decision threshold is $p^* = \frac{|C_{FP}|}{|C_{FP}| + V_{TP} + |C_{FN}|}$, which is typically much lower than $0.50$ (or achieved via `class_weight='balanced'`).

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P4: Preprocessing, Pipelines & Metrics
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Prevalence-Invariant Evaluation (`class_likelihood_ratios`)**: Precision and $F_1$ shift drastically when test/production class prevalence $\pi = P(Y=1)$ differs from training. Positive and Negative Likelihood Ratios ($LR^+ = \frac{\text{sensitivity}}{1 - \text{specificity}}$, $LR^- = \frac{1 - \text{sensitivity}}{\text{specificity}}$) depend solely on conditional rates within each class and are **statistically invariant to base-rate shifts**.
- **Fraction of Deviance Explained (`d2_log_loss_score`)**: Generalizes $R^2$ to probabilistic classification by measuring the percentage reduction in log-loss relative to a constant prior-probability null model (`DummyClassifier(strategy='prior')`).

### Official User Guide Links
- [Metrics and scoring: quantifying the quality of predictions](https://scikit-learn.org/stable/modules/model_evaluation.html)
- [Dummy estimators (baselines)](https://scikit-learn.org/stable/modules/model_evaluation.html#dummy-estimators)

### Primary API Reference Links
- [`sklearn.metrics.make_scorer`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.make_scorer.html)
- [`sklearn.metrics.class_likelihood_ratios`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.class_likelihood_ratios.html)
- [`sklearn.metrics.d2_log_loss_score`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.d2_log_loss_score.html)
- [`sklearn.dummy.DummyClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.dummy.DummyClassifier.html)
- [`sklearn.dummy.DummyRegressor`](https://scikit-learn.org/stable/modules/generated/sklearn.dummy.DummyRegressor.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Class Likelihood Ratios to measure classification performance](https://scikit-learn.org/stable/auto_examples/model_selection/plot_likelihood_ratios.html)
