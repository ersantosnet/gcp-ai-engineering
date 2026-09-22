# 🎯 Lesson 05.4: Probability Calibration & Profit-Optimal Threshold Tuning

> **Theme:** Scikit-Learn — P2


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 05.4: Probability Calibration & Profit-Optimal Threshold Tuning** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 05.4: Probability Calibration & Profit-Optimal Threshold Tuning**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 05.4: Probability Calibration & Profit-Optimal Threshold Tuning**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Discrimination vs. Calibration

A classifier can achieve an outstanding **ROC-AUC of 0.92** (meaning it ranks positive instances above negative instances 92% of the time) and yet produce **completely uncalibrated probabilities**!
* **Well-Calibrated Probability Definition**: Among all samples where the model predicts $\hat{p}(y=1 \mid x) = 0.80$, the empirical fraction of true positives should be **80%**:

$$\mathbb{P}\big(Y = 1 \;\big|\; \hat{p}(X) = q\big) = q \quad \forall q \in [0, 1]$$

### Why Tree Ensembles & SVMs Are Systematically Miscalibrated
1. **`RandomForestClassifier` (Under-confident S-Curve)**: Because predictions are averages across $B$ noisy bootstrap trees, getting $\hat{p}=0.0$ or $\hat{p}=1.0$ requires *every single tree* in the forest to agree. Consequently, probability histograms pile up away from 0 and 1 (e.g., between `0.15` and `0.85`), creating a classic **S-curve** on a Reliability Diagram (`CalibrationDisplay`).
2. **Deep Boosted Trees / Naive Bayes (Over-confident)**: Sequential boosting pushes margins toward $\pm \infty$, concentrating predicted probabilities near `0.001` and `0.999`.

### Proper Scoring Rules: Brier Score Decomposition
Unlike ROC-AUC (which is rank-only and invariant to monotonic probability distortions), the **Brier Score** (`brier_score_loss`) measures the mean squared error of probabilistic forecasts:

$$\text{Brier Score} = \frac{1}{N} \sum_{i=1}^N \left(y_i - \hat{p}_i\right)^2 = \underbrace{\text{Reliability (Calibration Error)}}_{\text{Minimized by CalibratedClassifierCV}} - \text{Resolution} + \text{Uncertainty}$$

---

## 2. Post-Hoc Calibration (`CalibratedClassifierCV`) & Decision Thresholding (`TunedThresholdClassifierCV`)

### A. Platt Scaling (`method="sigmoid"`) vs. Isotonic Regression (`method="isotonic"`)
* **Platt Scaling (`method="sigmoid"`)**: Fits a 2-parameter logistic sigmoid $\hat{p}_{\text{cal}} = \frac{1}{1 + \exp(A f(x) + B)}$ on out-of-fold predictions. Ideal for smaller calibration sets ($N < 1,000$) or symmetric S-curve distortions.
* **Isotonic Regression (`method="isotonic"`)**: Fits a non-parametric, piecewise-constant monotonically non-decreasing step function via the Pool-Adjacent-Violators Algorithm (PAVA). Fixes arbitrary calibration shapes when $N > 1,000$, though it can overfit on small samples.

### B. Decoupling Probability Estimation from Business Action (`TunedThresholdClassifierCV`)
The default `predict(X)` threshold of $t = 0.50$ assumes **equal misclassification costs** ($C_{\text{FP}} = C_{\text{FN}}$). In real business problems (e.g., fraud intervention, churn retention offers, loan underwriting), costs are highly asymmetric:
* Suppose catching a true churner (True Positive) yields **+\$180 net retention value**, while sending a retention discount to a loyal user who wasn't going to churn (False Positive) costs **-\$35**.
* The theoretical Bayes-optimal probability threshold $t^*$ occurs where expected marginal profit equals zero:

$$t^* \, (+180) + (1 - t^*) \, (-35) = 0 \implies t^* = \frac{35}{180 + 35} \approx 0.1628$$

Scikit-Learn's **`TunedThresholdClassifierCV`** wraps any classifier and optimizes the exact decision threshold $t^* \in (0, 1)$ via out-of-fold cross-validation against any custom business metric (`make_scorer`), updating `.predict(X)` automatically without retraining the model!

```mermaid
flowchart LR
    RAW_ENS["Uncalibrated Ensemble<br/>(RandomForest / HistGBDT)"] -->|"Distorted Scores f(x)"| CAL["CalibratedClassifierCV<br/>(method='sigmoid' or 'isotonic', cv=5)"]
    CAL -->|"Calibrated Probabilities p(y=1 given x)<br/>Verified via CalibrationDisplay & Brier Score"| THR["TunedThresholdClassifierCV<br/>(scoring=custom_profit_scorer, cv=5)"]
    THR -->|"Optimal Decision Threshold t* != 0.50"| PROD["Production .predict(X)<br/>Maximizes Net Dollar Profit ($)"]
```

