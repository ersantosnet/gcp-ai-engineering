# 🏛️ Lesson 08.4: Enterprise Capstone — End-to-End Customer Retention & Dynamic Pricing ML System

## 1. Executive Summary & System Blueprint

Welcome to the **Capstone Project** of the Scikit-Learn Machine Learning & MLOps Workshop. In this culminating lesson, we synthesize every architectural pattern across Modules 01–08 into a production-ready **Enterprise B2B Customer Retention & Dynamic Discounting System**:

1. **Multi-Modal Heterogeneous DAG (`ColumnTransformer`)**: Simultaneously processes continuous usage telemetry (with missingness indicators + `RobustScaler`), high-cardinality industry verticals (`TargetEncoder`), nominal contract tiers (`OneHotEncoder`), and unstructured customer support ticket text (`TfidfVectorizer`).
2. **Stacked Gradient Boosting Meta-Ensemble (`StackingClassifier`)**: Blends non-linear tree interactions (`HistGradientBoostingClassifier`) with a regularized linear margin (`LogisticRegression`) via out-of-fold meta-stacking.
3. **Asymmetric Profit Optimization (`TunedThresholdClassifierCV`)**: Replaces the naive `0.50` probability cutoff with cross-validated threshold tuning against a real **Net Dollar Retention Cost Matrix**.
4. **Zero-Pickle Supply Chain & Vertex AI Serving Contract**: Exports a verified `.skops` artifact with a SHA-256 digest and `skops.card` Model Card, and serves predictions through a **Vertex AI Custom Prediction Routine / FastAPI schema** (`{"instances": [...]}` $\rightarrow$ `{"predictions": [...]}`).

---

## 2. End-to-End System Architecture

```mermaid
flowchart TD
    subgraph DATA["Multi-Modal B2B Account Telemetry"]
        N["Numeric Telemetry + NaNs<br/>(SimpleImputer + RobustScaler)"]
        C["High-Card Vertical<br/>(Cross-Fitted TargetEncoder)"]
        O["Contract Tier<br/>(OneHotEncoder)"]
        T["Support Ticket Text<br/>(TfidfVectorizer 1-2 ngrams)"]
    end

    subgraph ENSEMBLE["Stacked Ensemble & Profit Thresholding"]
        CT["ColumnTransformer<br/>(Unified Feature Matrix)"]
        STACK["StackingClassifier<br/>(HistGBDT + LogisticRegression)"]
        THRESH["TunedThresholdClassifierCV<br/>(Maximizes Net Retained ARR $)"]
    end

    subgraph MLOPS["MLOps Governance & Cloud Serving"]
        SKOPS["Zero-Pickle .skops Artifact +<br/>SHA-256 + skops.card.Card"]
        VERTEX["FastAPI / Vertex AI Endpoint<br/>(POST /v1/endpoints:predict)"]
        EXEC["Executive Financial Impact &<br/>Subgroup Audit Report"]
    end

    N & C & O & T --> CT --> STACK --> THRESH --> SKOPS --> VERTEX --> EXEC
```

---

## 3. Financial Cost Matrix & Optimal Decision Threshold

Let a targeted retention intervention (automated `$400` renewal discount credit + CSM outreach) have a $70\%$ save rate on true churners (`ARR = $4,000`). The per-account net financial payoff matrix is:

| Actual Outcome | Predicted Action: **Intervene ($\hat{y}=1$)** | Predicted Action: **No Action ($\hat{y}=0$)** |
| :--- | :---: | :---: |
| **True Churner ($y=1$)** | **True Positive (TP)**: Save $0.70 \times \$4,000 - \$400 = +\$2,400$ | **False Negative (FN)**: Lose full contract $-\$4,000$ |
| **Retained Account ($y=0$)** | **False Positive (FP)**: Waste discount credit $-\$400$ | **True Negative (TN)**: $\$0$ baseline |

Because missing a true churner costs $\$6,400$ in opportunity loss relative to intervening ($+\$2,400 - (-\$4,000)$), whereas a false alarm costs only $\$400$, the Bayes-optimal probability threshold is:

$$\tau^* = \frac{C_{\text{FP}} - C_{\text{TN}}}{(C_{\text{FP}} - C_{\text{TN}}) + (U_{\text{TP}} - C_{\text{FN}})} = \frac{400}{400 + (2400 - (-4000))} = \frac{400}{6800} \approx 0.0588$$

`TunedThresholdClassifierCV` discovers the empirically optimal threshold directly on out-of-fold probability estimates!

---

## 4. Vertex AI / FastAPI Serving Contract Pattern

Google Cloud **Vertex AI Prediction Endpoints** enforce a strict JSON envelope:
* **Request Payload**: `{"instances": [{"arr_usd": 18500.0, "usage_delta": -0.32, "vertical": "FinTech", "tier": "Enterprise", "ticket_text": "urgent billing cancellation api timeout"}, ...]}`
* **Response Payload**: `{"predictions": [{"churn_probability": 0.684, "optimal_threshold": 0.142, "recommended_action": "RETENTION_DISCOUNT_OFFER", "expected_net_value_usd": 1513.60}, ...]}`

---

## 5. Production Engineering Checklist

> [!IMPORTANT]
> **End-to-End Pipeline Encapsulation**: Never deploy separate preprocessing scripts and model weights. By binding `ColumnTransformer` (including `TfidfVectorizer` and `TargetEncoder`) and `TunedThresholdClassifierCV` into a single Scikit-Learn `Pipeline` serialized via `skops.io`, the Vertex AI container accepts raw JSON dictionaries/DataFrames and outputs profit-optimal decisions in one atomic `.predict()` call.

---

## Official Scikit-Learn Documentation & NotebookLM References

> **Grounded NotebookLM Source Partition**: Scikit-Learn — All 5 NotebookLM Partitions (`P1`–`P5`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **End-to-End Production Architecture**: Combines `ColumnTransformer(set_output='pandas')`, cross-fitted `TargetEncoder`, `MissingIndicator`, constrained `HistGradientBoostingClassifier`, `CalibratedClassifierCV(FrozenEstimator(...), method='temperature' | 'sigmoid')`, `TunedThresholdClassifierCV`, and `skops.io` persistence.

### Official User Guide Links
- [Pipelines and composite estimators](https://scikit-learn.org/stable/modules/compose.html)
- [Tuning the decision threshold for cost-sensitive learning](https://scikit-learn.org/stable/modules/classification_threshold.html)
- [Model persistence (skops & ONNX)](https://scikit-learn.org/stable/model_persistence.html)

### Primary API Reference Links
- [`sklearn.ensemble.HistGradientBoostingClassifier`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingClassifier.html)
- [`sklearn.preprocessing.TargetEncoder`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.TargetEncoder.html)
- [`sklearn.calibration.CalibratedClassifierCV`](https://scikit-learn.org/stable/modules/generated/sklearn.calibration.CalibratedClassifierCV.html)
- [`sklearn.model_selection.TunedThresholdClassifierCV`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TunedThresholdClassifierCV.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Post-tuning the decision threshold for cost-sensitive learning](https://scikit-learn.org/stable/auto_examples/model_selection/plot_cost_sensitive_learning.html)
- [Column Transformer with Mixed Types](https://scikit-learn.org/stable/auto_examples/compose/plot_column_transformer_mixed_types.html)
