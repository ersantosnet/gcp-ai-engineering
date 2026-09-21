"""Lesson 01.4 Demo: IsolationForest, LocalOutlierFactor(novelty=True) & StratifiedGroupKFold."""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.model_selection import GroupKFold, StratifiedGroupKFold, StratifiedKFold, cross_val_score
from sklearn.neighbors import LocalOutlierFactor


def generate_clinical_visits_dataset(n_patients: int = 350, visits_per_patient: int = 6, random_state: int = 42):
    """Generate multi-visit patient data with patient-specific baselines and joint anomalies."""
    rng = np.random.default_rng(random_state)
    total_rows = n_patients * visits_per_patient
    patient_ids = np.repeat(np.arange(n_patients), visits_per_patient)

    # Patient-level latent baseline fingerprint (causes massive leakage if split across train/test!)
    patient_baseline_A = rng.normal(0, 1.8, size=n_patients)[patient_ids]
    patient_baseline_B = rng.normal(0, 1.8, size=n_patients)[patient_ids]
    patient_risk = rng.normal(-1.4, 1.2, size=n_patients)[patient_ids]

    # Correlated physiological signals (e.g. heart rate & blood pressure index)
    shared_drive = rng.normal(0, 1.0, size=total_rows)
    vital_1 = shared_drive + 0.85 * patient_baseline_A + rng.normal(0, 0.25, size=total_rows)
    vital_2 = shared_drive + 0.85 * patient_baseline_A + rng.normal(0, 0.25, size=total_rows)
    biomarker = patient_baseline_B + rng.normal(0, 0.3, size=total_rows)

    logit = patient_risk + 0.9 * vital_1 - 0.7 * biomarker
    readmitted = rng.binomial(1, 1.0 / (1.0 + np.exp(-logit)))

    X = np.column_stack([vital_1, vital_2, biomarker, patient_baseline_A, patient_baseline_B])

    # Inject 3% multivariate anomalies (within univariate bounds [-3, 3], but breaking vital_1 == vital_2 correlation)
    n_outliers = int(0.03 * total_rows)
    outlier_idx = rng.choice(total_rows, size=n_outliers, replace=False)
    is_true_outlier = np.zeros(total_rows, dtype=int)
    is_true_outlier[outlier_idx] = 1
    X[outlier_idx, 0] = 2.4
    X[outlier_idx, 1] = -2.4

    return X, readmitted, patient_ids, is_true_outlier


def main() -> None:
    print("=" * 78)
    print("LESSON 01.4: MULTIVARIATE OUTLIER DETECTION & LEAKAGE-FREE DATA SPLITTING")
    print("=" * 78)
    X, y, groups, is_outlier = generate_clinical_visits_dataset()
    print(f"Total Visits: {len(X)} across {len(np.unique(groups))} Patients | Readmission Rate: {y.mean():.2%}\n")

    # Part 1: Univariate Z-Score vs IsolationForest vs LocalOutlierFactor(novelty=True)
    z_max = np.max(np.abs((X[:, :2] - X[:, :2].mean(axis=0)) / X[:, :2].std(axis=0)), axis=1)
    univariate_pred = (z_max > 3.0).astype(int)

    iso = IsolationForest(contamination=0.03, random_state=42)
    iso_pred = (iso.fit_predict(X[:, :2]) == -1).astype(int)

    lof = LocalOutlierFactor(n_neighbors=25, contamination=0.03, novelty=True)
    lof.fit(X[:1500, :2])
    lof_pred = (lof.predict(X[:, :2]) == -1).astype(int)

    print("--- PART 1: JOINT MULTIVARIATE ANOMALY DETECTION (F1 AGAINST TRUE INJECTED OUTLIERS) ---")
    det_df = pd.DataFrame([
        {"Detector": "Univariate |Z| > 3.0", "Flagged Count": univariate_pred.sum(), "Detection F1": f"{f1_score(is_outlier, univariate_pred):.3f}"},
        {"Detector": "IsolationForest (2D Joint)", "Flagged Count": iso_pred.sum(), "Detection F1": f"{f1_score(is_outlier, iso_pred):.3f}"},
        {"Detector": "LocalOutlierFactor (novelty=True)", "Flagged Count": lof_pred.sum(), "Detection F1": f"{f1_score(is_outlier, lof_pred):.3f}"},
    ])
    print(det_df.to_string(index=False))

    # Part 2: Prove Patient Group Leakage in Cross-Validation
    print("\n--- PART 2: PATIENT GROUP LEAKAGE AUDIT (StratifiedKFold vs StratifiedGroupKFold) ---")
    rf = RandomForestClassifier(n_estimators=120, max_depth=12, random_state=42)

    leaky_cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    group_cv = GroupKFold(n_splits=5)
    strat_group_cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)

    auc_leaky = cross_val_score(rf, X, y, cv=leaky_cv, scoring="roc_auc").mean()
    auc_group = cross_val_score(rf, X, y, groups=groups, cv=group_cv, scoring="roc_auc").mean()
    auc_strat_group = cross_val_score(rf, X, y, groups=groups, cv=strat_group_cv, scoring="roc_auc").mean()

    split_df = pd.DataFrame([
        {"Splitter": "StratifiedKFold (LEAKY - ignores patient_id)", "Mean ROC-AUC": f"{auc_leaky:.4f}", "Status": "Optimistically Biased (+Leakage)"},
        {"Splitter": "GroupKFold (Strict Patient Isolation)", "Mean ROC-AUC": f"{auc_group:.4f}", "Status": "Unbiased Generalization"},
        {"Splitter": "StratifiedGroupKFold (Isolated + Class Balanced)", "Mean ROC-AUC": f"{auc_strat_group:.4f}", "Status": "Gold Standard"},
    ])
    print(split_df.to_string(index=False))
    print(f"\nTakeaway: Ignoring patient grouping inflated ROC-AUC by +{auc_leaky - auc_strat_group:.4f}!")


if __name__ == "__main__":
    main()
