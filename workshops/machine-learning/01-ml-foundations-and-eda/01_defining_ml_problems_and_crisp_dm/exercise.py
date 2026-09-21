"""Lesson 01.1 Exercise: Asymmetric Fraud Cost Scorer & Baseline Verification."""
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
    """Compute average financial cost per transaction (LOWER is better).

    Parameters:
    - False Positive (FP): Blocking a legitimate cardholder costs `fp_cost` ($12).
    - False Negative (FN): Missing a fraudulent transaction loses `fn_cost` ($450).
    - True Positive (TP): Catching fraud costs `tp_investigation_cost` ($8) in review.
    - True Negative (TN): $0 cost.
    """
    # TODO 1: Unpack (tn, fp, fn, tp) using confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    # and return the average dollar cost per transaction.
    raise NotImplementedError("Complete TODO 1 in compute_fraud_cost_per_tx")


def create_cost_minimizing_scorer():
    """Wrap `compute_fraud_cost_per_tx` in a Scikit-Learn scorer where LOWER cost is better."""
    # TODO 2: Return make_scorer(..., greater_is_better=False)
    raise NotImplementedError("Complete TODO 2 in create_cost_minimizing_scorer")


def benchmark_fraud_models(X: np.ndarray, y: np.ndarray) -> dict[str, float]:
    """Evaluate DummyClassifier(most_frequent), LogisticRegression(default), and
    LogisticRegression(class_weight='balanced') using 5-fold StratifiedKFold.

    Return a dictionary mapping keys:
      'dummy_cost', 'logreg_default_cost', 'logreg_balanced_cost'
    to their positive mean dollar cost per transaction across the 5 folds.
    """
    # TODO 3: Run cross_val_score with create_cost_minimizing_scorer() and negate the scores
    # back to positive dollar costs.
    raise NotImplementedError("Complete TODO 3 in benchmark_fraud_models")


if __name__ == "__main__":
    X_data, y_data = make_classification(
        n_samples=2500, n_features=10, n_informative=6,
        weights=[0.95, 0.05], random_state=42
    )
    y_test_true = np.array([0, 0, 1, 1])
    y_test_pred = np.array([0, 1, 0, 1])
    expected_single = (0 + 12.0 + 450.0 + 8.0) / 4.0
    assert np.isclose(compute_fraud_cost_per_tx(y_test_true, y_test_pred), expected_single), (
        "Cost calculation mismatch on toy example!"
    )

    scorer = create_cost_minimizing_scorer()
    results = benchmark_fraud_models(X_data, y_data)
    print("Fraud Cost Benchmark ($/tx):", results)
    assert results["logreg_balanced_cost"] < results["dummy_cost"], (
        "Cost-balanced LogisticRegression must achieve lower cost than DummyClassifier!"
    )
    assert results["logreg_balanced_cost"] < results["logreg_default_cost"], (
        "Cost-balanced LogisticRegression must reduce FN cost vs default 0.5 threshold!"
    )
    print("All Lesson 01.1 Exercise assertions passed!")
