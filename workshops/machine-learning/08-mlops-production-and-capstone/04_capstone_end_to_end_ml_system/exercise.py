"""
Lesson 08.4 Exercise: Enterprise Capstone — Multi-Modal Retention, Threshold Optimization & `.skops`.

Complete the three TODO functions to build, optimize, serialize, and verify the end-to-end
B2B customer retention system.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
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


def net_profit_per_account(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """
    TODO 1: Compute average net retention profit (USD per account) using `confusion_matrix`:
      - True Positive (TP)  : +$2,400
      - False Positive (FP) : -$400
      - False Negative (FN) : -$4,000
      - True Negative (TN)  : $0
    Return total_usd / len(y_true).
    """
    raise NotImplementedError("TODO 1: Implement net_profit_per_account")


def build_and_serialize_capstone(
    X_train: pd.DataFrame, y_train: np.ndarray, artifact_path: Path
) -> TunedThresholdClassifierCV:
    """
    TODO 2:
    1. Build a `ColumnTransformer` with:
       - 'num': Pipeline([SimpleImputer(strategy='median', add_indicator=True), RobustScaler()])
                on ['arr_usd', 'usage_yoy_delta', 'p99_latency_ms', 'open_incidents']
       - 'high_card': TargetEncoder(smooth='auto', cv=3) on ['vertical']
       - 'nom': OneHotEncoder(handle_unknown='infrequent_if_exist', sparse_output=False) on ['tier']
       - 'tfidf': TfidfVectorizer(max_features=24, ngram_range=(1, 2)) on 'ticket_text'
    2. Chain into a `StackingClassifier` (HistGradientBoostingClassifier + LogisticRegression)
       and wrap in `TunedThresholdClassifierCV` optimizing `make_scorer(net_profit_per_account)`
       over `thresholds=np.linspace(0.05, 0.85, 41)`.
    3. Fit on `(X_train, y_train)`, dump to `artifact_path` via `skops.io.dump`, and reload
       via `skops.io.load(artifact_path, trusted=skops.io.get_untrusted_types(file=artifact_path))`.
    4. Return the reloaded model.
    """
    raise NotImplementedError("TODO 2: Implement build_and_serialize_capstone")


def make_capstone_dataset(seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray, np.ndarray]:
    """Generates a multi-modal B2B telemetry dataset without label leakage into ticket_text."""
    rng = np.random.default_rng(seed)
    n = 1200
    arr_usd = np.clip(rng.lognormal(9.1, 0.65, size=n), 1500.0, 100000.0)
    usage_yoy_delta = rng.normal(0.0, 0.35, size=n)
    p99_latency_ms = rng.exponential(80.0, size=n) + 20.0
    open_incidents = rng.poisson(1.8, size=n).astype(float)
    verticals = rng.choice([f"V_{i:02d}" for i in range(12)], size=n)
    tiers = rng.choice(["Enterprise", "Growth", "Starter"], size=n, p=[0.25, 0.45, 0.30])

    latent = (
        -1.6
        - 3.0 * usage_yoy_delta
        + 0.008 * p99_latency_ms
        + 0.40 * open_incidents
        + np.where(np.isin(verticals, ["V_01", "V_04", "V_09"]), 1.1, -0.4)
        + rng.normal(0.0, 0.55, size=n)
    )
    y_all = (latent > 0.0).astype(int)

    risk_phrases = [
        "urgent cancellation billing sla outage timeout",
        "api latency spike escalation competitor migration",
        "renewal pushback budget cut seat reduction",
    ]
    healthy_phrases = [
        "onboarding sso upgrade expansion",
        "feature request dashboard export api quota",
        "positive quarterly business review renewal",
    ]
    text_latent = latent + rng.normal(0.0, 0.9, size=n)
    ticket_text = [
        rng.choice(risk_phrases)
        if text_latent[i] > 0.2
        else (
            rng.choice(healthy_phrases)
            if text_latent[i] < -0.2
            else "general support ticket account inquiry status check"
        )
        for i in range(n)
    ]
    usage_yoy_delta[rng.random(n) < 0.06] = np.nan

    X_all = pd.DataFrame(
        {
            "arr_usd": arr_usd,
            "usage_yoy_delta": usage_yoy_delta,
            "p99_latency_ms": p99_latency_ms,
            "open_incidents": open_incidents,
            "vertical": verticals,
            "tier": tiers,
            "ticket_text": ticket_text,
        }
    )
    return train_test_split(X_all, y_all, test_size=0.25, stratify=y_all, random_state=seed)


def verify_exercise(seed: int = 42) -> None:
    X_tr, X_te, y_tr, y_te = make_capstone_dataset(seed=seed)

    with tempfile.TemporaryDirectory() as tmpdir:
        skops_file = Path(tmpdir) / "capstone.skops"
        model = build_and_serialize_capstone(X_tr, y_tr, skops_file)
        assert skops_file.exists() and skops_file.stat().st_size > 0
        assert 0.05 < model.best_threshold_ < 0.50

        probs_te = model.predict_proba(X_te)[:, 1]
        preds_default = (probs_te >= 0.50).astype(int)
        preds_tuned = model.predict(X_te)

        profit_default = net_profit_per_account(y_te, preds_default)
        profit_tuned = net_profit_per_account(y_te, preds_tuned)
        assert profit_tuned > profit_default
        print("All Lesson 08.4 Capstone assertions PASSED!")


if __name__ == "__main__":
    verify_exercise()
