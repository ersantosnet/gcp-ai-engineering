# 🌲 Lesson 05.1: Bagging, Random Forests & Out-Of-Bag (OOB) Validation

> **Theme:** Scikit-Learn — P2: Supervised Learning


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 05.1: Bagging, Random Forests & Out-Of-Bag (OOB) Validation** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 05.1: Bagging, Random Forests & Out-Of-Bag (OOB) Validation**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 05.1: Bagging, Random Forests & Out-Of-Bag (OOB) Validation**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Variance Reduction & Bootstrap Aggregation

An unpruned Decision Tree (`DecisionTreeClassifier(max_depth=None)`) has **low bias** (it can approximate arbitrarily complex non-linear decision boundaries) but **catastrophically high variance** (small perturbations in training data produce completely different tree structures).

**Bootstrap Aggregating (Bagging)** mitigates this variance by training $B$ independent base estimators on bootstrap resamples (sampling $N$ rows *with replacement*) and averaging their predictions.

### Mathematical Proof of Variance Reduction & The Correlation Bottleneck
Suppose we have $B$ identically distributed trees, each with prediction variance $\sigma^2 = \text{Var}(T_b(x))$ and pairwise correlation $\rho = \text{Corr}(T_i(x), T_j(x))$. The variance of the ensemble average $\bar{T}(x) = \frac{1}{B}\sum_{b=1}^B T_b(x)$ is:

$$\text{Var}\left(\frac{1}{B} \sum_{b=1}^B T_b(x)\right) = \frac{1 - \rho}{B}\sigma^2 + \rho \sigma^2$$

* **First Term $\left(\frac{1-\rho}{B}\sigma^2\right)$**: Shrinks toward **zero** as the number of trees $B$ (`n_estimators`) increases. Adding more trees in a Random Forest *does not cause overfitting*; it asymptotically eliminates sampling noise.
* **Second Term ($\rho \sigma^2$)**: The irreducible variance floor determined by **inter-tree correlation $\rho$**. In standard `BaggingClassifier`, if one dominant feature (e.g., `credit_score`) exists, every single bootstrap tree splits on `credit_score` at the root node, making $\rho$ very high!
* **How `RandomForestClassifier` & `ExtraTreesClassifier` Break $\rho$**:
  1. **`RandomForestClassifier`**: At every node split, only a random subset of $m$ features (`max_features="sqrt"` for classification, `1/3` for regression) is eligible. Dominant features are excluded from ~70% of root splits, drastically reducing $\rho$.
  2. **`ExtraTreesClassifier` (Extremely Randomized Trees)**: Goes one step further—instead of searching all possible thresholds for the best feature split, it draws **random cut thresholds** for each candidate feature and picks the best among those random cuts. This slightly increases individual tree bias $\sigma^2$ while driving pairwise correlation $\rho$ down even further and training 2–3x faster.

---

## 2. Out-Of-Bag (OOB) Asymptotic Probability ($1 - e^{-1} \approx 63.2\%$)

When drawing a bootstrap sample of size $N$ with replacement from $N$ rows, the probability that a specific row $i$ is **not** selected in a single draw is $1 - \frac{1}{N}$. Across $N$ independent draws:

$$\lim_{N \to \infty} \left(1 - \frac{1}{N}\right)^N = e^{-1} \approx 0.36788 \quad (36.8\% \text{ Out-Of-Bag})$$

Thus, each tree is trained on roughly **63.2%** of unique rows, leaving **36.8% of the dataset completely unseen (Out-Of-Bag)** for that tree. By setting `oob_score=True`, Scikit-Learn aggregates predictions for each row $i$ exclusively from the ~36.8% of trees that **never saw row $i$ during training**, providing a zero-leakage validation estimate nearly identical to 5-Fold Cross-Validation at zero extra training cost!

