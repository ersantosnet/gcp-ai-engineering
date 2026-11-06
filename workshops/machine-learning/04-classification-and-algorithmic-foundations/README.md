# 🎯 Module 04: Classification & Algorithmic Foundations


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Module 04: Classification & Algorithmic Foundations** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Module 04: Classification & Algorithmic Foundations**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 04: Classification & Algorithmic Foundations**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

Welcome to **Module 04** of the Scikit-Learn Mastery Workshop! Classification algorithms partition feature space $\mathbb{R}^d$ into decision regions, either by computing **geometric distances**, estimating **posterior class probabilities**, constructing **orthogonal recursive splits**, finding **maximum-margin hyperplanes in Hilbert spaces**, or learning **hierarchical non-linear representations**.

In this module, you will dissect the five foundational families of classification algorithms in Scikit-Learn—understanding how each constructs its decision boundary, its computational complexity at train and inference time, and its critical hyperparameter failure modes.

---

## 🗺️ Module Architecture & Learning Progression

```mermaid
flowchart LR
    subgraph L1["04.1 Distance & KNN"]
        A1["Minkowski & Cosine Metrics"] --> A2["KDTree & BallTree Indexing"]
        A2 --> A3["Voronoi Decision Boundaries"]
    end

    subgraph L2["04.2 Probabilistic Linear"]
        B1["Sigmoid & Softmax Links"] --> B2["Cross-Entropy & Log-Odds"]
        B2 --> B3["L1 Sparsity & OvR vs Multinomial"]
    end

    subgraph L3["04.3 Decision Trees & Pruning"]
        C1["Shannon Entropy vs Gini"] --> C2["Orthogonal Recursive Splits"]
        C2 --> C3["Minimal Cost-Complexity ccp_alpha"]
    end

    subgraph L4["04.4 SVMs & Kernel Trick"]
        D1["Hard vs Soft Margin (C)"] --> D2["Dual Formulation & RBF Kernel"]
        D2 --> D3["Nystroem Scalability"]
    end

    subgraph L5["04.5 Neural Nets & MLPs"]
        E1["ReLU & Hidden Layers"] --> E2["Backprop & Adam vs SGD"]
        E2 --> E3["L2 Alpha & Early Stopping"]
    end

    L1 --> L2 --> L3 --> L4 --> L5
```

---

## 📚 Lesson Catalog

| Lesson | Title | Directory | Core Mathematical & Scikit-Learn Concepts |
| :---: | :--- | :--- | :--- |
| **04.1** | **Distance Classifiers & Decision Boundaries** | [`01_distance_classifiers_and_decision_boundaries`](./01_distance_classifiers_and_decision_boundaries/README.md) | `KNeighborsClassifier`, uniform vs inverse-distance weighting, spatial trees (`KDTree`, `BallTree`) vs brute-force complexity, Minkowski ($p=1, 2$) metrics, curse of dimensionality, and `DecisionBoundaryDisplay`. |
| **04.2** | **Probabilistic Logistic Regression & Multiclass** | [`02_probabilistic_classification_and_logistic_regression`](./02_probabilistic_classification_and_logistic_regression/README.md) | Bernoulli & categorical log-likelihoods, Sigmoid $\sigma(z)$ and Softmax activations, log-odds & odds ratios ($e^{\beta_j}$), $L_1$-regularized sparse selection (`solver="saga"`), and `OneVsRestClassifier` vs multinomial cross-entropy. |
| **04.3** | **Decision Trees, Impurity & Cost Pruning** | [`03_decision_trees_entropy_and_pruning`](./03_decision_trees_entropy_and_pruning/README.md) | Recursive CART partitioning, Information Gain (Shannon Entropy) vs Gini Impurity ($1 - \sum p_k^2$), tree inspection (`plot_tree`, `export_text`), and post-pruning via `cost_complexity_pruning_path` (`ccp_alpha`). |
| **04.4** | **Support Vector Machines & Kernel Trick** | [`04_support_vector_machines_and_kernels`](./04_support_vector_machines_and_kernels/README.md) | Maximum-margin hyperplanes ($2/\Vert\mathbf{w}\Vert$), Hinge loss & soft-margin slack penalty $C$, Mercer's theorem & RBF/Polynomial kernels (`SVC`), and scaling to large datasets via `Nystroem` kernel approximation + `LinearSVC`. |
| **04.5** | **Neural Networks & Multi-Layer Perceptrons** | [`05_neural_networks_and_mlp_foundations`](./05_neural_networks_and_mlp_foundations/README.md) | Feedforward architectures (`MLPClassifier` & `MLPRegressor`), ReLU/Tanh/Softmax activations, chain-rule backpropagation, `adam` vs `sgd` momentum optimizers, weight decay (`alpha`), and `early_stopping=True`. |

---

## 🎯 Comparative Algorithmic Matrix

| Algorithm Family | Decision Boundary Geometry | Feature Scaling Required? | Train Complexity | Inference Latency | Native Probability Calibration |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **K-Nearest Neighbors (`KNN`)** | Non-linear piecewise Voronoi tessellation | **Mandatory** | $\mathcal{O}(N d \log N)$ (Tree build) | **Slow** ($\mathcal{O}(d \log N)$ to $\mathcal{O}(Nd)$) | Discrete step fractions ($k_c / k$) |
| **Logistic Regression** | Linear hyperplane ($\mathbf{w}^T\mathbf{x} + b = 0$) | **Mandatory** (for $L_1/L_2$ penalty) | **Fast** ($\mathcal{O}(N d \cdot \text{iter})$) | **Ultra-Fast** ($\mathcal{O}(d)$) | **Well-Calibrated** (optimizes Log-Loss) |
| **Decision Tree (`CART`)** | Axis-aligned orthogonal hyper-rectangles | **No** (monotone invariant) | $\mathcal{O}(N d \log N)$ | **Ultra-Fast** ($\mathcal{O}(\text{depth})$) | Poor if unpruned ($0/1$ leaf ratios) |
| **Kernel SVM (`SVC`)** | Non-linear smooth manifold in $\mathbb{R}^d$ | **Mandatory** (for $\gamma \Vert\mathbf{x}-\mathbf{x}'\Vert^2$) | **Slow** ($\mathcal{O}(N^2 d)$ to $\mathcal{O}(N^3 d)$) | Moderate ($\mathcal{O}(N_{\text{SV}} d)$) | Requires expensive Platt scaling (`probability=True`) |
| **Multi-Layer Perceptron (`MLP`)** | Compositional continuous polytope / smooth | **Mandatory** (gradient conditioning) | Moderate ($\mathcal{O}(N \cdot \text{weights} \cdot \text{epochs})$) | **Fast** (Matrix multiplications) | Often overconfident without regularization |

---

## 🚀 How to Work Through This Module

For each lesson folder (`01_...` through `05_...`):
1. **Read [`README.md`](./01_distance_classifiers_and_decision_boundaries/README.md)** for the geometric intuition, mathematical derivations, and Scikit-Learn pipeline patterns.
2. **Execute `demo.py`** to see head-to-head empirical benchmarks and diagnostic tables:
   ```bash
   python3 04-classification-and-algorithmic-foundations/01_distance_classifiers_and_decision_boundaries/demo.py
   ```
3. **Explore `demo.ipynb`** for rich visual storytelling and markdown interpretations.
4. **Complete `exercise.py`** and verify your implementation against `solution.py`.
