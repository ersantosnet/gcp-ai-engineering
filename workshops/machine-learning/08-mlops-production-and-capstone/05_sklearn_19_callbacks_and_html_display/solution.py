#!/usr/bin/env python3
"""Lesson 08.5 Solution: Scikit-Learn HTML Estimator Audit & Staged Iteration Monitor."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.utils import estimator_html_repr


def audit_pipeline_html_and_trace(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
) -> tuple[str, pd.DataFrame]:
    """Fit a pandas-output Pipeline, export its HTML representation, and record staged validation metrics."""
    num_pipe = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    preproc = ColumnTransformer(
        [
            ("num", num_pipe, ["spend_usd", "tenure_months", "support_calls"]),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["plan_tier"]),
        ]
    )
    pipe = Pipeline(
        [
            ("preprocess", preproc),
            ("classifier", HistGradientBoostingClassifier(max_iter=35, learning_rate=0.08, random_state=42)),
        ]
    )
    pipe.set_output(transform="pandas")
    pipe.fit(X_train, y_train)

    html_str = estimator_html_repr(pipe)
    X_te_trans = pipe.named_steps["preprocess"].transform(X_test)
    clf: HistGradientBoostingClassifier = pipe.named_steps["classifier"]

    rows = []
    for idx, proba in enumerate(clf.staged_predict_proba(X_te_trans), start=1):
        rows.append(
            {
                "iteration": idx,
                "val_log_loss": float(log_loss(y_test, proba)),
                "val_roc_auc": float(roc_auc_score(y_test, proba[:, 1])),
            }
        )
    return html_str, pd.DataFrame(rows)


if __name__ == "__main__":
    rng = np.random.default_rng(42)
    n = 800
    df = pd.DataFrame(
        {
            "spend_usd": rng.lognormal(4.5, 0.7, size=n),
            "tenure_months": rng.integers(1, 60, size=n).astype(float),
            "support_calls": rng.poisson(2.2, size=n).astype(float),
            "plan_tier": rng.choice(["Starter", "Pro", "Enterprise"], size=n),
        }
    )
    y = (
        -0.7 - 0.04 * df["tenure_months"].to_numpy() + 0.4 * df["support_calls"].to_numpy() + rng.normal(0, 0.5, size=n)
        > 0
    ).astype(int)

    X_tr, X_te, y_tr, y_te = train_test_split(df, y, test_size=0.25, stratify=y, random_state=42)
    html_str, trace_df = audit_pipeline_html_and_trace(X_tr, y_tr, X_te, y_te)
    assert "HistGradientBoostingClassifier" in html_str
    assert list(trace_df.columns) == ["iteration", "val_log_loss", "val_roc_auc"]
    assert trace_df["val_roc_auc"].max() > 0.70
    print("All Lesson 08.5 Solution assertions passed!")
