"""Lesson 02.5 Demo: Multi-Modal TF-IDF + Custom Transformer + SelectFromModel & RFECV."""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import HashingVectorizer, TfidfVectorizer
from sklearn.feature_selection import RFECV, SelectFromModel
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC
from sklearn.utils.validation import check_is_fitted


class TicketMetadataExtractor(BaseEstimator, TransformerMixin):
    """Custom Scikit-Learn 1.6+ compliant transformer extracting urgency signals from ticket text."""

    def __init__(self, urgency_keywords: tuple[str, ...] = ("outage", "breach", "lawyer", "cancel", "down")) -> None:
        self.urgency_keywords = urgency_keywords

    def __sklearn_tags__(self):
        tags = super().__sklearn_tags__()
        tags.input_tags.string = True
        tags.input_tags.allow_nan = True
        tags.input_tags.two_d_array = True
        return tags

    def fit(self, X, y=None):
        self.n_features_in_ = 1 if np.asarray(X).ndim == 1 else np.asarray(X).shape[1]
        self.feature_names_out_ = np.array(["char_length", "exclamation_count", "urgency_keyword_hits"], dtype=object)
        return self

    def transform(self, X) -> np.ndarray:
        check_is_fitted(self, attributes=["n_features_in_", "feature_names_out_"])
        series = pd.Series(np.asarray(X).ravel()).fillna("").astype(str)
        char_len = series.str.len().to_numpy(dtype=float)
        exclamations = series.str.count("!").to_numpy(dtype=float)
        lower_s = series.str.lower()
        kw_hits = np.zeros(len(series), dtype=float)
        for kw in self.urgency_keywords:
            kw_hits += lower_s.str.contains(kw, regex=False).to_numpy(dtype=float)
        return np.column_stack([char_len, exclamations, kw_hits])

    def get_feature_names_out(self, input_features=None) -> np.ndarray:
        check_is_fitted(self, attributes=["feature_names_out_"])
        return self.feature_names_out_


def generate_multimodal_tickets_dataset(n: int = 1200, n_noise_cols: int = 25, random_state: int = 42) -> pd.DataFrame:
    """Synthesize support tickets with structured telemetry, text transcripts, and 25 pure-noise features."""
    rng = np.random.default_rng(random_state)
    urgent_phrases = [
        "production outage system down critical cancel contract!",
        "security breach error 500 lawyer escalation immediately!!",
        "database cluster down severe outage cancel subscription!",
        "api latency spike production down urgent escalation!",
    ]
    normal_phrases = [
        "question about monthly invoice billing pdf download",
        "how to add a new team member seat in dashboard settings",
        "feature request for dark mode export csv report",
        "updating credit card expiration date in billing portal",
    ]

    is_escalated = rng.binomial(1, 0.28, size=n)
    texts = []
    for label in is_escalated:
        if label == 1 and rng.random() < 0.82:
            texts.append(rng.choice(urgent_phrases))
        elif label == 0 and rng.random() < 0.85:
            texts.append(rng.choice(normal_phrases))
        else:
            texts.append(rng.choice(urgent_phrases + normal_phrases))

    downtime_mins = np.where(is_escalated == 1, rng.exponential(25.0, size=n), rng.exponential(5.0, size=n))
    account_mrr = rng.normal(2500, 600, size=n).clip(200, 10000)

    data = {
        "ticket_text": texts,
        "downtime_mins": downtime_mins,
        "account_mrr": account_mrr,
        "is_escalated": is_escalated,
    }
    for j in range(n_noise_cols):
        data[f"noise_var_{j:02d}"] = rng.normal(0, 1, size=n)
    return pd.DataFrame(data)


