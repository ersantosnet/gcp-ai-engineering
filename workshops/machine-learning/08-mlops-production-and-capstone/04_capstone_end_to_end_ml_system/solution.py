"""
Lesson 08.4 Reference Solution: Capstone End-to-End Enterprise Customer Retention ML System.
"""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd
from skops import io
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, StackingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, make_scorer
from sklearn.model_selection import StratifiedKFold, TunedThresholdClassifierCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, RobustScaler, TargetEncoder


def business_net_profit_metric(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """
    Net retention dollar utility per account:
      TP = +$2,400 | FP = -$400 | FN = -$4,000 | TN = $0
    """
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return float(((tp * 2400.0) - (fp * 400.0) - (fn * 4000.0)) / len(y_true))


def build_and_fit_capstone_pipeline(
    X_train: pd.DataFrame, y_train: np.ndarray
) -> TunedThresholdClassifierCV:
    """
    Constructs and fits the multi-modal `ColumnTransformer` + `StackingClassifier`
    wrapped inside `TunedThresholdClassifierCV`.
    """
    num_pipe = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
            ("scaler", RobustScaler()),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", num_pipe, ["arr_usd", "usage_delta"]),
            (
                "high_card",
                TargetEncoder(smooth="auto", cv=3),
                ["vertical"],
            ),
            (
                "nom_cat",
                OneHotEncoder(handle_unknown="infrequent_if_exist", sparse_output=False),
                ["tier"],
            ),
            ("nlp", TfidfVectorizer(max_features=20), "ticket_text"),
        ]
    )

    stack = StackingClassifier(
        estimators=[
            ("hgb", HistGradientBoostingClassifier(max_iter=60, random_state=42)),
            ("lr", LogisticRegression(random_state=42)),
        ],
        final_estimator=LogisticRegression(random_state=42),
        cv=3,
        n_jobs=1,
    )

    base_pipe = Pipeline(
        [
            ("preprocess", preprocessor),
            ("stack", stack),
        ]
    )

    profit_scorer = make_scorer(business_net_profit_metric, greater_is_better=True)
    tuned = TunedThresholdClassifierCV(
        estimator=base_pipe,
        scoring=profit_scorer,
        cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=42),
        thresholds=np.linspace(0.04, 0.85, 40),
        n_jobs=1,
    )
    tuned.fit(X_train, y_train)
    return tuned


def serve_vertex_ai_request(
    skops_bytes: bytes,
    allowed_types: set[str],
    request_payload: dict[str, list[dict[str, Any]]],
) -> dict[str, list[dict[str, Any]]]:
    """
    Validates `skops_bytes` against `allowed_types`, loads the estimator, and formats
    the Vertex AI prediction response.
    """
    untrusted = list(io.get_untrusted_types(data=skops_bytes))
    disallowed = [t for t in untrusted if t not in allowed_types]
    if disallowed:
        raise PermissionError(f"Untrusted types blocked: {disallowed}")

    model = io.loads(skops_bytes, trusted=untrusted)
    df_in = pd.DataFrame(request_payload["instances"])
    probs = model.predict_proba(df_in)[:, 1]
    preds = model.predict(df_in)
    opt_threshold = float(model.best_threshold_)

    predictions = [
        {
            "churn_probability": float(p),
            "intervene": bool(pred == 1),
            "optimal_threshold": opt_threshold,
        }
        for p, pred in zip(probs, preds)
    ]
    return {"predictions": predictions}


if __name__ == "__main__":
    rng = np.random.default_rng(42)
    n = 900
    arr = rng.uniform(2000, 50000, size=n)
    usage = rng.normal(0, 1, size=n)
    vertical = rng.choice(["FinTech", "HealthTech", "Retail", "SaaS", "Gov"], size=n)
    tier = rng.choice(["Enterprise", "Growth", "Starter"], size=n)

    logits = -1.1 - 1.8 * usage + np.where(vertical == "Retail", 1.1, -0.3) + rng.normal(0, 0.5, size=n)
    y_all = (logits > 0.0).astype(int)
    tickets = [
        "cancel account billing outage timeout" if lbl == 1 else "dashboard export upgrade"
        for lbl in y_all
    ]
    usage_nan = usage.copy()
    usage_nan[rng.random(n) < 0.05] = np.nan

    df_all = pd.DataFrame(
        {
            "arr_usd": arr,
            "usage_delta": usage_nan,
            "vertical": vertical,
            "tier": tier,
            "ticket_text": tickets,
        }
    )
    X_tr, X_te, y_tr, y_te = train_test_split(
        df_all, y_all, test_size=0.25, stratify=y_all, random_state=42
    )

    capstone_est = build_and_fit_capstone_pipeline(X_tr, y_tr)
    assert capstone_est is not None, "Capstone estimator must be fitted."
    assert capstone_est.best_threshold_ < 0.35, (
        f"Optimal threshold should be < 0.35 due to -$4000 FN penalty, got {capstone_est.best_threshold_:.3f}"
    )

    probs_te = capstone_est.predict_proba(X_te)[:, 1]
    profit_default = business_net_profit_metric(y_te, (probs_te >= 0.50).astype(int))
    profit_tuned = business_net_profit_metric(y_te, capstone_est.predict(X_te))
    assert profit_tuned > profit_default, "Tuned threshold must achieve higher net profit than 0.50!"

    raw_skops = io.dumps(capstone_est)
    allowed = set(io.get_untrusted_types(data=raw_skops))
    payload = {"instances": X_te.iloc[:4].to_dict(orient="records")}
    resp = serve_vertex_ai_request(raw_skops, allowed, payload)

    assert "predictions" in resp and len(resp["predictions"]) == 4
    assert "churn_probability" in resp["predictions"][0]
    assert "intervene" in resp["predictions"][0]
    assert "optimal_threshold" in resp["predictions"][0]

    print(f"Optimal Threshold: {capstone_est.best_threshold_:.4f}")
    print(f"Default Profit/Acct: ${profit_default:,.2f} | Tuned Profit/Acct: ${profit_tuned:,.2f}")
    print("All Lesson 08.4 Capstone Reference Solution assertions passed!")
