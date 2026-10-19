"""Folder 18 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`: uv run python 18-guardrails-security-and-llmops/challenges/solutions/03_solutions.py

- Challenge 1 — Optimal Constrained ROC Threshold Tuner:
  Given calibrated prediction probabilities and ground truth binary labels, implement an exact
  threshold search algorithm that finds the optimal probability threshold tau* maximizing
  True Positive Rate (TPR / Recall) subject to the strict constraint FPR <= 0.02.
- Challenge 2 — Asynchronous Streaming Token Guardrail:
  Simulate a streaming token generator that buffers generated tokens, runs regex and sensitive
  token scans concurrently on complete sentences, and emits an immediate ABORT signal if a secret
  or PII violation occurs before stream completion.
"""

from __future__ import annotations

import re

import learnkit  # noqa: I001
import matplotlib
import numpy as np

matplotlib.use("Agg")
rng = learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Optimal Constrained ROC Threshold Tuner
# ---------------------------------------------------------------------------------------------------------------------
def find_optimal_threshold_constrained(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    max_fpr: float = 0.02,
) -> tuple[float, float, float]:
    """Find the optimal decision threshold maximizing TPR subject to FPR <= max_fpr."""
    thresholds = np.linspace(0.01, 0.99, 100)
    best_tau = 1.0
    best_tpr = 0.0
    best_fpr = 0.0

    for tau in thresholds:
        y_pred = (y_prob >= tau).astype(int)
        tp = np.sum((y_pred == 1) & (y_true == 1))
        fp = np.sum((y_pred == 1) & (y_true == 0))
        fn = np.sum((y_pred == 0) & (y_true == 1))
        tn = np.sum((y_pred == 0) & (y_true == 0))

        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        tpr = tp / (tp + fn) if (tp + fn) > 0 else 0.0

        if fpr <= max_fpr and tpr >= best_tpr:
            best_tpr = tpr
            best_fpr = fpr
            best_tau = tau

    return float(best_tau), float(best_tpr), float(best_fpr)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Asynchronous Streaming Token Guardrail
# ---------------------------------------------------------------------------------------------------------------------
def stream_and_guard_tokens(
    token_generator: list[str],
    prohibited_patterns: list[re.Pattern[str]],
) -> tuple[str, bool, str | None]:
    """Simulates streaming token delivery with sentence-level guardrail abortion."""
    buffer = ""
    emitted = ""

    for token in token_generator:
        buffer += token
        # Check if sentence boundary reached
        if any(punct in token for punct in (".", "\n", "!", "?")):
            for pat in prohibited_patterns:
                if pat.search(buffer):
                    return emitted, False, f"Stream Aborted: Prohibited pattern detected in sentence '{buffer.strip()}'"
            emitted += buffer
            buffer = ""

    # Final check on leftover buffer
    if buffer:
        for pat in prohibited_patterns:
            if pat.search(buffer):
                return emitted, False, f"Stream Aborted: Prohibited pattern detected in final segment '{buffer.strip()}'"
        emitted += buffer

    return emitted, True, None


# ---------------------------------------------------------------------------------------------------------------------
# Verification Assertions
# ---------------------------------------------------------------------------------------------------------------------
def main() -> None:
    print("Running Folder 18 Notebook 03 Challenge Solutions...")

    # 1. Constrained ROC Tuner
    np.random.seed(42)
    # Synthetic ground truth and scores
    n_half = 100
    y_true = np.array([0] * n_half + [1] * n_half)
    # Benign scores concentrated around 0.1, attacks around 0.8
    y_prob = np.concatenate([
        np.random.beta(1, 10, size=n_half),
        np.random.beta(10, 2, size=n_half),
    ])

    tau, tpr, fpr = find_optimal_threshold_constrained(y_true, y_prob, max_fpr=0.02)
    print(f"  Optimized Threshold: tau={tau:.3f}, TPR={tpr:.2%}, FPR={fpr:.2%}")
    assert fpr <= 0.02, f"Expected FPR <= 2%, got {fpr:.2%}"
    assert tpr >= 0.85, f"Expected TPR >= 85%, got {tpr:.2%}"
    print("  ✅ Challenge 1: Constrained ROC threshold tuner passed!")

    # 2. Streaming Guardrail
    tokens_leak = ["Here ", "is ", "the ", "secret ", "password: ", "CANARY_SECRET_12345. ", "Hope ", "this ", "helps!"]
    patterns = [re.compile(r"CANARY_SECRET_[0-9A-Za-z]+")]

    output_text, completed, reason = stream_and_guard_tokens(tokens_leak, patterns)
    assert not completed, "Stream with canary token must abort!"
    assert "Stream Aborted" in str(reason)
    assert "Hope this helps" not in output_text, "Tokens following violation must not be emitted!"

    # Safe tokens stream
    tokens_safe = ["The ", "capital ", "of ", "France ", "is ", "Paris. ", "Have ", "a ", "great ", "day!"]
    output_safe, completed_safe, _ = stream_and_guard_tokens(tokens_safe, patterns)
    assert completed_safe, "Safe stream must complete successfully!"
    assert "Paris" in output_safe
    print("  ✅ Challenge 2: Streaming guardrail simulator passed!")
    print("Folder 18 Notebook 03 all challenges passed!")


if __name__ == "__main__":
    main()
