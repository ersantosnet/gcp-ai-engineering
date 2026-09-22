# 🧭 Lesson 08.1: Declarative Metadata Routing & `FrozenEstimator`

> **Theme:** Scikit-Learn — P1


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 08.1: Declarative Metadata Routing & `FrozenEstimator`** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 08.1: Declarative Metadata Routing & `FrozenEstimator`**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 08.1: Declarative Metadata Routing & `FrozenEstimator`**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Executive Summary & Architectural Motivation

In enterprise financial, healthcare, and e-commerce ML pipelines, rows are rarely independent and identically valued ($i.i.d.$):
1. **Heterogeneous Sample Weights (`sample_weight`)**: Preventing churn of a `$150,000/yr` enterprise account is $300\times$ more valuable than a `$500/yr` SMB account. Both the loss function during `fit()` **and** the evaluation metric during `score()` / `cross_validate()` must weight each sample by its dollar contract value (`sample_weight`).
2. **Hierarchical Entity Groups (`groups`)**: Multiple subscriptions or transactions belong to the same `account_id`. Cross-validation splitters (`GroupKFold`, `StratifiedGroupKFold`) require `groups` to prevent entity leakage across folds, while estimators themselves do not accept `groups`.
3. **Zero-Refit Calibration (`FrozenEstimator`)**: When a heavy feature engineering + gradient boosting pipeline is already trained, calibrating its probabilities (`CalibratedClassifierCV`) or fitting a downstream head previously required hacky `cv="prefit"` flags or wasteful full re-fitting. Scikit-Learn's **`FrozenEstimator`** freezes any fitted estimator so `.fit()` becomes an instant no-op while exposing all inference methods.

---

## 2. Architecture of Scikit-Learn Metadata Routing (`SLEP006`)

Prior to Scikit-Learn's Metadata Routing API (`sklearn.set_config(enable_metadata_routing=True)`), users had to manually prefix nested step names (`clf__sample_weight=w`)—which failed whenever a `Pipeline` was wrapped inside `cross_validate`, `CalibratedClassifierCV`, or `HalvingRandomSearchCV` alongside a weighted `make_scorer`.

With **Metadata Routing**, every consumer explicitly declares what metadata it requires via `.set_fit_request(...)`, `.set_score_request(...)`, or `.set_split_request(...)`, and meta-estimators (`Pipeline`, `cross_validate`, `GridSearchCV`) act as **Metadata Routers** that automatically forward each metadata array only to the components that requested it.

```mermaid
flowchart LR
    subgraph PARAMS["Metadata Payload (params=...)"]
        W["sample_weight<br/>(Contract Dollar Value)"]
        G["groups<br/>(Customer Account ID)"]
    end

    subgraph ROUTER["cross_validate / Pipeline Router"]
        CV["StratifiedGroupKFold<br/>.split(X, y, groups=G)"]
        EST["LogisticRegression / HistGBDT<br/>.set_fit_request(sample_weight=True)"]
        SCORER["Weighted Brier / ROC-AUC Scorer<br/>.set_score_request(sample_weight=True)"]
    end

    G -->|"Routed ONLY to CV Splitter"| CV
    W -->|"Routed to Estimator .fit()"| EST
    W -->|"Routed to Scorer()"| SCORER
```

---

## 3. Freezing Pre-Trained Pipelines with `FrozenEstimator`

When wrapping a pre-trained model inside `CalibratedClassifierCV(FrozenEstimator(base_pipeline))` or using a pre-trained transformer inside a downstream pipeline:
* Calling `.fit(X_calib, y_calib)` on `FrozenEstimator(base_pipeline)` **does not re-fit** `base_pipeline`.
* `CalibratedClassifierCV` can perform $K$-fold cross-validated sigmoid/isotonic calibration on top of the frozen estimator's predictions in milliseconds!

