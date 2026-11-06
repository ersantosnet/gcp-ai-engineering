# 🧭 Lesson 04.1: Distance Classifiers, Spatial Indexing & Decision Boundaries

> **Theme:** Scikit-Learn — P2


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 04.1: Distance Classifiers, Spatial Indexing & Decision Boundaries** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 🎯 Learning Objectives
1. Formulate non-parametric **K-Nearest Neighbors (`KNeighborsClassifier`)** estimation of posterior probabilities $\hat{P}(Y=c | \mathbf{x}) = \frac{\sum_{i \in \mathcal{N}_k(\mathbf{x})} w_i \mathbb{I}(y_i = c)}{\sum_{i \in \mathcal{N}_k(\mathbf{x})} w_i}$.
2. Compare **Minkowski ($p=1$ Manhattan, $p=2$ Euclidean)**, **Cosine**, and **Mahalanobis** distance geometries and explain why unscaled features destroy KNN topology.
3. Understand how spatial indexing trees (**`KDTree`** vs **`BallTree`** vs **`brute`**) accelerate nearest-neighbor lookup and why they degrade under the **Curse of Dimensionality** ($d > 20$).
4. Visualize piecewise Voronoi decision boundaries across $k$ and weighting schemes (`uniform` vs `distance`) using **`DecisionBoundaryDisplay`**.

---

## 🧠 Mathematical Intuition: Local Density & Spatial Trees

Unlike parametric models that compress the training set into a fixed weight vector $\mathbf{w} \in \mathbb{R}^d$, `KNeighborsClassifier` is an **instance-based (lazy) non-parametric estimator** that retains the training manifold and estimates local class density around a query point $\mathbf{x}_q$:

$$
\hat{P}(Y = c \mid \mathbf{x}_q) = \begin{cases} \frac{1}{k} \sum_{i \in \mathcal{N}_k(\mathbf{x}_q)} \mathbb{I}(y_i = c) & \text{if } \text{weights}=\text{'uniform'} \cr \frac{\sum_{i \in \mathcal{N}_k(\mathbf{x}_q)} d(\mathbf{x}_q, \mathbf{x}_i)^{-1} \mathbb{I}(y_i = c)}{\sum_{i \in \mathcal{N}_k(\mathbf{x}_q)} d(\mathbf{x}_q, \mathbf{x}_i)^{-1}} & \text{if } \text{weights}=\text{'distance'} \end{cases}
$$

```mermaid
flowchart TD
    Q["Query Vector x_q ∈ ℝ^d<br/>(Must be Standardized via StandardScaler!)"] --> D{"Dimensionality d & Metric?"}
    D -- "Low d (d ≤ 15), Minkowski L1/L2" --> KDT["KDTree (Axis-Aligned Hyper-Rectangles)<br/>Build: O(d N log N) | Query: O(d log N)"]
    D -- "Moderate d (15 < d ≤ 35) or General Metric" --> BT["BallTree (Nested Metric Hyperspheres)<br/>Prunes branches via Triangle Inequality<br/>d(x_q, center) - radius > d_k_best"]
    D -- "High d (d > 35) or Cosine / Sparse" --> BRUTE["Brute-Force BLAS Matrix Multiply<br/>||x_q - x_i||₂² = ||x_q||² + ||x_i||² - 2 x_q^T x_i<br/>Query: O(N d) (Avoids tree backtracking)"]
```

### 1. Why Feature Scaling is Mathematically Mandatory
In Euclidean ($L_2$) distance:
$$d_2(\mathbf{x}_q, \mathbf{x}_i) = \sqrt{\sum_{j=1}^{d} (x_{q,j} - x_{i,j})^2}$$
If feature $x_1$ is `annual_salary` ($\sigma_1 = 40,000$) and feature $x_2$ is `account_tenure_years` ($\sigma_2 = 2$), then $(x_{q,1} - x_{i,1})^2 \approx 1.6 \times 10^9$ while $(x_{q,2} - x_{i,2})^2 \approx 4$. Feature $x_1$ contributes **99.9999998%** of the squared distance! Wrapping `KNeighborsClassifier` inside `make_pipeline(StandardScaler(), KNeighborsClassifier())` equalizes coordinate variance so all dimensions contribute fairly.

