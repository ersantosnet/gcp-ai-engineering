# 🧬 Lesson 06.4: Gaussian Mixture Models (`GaussianMixture`) & Semi-Supervised Learning (`SelfTraining`, `LabelSpreading`)

> **Theme:** Scikit-Learn — P2


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 06.4: Gaussian Mixture Models (`GaussianMixture`) & Semi-Supervised Learning (`SelfTraining`, `LabelSpreading`)** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 06.4: Gaussian Mixture Models (`GaussianMixture`) & Semi-Supervised Learning (`SelfTraining`, `LabelSpreading`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 06.4: Gaussian Mixture Models (`GaussianMixture`) & Semi-Supervised Learning (`SelfTraining`, `LabelSpreading`)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Generative EM Clustering & Semi-Supervised Induction

### A. Gaussian Mixture Models (`GaussianMixture`) via Expectation-Maximization (EM)
`KMeans` is a special, restricted case of a Gaussian Mixture Model where every cluster has an **isotropic spherical covariance matrix** ($\Sigma_k = \sigma^2 I$), equal prior weights ($\pi_k = 1/K$), and hard binary assignments ($r_{ik} \in \lbrace 0, 1\rbrace$).

By contrast, **`GaussianMixture`** models the probability density of observation $x_i \in \mathbb{R}^p$ as a weighted mixture of $K$ multivariate Gaussian distributions with arbitrary ellipsoidal covariance matrices $\Sigma_k$:

$$p(x_i \mid \Theta) = \sum_{k=1}^K \pi_k \mathcal{N}(x_i \mid \mu_k, \Sigma_k), \qquad \sum_{k=1}^K \pi_k = 1$$

The **Expectation-Maximization (EM)** algorithm maximizes the marginal log-likelihood $\sum_{i=1}^N \ln p(x_i \mid \Theta)$:
1. **E-Step (Soft Responsibilities $\gamma_{ik}$)**: Compute the posterior probability (`gmm.predict_proba(X)`) that component $k$ generated sample $x_i$:

$$\gamma_{ik} = \frac{\pi_k \mathcal{N}(x_i \mid \mu_k, \Sigma_k)}{\sum_{j=1}^K \pi_j \mathcal{N}(x_i \mid \mu_j, \Sigma_j)}$$

2. **M-Step (Parameter Update)**: Update $\pi_k$, $\mu_k$, and $\Sigma_k$ using responsibility-weighted sample averages.

### B. Selecting $K$ Rigorously: BIC & AIC Information Criteria
Because adding more Gaussians always increases log-likelihood $\ln \mathcal{L}$, we select the optimal number of components $K^*$ and `covariance_type` (`"full"`, `"tied"`, `"diag"`, `"spherical"`) by minimizing the **Bayesian Information Criterion (BIC)** or **Akaike Information Criterion (AIC)** (`gmm.bic(X)`, `gmm.aic(X)`), which penalize parameter count $d_{\text{params}}$:

$$\text{BIC} = -2 \ln \mathcal{L} + d_{\text{params}} \ln N, \qquad \text{AIC} = -2 \ln \mathcal{L} + 2 d_{\text{params}}$$

Furthermore, `gmm.score_samples(X)` returns the exact per-sample log-density $\ln p(x_i)$, enabling principled probabilistic anomaly detection (flagging the lowest 1% log-density observations).

---

## 2. Semi-Supervised Learning with 95% Unlabeled Data (`label = -1`)

In production fraud, medical imaging, or cybersecurity pipelines, millions of unlabeled events stream in daily while human analysts can only label **1% to 5%** of rows. Scikit-Learn represents unlabeled rows with the sentinel value **`y = -1`** and offers two complementary semi-supervised architectures:

1. **Wrapper Pseudo-Labeling (`SelfTrainingClassifier`)**:
   * Trains any probabilistic base classifier (e.g., `HistGradientBoostingClassifier` or `RandomForestClassifier`) on the 5% labeled subset ($y \neq -1$).
   * Predicts probabilities on the 95% unlabeled pool ($y = -1$). Any unlabeled sample whose confidence exceeds a high threshold (`threshold=0.85`) is assigned a **pseudo-label** and added to the training set for the next iteration until convergence.
2. **Transductive Graph Diffusion (`LabelSpreading` / `LabelPropagation`)**:
   * Constructs a similarity graph $W_{ij} = \exp(-\gamma \Vert x_i - x_j\Vert_2^2)$ connecting all labeled and unlabeled points.
   * Iteratively diffuses label distributions across high-density bridges (`LabelSpreading` uses normalized graph Laplacian regularization with clamping factor $\alpha=0.2$ to tolerate noisy human labels). Even when only 2–5% of a curved manifold is labeled, graph diffusion propagates labels along the entire manifold!

```mermaid
flowchart TD
    subgraph GMM_FLOW["1. Probabilistic Generative Clustering (GaussianMixture)"]
        DATA["Anisotropic / Ellipsoidal Data X"] --> BIC_SCAN["Scan K=1..8 & covariance_type='full'<br/>Minimize gmm.bic(X) / gmm.aic(X)"]
        BIC_SCAN --> GMM_FIT["Optimal GaussianMixture(n_components=K*)"]
        GMM_FIT --> SOFT["Soft Posterior Probabilities<br/>gmm.predict_proba(X)"]
        GMM_FIT --> DENS["Log-Density Anomaly Score<br/>gmm.score_samples(X)"]
    end

    subgraph SEMISUP_FLOW["2. Semi-Supervised Learning (5% Labeled y in {0,1}, 95% Unlabeled y = -1)"]
        PARTIAL["Partially Labeled Dataset<br/>(95% y = -1)"] --> SELF["SelfTrainingClassifier(estimator, threshold=0.85)<br/>Iterative High-Confidence Pseudo-Labeling"]
        PARTIAL --> GRAPH["LabelSpreading(kernel='knn' or 'rbf', alpha=0.2)<br/>Normalized Graph Laplacian Diffusion"]
    end
```

---

## 3. Scikit-Learn Implementation Patterns

```python
import numpy as np
from sklearn.mixture import GaussianMixture
from sklearn.semi_supervised import SelfTrainingClassifier, LabelSpreading
from sklearn.ensemble import RandomForestClassifier

# 1. Select optimal GaussianMixture components K* via BIC minimization
bics = [GaussianMixture(n_components=k, covariance_type="full", random_state=42).fit(X).bic(X) for k in range(1, 8)]
best_k = int(np.argmin(bics) + 1)
gmm = GaussianMixture(n_components=best_k, covariance_type="full", random_state=42).fit(X)
log_densities = gmm.score_samples(X)  # Lowest 1% = density anomalies

# 2. Semi-Supervised Learning (y_semi has -1 for 95% of rows)
self_trainer = SelfTrainingClassifier(
    estimator=RandomForestClassifier(n_estimators=100, random_state=42),
    threshold=0.80,
).fit(X_train, y_semi)

label_spreader = LabelSpreading(kernel="knn", n_neighbors=11, alpha=0.2).fit(X_train, y_semi)
```

---

## 4. Production Pitfalls & Engineering Best Practices

1. **Pitfall: Confirmation Bias in `SelfTrainingClassifier` with Uncalibrated Base Models**:
   * If your base classifier is overconfident (producing $\hat{p} > 0.90$ on early mistakes), `SelfTrainingClassifier` will inject incorrect pseudo-labels into iteration 1 and amplify its own errors! Wrap the base model in `CalibratedClassifierCV` or set a strict confidence threshold (`threshold=0.85+`).
2. **Pitfall: Singularity Collapse in `GaussianMixture(covariance_type="full")`**:
   * If a cluster shrinks to a few collinear points in high dimensions, $\Sigma_k$ becomes singular. Scikit-Learn adds `reg_covar=1e-6` to the diagonal of $\Sigma_k$ by default; increase `reg_covar=1e-4` when fitting GMMs in $p > 30$ dimensions.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P2 (`e0e1812b-...`) & P3

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Variational Dirichlet Process Mixtures (`BayesianGaussianMixture`) & Semi-Supervised Graph Propagation**: `BayesianGaussianMixture(weight_concentration_prior_type='dirichlet_process')` automatically prunes unneeded mixture components to zero weight, while `SelfTrainingClassifier` and `LabelSpreading` leverage unlabeled data ($y = -1$) under low-density separation and manifold smoothness assumptions.

### Official User Guide Links
- [Gaussian mixture models](https://scikit-learn.org/stable/modules/mixture.html)
- [Semi-supervised learning (SelfTrainingClassifier, LabelSpreading)](https://scikit-learn.org/stable/modules/semi_supervised.html)

### Primary API Reference Links
- [`sklearn.mixture.GaussianMixture`](https://scikit-learn.org/stable/modules/generated/sklearn.mixture.GaussianMixture.html)
- [`sklearn.mixture.BayesianGaussianMixture`](https://scikit-learn.org/stable/modules/generated/sklearn.mixture.BayesianGaussianMixture.html)
- [`sklearn.semi_supervised.SelfTrainingClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.semi_supervised.SelfTrainingClassifier.html)
- [`sklearn.semi_supervised.LabelSpreading`](https://scikit-learn.org/stable/modules/generated/sklearn.semi_supervised.LabelSpreading.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Gaussian Mixture Model Selection (BIC & AIC)](https://scikit-learn.org/stable/auto_examples/mixture/plot_gmm_selection.html)
- [Decision boundary of semi-supervised classifiers versus SVM on the Iris dataset](https://scikit-learn.org/stable/auto_examples/semi_supervised/plot_semi_supervised_versus_svm_iris.html)
