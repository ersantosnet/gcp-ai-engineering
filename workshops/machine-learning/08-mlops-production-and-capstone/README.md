# ⚙️ Module 08: MLOps, Production Engineering & Enterprise Capstone


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Module 08: MLOps, Production Engineering & Enterprise Capstone** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

Welcome to **Module 08**, the culminating engineering module of the Scikit-Learn Machine Learning & MLOps Workshop. A high-scoring model in a notebook creates zero business value until it can route dynamic sample metadata cleanly, serialize without arbitrary code execution vulnerabilities, monitor itself for production data drift, and serve real-time profit-optimized decisions.

In this module, we master Scikit-Learn's modern **Metadata Routing API & `FrozenEstimator`**, replace unsafe `pickle` artifacts with **zero-pickle `skops.io` serialization and automated `skops.card` Model Cards**, build a **Statistical Drift & Calibration Decay Monitor (PSI + KS-Test)** with automated retraining triggers, and synthesize the entire 8-module curriculum in an **End-to-End Enterprise Customer Retention & Pricing System**.

---

## 🗺️ Module Architecture & Production Lifecycle

```mermaid
flowchart TD
    subgraph L1["08.1 Metadata Routing & Frozen Estimators"]
        M1["set_config(enable_metadata_routing=True)"] --> M2["Route sample_weight & groups<br/>Through Pipeline + Scorer + CV"]
        M2 --> M3["FrozenEstimator<br/>(Zero-Refit Calibration & Head Tuning)"]
    end

    subgraph L2["08.2 Secure Serialization & Model Governance"]
        S1["Pickle/Joblib RCE Vulnerability<br/>(__reduce__ Exploit Risk)"] --> S2["skops.io.dump & get_untrusted_types()<br/>(Strict Type Allowlisting)"]
        S2 --> S3["skops.card.Card<br/>(Automated Audit & Compliance Artifact)"]
    end

    subgraph L3["08.3 Drift Detection & Auto-Retraining"]
        D1["Production Telemetry Stream"] --> D2["Covariate & Prediction Shift<br/>(PSI > 0.25 & KS-Test p < 0.01)"]
        D2 --> D3["Calibration Decay Alert<br/>(Brier & ECE Spike)"]
        D3 --> D4["Champion vs Challenger<br/>Automated Retraining Gate"]
    end

    subgraph L4["08.4 Enterprise Capstone ML System"]
        C1["Multi-Modal ColumnTransformer<br/>(Numeric + TargetEnc + TF-IDF)"] --> C2["Stacked HistGBDT Ensemble +<br/>TunedThresholdClassifierCV"]
        C2 --> C3["Verified .skops Artifact +<br/>FastAPI / Vertex AI Serving Contract"]
        C3 --> C4["Executive Financial Impact &<br/>Governance Report"]
    end

    L1 --> L2 --> L3 --> L4
```

---

## 📚 Lesson Curriculum

| Lesson | Title | Directory | Key Scikit-Learn / MLOps APIs & Concepts |
| :---: | :--- | :--- | :--- |
| **08.1** | **Metadata Routing & `FrozenEstimator`** | [`01_metadata_routing_and_frozen_estimators`](./01_metadata_routing_and_frozen_estimators/README.md) | `sklearn.set_config(enable_metadata_routing=True)`, `.set_fit_request()`, `.set_score_request()`, routing `sample_weight` and `groups`, and `FrozenEstimator`. |
| **08.2** | **Secure Serialization & Model Cards (`skops`)** | [`02_secure_serialization_and_model_cards_skops`](./02_secure_serialization_and_model_cards_skops/README.md) | `pickle` RCE mechanics vs. `skops.io.dump`/`load`, `get_untrusted_types()`, cryptographic SHA-256 checksums, and `skops.card.Card` generation. |
| **08.3** | **Data Drift Monitoring (PSI / KS) & Auto-Retraining** | [`03_data_drift_monitoring_and_retraining`](./03_data_drift_monitoring_and_retraining/README.md) | Population Stability Index (PSI), two-sample Kolmogorov-Smirnov (`ks_2samp`) tests, concept vs. covariate shift, calibration decay, and Champion-Challenger retraining triggers. |
| **08.4** | **Capstone: End-to-End Enterprise ML System** | [`04_capstone_end_to_end_ml_system`](./04_capstone_end_to_end_ml_system/README.md) | Multi-modal `ColumnTransformer` (`TfidfVectorizer` + `TargetEncoder` + `RobustScaler`), `StackingClassifier` (`HistGradientBoosting` + `LogisticRegression`), `TunedThresholdClassifierCV`, `.skops` export, Vertex AI / FastAPI payload validation, and Executive Summary Report. |

---

## 🎯 Learning Objectives

By completing Module 08, you will be able to:
1. **Orchestrate Complex Sample Metadata**: Use Scikit-Learn's declarative `MetadataRouter` (`enable_metadata_routing=True`) to pass dollar-value `sample_weight` and customer `groups` simultaneously into encoders, classifiers, cross-validation splitters, and evaluation scorers.
2. **Freeze Upstream Estimators**: Wrap heavy pre-trained pipelines in `FrozenEstimator` so downstream probability calibrators (`CalibratedClassifierCV`) or threshold tuners never waste compute re-fitting base models.
3. **Harden Model Supply-Chain Security**: Eliminate `pickle`/`joblib` Remote Code Execution (RCE) risks by auditing untrusted types with `skops.io.get_untrusted_types()` and generating compliance-ready `skops.card` Model Cards.
4. **Build Production Drift & Calibration Monitors**: Quantify feature drift via Population Stability Index ($\text{PSI}$) and Kolmogorov-Smirnov statistics, distinguish benign covariate drift from destructive concept drift, and trigger automated Challenger retraining.
5. **Deliver a Full-Lifecycle Enterprise ML System**: Combine multi-modal tabular + text feature engineering, stacked gradient boosting, cost-matrix decision thresholding, `.skops` packaging, and Vertex AI serving schemas into a single cohesive system.

---

## 🚀 Running the Lessons

```bash
# Lesson 08.1: Metadata Routing & FrozenEstimator
python3 08-mlops-production-and-capstone/01_metadata_routing_and_frozen_estimators/demo.py
python3 08-mlops-production-and-capstone/01_metadata_routing_and_frozen_estimators/solution.py

# Lesson 08.2: Secure Serialization & Model Cards (skops)
python3 08-mlops-production-and-capstone/02_secure_serialization_and_model_cards_skops/demo.py
python3 08-mlops-production-and-capstone/02_secure_serialization_and_model_cards_skops/solution.py

# Lesson 08.3: Data Drift Monitoring & Automated Retraining
python3 08-mlops-production-and-capstone/03_data_drift_monitoring_and_retraining/demo.py
python3 08-mlops-production-and-capstone/03_data_drift_monitoring_and_retraining/solution.py

# Lesson 08.4: Enterprise Capstone End-to-End ML System
python3 08-mlops-production-and-capstone/04_capstone_end_to_end_ml_system/demo.py
python3 08-mlops-production-and-capstone/04_capstone_end_to_end_ml_system/solution.py
```
