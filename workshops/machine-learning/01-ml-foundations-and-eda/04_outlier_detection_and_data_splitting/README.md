# 🛡️ Lesson 01.4: Multivariate Outlier Detection & Leakage-Free Data Splitting

## 1. Theoretical Foundations: Joint Anomalies & Group Leakage

### Why Univariate Thresholds Fail ($Z$-Score / IQR)
A multivariate observation $\mathbf{x} = (x_1, x_2)$ can fall well within normal marginal bounds ($|z_1| < 2, |z_2| < 2$) while violating the joint correlation structure (e.g., a patient with low resting heart rate *and* dangerously low systolic pulse pressure simultaneously).

```mermaid
flowchart TD
    RAW["Raw Multi-Entity Dataset<br/>(X, y, group_id)"] --> SPLIT["1. Outer Split: StratifiedGroupKFold<br/>(Zero Entity Overlap Across Folds)"]
    SPLIT --> TRAIN["Training Fold (X_train, y_train)"]
    SPLIT --> VAL["Validation Fold (X_val, y_val)"]
    TRAIN --> FIT_OD["2. Fit Outlier Detector on Train ONLY<br/>LocalOutlierFactor(novelty=True) / IsolationForest"]
    FIT_OD --> FILTER["Filter Corrupted Train Rows<br/>(inlier_mask = pred == 1)"]
    FILTER --> FIT_ML["3. Fit Downstream Pipeline on Clean Train"]
    FIT_ML --> EVAL["4. Evaluate on Untouched Validation Fold"]
    VAL --> EVAL
```

### Scikit-Learn Multivariate Anomaly Detectors
1. **`IsolationForest(contamination=..., random_state=42)`**:
   Recursively partitions space using random axis-aligned cuts. Anomalies require significantly fewer splits to isolate, yielding a shorter expected path length $E(h(\mathbf{x}))$ from the root node.
2. **`LocalOutlierFactor(n_neighbors=20, novelty=True)`**:
   Compares the **local reachability density** $\text{lrd}_k(\mathbf{x})$ of a point to the average local reachability density of its $k$ nearest neighbors.
   > **CRITICAL**: By default, `LocalOutlierFactor` operates in transductive mode (`novelty=False`) and has no `.predict()` method for new data. To fit on `X_train` and evaluate on `X_val` without data leakage, you **must** set `novelty=True`.

---

## 2. Leakage-Free Cross-Validation Splitters

| Splitter | Preserves Class Ratio $P(y)$? | Prevents Group/Entity Leakage? | Primary Production Use Case |
| :--- | :---: | :---: | :--- |
| `KFold` | ❌ | ❌ | Balanced continuous regression with independent rows |
| `StratifiedKFold` | ✅ | ❌ | Imbalanced classification with strictly i.i.d. rows |
| `GroupKFold` | ❌ | ✅ | Repeated measurements per patient, merchant, or device |
| **`StratifiedGroupKFold`** | **✅** | **✅** | **Imbalanced classification with multiple rows per entity** |

---

## 3. Production Pitfalls & Engineering Checklist

1. **Ignoring Entity Grouping (`patient_id`, `customer_id`, `session_id`)**: If the same patient appears 8 times in the dataset and `StratifiedKFold` places 6 visits in `train` and 2 visits in `test`, a high-capacity tree model memorizes the patient's baseline vitals and reports an illusory $0.92$ ROC-AUC that collapses to $0.74$ on new patients. Always use `GroupKFold` or `StratifiedGroupKFold`.
2. **Filtering Outliers from the Validation/Test Set**: Unless an anomaly is a proven sensor hardware corruption rejected by an upstream API schema gate, test folds must remain unfiltered so evaluation reflects real production traffic.
