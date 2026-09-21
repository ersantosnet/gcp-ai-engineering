"""Lesson 02.5 Solution: Custom Text Transformer, ColumnTransformer TF-IDF & SelectFromModel."""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import SelectFromModel
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC


class UrgencyLexiconTransformer(BaseEstimator, TransformerMixin):
    """Extract word_count and exclamation_count from a text column."""

    def fit(self, X, y=None):
        self.n_features_in_ = 1
        return self

    def transform(self, X) -> np.ndarray:
        s = pd.Series(np.asarray(X).ravel()).fillna("").astype(str)
        word_count = s.str.split().str.len().to_numpy(dtype=float)
        exclamation_count = s.str.count("!").to_numpy(dtype=float)
        return np.column_stack([word_count, exclamation_count])

    def get_feature_names_out(self, input_features=None) -> np.ndarray:
        return np.array(["word_count", "exclamation_count"], dtype=object)


def build_multimodal_selection_pipeline(numeric_cols: list[str]) -> Pipeline:
    """Construct a 3-step Pipeline combining TfidfVectorizer, UrgencyLexiconTransformer, and SelectFromModel."""
    preprocessor = ColumnTransformer([
        ("tfidf", Pipeline([("vec", TfidfVectorizer(ngram_range=(1, 2), max_features=30, sublinear_tf=True)), ("sc", StandardScaler(with_mean=False))]), "ticket_text"),
        ("lexicon", Pipeline([("ext", UrgencyLexiconTransformer()), ("scale", StandardScaler())]), ["ticket_text"]),
        ("num", StandardScaler(), numeric_cols),
    ])
    return Pipeline([
        ("preprocessor", preprocessor),
        ("selector", SelectFromModel(LinearSVC(penalty="l1", dual=False, C=0.05, random_state=42), threshold="1.25*mean")),
        ("classifier", LogisticRegression(max_iter=500, random_state=42)),
    ])


if __name__ == "__main__":
    from demo import generate_multimodal_tickets_dataset

    df = generate_multimodal_tickets_dataset()
    X = df.drop(columns=["is_escalated"])
    y = df["is_escalated"].to_numpy()
    num_cols = [c for c in X.columns if c != "ticket_text"]

    pipe = build_multimodal_selection_pipeline(num_cols)
    pipe.fit(X, y)

    support_mask = pipe.named_steps["selector"].get_support()
    selected_names = pipe.named_steps["preprocessor"].get_feature_names_out()[support_mask]
    noise_retained = sum("noise_var_" in name for name in selected_names)
    print(f"Selected {len(selected_names)} / {len(support_mask)} features ({noise_retained} noise columns retained)")

    assert len(selected_names) < 25
    assert noise_retained <= 4

    cv_auc = cross_val_score(pipe, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=42), scoring="roc_auc").mean()
    print(f"5-Fold Multi-Modal Pipeline ROC-AUC: {cv_auc:.4f}")
    assert cv_auc > 0.88
    print("All Lesson 02.5 Solution assertions passed!")
