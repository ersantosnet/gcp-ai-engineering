# 🎲 Lesson 04.2: Probabilistic Classification, Log-Odds & Multiclass Logistic Regression

> **Theme:** Scikit-Learn — P2: Supervised Learning


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 04.2: Probabilistic Classification, Log-Odds & Multiclass Logistic Regression** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 🎯 Learning Objectives
1. Derive **Binary Logistic Regression** from the Bernoulli log-likelihood and **Log-Odds (Logit)** link function $\ln\left(\frac{p}{1-p}\right) = \mathbf{w}^T\mathbf{x} + b$.
2. Interpret learned weights $\beta_j$ quantitatively as **multiplicative Odds Ratios ($\text{OR}_j = e^{\beta_j}$)** per 1-SD change in feature $x_j$.
3. Contrast **$L_2$ (`lbfgs`)** vs **$L_1$ (`saga`)** regularized `LogisticRegression` (inverse regularization strength $C = \frac{1}{\alpha}$).
4. Compare **Multinomial Cross-Entropy (Softmax)** against **`OneVsRestClassifier`** on multiclass problems ($K \ge 3$).

---

## 🧠 Mathematical Intuition: Sigmoid, Softmax & Cross-Entropy

### 1. Binary Sigmoid & Log-Odds Interpretation
Instead of predicting an unbounded linear score $z = \mathbf{w}^T\mathbf{x} + b \in (-\infty, +\infty)$, Logistic Regression maps $z$ through the **Logistic Sigmoid Function**:
$$\hat{p}_i = P(Y_i = 1 \mid \mathbf{x}_i) = \sigma(z_i) = \frac{1}{1 + e^{-(\mathbf{w}^T\mathbf{x}_i + b)}}$$
Inverting $\sigma(z)$ yields the **Log-Odds (Logit)**:
$$\ln\left(\frac{\hat{p}_i}{1 - \hat{p}_i}\right) = \mathbf{w}^T\mathbf{x}_i + b \implies \frac{\hat{p}_i}{1 - \hat{p}_i} = e^{b} \prod_{j=1}^{d} \left(e^{w_j}\right)^{x_{i,j}}$$
Therefore, increasing feature $x_j$ by **+1 unit** multiplies the **odds** $\frac{P(Y=1)}{P(Y=0)}$ by exactly **$\text{Odds Ratio}_j = e^{w_j}$**!

```mermaid
flowchart TD
    X["Linear Logits z = W x + b"] --> BIN{"Number of Classes K"}
    BIN -- "Binary (K = 2)" --> SIG["Sigmoid Activation<br/>p = 1 / (1 + exp(-z))<br/>Binary Cross-Entropy (Log-Loss)"]
    BIN -- "Multiclass (K ≥ 3): Coupled" --> SOFT["Multinomial Softmax<br/>P(Y=k|x) = exp(z_k) / Σ_j exp(z_j)<br/>Single Joint Optimization over K×d Matrix"]
    BIN -- "Multiclass (K ≥ 3): Decoupled" --> OVR["OneVsRestClassifier(LogisticRegression)<br/>K Independent Binary Classifiers (k vs not-k)<br/>Normalizes independent sigmoids"]
```

### 2. Regularized Cross-Entropy Objective in Scikit-Learn
In Scikit-Learn, `LogisticRegression(C=...)` parameterizes regularization using **$C = \frac{1}{\lambda}$ (inverse penalty strength)**:
$$\min_{\mathbf{w}, b} \frac{1}{N} \sum_{i=1}^{N} \left[-y_i \ln(\hat{p}_i) - (1 - y_i)\ln(1 - \hat{p}_i)\right] + \frac{1}{C} \mathcal{R}(\mathbf{w})$$
- **Small $C$ (e.g., $C = 0.01$)**: **Strong regularization** ($\frac{1}{C} = 100$), shrinking weights toward zero and pulling predicted probabilities toward the prior.
- **Large $C$ (e.g., $C = 100.0$)**: **Weak regularization** ($\frac{1}{C} = 0.01$), trusting the training data likelihood.

