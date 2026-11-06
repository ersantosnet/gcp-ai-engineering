# 🌳 Lesson 04.3: Decision Trees, Impurity Criteria & Cost-Complexity Pruning

> **Theme:** Scikit-Learn — P2


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 04.3: Decision Trees, Impurity Criteria & Cost-Complexity Pruning** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 🎯 Learning Objectives
1. Formulate recursive greedy binary partitioning (**CART**) and compare **Shannon Entropy (Information Gain / Log-Loss)** against **Gini Impurity**.
2. Understand why decision trees are **invariant to monotonic feature scaling** yet produce **axis-aligned orthogonal step boundaries** that struggle with diagonal lines ($x_1 + x_2 = 0$).
3. Inspect learned split rules and leaf distributions using **`plot_tree`** and **`export_text`**.
4. Prevent severe leaf memorization using post-pruning via **Minimal Cost-Complexity Pruning (`cost_complexity_pruning_path` and `ccp_alpha`)**.

---

## 🧠 Mathematical Intuition: Recursive Impurity Reduction & Pruning

At internal node $m$ containing $N_m$ samples with empirical class proportions $p_{m,k} = \frac{1}{N_m} \sum_{i \in \mathcal{R}_m} \mathbb{I}(y_i = k)$, CART searches across every feature $j \in \lbrace 1,\dots,d\rbrace$ and midpoint threshold $s$ to maximize **Impurity Reduction (Information Gain)**:

$$\Delta \mathcal{I}(m, j, s) = \mathcal{I}(m) - \left(\frac{N_{\text{left}}}{N_m} \mathcal{I}(\text{left}) + \frac{N_{\text{right}}}{N_m} \mathcal{I}(\text{right})\right)$$

```mermaid
flowchart TD
    NODE["Node m (Samples N_m, Class Probs p_{m,k})"] --> CRIT{"Impurity Criterion I(m)"}
    CRIT -- "criterion='gini'" --> GINI["Gini Impurity<br/>G(m) = 1 - Σ_k p_{m,k}²<br/>Fast quadratic proxy (no logs)"]
    CRIT -- "criterion='entropy' / 'log_loss'" --> ENT["Shannon Entropy<br/>H(m) = - Σ_k p_{m,k} log₂(p_{m,k})<br/>Penalizes impure tails more sharply"]
    GINI & ENT --> FULL["Unconstrained Tree T_0 (max_depth=None)<br/>Zero Training Error, High Variance (Memorizes Noise)"]
    FULL --> CCP["Minimal Cost-Complexity Pruning<br/>R_α(T) = R(T) + ccp_alpha * |T|<br/>Prunes weakest internal subtrees along ccp_path"]
```

### 1. Gini Impurity vs Shannon Entropy
- **Gini Impurity**: $G(p) = \sum_{k=1}^K p_k (1 - p_k) = 1 - \sum_{k=1}^K p_k^2$. For binary classification ($p = P(Y=1)$), $G(p) = 2p(1-p)$, attaining a maximum of **`0.50`** at $p = 0.5$.
- **Shannon Entropy**: $H(p) = -\sum_{k=1}^K p_k \log_2(p_k)$. For binary classification, $H(p) = -p\log_2(p) - (1-p)\log_2(1-p)$, attaining a maximum of **`1.00` bit** at $p = 0.5$.
- **First-Order Taylor Equivalence**: Expanding $-\ln(p_k) \approx (1 - p_k)$ around $p_k = 1$ shows that **Gini Impurity is the first-order Taylor polynomial of Shannon Entropy**! In practice, their split choices agree >97% of the time, with Gini computing slightly faster by avoiding transcendental `log` evaluations.

### 2. Minimal Cost-Complexity Pruning (`ccp_alpha`)
Pre-pruning (`max_depth`, `min_samples_split`) suffers from the **Horizon Effect**: a greedy split with small immediate gain $\Delta \mathcal{I}_1$ might unlock a massive second-level interaction split $\Delta \mathcal{I}_2 \gg 0$ (such as an XOR gate!). Stopping early misses both splits.

**Post-Pruning (`ccp_alpha`)** grows the full tree $T_0$ first, then minimizes the penalized objective over subtrees $T \subseteq T_0$:
$$R_\alpha(T) = R(T) + \alpha_{\text{ccp}} \cdot |T|$$
where $R(T)$ is total leaf impurity and $|T|$ is the number of terminal leaves. For any internal node $t$ heading branch $T_t$, its **effective alpha** is:
$$\alpha_{\text{eff}}(t) = \frac{R(t) - R(T_t)}{|T_t| - 1}$$
Calling `clf.cost_complexity_pruning_path(X_train, y_train)` computes the exact sequence of critical thresholds $\alpha_0 < \alpha_1 < \dots < \alpha_M$ where weakest branches collapse!

---

## 🛠️ Scikit-Learn Implementation Patterns

```python
import numpy as np
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree

# 1. Compute Exact Cost-Complexity Pruning Path on Training Data
base_tree = DecisionTreeClassifier(criterion="gini", random_state=42)
path = base_tree.cost_complexity_pruning_path(X_train, y_train)
ccp_alphas, impurities = path.ccp_alphas, path.impurities

# 2. Fit Pruned Decision Tree with Optimal ccp_alpha
pruned_tree = DecisionTreeClassifier(
    criterion="gini",
    ccp_alpha=0.006,
    min_samples_leaf=5,
    random_state=42,
).fit(X_train, y_train)

# 3. Export Human-Readable Audit Rules
rules_str = export_text(pruned_tree, feature_names=feature_names, max_depth=3)
```

---

## ⚠️ Production Pitfalls & Best Practices

1. **Unpruned Decision Trees Output Uncalibrated $0.0$ / $1.0$ Probabilities**:
   - With `max_depth=None` and `min_samples_leaf=1`, every terminal leaf is 100% pure (`[N, 0]` or `[0, N]`), so `predict_proba` outputs hard `0.0` or `1.0`—causing infinite Log-Loss on any misclassified test observation! Setting `ccp_alpha > 0` and `min_samples_leaf >= 5` produces mixed leaves whose smoothed empirical frequencies yield far lower Log-Loss and higher ROC-AUC.
2. **Axis-Aligned Staircase Weakness on Diagonal Boundaries**:
   - Because CART splits one feature at a time ($x_j \le s$), approximating a 45-degree boundary $x_1 - x_2 = 0$ requires a high-variance staircase of dozens of orthogonal splits. Adding simple engineered ratios/differences ($x_1 - x_2$) or PCA coordinates allows a single depth-1 split to capture diagonal structure.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P2 (`e0e1812b-...`) & P4 (`cfcd4add-...`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Minimal Cost-Complexity Pruning (`cost_complexity_pruning_path`)**: Grow a full tree ($T_0$) and prune weakest subtrees sequentially along effective $\alpha_{\text{eff}}$ breakpoints where $R_\alpha(T) = R(T) + \alpha |T|$ ties.

### Official User Guide Links
- [Decision Trees & Minimal Cost-Complexity Pruning](https://scikit-learn.org/stable/modules/tree.html#minimal-cost-complexity-pruning)

### Primary API Reference Links
- [`sklearn.tree.DecisionTreeClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.tree.DecisionTreeClassifier.html)
- [`sklearn.tree.plot_tree`](https://scikit-learn.org/stable/modules/generated/sklearn.tree.plot_tree.html)
- [`sklearn.inspection.DecisionBoundaryDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.inspection.DecisionBoundaryDisplay.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Post pruning decision trees with cost complexity pruning](https://scikit-learn.org/stable/auto_examples/tree/plot_cost_complexity_pruning.html)
