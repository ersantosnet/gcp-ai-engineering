"""Folder 13 · Notebook 01 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 13-retrieval-augmented-generation/challenges/solutions/01_solutions.py

- Challenge 1: Dynamic Threshold Optimizer for Confidence-Gated RAG Abstention.
- Challenge 2: Multi-Span Citation Extractor and Validator.
"""

import re
from typing import Any

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: Dynamic Threshold Optimizer
# =====================================================================
class DynamicThresholdOptimizer:
    """Calibrates optimal RAG abstention threshold maximizing F1 classification."""

    def __init__(self, candidate_thresholds: list[float] | None = None) -> None:
        self.candidate_thresholds = candidate_thresholds or [0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50]

    def optimize(
        self,
        in_domain_scores: list[float],
        out_of_domain_scores: list[float],
    ) -> dict[str, Any]:
        """Finds threshold maximizing F1 score (in-domain should answer, out-of-domain should abstain)."""
        best_f1 = -1.0
        best_threshold = self.candidate_thresholds[0]

        for theta in self.candidate_thresholds:
            # In-domain answered (score >= theta) = True Positive
            tp = sum(1 for s in in_domain_scores if s >= theta)
            # In-domain abstained (score < theta) = False Negative
            fn = sum(1 for s in in_domain_scores if s < theta)
            # Out-of-domain answered (score >= theta) = False Positive
            fp = sum(1 for s in out_of_domain_scores if s >= theta)
            # Out-of-domain abstained (score < theta) = True Negative
            _tn = sum(1 for s in out_of_domain_scores if s < theta)

            precision = tp / max(1, tp + fp)
            recall = tp / max(1, tp + fn)
            f1 = (2 * precision * recall) / max(1e-6, precision + recall)

            if f1 > best_f1:
                best_f1 = f1
                best_threshold = theta

        return {
            "optimal_threshold": best_threshold,
            "best_f1": round(best_f1, 4),
        }


# =====================================================================
# Challenge 2: Multi-Span Citation Extractor & Validator
# =====================================================================
class MultiSpanCitationValidator:
    """Extracts and verifies multi-chunk citations (e.g. [chunk_1, chunk_2])."""

    def extract_citations(self, text: str) -> list[str]:
        """Extracts individual chunk IDs from comma-separated bracketed citations."""
        matches = re.findall(r"\[([\w\s,-]+)\]", text)
        cited_ids = []
        for match in matches:
            parts = [p.strip() for p in match.split(",") if p.strip()]
            cited_ids.extend(parts)
        return cited_ids

    def validate(self, text: str, retrieved_ids: set[str]) -> tuple[bool, set[str]]:
        """Asserts that all extracted chunk IDs belong to the retrieved set."""
        cited = set(self.extract_citations(text))
        phantom_citations = cited - retrieved_ids
        is_valid = len(phantom_citations) == 0
        return is_valid, phantom_citations


def main() -> None:
    print("Testing Challenge 1: DynamicThresholdOptimizer...")
    optimizer = DynamicThresholdOptimizer()
    id_scores = [0.55, 0.62, 0.48, 0.70, 0.52, 0.65, 0.41, 0.58]
    ood_scores = [0.15, 0.22, 0.18, 0.29, 0.25, 0.31, 0.12, 0.20]

    opt_res = optimizer.optimize(id_scores, ood_scores)
    print("Optimal Calibration Result:", opt_res)
    learnkit.check(opt_res["best_f1"] >= 0.90, "Optimal threshold should achieve high F1 separation")
    learnkit.check(0.30 <= opt_res["optimal_threshold"] <= 0.40, "Optimal threshold should lie between 0.30 and 0.40")

    print("\nTesting Challenge 2: MultiSpanCitationValidator...")
    validator = MultiSpanCitationValidator()
    sample_text = "The PWA binds to port 8085 [doc_01, doc_02] and uses Firestore [doc_03]."
    retrieved = {"doc_01", "doc_02", "doc_03", "doc_04"}

    extracted = validator.extract_citations(sample_text)
    print("Extracted Citations:", extracted)
    learnkit.check(extracted == ["doc_01", "doc_02", "doc_03"], "Multi-chunk brackets must be parsed cleanly")

    is_valid, phantoms = validator.validate(sample_text, retrieved)
    learnkit.check(is_valid and not phantoms, "Valid citations must pass")

    bad_text = "This claim references a phantom [doc_999]."
    bad_valid, bad_phantoms = validator.validate(bad_text, retrieved)
    learnkit.check(not bad_valid and "doc_999" in bad_phantoms, "Phantom citations must be flagged")

    print("\n✅ All Challenge 1 & 2 solutions verified successfully.")


if __name__ == "__main__":
    main()