```mermaid
flowchart TD
    DATA["Full Training Dataset (N rows, p features)"] --> BS1["Bootstrap Sample 1<br/>(~63.2% In-Bag, ~36.8% OOB)"]
    DATA --> BS2["Bootstrap Sample 2<br/>(~63.2% In-Bag, ~36.8% OOB)"]
    DATA --> BSB["Bootstrap Sample B<br/>(~63.2% In-Bag, ~36.8% OOB)"]

    BS1 -->|"Split on random √p features"| T1["Tree 1"]
    BS2 -->|"Split on random √p features"| T2["Tree 2"]
    BSB -->|"Split on random √p features"| TB["Tree B"]

    T1 & T2 & TB -->|"Average Class Probabilities"| ENS["Ensemble Prediction p(y given x)"]
    T1 & T2 & TB -.->|"Predict only on each tree's 36.8% OOB rows"| OOB["Out-Of-Bag Validation Score<br/>(oob_score_ & oob_decision_function_)"]
```

---

## 3. Scikit-Learn Implementation Patterns

```python
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import BaggingClassifier, RandomForestClassifier, ExtraTreesClassifier

# 1. Standard Bootstrap Bagging (all features considered at every split -> higher rho)
bagging = BaggingClassifier(
    estimator=DecisionTreeClassifier(max_depth=None),
    n_estimators=200,
    oob_score=True,
    n_jobs=-1,
    random_state=42,
)

# 2. Random Forest (feature subsampling max_features="sqrt" -> lower rho)
rf = RandomForestClassifier(
    n_estimators=200,
    max_features="sqrt",
    oob_score=True,
    n_jobs=-1,
    random_state=42,
)

# 3. Extra-Trees (random feature subsets + random split thresholds -> lowest rho)
et = ExtraTreesClassifier(
    n_estimators=200,
    max_features="sqrt",
    bootstrap=True,  # Must enable bootstrap=True to compute OOB score in ExtraTrees!
    oob_score=True,
    n_jobs=-1,
    random_state=42,
)
```

---

## 4. Production Pitfalls & Engineering Best Practices

1. **Pitfall: Forgetting `bootstrap=True` on `ExtraTreesClassifier` when requesting `oob_score=True`**:
   * By default, `ExtraTreesClassifier` uses the entire training set (`bootstrap=False`) and relies solely on random cut points for variance reduction. To extract `oob_score_`, you must explicitly set `bootstrap=True`.
2. **Pitfall: Leaking Preprocessing Before `oob_score=True`**:
   * While `oob_score_` is leak-free with respect to the trees, if you fit a `TargetEncoder` or `KNNImputer` on the entire dataset *before* passing `X` to `RandomForestClassifier(oob_score=True)`, the OOB rows have already leaked through the preprocessor.
3. **Pitfall: Deep Unconstrained Trees in Memory-Constrained Serving**:
   * Setting `max_depth=None` on 500 trees with $10^6$ noisy rows creates millions of leaf nodes, bloating serialized model sizes (`>500 MB`). Setting `min_samples_leaf=5` or `max_depth=16` typically trims model memory by **80%** while improving test ROC-AUC.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P2: Supervised Learning
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Variance Reduction via De-Correlated Trees ($\rho \sigma^2 + \frac{1-\rho}{B}\sigma^2$)**: Random Forests (`max_features='sqrt'`) and Extremely Randomized Trees (`ExtraTreesClassifier`) reduce pairwise tree correlation $\rho$, driving ensemble variance below any individual CART tree.

### Official User Guide Links
- [Ensemble methods: Bagging, Random Forests, and Extra-Trees](https://scikit-learn.org/stable/modules/ensemble.html#forests-of-randomized-trees)

### Primary API Reference Links
- [`sklearn.ensemble.RandomForestClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html)
- [`sklearn.ensemble.ExtraTreesClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.ExtraTreesClassifier.html)
- [`sklearn.ensemble.BaggingClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.BaggingClassifier.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [OOB Errors for Random Forests](https://scikit-learn.org/stable/auto_examples/ensemble/plot_ensemble_oob.html)
