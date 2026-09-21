"""Lesson 01.1 Solution: Asymmetric Fraud Cost Scorer & Baseline Verification."""
import numpy as np
from sklearn.datasets import make_classification
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, make_scorer
from sklearn.model_selection import StratifiedKFold, cross_val_score


def compute_fraud_cost_per_tx(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    fp_cost: float = 12.0,
    fn_cost: float = 450.0,
    tp_investigation_cost: float = 8.0,
) -> float:
    """Compute average financial cost per transaction (LOWER is better)."""
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    total_cost = (fp * fp_cost) + (fn * fn_cost) + (tp * tp_investigation_cost) + (tn * 0.0)
    return float(total_cost / len(y_true))


def create_cost_minimizing_scorer():
    """Wrap `compute_fraud_cost_per_tx` in a Scikit-Learn scorer where LOWER cost is better."""
    return make_scorer(compute_fraud_cost_per_tx, greater_is_better=False)


def benchmark_fraud_models(X: np.ndarray, y: np.ndarray) -> dict[str, float]:
    """Evaluate DummyClassifier, default LogisticRegression, and balanced LogisticRegression."""
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scorer = create_cost_minimizing_scorer()

    dummy = DummyClassifier(strategy="most_frequent")
    lr_default = LogisticRegression(max_iter=500, random_state=42)
    lr_balanced = LogisticRegression(class_weight="balanced", max_iter=500, random_state=42)

    dummy_cost = -float(np.mean(cross_val_score(dummy, X, y, cv=cv, scoring=scorer)))
    default_cost = -float(np.mean(cross_val_score(lr_default, X, y, cv=cv, scoring=scorer)))
    balanced_cost = -float(np.mean(cross_val_score(lr_balanced, X, y, cv=cv, scoring=scorer)))

    return {
        "dummy_cost": dummy_cost,
        "logreg_default_cost": default_cost,
        "logreg_balanced_cost": balanced_cost,
    }


if __name__ == "__main__":
    X_data, y_data = make_classification(
        n_samples=2500, n_features=10, n_informative=6,
        weights=[0.95, 0.05], random_state=42
    )
    y_test_true = np.array([0, 0, 1, 1])
    y_test_pred = np.array([0, 1, 0, 1])
    expected_single = (0 + 12.0 + 450.0 + 8.0) / 4.0
    assert np.isclose(compute_fraud_cost_per_tx(y_test_true, y_test_pred), expected_single)

    results = benchmark_fraud_models(X_data, y_data)
    print("Fraud Cost Benchmark ($/tx):", {k: round(v, 2) for k, v in results.items()})
    assert results["logreg_balanced_cost"] < results["dummy_cost"]
    assert results["logreg_balanced_cost"] < results["logreg_default_cost"]
    print("All Lesson 01.1 Solution assertions passed!")