### 3. Multinomial Softmax vs `OneVsRestClassifier`
- **Multinomial Softmax** (`LogisticRegression(solver="lbfgs")` default in modern Scikit-Learn): Models all $K$ classes jointly via $P(Y=k|\mathbf{x}) = \frac{e^{\mathbf{w}_k^T\mathbf{x} + b_k}}{\sum_{j=1}^K e^{\mathbf{w}_j^T\mathbf{x} + b_j}}$. Because all logits share the denominator, probabilities are **mutually exclusive and jointly calibrated**.
- **`OneVsRestClassifier(LogisticRegression())`**: Trains $K$ separate binary classifiers ($c_k$ vs all other classes combined) and divides each independent sigmoid $\sigma(z_k)$ by $\sum_{j=1}^K \sigma(z_j)$. Useful when classes are non-exclusive (multi-label) or require class-specific feature engineering, but typically yields slightly higher multiclass Log-Loss than coupled Softmax when classes are mutually exclusive.

---

## 🛠️ Scikit-Learn Implementation Patterns

```python
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# 1. Sparse L1-Regularized Logistic Regression (SAGA solver supports L1 & ElasticNet)
l1_logistic = make_pipeline(
    StandardScaler(),
    LogisticRegression(l1_ratio=1.0, C=0.2, solver="saga", max_iter=2000, random_state=42),
)

# 2. Coupled Multinomial Softmax Logistic Regression
softmax_clf = make_pipeline(
    StandardScaler(),
    LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000, random_state=42),
)

# 3. Explicit One-Vs-Rest Binary Decomposition
ovr_clf = make_pipeline(
    StandardScaler(),
    OneVsRestClassifier(LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000)),
)
```

---

## ⚠️ Production Pitfalls & Best Practices

1. **Note on Scikit-Learn 1.8+ `penalty` & `l1_ratio` Deprecation**:
   - In modern Scikit-Learn (`>=1.8`), `l1_ratio` controls $L_1$ vs $L_2$ regularization (`l1_ratio=0.0` for pure $L_2$, `l1_ratio=1.0` for pure $L_1$ with `solver="saga"` or `"liblinear"`, and $0 < \text{l1\_ratio} < 1$ for ElasticNet with `solver="saga"`), replacing the legacy `penalty="l1"/"l2"` string argument.
2. **Complete Separation & Weight Explosion**:
   - If a dataset is perfectly linearly separable, unregularized maximum likelihood drives $\|\mathbf{w}\| \to \infty$ so that $\sigma(\mathbf{w}^T\mathbf{x}) \to 0$ or $1$. Always retain finite $L_2$/$L_1$ regularization ($C \in [0.01, 10.0]$) to guarantee bounded weights and well-calibrated probabilities.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P2: Supervised Learning
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Scikit-Learn 1.8+ Deprecation of `penalty` in `LogisticRegression`**: The legacy `penalty='l1' | 'l2' | 'elasticnet'` parameter is deprecated in Scikit-Learn 1.8+. Regularization is now unified via `l1_ratio` (`0.0` for $L_2$, `1.0` for $L_1$, $0 < \text{l1\_ratio} < 1$ for Elastic-Net) and `C` (`C=np.inf` for unpenalized MLE).
- **Second-Order `newton-cholesky` Solver**: For datasets where $n_{\text{samples}} \gg n_{\text{features}}$ (especially with one-hot encoded categoricals), `solver='newton-cholesky'` computes exact Hessian Cholesky factorizations and converges significantly faster than `lbfgs` or `saga`.

### Official User Guide Links
- [Logistic regression (Binary & Multinomial Softmax, Solvers, Regularization)](https://scikit-learn.org/stable/modules/linear_model.html#logistic-regression)
- [Multiclass and multioutput algorithms](https://scikit-learn.org/stable/modules/multiclass.html)

### Primary API Reference Links
- [`sklearn.linear_model.LogisticRegression`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html)
- [`sklearn.linear_model.LogisticRegressionCV`](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegressionCV.html)
- [`sklearn.multiclass.OneVsRestClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.multiclass.OneVsRestClassifier.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [L1 Penalty and Sparsity in Logistic Regression](https://scikit-learn.org/stable/auto_examples/linear_model/plot_logistic_l1_l2_sparsity.html)
