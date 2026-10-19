"""Folder 13 · Notebook 04 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 13-retrieval-augmented-generation/challenges/solutions/04_solutions.py

- Challenge 1: Confidence-Weighted Claim Faithfulness Autorater.
- Challenge 2: CI Regression Diff Reporter for RAG Prompts.
"""

from typing import Any

import learnkit  # noqa: I001
import matplotlib
import numpy as np

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: Confidence-Weighted Claim Faithfulness Autorater
# =====================================================================
class WeightedFaithfulnessAutorater:
    """Computes a soft probability-weighted faithfulness score across atomic claims."""

    def evaluate(self, claim_scores: list[float]) -> dict[str, Any]:
        """Maps raw logits to sigmoid probabilities and returns weighted score."""
        probs = [1.0 / (1.0 + np.exp(-s)) for s in claim_scores]
        mean_prob = float(np.mean(probs)) if probs else 0.0
        strict_pass = all(p >= 0.50 for p in probs)
        return {
            "mean_faithfulness_prob": round(mean_prob, 4),
            "claim_probabilities": [round(p, 4) for p in probs],
            "strict_grounding_pass": strict_pass,
        }


# =====================================================================
# Challenge 2: CI Regression Diff Reporter for RAG Prompts
# =====================================================================
class CIRegressionReporter:
    """Compares baseline vs candidate RAG evaluation metrics and formats a markdown summary."""

    def compare(
        self,
        baseline_metrics: list[float],
        candidate_metrics: list[float],
        threshold_delta: float = -0.02,
    ) -> dict[str, Any]:
        b_mean = float(np.mean(baseline_metrics))
        c_mean = float(np.mean(candidate_metrics))
        delta = c_mean - b_mean
        is_regression = delta < threshold_delta

        report_md = (
            "### RAG Evaluation Regression Gate Report\n"
            f"- **Baseline Mean:** {b_mean:.4f}\n"
            f"- **Candidate Mean:** {c_mean:.4f}\n"
            f"- **Delta:** {delta:+.4f}\n"
            f"- **Status:** {'❌ REGRESSION DETECTED' if is_regression else '✅ BUILD APPROVED'}\n"
        )

        return {
            "baseline_mean": b_mean,
            "candidate_mean": c_mean,
            "delta": delta,
            "is_regression": is_regression,
            "markdown_report": report_md,
        }


def main() -> None:
    print("Testing Challenge 1: WeightedFaithfulnessAutorater...")
    autorater = WeightedFaithfulnessAutorater()
    # High confidence claims (logits > 2.0) vs poor claim (logit < -2.0)
    good_claims = [2.5, 3.1, 1.8]
    mixed_claims = [2.5, -2.1, 1.8]

    res_good = autorater.evaluate(good_claims)
    res_mixed = autorater.evaluate(mixed_claims)
    print("Good claims eval:", res_good)
    print("Mixed claims eval:", res_mixed)

    learnkit.check(res_good["strict_grounding_pass"] is True, "Good claims should pass strict grounding")
    learnkit.check(res_mixed["strict_grounding_pass"] is False, "Mixed claims should fail strict grounding")

    print("\nTesting Challenge 2: CIRegressionReporter...")
    reporter = CIRegressionReporter()
    baseline = [0.85, 0.88, 0.90, 0.84, 0.86]
    candidate_good = [0.89, 0.91, 0.92, 0.88, 0.90]
    candidate_bad = [0.70, 0.72, 0.71, 0.69, 0.73]

    gate_good = reporter.compare(baseline, candidate_good)
    gate_bad = reporter.compare(baseline, candidate_bad)

    print("Candidate Good Report:\n", gate_good["markdown_report"])
    print("Candidate Bad Report:\n", gate_bad["markdown_report"])

    learnkit.check(not gate_good["is_regression"], "Improving candidate should not trigger regression")
    learnkit.check(gate_bad["is_regression"], "Degrading candidate must trigger regression")

    print("\n✅ All Challenge 1 & 2 solutions verified successfully.")


if __name__ == "__main__":
    main()