### 2. Bias-Variance Trade-Off in $k$ (`n_neighbors`)
- **$k = 1$ (Low Bias, Maximum Variance)**: Partitioning $\mathbb{R}^d$ into a exact **1st-order Voronoi tessellation**. Every single noisy label creates a parasitic "island" pocket in the decision boundary.
- **$k \to N$ (Maximum Bias, Zero Variance)**: The boundary smooths out completely until $\hat{P}(Y=c|\mathbf{x}_q)$ collapses to the global prior class frequency for all $\mathbf{x}_q$.
- **`weights='distance'`**: Allows using a larger neighborhood $k$ (reducing variance) while giving exponentially higher priority ($1/d$) to very close neighbors (preserving low local bias).

---

## 🛠️ Scikit-Learn Implementation Patterns

```python
import matplotlib.pyplot as plt
from sklearn.inspection import DecisionBoundaryDisplay
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# 1. Production-safe Distance-Weighted KNN Pipeline with BallTree indexing
knn_pipe = make_pipeline(
    StandardScaler(),
    KNeighborsClassifier(
        n_neighbors=15,
        weights="distance",
        algorithm="ball_tree",
        leaf_size=30,
        metric="minkowski",
        p=2,  # p=1: Manhattan (L1), p=2: Euclidean (L2)
    ),
)

# 2. Visualizing 2D Non-Linear Decision Boundaries
fig, ax = plt.subplots(figsize=(6, 5))
DecisionBoundaryDisplay.from_estimator(
    knn_pipe.fit(X_2d, y),
    X_2d,
    response_method="predict_proba",
    cmap="RdBu",
    alpha=0.6,
    ax=ax,
)
```

---

## ⚠️ Production Pitfalls & Best Practices

1. **Inference Latency & Memory Footprint ($\mathcal{O}(N d)$ Model Size)**:
   - Unlike `LogisticRegression` (which stores $d+1$ floats), `KNeighborsClassifier` serializes the **entire training matrix $\mathbf{X}_{\text{train}}$** inside the `.skops`/`.pkl` artifact! For $N = 1,000,000$, KNN model artifacts are ratusan of megabytes and violate sub-millisecond SLA budgets unless combined with approximate nearest neighbor (ANN) indexes or prototype reduction.
2. **The Curse of Dimensionality ($d > 30$)**:
   - In high dimensions, the ratio between the distance to the farthest point and the nearest point approaches $1$ ($\lim_{d \to \infty} \frac{d_{\max} - d_{\min}}{d_{\min}} \to 0$). All points sit near the shell of a hypersphere, rendering Euclidean neighborhoods meaningless and causing `KDTree`/`BallTree` to inspect nearly 100% of leaves. Apply `PCA` or feature selection before KNN when $d > 20$.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P2 (`e0e1812b-...`) & P4 (`cfcd4add-...`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Visualizing 2D Classifier Surfaces (`DecisionBoundaryDisplay.from_estimator`)**: Rather than manually constructing `np.meshgrid` arrays, use `sklearn.inspection.DecisionBoundaryDisplay.from_estimator(clf, X, response_method='predict_proba')` to plot calibrated posterior contours and decision boundaries.

### Official User Guide Links
- [Nearest Neighbors Classification](https://scikit-learn.org/stable/modules/neighbors.html)
- [Linear and Quadratic Discriminant Analysis](https://scikit-learn.org/stable/modules/lda_qda.html)
- [Naive Bayes](https://scikit-learn.org/stable/modules/naive_bayes.html)

### Primary API Reference Links
- [`sklearn.neighbors.KNeighborsClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.neighbors.KNeighborsClassifier.html)
- [`sklearn.discriminant_analysis.LinearDiscriminantAnalysis`](https://scikit-learn.org/stable/modules/generated/sklearn.discriminant_analysis.LinearDiscriminantAnalysis.html)
- [`sklearn.inspection.DecisionBoundaryDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.inspection.DecisionBoundaryDisplay.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Classifier comparison (DecisionBoundaryDisplay)](https://scikit-learn.org/stable/auto_examples/classification/plot_classifier_comparison.html)
