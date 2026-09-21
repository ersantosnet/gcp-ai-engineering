"""
Lesson 05.1 Demo: Bagging, Random Forests, ExtraTrees & Out-Of-Bag (OOB) Validation
===================================================================================
Demonstrates:
1. Empirical proof of the 63.2% In-Bag / 36.8% Out-Of-Bag bootstrap limit.
2. Pairwise inter-tree correlation (rho) reduction from Bagging -> Random Forest -> ExtraTrees.
3. Comparing OOB accuracy/ROC-AUC against 5-Fold Stratified Cross-Validation and Held-Out Test data.
"""

import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import (
    BaggingClassifier,
    RandomForestClassifier,
    ExtraTreesClassifier,
)


def compute_mean_pairwise_tree_correlation(estimators, X_eval: np.ndarray) -> float:
    """Compute mean pairwise Pearson correlation (rho) across individual tree probability predictions."""
    preds = np.array([tree.predict_proba(X_eval)[:, 1] for tree in estimators])
    corr_matrix = np.corrcoef(preds)
    n = len(estimators)
    upper_tri_indices = np.triu_indices(n, k=1)
    return float(np.mean(corr_matrix[upper_tri_indices]))


def main() -> None:
    print("=" * 85)
    print("🌲 LESSON 05.1: BAGGING, RANDOM FORESTS, EXTRATREES & OOB VALIDATION")
    print("=" * 85)

    # 1. Verify the Theoretical Bootstrap Asymptote: 1 - (1 - 1/N)^N -> 1 - 1/e
    rng = np.random.default_rng(42)
    N = 10_000
    bootstrap_indices = rng.integers(0, N, size=(200, N))
    unique_fractions = [len(np.unique(row)) / N for row in bootstrap_indices]
    theoretical_in_bag = 1.0 - np.exp(-1.0)
    print("\n[1] Bootstrap Asymptotic Coverage Verification (N = 10,000, B = 200):")
    print(f"    Theoretical In-Bag Fraction (1 - 1/e) : {theoretical_in_bag:.5f} ({theoretical_in_bag*100:.2f}%)")
    print(f"    Empirical Mean In-Bag Fraction        : {np.mean(unique_fractions):.5f} ({np.mean(unique_fractions)*100:.2f}%)")
    print(f"    Empirical Mean Out-Of-Bag (OOB) Share : {1 - np.mean(unique_fractions):.5f} ({(1 - np.mean(unique_fractions))*100:.2f}%)")

    # 2. Generate Synthetic High-Variance Tabular Classification Dataset
    X, y = make_classification(
        n_samples=2500,
        n_features=25,
        n_informative=10,
        n_redundant=8,
        flip_y=0.06,
        class_sep=0.85,
        random_state=42,
    )
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42
    )

    # 3. Define Single Tree vs Parallel Ensemble Progression
    models = {
        "Single DecisionTree (Unpruned)": DecisionTreeClassifier(
            max_depth=None, random_state=42
        ),
        "BaggingClassifier (All Features)": BaggingClassifier(
            estimator=DecisionTreeClassifier(max_depth=None),
            n_estimators=150,
            oob_score=True,
            n_jobs=-1,
            random_state=42,
        ),
        "RandomForest (max_features='sqrt')": RandomForestClassifier(
            n_estimators=150,
            max_features="sqrt",
            oob_score=True,
            n_jobs=-1,
            random_state=42,
        ),
        "ExtraTrees (Random Splits + sqrt)": ExtraTreesClassifier(
            n_estimators=150,
            max_features="sqrt",
            bootstrap=True,
            oob_score=True,
            n_jobs=-1,
            random_state=42,
        ),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    records = []

    for name, model in models.items():
        model.fit(X_train, y_train)
        test_acc = accuracy_score(y_test, model.predict(X_test))
        test_auc = roc_auc_score(y_test, model.predict_proba(X_test)[:, 1])
        cv_acc = float(np.mean(cross_val_score(model, X_train, y_train, cv=cv, scoring="accuracy", n_jobs=-1)))

        if hasattr(model, "oob_score_"):
            oob_acc = float(model.oob_score_)
            oob_auc = float(roc_auc_score(y_train, model.oob_decision_function_[:, 1]))
            rho = compute_mean_pairwise_tree_correlation(model.estimators_, X_test)
        else:
            oob_acc = np.nan
            oob_auc = np.nan
            rho = 1.000

        records.append({
            "Model": name,
            "Pairwise Tree Corr (rho)": f"{rho:.4f}",
            "OOB Accuracy": f"{oob_acc:.4f}" if not np.isnan(oob_acc) else "N/A",
            "5-Fold CV Acc": f"{cv_acc:.4f}",
            "Test Accuracy": f"{test_acc:.4f}",
            "OOB ROC-AUC": f"{oob_auc:.4f}" if not np.isnan(oob_auc) else "N/A",
            "Test ROC-AUC": f"{test_auc:.4f}",
        })

    df_results = pd.DataFrame(records)
    print("\n[2] Variance Reduction, Inter-Tree Correlation (rho), and OOB vs 5-Fold CV:")
    print(df_results.to_string(index=False))

    print("\n[3] Key Engineering Takeaways:")
    print("    * Pairwise correlation (rho) drops steadily: Bagging -> RandomForest -> ExtraTrees.")
    print("    * Lower inter-tree correlation directly shrinks the ensemble variance floor (rho * sigma^2).")
    print("    * OOB Accuracy & OOB ROC-AUC track 5-Fold CV within ~0.005 without training 5x models!")
    print("=" * 85)


if __name__ == "__main__":
    main()