---

## 3. Scikit-Learn Implementation Patterns

```python
import numpy as np
from sklearn.metrics import brier_score_loss, make_scorer, confusion_matrix
from sklearn.calibration import CalibratedClassifierCV, CalibrationDisplay
from sklearn.model_selection import TunedThresholdClassifierCV

# 1. Calibrate an under-confident RandomForest using 5-Fold Cross-Validation
calibrated_rf = CalibratedClassifierCV(
    estimator=rf_model,
    method="isotonic",  # or "sigmoid" for Platt scaling
    cv=5,
)
calibrated_rf.fit(X_train, y_train)

# 2. Define a custom asymmetric Dollar Profit business scorer
def net_profit_metric(y_true, y_pred):
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    return float(tp * 180.0 - fp * 35.0 - fn * 40.0)

profit_scorer = make_scorer(net_profit_metric, greater_is_better=True)

# 3. Automatically tune the decision threshold t* via cross-validation
profit_tuned_clf = TunedThresholdClassifierCV(
    estimator=calibrated_rf,
    scoring=profit_scorer,
    cv=5,
    thresholds=100,
    random_state=42,
)
profit_tuned_clf.fit(X_train, y_train)
print(f"Optimal Threshold t*: {profit_tuned_clf.best_threshold_:.3f}")
```

---

## 4. Production Pitfalls & Engineering Best Practices

1. **Pitfall: Tuning Thresholds BEFORE Probability Calibration**:
   * If a model's probabilities are drifted or compressed into `[0.2, 0.7]`, theoretical cost-ratio thresholds ($t^* = \frac{C_{FP}}{C_{TP} + C_{FP}}$) fail unless probabilities are calibrated first. Always place `CalibratedClassifierCV` *inside* `TunedThresholdClassifierCV`.
2. **Pitfall: Using `class_weight="balanced"` When You Need True Probabilities**:
   * Oversampling (SMOTE) or setting `class_weight="balanced"` artificially inflates the prior $P(Y=1)$ toward `0.50`, destroying probability calibration and worsening Brier Score. Instead, train on the natural class distribution, calibrate with `CalibratedClassifierCV`, and adjust the operating point with `TunedThresholdClassifierCV`!

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P2 (`e0e1812b-...`), P4 (`cfcd4add-...`) & P5 (`9aaa2c80-...`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Temperature Scaling (`CalibratedClassifierCV(method='temperature')`) & `FrozenEstimator`**: Scikit-Learn supports single-parameter `'temperature'` scaling (minimizing log-loss via a scalar temperature $T$, preserving multiclass ranking) alongside `'sigmoid'` (Platt) and `'isotonic'`. To calibrate an already-fitted estimator on a validation set without refitting, wrap it in `FrozenEstimator(model)` (`cv='prefit'` is deprecated).
- **Cost-Sensitive Thresholding (`TunedThresholdClassifierCV` & `FixedThresholdClassifier`)**: Decouple probability estimation from action selection using `TunedThresholdClassifierCV` (cross-validated custom profit scorer) or `FixedThresholdClassifier` (explicit operational cutoff).

### Official User Guide Links
- [Probability calibration (Sigmoid, Isotonic, Temperature)](https://scikit-learn.org/stable/modules/calibration.html)
- [Tuning the decision threshold for class prediction](https://scikit-learn.org/stable/modules/classification_threshold.html)

### Primary API Reference Links
- [`sklearn.calibration.CalibratedClassifierCV`](https://scikit-learn.org/stable/modules/generated/sklearn.calibration.CalibratedClassifierCV.html)
- [`sklearn.calibration.CalibrationDisplay`](https://scikit-learn.org/stable/modules/generated/sklearn.calibration.CalibrationDisplay.html)
- [`sklearn.model_selection.TunedThresholdClassifierCV`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TunedThresholdClassifierCV.html)
- [`sklearn.model_selection.FixedThresholdClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.FixedThresholdClassifier.html)
- [`sklearn.frozen.FrozenEstimator`](https://scikit-learn.org/stable/modules/generated/sklearn.frozen.FrozenEstimator.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Probability Calibration curves](https://scikit-learn.org/stable/auto_examples/calibration/plot_calibration_curve.html)
- [Post-tuning the decision threshold for cost-sensitive learning](https://scikit-learn.org/stable/auto_examples/model_selection/plot_cost_sensitive_learning.html)