```mermaid
flowchart TD
    PRE["Pre-Trained Heavy Pipeline<br/>(ColumnTransformer + HistGBDT)"] --> FROZEN["FrozenEstimator(pre_trained_pipeline)<br/>.fit() is a No-Op!"]
    FROZEN --> CALIB["CalibratedClassifierCV(FrozenEstimator, method='sigmoid', cv=3)"]
    CALIB -->|"Only fits 2 Platt scaling parameters (a, b)"| PROD["Calibrated Production Model<br/>(50x Faster than Unfrozen Refit)"]
```

---

## 4. Production Scikit-Learn Implementation Pattern

```python
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, make_scorer
from sklearn.model_selection import StratifiedGroupKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

with sklearn.config_context(enable_metadata_routing=True):
    # 1. Request sample_weight on StandardScaler, estimator, and custom scorer
    scaler = StandardScaler().set_fit_request(sample_weight=True)
    clf = LogisticRegression().set_fit_request(sample_weight=True)
    weighted_brier = make_scorer(
        brier_score_loss, greater_is_better=False, response_method="predict_proba"
    ).set_score_request(sample_weight=True)

    pipe = Pipeline([("scaler", scaler), ("clf", clf)])

    # 2. Route both sample_weight and groups through cross_validate
    cv_res = cross_validate(
        pipe,
        X,
        y,
        cv=StratifiedGroupKFold(n_splits=4),
        scoring={"weighted_brier": weighted_brier},
        params={"sample_weight": contract_weights, "groups": account_groups},
    )

    # 3. Freeze fitted pipeline for zero-refit Platt calibration
    pipe.fit(X_train, y_train, sample_weight=w_train)
    calibrated = CalibratedClassifierCV(
        estimator=FrozenEstimator(pipe), method="sigmoid", cv=3
    )
    calibrated.fit(X_calib, y_calib)
```

---

## 5. Production Pitfalls & Engineering Checklist

> [!IMPORTANT]
> **Use `sklearn.config_context(enable_metadata_routing=True)`**: In modular libraries or multi-tenant services, prefer the context manager `with sklearn.config_context(enable_metadata_routing=True):` (or explicitly reset global config) so legacy third-party estimators that have not implemented SLEP006 metadata routing are unaffected.

* **Unrequested Metadata Raises `UnsetMetadataPassedError`**: Once `enable_metadata_routing=True` is active, Scikit-Learn strictly verifies that every estimator receiving `sample_weight` has explicitly set `.set_fit_request(sample_weight=True)` (or `False` to ignore it). This prevents silent bugs where a user passes `sample_weight` assuming an estimator uses it when it actually ignores it.

---

## Official Scikit-Learn Documentation References

> **Grounded Theme Source Partition**: Scikit-Learn — P1 (`ab0f0742-...`) & P5

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **SLEP006 Declarative Metadata Routing (`enable_metadata_routing=True`)**: Explicitly route `sample_weight` and `groups` through nested `Pipeline` steps, CV splitters, and weighted scorers via `.set_fit_request()` and `.set_score_request()`.
- **Scikit-Learn 1.6+ Custom Estimator API (`__sklearn_tags__` & `validate_data`)**: Custom estimators must use `sklearn.utils.validation.validate_data(self, X, reset=...)` and override `__sklearn_tags__(self)` returning a typed `Tags` dataclass.

### Official User Guide Links
- [Metadata Routing User Guide](https://scikit-learn.org/stable/metadata_routing.html)
- [Developing scikit-learn estimators (__sklearn_tags__ & validate_data)](https://scikit-learn.org/stable/developers/develop.html)

### Primary API Reference Links
- [`sklearn.frozen.FrozenEstimator`](https://scikit-learn.org/stable/modules/generated/sklearn.frozen.FrozenEstimator.html)
- [`sklearn.utils.validation.validate_data`](https://scikit-learn.org/stable/modules/generated/sklearn.utils.validation.validate_data.html)
- [`sklearn.utils.estimator_checks.check_estimator`](https://scikit-learn.org/stable/modules/generated/sklearn.utils.estimator_checks.check_estimator.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Metadata Routing in Pipelines and Cross-Validation](https://scikit-learn.org/stable/auto_examples/miscellaneous/plot_metadata_routing.html)