def main() -> None:
    print("=" * 78)
    print("LESSON 02.5: MULTI-MODAL TF-IDF, CUSTOM ESTIMATORS & FEATURE SELECTION")
    print("=" * 78)
    df = generate_multimodal_tickets_dataset()
    X = df.drop(columns=["is_escalated"])
    y = df["is_escalated"].to_numpy()
    num_cols = [c for c in X.columns if c != "ticket_text"]

    preprocessor = ColumnTransformer([
        ("tfidf", Pipeline([("vec", TfidfVectorizer(ngram_range=(1, 2), max_features=35, sublinear_tf=True)), ("sc", StandardScaler(with_mean=False))]), "ticket_text"),
        ("text_stats", Pipeline([("ext", TicketMetadataExtractor()), ("sc", StandardScaler())]), ["ticket_text"]),
        ("num", StandardScaler(), num_cols),
    ])

    X_feat = preprocessor.fit_transform(X, y)
    feat_names = preprocessor.get_feature_names_out()
    print(f"Total Engineered Features before Selection: {X_feat.shape[1]} (35 TF-IDF + 3 Custom Stats + 27 Numeric)")

    # 1. L1 SelectFromModel
    l1_selector = SelectFromModel(
        LinearSVC(penalty="l1", dual=False, C=0.03, random_state=42)
    )
    X_l1 = l1_selector.fit_transform(X_feat, y)
    kept_l1 = feat_names[l1_selector.get_support()]
    noise_kept_l1 = sum("noise_var_" in f for f in kept_l1)

    # 2. RFECV (Recursive Feature Elimination with Cross-Validation)
    rfecv = RFECV(
        estimator=LogisticRegression(max_iter=500, random_state=42),
        step=5,
        cv=StratifiedKFold(5, shuffle=True, random_state=42),
        scoring="roc_auc",
    )
    X_rfe = rfecv.fit_transform(X_feat, y)
    kept_rfe = feat_names[rfecv.get_support()]
    noise_kept_rfe = sum("noise_var_" in f for f in kept_rfe)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    pipes = {
        "All 65 Features (Unpruned with 25 Noise Cols)": Pipeline([("pre", preprocessor), ("clf", LogisticRegression(C=1.0, max_iter=500))]),
        f"SelectFromModel L1 ({X_l1.shape[1]} features kept, {noise_kept_l1} noise)": Pipeline([("pre", preprocessor), ("sel", l1_selector), ("clf", LogisticRegression(C=1.0, max_iter=500))]),
        f"RFECV Optimal ({X_rfe.shape[1]} features kept, {noise_kept_rfe} noise)": Pipeline([("pre", preprocessor), ("sel", rfecv), ("clf", LogisticRegression(C=1.0, max_iter=500))]),
    }

    rows = []
    for name, p in pipes.items():
        auc = cross_val_score(p, X, y, cv=cv, scoring="roc_auc").mean()
        rows.append({"Pipeline Configuration": name, "5-Fold ROC-AUC": f"{auc:.4f}"})

    print("\n--- MULTI-MODAL FEATURE SELECTION BENCHMARK ---")
    print(pd.DataFrame(rows).to_string(index=False))
    print("\nTop Retained Signal Features (SelectFromModel L1):", [str(f) for f in kept_l1[:8]])

    # 3. NotebookLM P4 & P5 Grounding: Stateless Out-of-Core Streaming (HashingVectorizer + partial_fit)
    print("\n--- PART 2: OUT-OF-CORE STREAMING TEXT CLASSIFICATION (HashingVectorizer + partial_fit) ---")
    hasher = HashingVectorizer(n_features=2**10, alternate_sign=False, ngram_range=(1, 2))
    stream_clf = SGDClassifier(loss="log_loss", alpha=1e-4, random_state=42)
    batch_size = 250
    for start in range(0, 1000, batch_size):
        X_chunk = hasher.transform(df["ticket_text"].iloc[start : start + batch_size])
        y_chunk = y[start : start + batch_size]
        stream_clf.partial_fit(X_chunk, y_chunk, classes=np.array([0, 1]))
    X_eval_hash = hasher.transform(df["ticket_text"].iloc[1000:])
    stream_auc = roc_auc_score(y[1000:], stream_clf.predict_proba(X_eval_hash)[:, 1])
    print(f"    Stateless HashingVectorizer (1,024 buckets) + 4 Mini-Batch partial_fit() Test ROC-AUC: {stream_auc:.4f}")


if __name__ == "__main__":
    main()
