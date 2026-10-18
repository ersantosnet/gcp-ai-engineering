"""
Lesson 08.2 Exercise: Secure Model Serialization (`skops.io`) & Governance Model Cards.

Complete the TODO sections to:
1. Serialize a Scikit-Learn Pipeline to bytes using `skops.io.dumps()`, audit its
   untrusted types via `skops.io.get_untrusted_types(data=...)`, and enforce an
   organizational allowlist policy before calling `skops.io.loads()`.
2. Construct a `skops.card.Card` with model description, limitations, and evaluation
   metrics, returning the rendered Markdown string.
"""

from __future__ import annotations

from typing import Any
import numpy as np
from skops import card, io
from sklearn.datasets import make_classification
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler


def secure_roundtrip_pipeline(
    estimator: Any,
    allowed_types: set[str],
) -> tuple[bytes, list[str], Any]:
    """
    Serializes `estimator` using `skops.io.dumps()`, inspects untrusted types via
    `skops.io.get_untrusted_types(data=raw_bytes)`, raises a `PermissionError` if any
    untrusted type is NOT in `allowed_types`, and otherwise loads and returns the model.

    Returns `(raw_bytes, untrusted_types_list, loaded_estimator)`.
    """
    # TODO 1: Dump estimator to bytes via io.dumps, inspect untrusted types via
    # io.get_untrusted_types(data=...), validate against allowed_types (raising
    # PermissionError if any untrusted type is not allowed), and reconstruct via io.loads.
    raise NotImplementedError("TODO 1: Implement secure_roundtrip_pipeline")


def build_governance_model_card(
    estimator: Any,
    X_test: np.ndarray,
    y_test: np.ndarray,
    model_description: str,
    limitations: str,
) -> str:
    """
    Evaluates `estimator` on `(X_test, y_test)` to compute `roc_auc` and `brier_score`,
    creates a `skops.card.Card(estimator)`, adds `model_description`, `limitations`,
    and the metrics (`"ROC-AUC"` and `"Brier Score"`), and returns `card.render()`.
    """
    # TODO 2: Instantiate card.Card(estimator), add text sections and metrics, and return render().
    return ""


def _unapproved_transform(X: np.ndarray) -> np.ndarray:
    return X * 2.0


if __name__ == "__main__":
    X_data, y_data = make_classification(n_samples=600, n_features=10, random_state=42)
    safe_pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", HistGradientBoostingClassifier(max_iter=30, random_state=42)),
        ]
    ).fit(X_data[:450], y_data[:450])

    approved_sklearn_types = {
        "sklearn.ensemble._hist_gradient_boosting.predictor.TreePredictor"
    }
    raw_b, untrusted_list, reloaded = secure_roundtrip_pipeline(
        safe_pipe, allowed_types=approved_sklearn_types
    )
    assert len(raw_b) > 100
    assert set(untrusted_list).issubset(approved_sklearn_types)
    assert np.allclose(
        safe_pipe.predict_proba(X_data[450:]), reloaded.predict_proba(X_data[450:])
    )

    # Verify unapproved custom function is blocked with PermissionError
    unsafe_pipe = Pipeline(
        [
            ("custom", FunctionTransformer(_unapproved_transform)),
            ("clf", HistGradientBoostingClassifier(max_iter=20, random_state=42)),
        ]
    ).fit(X_data[:450], y_data[:450])

    blocked = False
    try:
        secure_roundtrip_pipeline(unsafe_pipe, allowed_types=approved_sklearn_types)
    except PermissionError:
        blocked = True
    assert blocked, "Expected PermissionError when untrusted type is not in allowed_types!"

    md_card = build_governance_model_card(
        safe_pipe,
        X_data[450:],
        y_data[450:],
        model_description="Enterprise Churn Classifier v1.0",
        limitations="For B2B accounts only.",
    )
    assert "Enterprise Churn Classifier v1.0" in md_card
    assert "ROC-AUC" in md_card
    assert "Brier Score" in md_card

    print("All Lesson 08.2 Exercise assertions passed!")
