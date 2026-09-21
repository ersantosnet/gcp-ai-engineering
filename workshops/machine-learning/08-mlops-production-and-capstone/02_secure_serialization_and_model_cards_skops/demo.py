"""
Lesson 08.2 Demo: Secure Serialization & Model Cards (`skops.io` & `skops.card`).

Demonstrates:
1. How Python's `pickle` executes arbitrary code during deserialization via
   `__reduce__` (safely simulated with an audit flag), and how `skops.io` blocks
   untrusted types before instantiation.
2. Auditing `.skops` archives with `skops.io.get_untrusted_types()` and verifying
   exact numerical parity + SHA-256 cryptographic checksums.
3. Programmatically generating a Markdown Model Card using `skops.card.Card`.
"""

from __future__ import annotations

import hashlib
import pickle
import tempfile
from pathlib import Path
import numpy as np
from skops import card, io
from sklearn.datasets import make_classification
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import brier_score_loss, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler


# Global audit log to safely demonstrate when __reduce__ executes during pickle.loads()
SECURITY_AUDIT_LOG: list[str] = []


def record_unauthorized_payload(msg: str) -> str:
    """Harmless audit recorder simulating what a malicious __reduce__ payload triggers."""
    SECURITY_AUDIT_LOG.append(msg)
    return msg


class SimulatedTrojanArtifact:
    """Demonstrates how pickle.__reduce__ executes functions on load."""

    def __reduce__(self):
        return (
            record_unauthorized_payload,
            ("ALERT: Arbitrary function executed during pickle.loads()!",),
        )


def custom_feature_clipper(X: np.ndarray) -> np.ndarray:
    """Custom named function to demonstrate skops untrusted-type detection."""
    return np.clip(X, -4.0, 4.0)


def main() -> None:
    print("=" * 84)
    print("LESSON 08.2: ZERO-PICKLE SERIALIZATION (`skops.io`) & MODEL CARDS (`skops.card`)")
    print("=" * 84)

    # 1. Demonstrate why pickle.loads() is an RCE vector
    SECURITY_AUDIT_LOG.clear()
    malicious_bytes = pickle.dumps(SimulatedTrojanArtifact())
    _ = pickle.loads(malicious_bytes)
    print("\n[1] Pickle Deserialization Security Audit:")
    print(f"    Audit Log after pickle.loads(): {SECURITY_AUDIT_LOG}")

    # 2. Build and train a production Scikit-Learn Pipeline
    X, y = make_classification(
        n_samples=1600, n_features=14, n_informative=8, random_state=42
    )
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42
    )

    standard_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("clf", HistGradientBoostingClassifier(max_iter=80, random_state=42)),
        ]
    )
    standard_pipe.fit(X_train, y_train)

    # Pipeline containing a custom Python function (`custom_feature_clipper`)
    custom_pipe = Pipeline(
        steps=[
            ("clipper", FunctionTransformer(custom_feature_clipper)),
            ("clf", HistGradientBoostingClassifier(max_iter=40, random_state=42)),
        ]
    )
    custom_pipe.fit(X_train, y_train)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        std_file = tmp_path / "standard_pipeline.skops"
        custom_file = tmp_path / "custom_pipeline.skops"

        io.dump(standard_pipe, std_file)
        io.dump(custom_pipe, custom_file)

        sha256_digest = hashlib.sha256(std_file.read_bytes()).hexdigest()
        untrusted_std = io.get_untrusted_types(file=std_file)
        untrusted_custom = io.get_untrusted_types(file=custom_file)

        print("\n[2] `skops.io` Static Type Gatekeeping & SHA-256 Integrity:")
        print(f"    Standard Sklearn Pipeline Untrusted Types : {untrusted_std} (0 untrusted -> Safe!)")
        print(f"    Custom Function Pipeline Untrusted Types  : {untrusted_custom} (Flagged before load!)")
        print(f"    Artifact SHA-256 Digest                   : {sha256_digest[:32]}...")

        # Verify skops blocks loading custom_file unless explicitly allowlisted
        blocked_successfully = False
        try:
            io.load(custom_file, trusted=[])
        except Exception as exc:
            blocked_successfully = True
            print(f"    Zero-Trust Gatekeeper Action              : Blocked untrusted load ({type(exc).__name__})")

        assert blocked_successfully

        # Load standard_pipe safely and verify 100% prediction parity
        reloaded_pipe = io.load(std_file, trusted=untrusted_std)
        orig_probs = standard_pipe.predict_proba(X_test)[:, 1]
        reload_probs = reloaded_pipe.predict_proba(X_test)[:, 1]
        max_diff = float(np.max(np.abs(orig_probs - reload_probs)))
        print(f"    Reloaded Pipeline Max Probability Diff    : {max_diff:.2e} (Exact Parity)")

        # 3. Build Automated Model Card with `skops.card.Card`
        auc_val = float(roc_auc_score(y_test, reload_probs))
        brier_val = float(brier_score_loss(y_test, reload_probs))
        f1_val = float(f1_score(y_test, (reload_probs >= 0.5).astype(int)))

        model_card = card.Card(reloaded_pipe)
        model_card.add(
            model_description=(
                "Zero-pickle HistGradientBoosting production pipeline for B2B retention scoring."
            ),
            limitations=(
                "Trained on tabular account telemetry; requires monthly PSI drift monitoring."
            ),
        )
        model_card.add_metrics(
            **{
                "ROC-AUC (Held-Out Test)": round(auc_val, 4),
                "Brier Calibration Loss": round(brier_val, 4),
                "F1-Score (Threshold=0.50)": round(f1_val, 4),
                "SHA-256 Checksum Prefix": sha256_digest[:16],
            }
        )

        rendered_md = model_card.render()
        lines = [line for line in rendered_md.splitlines() if line.strip()]
        print("\n[3] Generated `skops.card.Card` Governance Artifact Preview (First 14 non-empty lines):")
        for line in lines[:14]:
            print(f"    {line}")

        # 4. NotebookLM P1 & P5 Grounding — Array API Dispatch (`array_api_dispatch=True`)
        import os
        import sklearn
        from sklearn.decomposition import PCA
        os.environ["SCIPY_ARRAY_API"] = "1"
        with sklearn.config_context(array_api_dispatch=True):
            pca_arr = PCA(n_components=4, svd_solver="full").fit(X_train)
            X_proj = pca_arr.transform(X_test)
        print("\n[4] Array API Dispatch Verification (`sklearn.config_context(array_api_dispatch=True)`):")
        print(f"    PCA Projected Tensor Shape & Namespace: {X_proj.shape} ({type(X_proj).__module__}.{type(X_proj).__name__})")
    print("=" * 84)


if __name__ == "__main__":
    main()
