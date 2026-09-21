# 🎯 Lesson 01.1: Defining ML Problems, Cost Matrices & Naive Baselines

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
